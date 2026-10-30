"""Native E120 grain allocation client through its registered callback.

SPDX-License-Identifier: MIT
Stops at the memory backend's exclusion entry, never models an allocated
pixel buffer or successful allocator result.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,call,memory,ENGINE
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers
from e120_lab.current_settings import invoke
from e120_lab.grain_source import directory_state,SLOT,JOB,BUILDER
from e120_lab.section3_initializers import ARENA,ARENA_SIZE,INTERNAL,INTERNAL_SIZE

META=0x6188EF18
META_OUT=0x19060000
META_BIND=0x604E65DC
CLIENT=0x604E2D3E
ALLOC=0x60482B37
BACKEND=0x6050BCC7
EXCLUSION=0x60088483
HISTORY=0xA1C26B4C


def registration_controls(image):
    rows=[]
    for identifier,output in ((1,META_OUT),(9,META_OUT),(0,META_OUT),(10,META_OUT),(1,0)):
        original=bytes([0xA5])*144
        result=call(image,META_BIND,0xE0,12,{'d0':identifier,'a0':0,'a1':output},
                    [Region('metadata',META,original,'rw',True),Region('out',META_OUT,b'\xa5'*4,'rw',True)])
        code=0 if output and identifier in (1,9) else 0x9C81 if not output else 0x9C82
        require(result['registers']['d0']==code,'Native metadata registration status differs')
        expected=bytearray(original)
        if code==0:
            offset=(identifier-1)*16;struct.pack_into('<H',expected,offset,identifier)
            struct.pack_into('<I',expected,offset+4,0);expected[offset+12]=1
            require(memory(result,'out')==struct.pack('<I',META+offset),'Metadata row address differs')
        else:require(memory(result,'out')==b'\xa5'*4,'Rejected metadata registration wrote output')
        require(memory(result,'metadata')==expected,'Metadata registration changed unrelated fields')
        rows.append(dict(logical_id=identifier,null_output=not bool(output),return_code=hex(code),
                         native_bytes_match=True))
    return rows


def setup(image,regions,helpers,fill,fmt,condition):
    state=E120State(image,0x6006DA1C,0xA0,12,{'d0':3},
                    [Region('helpers',0x47001000,helpers,'rx'),*regions])
    state.ram('constructor_arena',ARENA,bytes([fill])*ARENA_SIZE)
    state.ram('internal_descriptors',INTERNAL,bytes([fill])*INTERNAL_SIZE,aliases=False)
    result=state.run({CALLER+7},limit=500000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            'Native section-3 construction failed')
    constructor_steps=state.steps
    state.ram('diagnostic_history',HISTORY,bytes([fill])*1208)
    _,history_steps=invoke(state,0x604DC988,0,4)
    require(state.read(HISTORY,1208)==bytes(1208),'Native history initialization differs')
    state.ram('btrace_fixture',0xA1C286F0,bytes([fill])*4)
    _,trace_steps=invoke(state,0x60509AA9,0x80,4,{'d0':0,'d1':22})
    require(state.read(0xA1C286F0,4)==struct.pack('<2H',0,22),'Native btrace setter differs')
    state.ram('memory_lock_flags',0xA1C2B734,bytes([fill])*4)
    _,lock_steps=invoke(state,0x6050C09E,0x80,4)
    require(state.read(0xA1C2B734,4)==bytes(4),'Native memory lock flag reset differs')
    if condition!='missing_log_flag':
        # Explicit BSS-clear-completed diagnostic scenario, not an executed DMA.
        state.ram('diagnostic_output_flag_clear_fixture',0x6188EE86,bytes(2))
    state.ram('job_metadata',META,bytes([fill])*144)
    state.ram('metadata_pointer',META_OUT,b'\xa5'*4,aliases=False)
    value,_=invoke(state,META_BIND,0xE0,12,{'d0':1,'a0':0,'a1':META_OUT})
    require(value==0 and state.read(META_OUT,4)==struct.pack('<I',META),'Native metadata bind failed')
    if condition=='inactive_metadata':state.write(META+12,b'\0')
    job=bytearray(0x3A40)
    struct.pack_into('<2I',job,0,0 if condition=='missing_callback' else CLIENT,
                     0 if condition=='missing_metadata' else META)
    state.ram('processing_job_callback_fixture',JOB,job,aliases=False)
    slot=bytearray(100);struct.pack_into('<H',slot,0,fmt)
    state.ram('grain_slot',SLOT,slot,aliases=False)
    state.ram('cpu0',0x8050,bytes(4),aliases=False)
    state.write(0xA1C184BC,bytes(4));state.write(0xA1C184C0,bytes(1))
    state.write(CALLER,b'\xdd'+struct.pack('<i',BUILDER-CALLER)+bytes((0xF0,16)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,a0=SLOT,a1=JOB)
    return state,dict(constructor_instructions=constructor_steps,history_init_instructions=history_steps,
        btrace_set_instructions=trace_steps,lock_flag_init_instructions=lock_steps,
        callback_pair_is_explicit_job_fixture=True,registered_metadata_owner_pointer=0,
        diagnostic_flag_zero_is_fixture=condition!='missing_log_flag')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(image[0x604E6710-BASE:0x604E6716-BASE]==b'\xfc\xcc'+struct.pack('<I',CLIENT),
            'Native job-wrapper callback binding differs')
    require(image[0x604E6631-BASE:0x604E6634-BASE]==bytes.fromhex('f8c204'),
            'E120 metadata row stride differs')
    require(image[0x60616FEF-BASE:0x60616FF6-BASE]==b'btrace\0','Native diagnostic command label differs')
    regions,directory=directory_state(image,blocks);helpers,_=load_helpers(image)
    controls=registration_controls(image);rows=[]
    scenarios=[(fill,fmt,'active') for fill in (0xA5,0x5A) for fmt in (2,3,4)]
    scenarios += [(0xA5,3,c) for c in ('missing_callback','missing_metadata','inactive_metadata','missing_log_flag')]
    for fill,fmt,condition in scenarios:
        state,initialization=setup(image,regions,helpers,fill,fmt,condition)
        start=state.steps
        result=state.run({ALLOC,CALLER+7},limit=50000)
        require(result['status']=='breakpoint' and state.regs['pc']==ALLOC and state.regs['a0']==JOB,
                'Real texture builder did not reach allocation wrapper')
        descriptor=state.regs['a1'];size,tag=struct.unpack('<2I',state.read(descriptor+72,8))
        require((size,tag)==(0x240400,0x11100) and state.read(descriptor+64,4)==bytes(4),
                'Source texture allocation request differs')
        result=state.run({BACKEND,0x60482B6C,CALLER+7},limit=100000)
        if condition=='active':
            require(result['status']=='breakpoint' and state.regs['pc']==BACKEND and
                    tuple(state.regs[k] for k in ('d0','d1','a0','a1'))==(size,3,0x6060B5DC,13),
                    f'Native allocation callback did not reach backend: {result.get("fault")}')
            result=state.run({EXCLUSION,CALLER+7},limit=100000)
            require(result['status']=='breakpoint' and state.regs['pc']==EXCLUSION and
                    state.regs['d0']==0 and state.regs['mdr']==0x6050C134,
                    f'Native backend exclusion frontier differs: {result.get("fault")}')
            outcome=dict(backend_reached=True,backend_size=size,backend_class=3,
                stop_before=hex(EXCLUSION),caller_return='0x6050c134',allocation_completed=False)
        elif condition=='missing_log_flag':
            require(result['status']=='memory_fault' and result['fault']['address']==0x6188EE86,
                    'Unmapped diagnostic flag did not fail closed')
            outcome=dict(backend_reached=False,unqualified_read=result['fault'],allocation_completed=False)
        else:
            wrapper_code=0x9EC3 if condition=='missing_callback' else 0x9E01
            require(result['status']=='breakpoint' and state.regs['pc']==0x60482B6C and
                    state.regs['d0']==wrapper_code,'Native allocation-wrapper error differs')
            result=state.run({BACKEND,CALLER+7},limit=100000)
            wanted=0x9EC3
            require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and
                    state.regs['sp']==SP and state.regs['d0']==wanted and
                    all(state.regs[k]==v for k,v in SAVED.items()),'Native failure/cleanup return differs')
            outcome=dict(backend_reached=False,wrapper_return_code=hex(wrapper_code),
                         native_return_code=hex(wanted),allocation_completed=False)
        require(state.read(descriptor+64,4)==bytes(4),'Probe supplied or fabricated an allocation pointer')
        require(all(e['kind']=='execution' for e in state.events),'Unexpected callback/backend success model')
        rows.append(dict(format_code=fmt,initial_fill=fill,condition=condition,
            initialization=initialization,source_allocation=dict(bytes=size,tag=hex(tag),pointer_still_zero=True),
            native_builder_client_instructions=state.steps-start,**outcome))
    return dict(passed=True,main_sha256=sha(image),metadata_registration=controls,
        native_metadata_entry=hex(META_BIND),metadata_row_bytes=16,metadata_rows=9,
        callback=hex(CLIENT),callback_binding_instruction='0x604e6710',allocation_wrapper=hex(ALLOC),
        backend=hex(BACKEND),cases=rows,resource_directory_provenance=directory,
        limits=['No allocator return, successful buffer address, pixel job or free is modeled.',
                'Constructor/history/metadata and callback prefix execute natively; backend exclusion is an explicit stop.',
                'The job header callback pair is supplied from the reviewed binding; full job construction/ownership lifecycle is not executed.',
                'The registered metadata owner pointer is an explicit zero fixture, not a real capture owner.',
                'Resource-directory bytes come from the existing exact-package transfer model; physical storage is not executed.',
                'CPU0, cleared resource flags and a zero diagnostic output flag remain explicit scenarios, not a complete boot/DMA proof.',
                'Only the first source-texture allocation is covered; destination allocation, pixels and independent grain-size semantics remain open.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/section3_initializers.py',
             ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,registration_cases=5,allocation_frontiers=6,negative_paths=4,allocations_completed=0)))


if __name__=='__main__':main()
