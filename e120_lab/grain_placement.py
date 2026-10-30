"""Loaded-section placement candidate for the isolated grain detour.

SPDX-License-Identifier: MIT
Native loader request and constructor-prefix bounds, then explicit file-byte
transfer in emulator RAM. No unused-space or physical-load safety claim.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE,REQUEST,OUTPUT,CONTEXT
from e120_lab.runtime import E120State
from e120_lab.grain_detour import injection as host_injection,SITE,JOIN,composed
from e120_lab.grain_isolated import configure,assert_footprint
from e120_lab.grain_constant import SCENARIOS
from e120_lab.loader_probe import ENTRY,STORAGE_SERVICE,SELECTED_SECTION
from e120_lab.control_surface import ICM_BUILDER,art_request

START,END=0x603F0000,0x60662000
CTORS,CTOR_BYTES=0x60661FA0,44
TARGET=CTORS+CTOR_BYTES


def candidate(image,value):
    _,hook=host_injection(image,value)
    require(image[TARGET-BASE:END-BASE]==b'\xff'*(END-TARGET),'Candidate terminal fill differs')
    require(len(hook)==18 and TARGET+len(hook)<=END,'Code does not fit candidate extent')
    relocated=bytearray(hook)
    require(relocated[13]==0xDC,'Expected final long jump')
    struct.pack_into('<i',relocated,14,JOIN-(TARGET+13))
    modified=bytearray(image)
    modified[SITE-BASE:SITE-BASE+5]=b'\xdc'+struct.pack('<i',TARGET-SITE)
    modified[TARGET-BASE:TARGET-BASE+len(relocated)]=relocated
    require(modified[:SITE-BASE]==image[:SITE-BASE] and
            modified[SITE-BASE+5:TARGET-BASE]==image[SITE-BASE+5:TARGET-BASE] and
            modified[TARGET-BASE+len(relocated):]==image[TARGET-BASE+len(relocated):],
            'Placement changed bytes outside detour and candidate extent')
    return bytes(modified),bytes(relocated)


def constructor_bound(image):
    state=E120State(image,0x6006DA1C,0xA0,12,{'d0':3})
    result=state.run({0x6006DAA9},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x6006DAA9 and
            state.regs['a2']==CTORS and state.regs['d2']==CTOR_BYTES,
            'Native constructor-prefix bounds differ')
    require(image[0x6006DAAE-BASE:0x6006DAB3-BASE]==bytes.fromhex('522afcc1f3'),
            'Constructor loop stride/count control differs')
    pointers=struct.unpack_from('<11I',image,CTORS-BASE)
    require(state.regs['a0']==pointers[0] and all(START<=p<END for p in pointers),
            'Constructor table target differs')
    return dict(entry='0x6006da1c',stop_before_first_constructor_call='0x6006daa9',
                table_start=hex(CTORS),table_bytes=CTOR_BYTES,table_end_exclusive=hex(TARGET),
                pointers=[hex(p) for p in pointers],constructor_bodies_executed=False)


def unloaded_state(image):
    state=E120State(image,ENTRY,0,0)
    state.regions=[r for r in state.regions if r.name!='main']
    state.regions += [Region('main_before_section3',BASE,image[:START-BASE],'rx'),
                      Region('main_after_section3',END,image[END-BASE:],'rx')]
    state.ram('selected_section_fixture',SELECTED_SECTION,struct.pack('<I',3))
    return state


def load_and_execute(image):
    state=unloaded_state(image)
    result=state.run({STORAGE_SERVICE},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==STORAGE_SERVICE and
            tuple(state.regs[k] for k in ('a0','a1','d0','d1'))==
            (0xA03F0000,0x806CF000,END-START,0x101),'Native section load request differs')
    request_proof={k:hex(state.regs[k]) for k in ('a0','a1','d0','d1')}
    # Negative execution test uses the same missing section; no default image
    # mapping supplies either original builder instructions or injected code.
    state.write(CALLER,b'\xdd'+struct.pack('<i',ICM_BUILDER-CALLER)+bytes((0xF0,20)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,a0=CONTEXT)
    missing=state.run({CALLER+7},limit=1000)
    require(missing['status']=='memory_fault' and missing['fault']['address']==ICM_BUILDER,
            'Missing-section negative control did not fault at builder fetch')
    # Exact file bytes under the observed loader contract. This is NOT an
    # executed storage backend or a completed native loader callback.
    state.ram('modeled_section3_transfer',START,image[START-BASE:END-BASE],executable=True)
    require(state.read(TARGET,18)==image[TARGET-BASE:TARGET-BASE+18],
            'Modeled section transfer omitted the candidate code')
    key=0x01010068;req=art_request(key,0x100,0)
    ctx=bytearray(192);struct.pack_into('<3I',ctx,4,REQUEST,OUTPUT,OUTPUT+0x20C)
    struct.pack_into('<I',ctx,48,key);struct.pack_into('<I',ctx,56,0xFFFFFFFF)
    state.ram('request',REQUEST,req,aliases=False)
    state.ram('context',CONTEXT,ctx,aliases=False)
    state.ram('configuration',OUTPUT,bytes(8192),aliases=False)
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,a0=CONTEXT)
    completed=state.run({CALLER+7},limit=30000)
    require(completed['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Loaded candidate did not return')
    return state.read(OUTPUT,8192),dict(state.regs),dict(native_loader_request=request_proof,
        missing_section_fault=missing['fault'],file_bytes_transferred=END-START,
        section_sha256=sha(image[START-BASE:END-BASE]),native_loader_callback_completed=False,
        physical_storage_executed=False,loader_frame_discarded_before_builder_probe=True,
        candidate_code_from_loaded_section=True,no_external_hook_region=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    bound=constructor_bound(image)
    # Literal-reference inventory is evidence of direct uses only. Computed
    # addressing and unexecuted consumers are explicitly not excluded by it.
    references=[]
    for address in range(TARGET,END):
        needle=struct.pack('<I',address);pos=0
        while True:
            pos=image.find(needle,pos)
            if pos<0:break
            references.append(dict(target=hex(address),location=hex(BASE+pos)));pos+=1
    candidates={v:candidate(image,v) for v in (0,512,1024)}
    direct=[];loaded=[];chains=[]
    for value,(modified,code) in candidates.items():
        for name,key,stage,kind,expected in SCENARIOS:
            a=configure(image,key,stage,kind);b=configure(modified,key,stage,kind)
            require(a[:2]==b[:2] and a[3]==b[3]==expected and a[4]['registers']==b[4]['registers'],
                    'Placed candidate changed selector/context/return state')
            delta=assert_footprint(a[2],b[2],expected,value)
            direct.append(dict(scenario=name,raw_value=value,changed_offsets=delta,all_registers_equal=True))
        baseline=configure(image,0x01010068,0x100,0)
        cfg,regs,proof=load_and_execute(modified)
        require(regs==baseline[4]['registers'],'Section-loaded return state differs')
        assert_footprint(baseline[2],cfg,1,value)
        loaded.append(dict(raw_value=value,**proof))
        for kind in (0,3):
            for bank in (0,1):
                a=composed(image,0x01020068,kind,bank)
                b=composed(modified,0x01020068,kind,bank)
                require(a[1:4]==b[1:4],'Placed composed call changed context/registers')
                assert_footprint(a[0],b[0],1,value)
                chains.append(dict(raw_value=value,kind=kind,**b[4]))
    return dict(passed=True,main_sha256=sha(image),constructor_bounds=bound,
        candidate_extent=dict(start=hex(TARGET),end_exclusive=hex(END),original_fill=255,bytes=END-TARGET,
                              code_bytes=18,remaining_bytes=END-TARGET-18),
        direct_literal_references_into_candidate_extent=references,
        candidates={str(v):dict(code_hex=c.hex(),code_sha256=sha(c),modified_main_sha256=sha(m))
                    for v,(m,c) in candidates.items()},direct_cases=direct,loaded_cases=loaded,composed_cases=chains,
        safe_unused_camera_space_proved=False,
        limits=['Terminal FF fill after a bounded constructor list is a placement candidate, not proof that every consumer leaves it unused.',
                'Literal scans do not exclude computed reads, DMA ranges, overlays, integrity checks or unexecuted code paths.',
                'Native loader arguments are executed, then an explicit exact file-byte transfer supplies emulator memory.',
                'Loader storage/notification completion, instruction-cache behavior and physical executable permissions are not modeled.',
                'No modified firmware is exported; no camera, recovery or hardware-load qualification.',
                'Raw coefficients remain uncalibrated; three extra profiles and grain size/strength semantics are still open.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_detour.py',ROOT/'e120_lab/grain_isolated.py',
             ROOT/'e120_lab/grain_constant.py',ROOT/'e120_lab/loader_probe.py',ROOT/'e120_lab/control_surface.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,direct_cases=27,modeled_load_cases=3,composed_cases=12,camera_space_safe=False)))


if __name__=='__main__':main()
