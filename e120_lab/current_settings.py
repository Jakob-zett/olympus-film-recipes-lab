"""Native current-record access using parsed stock defaults in host RAM.

SPDX-License-Identifier: MIT
Not a GUI edit, initialized camera state, bank commit or nonvolatile write.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, SP, SAVED, Region, ENGINE
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers
from e120_lab.settings_schema import initialize as schema_init, HASH

SOURCE=0x600FB950
DIRECTORY=0xA1BE81F4
PAYLOAD=0x19600000
GET,SET=0x602CB5F2,0x602CB645


def invoke(state,entry,mask,frame,registers=None):
    state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,**(registers or {}))
    before=state.steps;result=state.run({CALLER+7},limit=200000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            f"Current-setting call stopped: {result['status']} {result.get('fault')}")
    require(all(state.regs[k]==v for k,v in SAVED.items()),'Saved registers changed')
    return state.regs['d0'],state.steps-before


def setup(image, *, full_mode=False):
    source=0x600FB170 if full_mode else SOURCE
    if full_mode:
        require(image[0x600762F8-BASE:0x600762FE-BASE]==b'\xfc\xdd'+struct.pack('<I',0x600FB168),
                'Native full Mode-store source binding differs')
        require(struct.unpack_from('<H',image,0x600FB168-BASE)[0]==0x2C,
                'E120 Mode-store type differs')
    state=E120State(image,0x600760D6,0xF0,44)
    state.ram('source_directory',0x19300000,bytes(32768),aliases=False)
    state.ram('runtime_directory',DIRECTORY,bytes(32768))
    state.ram('current_payload',PAYLOAD,b'\xa5'*0x20000,aliases=False)
    invoke(state,0x600760D6,0xF0,44,{'a0':source,'a1':0,'d0':0x19300000})
    original=state.read(0x19300000,32768)
    invoke(state,0x600760D6,0xF0,44,{'a0':source,'a1':PAYLOAD,'d0':DIRECTORY})
    relocated=state.read(DIRECTORY,32768);records={}
    for offset in range(0,32768,8):
        key,count,source=struct.unpack_from('<HHI',original,offset)
        if not source:continue
        other,n,destination=struct.unpack_from('<HHI',relocated,offset)
        require((other,n)==(key,count),'Record relocation changed identity/count')
        width=(key&3) or 4;size=count*width
        require(BASE<=source<source+size<=BASE+len(image) and
                PAYLOAD<=destination<destination+size<=PAYLOAD+0x20000,'Record extent escaped verified inputs')
        state.write(destination,image[source-BASE:source-BASE+size])
        records[key]=(destination,size,width)
    state.regions.append(Region('cpu0',0x8050,bytes(4)))
    state.ram('primary_directory_scenario',0xA1BE81F0,bytes(2))
    state.ram('pointer_cache',0xA1C187D4,bytes(1028*4))
    state.ram('cache_enabled_scenario',0xA1C19EE0,b'\x01')
    state.ram('write_inhibit_scenario',0x61874628,b'\x00')
    state.ram('compound_scratch_ring',0x61862B48,b'\xa5'*1280)
    state.ram('compound_scratch_cursor',0x61863048,b'\x00')
    registry,_,_=schema_init(image);state.ram('type_registry',HASH,registry)
    helpers,_=load_helpers(image)
    state.regions.append(Region('helpers',0x47001000,helpers,'rx'))
    return state,records


def compound(state):
    invoke(state,0x6029C442,0xF0,88,{'d0':111})
    pointer=state.regs['a0'];data=state.read(pointer,64)
    value,_=invoke(state,0x602A4E67,0xE0,16,{'d0':111,'d1':pointer})
    return pointer,data,value


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    state,records=setup(image);rows=[]
    for key,value in ((111,2),(897,0),(111,5),(897,1),(111,2),(897,0)):
        record,index=struct.unpack_from('<HH',image,0x603AA9E0-BASE+4*key)
        pointer,size,width=records[record];target=pointer+index*width
        before=state.read(PAYLOAD,0x20000)
        _,steps=invoke(state,SET,0xC0,12,{'d0':key,'d1':value})
        after=state.read(PAYLOAD,0x20000)
        expected=bytearray(before);relative=target-PAYLOAD
        expected[relative:relative+width]=value.to_bytes(width,'little')
        require(after==expected,'Current setter changed another record or bank')
        current,_=invoke(state,GET,0,4,{'d0':key})
        require(current==value,'Current getter did not return stored scalar')
        rows.append(dict(setting=key,value=value,record=hex(record),width=width,
                         native_set_instructions=steps,only_target_cell_changed=True))
    # Both scalar reads and the rotating compound scratch buffer now execute
    # natively; no getter or scratch-pointer result is modeled.
    modes=[]
    for mode,aux,public in ((2,0,1),(5,1,3)):
        for key,value in ((111,mode),(897,aux)):
            invoke(state,SET,0xC0,12,{'d0':key,'d1':value})
        pointer,data,value=compound(state)
        require(data==struct.pack('<16I',mode,aux,*([0]*14)),'Native compound getter differs')
        require(value==public,'Native public conversion differs')
        modes.append(dict(raw_values=[mode,aux],public_value=public,scratch=hex(pointer),
                          no_scalar_getter_models=True))
    for key,value in ((111,2),(897,0),(111,5)):
        invoke(state,SET,0xC0,12,{'d0':key,'d1':value})
    _,intermediate,value=compound(state)
    require(value==27 and struct.unpack_from('<2I',intermediate)==(5,0),
            'Direct scalar-edit intermediate state differs')
    invoke(state,SET,0xC0,12,{'d0':897,'d1':1})
    require(compound(state)[2]==3,'Complete scalar pair did not restore canonical conversion')
    first_pointer=None;first_copy=None
    for index in range(21):
        mode,aux=(2,0) if index==0 else (5,1)
        for key,value in ((111,mode),(897,aux)):
            invoke(state,SET,0xC0,12,{'d0':key,'d1':value})
        pointer,data,_=compound(state)
        if index==0:first_pointer,first_copy=pointer,data
    require(pointer==first_pointer and state.read(first_pointer,64)==data and data!=first_copy,
            'Native temporary-buffer reuse changed')
    state.write(0x61874628,b'\x01')
    before=state.read(PAYLOAD,0x20000)
    invoke(state,SET,0xC0,12,{'d0':111,'d1':2})
    require(state.read(PAYLOAD,0x20000)==before,'Write inhibit failed')
    require(invoke(state,GET,0,4,{'d0':111})[0]==5,'Inhibited setter changed current mode')
    return dict(passed=True,main_sha256=sha(image),native_record_suffix=hex(SOURCE),
        parsed_records=len(records),current_record_cases=rows,compound_mode_cases=modes,
        intermediate_scalar_edit=dict(values=[5,0],converted_public_value=27,
            canonical_after_second_scalar_write=3,registered_edit_route_executed=False),
        scratch_lifetime=dict(calls=21,reused_first_pointer=hex(first_pointer),
            earlier_pointer_contents_overwritten=True,host_copy_sha256=sha(first_copy),
            later_contents_sha256=sha(data),camera_image_snapshot_executed=False),
        write_inhibit_control_passed=True,
        limits=['Stock ROM defaults copied into native-allocated test record extents; whole startup and saved camera state not reproduced.',
                'CPU0, primary directory, empty pointer cache and initial write flag are explicit scenarios.',
                'Direct current setters bypass registered callbacks/dependency rules; ACTIVE/LIVE/saved-bank records remain unchanged.',
                'No GUI selection, image snapshot, new profile or nonvolatile write established.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/settings_schema.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,current_writes=6,compound_modes=2,inhibit_checked=True)))


if __name__=='__main__':main()
