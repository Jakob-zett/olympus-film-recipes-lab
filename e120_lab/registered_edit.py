"""Native public-mode edit prefix with real callback and rule registries.

SPDX-License-Identifier: MIT
Stops before dependency propagation. This is not a completed GUI transaction.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, SP, SAVED, ENGINE
from e120_lab.current_settings import setup, invoke, PAYLOAD
from e120_lab.initialization_probe import startup_data, DATA_RAM

REGISTRIES=[('callbacks',0x6029CD9C,0x6186304C,64,311,0x6033ACD8,60),
            ('rules',0x6029E876,0x61863B08,32,221,0x60357824,20)]
DEPENDENCIES=0x6029CF11


def initialize(state,image):
    reports=[]
    for name,entry,address,buckets,count,source,stride in REGISTRIES:
        size=4*buckets+8*count
        state.ram(name+'_registry',address,b'\xa5'*size)
        _,steps=invoke(state,entry,0xB0,12)
        data=state.read(address,size);seen=set();keys=[]
        for bucket in range(buckets):
            node=struct.unpack_from('<I',data,4*bucket)[0]
            while node:
                require(address+4*buckets<=node<address+size and
                        (node-address-4*buckets)%8==0 and node not in seen,
                        'Invalid native registry chain')
                seen.add(node)
                descriptor,next_=struct.unpack_from('<2I',data,node-address)
                require(source<=descriptor<source+count*stride and (descriptor-source)%stride==0,
                        'Registry descriptor escaped source table')
                key=struct.unpack_from('<H',image,descriptor-BASE)[0]
                require(key&(buckets-1)==bucket,'Registry hash mismatch')
                keys.append(key);node=next_
        require(len(seen)==count,'Registry lost entries')
        reports.append(dict(name=name,entries=count,distinct_keys=len(set(keys)),native_instructions=steps))
    return reports


def dependency_frontier(image):
    state,records=setup(image);initialize(state,image)
    runtime,_=startup_data(image);state.ram('native_initialized_data',DATA_RAM,runtime)
    state.ram('native_bank_record_pointers',0x61871804,
              struct.pack('<3I',*(records[k][0] for k in (0x85D4,0x8B64,0x8B54))))
    state.ram('no_active_rule_recursion_scenario',0x61863B04,bytes(2))
    state.ram('rule_flags',0x61864CAC,b'\xa5'*2)
    invoke(state,0x6029E8F1,0,0)
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=1)
    result=state.run({0x600760CA,0x602A0CD6,CALLER+7},limit=500000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x600760CA and
            state.regs['d0']==0x1C005002,'Dependency frontier changed')
    missing=struct.unpack('<I',state.read(state.regs['sp']+8,4))[0]
    require(missing==0x7B62 and state.read(0xA1BE81F4+(missing>>4)*8,8)==bytes(8),
            'Missing record diagnosis differs')
    require(image[0x600B1770-BASE:0x600B1774-BASE]==b'\x62\x7b\x01\x00',
            'Candidate default-record declaration differs')
    return dict(public_mode_fixture=1,stopped_before_error_diagnostic='0x600760ca',
        error_code='0x1c005002',missing_record=hex(missing),
        candidate_stock_header='0x600b1770',candidate_header_not_yet_parsed=True,
        dependency_phase_entered=True,refresh_callback_reached=False,
        scope='Exact initialized-data bytes plus explicit idle rule counters; missing record is left absent, not synthesized.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    state,records=setup(image);registries=initialize(state,image)
    state.ram('native_bank_record_pointers',0x61871804,
              struct.pack('<3I',*(records[k][0] for k in (0x85D4,0x8B64,0x8B54))))
    invoke(state,0x6029CDF1,0,0,{'d0':111})
    descriptor=state.regs['a0']
    require(descriptor==0x6033B32C,'Mode callback descriptor differs')
    post_callback=struct.unpack_from('<I',image,descriptor-BASE+24)[0]
    require(post_callback==0x602A0CD6,'Mode refresh callback differs')
    dependencies=[]
    for key in (111,897):
        invoke(state,0x6029E8CB,0xC0,8,{'d0':key})
        row=state.regs['a0'];targets=[]
        if row:
            pointer=struct.unpack('<I',state.read(row+4,4))[0]
            count=struct.unpack('<H',state.read(row+8,2))[0]
            require(BASE<=pointer<=BASE+len(image)-count*2,'Dependency list outside stock')
            targets=list(struct.unpack('<'+str(count)+'H',state.read(pointer,count*2)))
        dependencies.append(dict(setting=key,list_record=hex(row),affected_rule_keys=targets))
    require(len(dependencies[0]['affected_rule_keys'])==21 and not dependencies[1]['affected_rule_keys'],
            'Reviewed mode dependency index differs')
    rows=[]
    for public in (1,3,2,7,12,1,54):
        pointer,_=invoke(state,0x602A4E8E,0xE0,16,{'d0':111,'d1':public})
        raw,aux=struct.unpack('<2I',state.read(pointer,8))
        before=state.read(PAYLOAD,0x20000)
        state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
        state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
        start=state.steps;result=state.run({DEPENDENCIES,CALLER+7},limit=100000)
        require(result['status']=='breakpoint' and state.regs['pc']==DEPENDENCIES and state.regs['d0']==111,
                f"Public edit did not reach dependency phase: {result['status']} {result.get('fault')}")
        expected=bytearray(before);locations=[]
        for key,value in ((111,raw),(897,aux)):
            record,index=struct.unpack_from('<HH',image,0x603AA9E0-BASE+4*key)
            location,_,width=records[record];location+=index*width
            relative=location-PAYLOAD;expected[relative:relative+width]=value.to_bytes(width,'little')
            live=records[0x8B54][0]+key*4;relative=live-PAYLOAD
            expected[relative:relative+4]=struct.pack('<I',value)
            locations.append(dict(setting=key,current_record=hex(record),value=value,live_updated=True))
        require(state.read(PAYLOAD,0x20000)==expected,'Edit prefix changed unexpected current/bank data')
        rows.append(dict(public_value=public,compound_values=[raw,aux],updates=locations,
            native_instructions=state.steps-start,stop_before=hex(DEPENDENCIES),
            current_and_live_updated=True,active_and_saved_unchanged=True,
            unknown_public_fallback_control=public==54,
            dependency_propagation_executed=False,refresh_callback_executed=False))
        if public==54:require((raw,aux)==(7,0),'Unknown public mode did not take stock fallback')
    return dict(passed=True,main_sha256=sha(image),registries=registries,
        native_dependency_index=dependencies,
        continuation_frontier=dependency_frontier(image),
        mode_callback_descriptor=hex(descriptor),post_edit_callback=hex(post_callback),cases=rows,
        limits=['Uses parsed stock-default record fixtures, explicit initial cache flags and synthetic record pointers.',
                'Each prefix is separately entered; its unfinished outer frame is discarded before the next fixture call.',
                'Stops before dependency propagation, refresh, observer notifications and public setter return.',
                'No GUI interaction, successful completed transaction, ACTIVE commit, image snapshot or persistence claimed.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/settings_schema.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,mode_prefixes=len(report['cases']),completed_gui_transactions=0)))


if __name__=='__main__':main()
