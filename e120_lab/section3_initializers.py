"""Native section-3 initializers and placed detour in a composed caller.

SPDX-License-Identifier: MIT
Poisoned bounded descriptor RAM, no allocator/peripheral/task success models.
Not a full boot, physical memory initialization or unused-space proof.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE,REQUEST,OUTPUT,CONTEXT
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers,BANK_DISPATCH
from e120_lab.control_surface import art_request,ICM_BUILDER,ICM_BANKS,ICM_OFFSET
from e120_lab.grain_placement import candidate,CTORS,CTOR_BYTES,TARGET
from e120_lab.grain_isolated import assert_footprint

ENTRY=0x6006DA1C
ARENA,ARENA_SIZE=0xA1C28708,0x302C
INTERNAL,INTERNAL_SIZE=0x8FF001B4,0x240
GUARD=b'\xd7'*16


def setup(image,helpers,fill,bank,omit=None):
    key=0x01010068;request=art_request(key,0x100,3)
    context=bytearray(192);struct.pack_into('<3I',context,4,REQUEST,OUTPUT,OUTPUT+0x20C)
    struct.pack_into('<I',context,48,key);struct.pack_into('<I',context,56,0xFFFFFFFF)
    configuration=bytearray(8192);struct.pack_into('<I',configuration,0,(0x200,0x400000)[bank])
    state=E120State(image,ENTRY,0xA0,12,{'d0':3},
        [Region('request',REQUEST,request),Region('context',CONTEXT,context,'rw',True),
         Region('configuration',OUTPUT,configuration,'rw',True),
         *[Region(f'bank{i}',addr,b'\xa5'*256,'w',True) for i,addr in enumerate(ICM_BANKS)]])
    if omit!='helpers':state.regions.append(Region('native_helpers',0x47001000,helpers,'rx'))
    for name,address,size in (('descriptor_arena',ARENA,ARENA_SIZE),('internal_descriptors',INTERNAL,INTERNAL_SIZE)):
        if omit==name:continue
        state.ram(name,address,bytes([fill])*size,aliases=address==ARENA)
        # Write-only sentinels expose adjacent stores; adjacent reads remain
        # unavailable instead of acquiring artificial input values.
        state.regions += [Region(name+'_before',address-16,GUARD,'w',True),
                          Region(name+'_after',address+size,GUARD,'w',True)]
    program=bytearray(b'\xdd'+struct.pack('<i',ENTRY-CALLER)+bytes((0xA0,12)))
    for function,mask,frame in ((ICM_BUILDER,0xF0,20),(BANK_DISPATCH,0xF0,24)):
        program+=b'\xfc\xdc'+struct.pack('<I',CONTEXT)
        program+=b'\xdd'+struct.pack('<i',function-(CALLER+len(program)))+bytes((mask,frame))
    require(len(program)==33,'Constructor/builder/writer caller length differs')
    state.regions[1]=Region('composed_caller',CALLER,bytes(program),'rx')
    return state


def execute_sequence(image,helpers,fill,bank):
    state=setup(image,helpers,fill,bank)
    entries=struct.unpack_from('<11I',image,CTORS-BASE);visited=[]
    for _ in range(12):
        result=state.run(set(entries)|{CALLER+7},limit=500000)
        require(result['status']=='breakpoint',f'Constructor execution failed: {result.get("fault")}')
        if state.regs['pc']==CALLER+7:break
        visited.append(state.regs['pc'])
        require(len(visited)<=11,'Unexpected nested constructor entry')
        step=state.run(set(),limit=1)
        require(step['status']=='instruction_limit' and step['completed']==1,
                'Constructor entry did not execute its first instruction')
    require(visited==list(entries) and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Native constructor order/caller restore differs')
    ctor_steps=state.steps;ctor_regs=dict(state.regs)
    before={name:state.read(address,size) for name,address,size in
            (('descriptor_arena',ARENA,ARENA_SIZE),('internal_descriptors',INTERNAL,INTERNAL_SIZE))}
    for stop in (CALLER+20,CALLER+33):
        result=state.run({stop},limit=30000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP and
                all(state.regs[k]==v for k,v in SAVED.items()),'Composed native operation failed to return')
        if stop==CALLER+20:builder_regs=dict(state.regs)
    for name,address,size in (('descriptor_arena',ARENA,ARENA_SIZE),('internal_descriptors',INTERNAL,INTERNAL_SIZE)):
        require(state.read(address-16,16)==GUARD and state.read(address+size,16)==GUARD,
                'Native descriptor initialization crossed a reviewed boundary')
        require(state.read(address,size)==before[name],'Builder/writer changed constructor descriptor state')
    require(state.read(TARGET,18)==image[TARGET-BASE:TARGET-BASE+18],
            'Candidate placement bytes changed during initializer/builder/writer sequence')
    config=state.read(OUTPUT,8192);block=config[ICM_OFFSET:ICM_OFFSET+164]
    expected=bytearray(b'\xa5'*256);expected[12:16]=block[:4];expected[56:216]=block[4:164]
    require(state.read(ICM_BANKS[bank],256)==expected and state.read(ICM_BANKS[1-bank],256)==b'\xa5'*256,
            'Composed register write differs')
    require(all(e['kind']=='execution' for e in state.events),'Unexpected service model or task switch')
    return before,config,[ctor_regs,builder_regs,dict(state.regs)],state.read(CONTEXT,192),dict(
        constructor_entries=[hex(p) for p in visited],native_constructor_instructions=ctor_steps,
        total_native_instructions=state.steps,bank=bank,initial_fill=fill,modeled_services=0,
        descriptors_sha256={name:sha(data) for name,data in before.items()},
        guards_preserved=True,candidate_bytes_preserved=True,unselected_bank_unchanged=True,
        register_output_sha256=sha(bytes(expected)),no_register_reset_between_three_calls=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;helpers,_=load_helpers(image)
    require(CTOR_BYTES==44,'Constructor table extent differs')
    bindings=((0x6050A0CD,ARENA),(0x6050C081,0xA1C2B6E0),(0x6050A20F,INTERNAL),
              (0x6050A988,0x8FF003B4))
    for address,value in bindings:
        require(image[address-BASE:address-BASE+6]==b'\xfc\xdc'+struct.pack('<I',value),
                'Descriptor target binding differs')
    negative=[]
    for omitted,address in (('descriptor_arena',ARENA),('internal_descriptors',INTERNAL),('helpers',0x47001D97)):
        state=setup(image,helpers,0xA5,0,omit=omitted)
        result=state.run({CALLER+7},limit=500000)
        require(result['status']=='memory_fault' and result['fault']['address']==address,
                'Missing-input constructor control differs')
        negative.append(dict(omitted=omitted,fault=result['fault'],completed=False))
    baselines={};rows=[]
    for fill in (0xA5,0x5A):
        for bank in (0,1):
            stock_result=execute_sequence(image,helpers,fill,bank)
            baselines[fill,bank]=stock_result
            for value in (0,512,1024):
                modified,code=candidate(image,value)
                actual=execute_sequence(modified,helpers,fill,bank)
                require(actual[0]==stock_result[0] and actual[2:4]==stock_result[2:4],
                        'Placed candidate changed constructor RAM, return registers or context')
                delta=assert_footprint(stock_result[1],actual[1],1,value)
                rows.append(dict(raw_value=value,changed_configuration_offsets=delta,
                    all_three_return_register_snapshots_equal=True,constructor_ram_equals_stock=True,**actual[4]))
    initialization=[]
    for name in ('descriptor_arena','internal_descriptors'):
        a=baselines[0xA5,0][0][name];b=baselines[0x5A,0][0][name]
        require(all(x==y or (x,y)==(0xA5,0x5A) for x,y in zip(a,b)),
                'Descriptor values unexpectedly depend on initial poison')
        initialization.append(dict(region=name,bytes=len(a),equal_across_fills=sum(x==y for x,y in zip(a,b)),
            initial_fill_retained_bytes=sum((x,y)==(0xA5,0x5A) for x,y in zip(a,b)),
            limit='Equal bytes and retained input markers only; retained bytes are not declared initialized.') )
    return dict(passed=True,main_sha256=sha(image),negative_controls=negative,cases=rows,
        stock_runs=[baselines[key][4] for key in sorted(baselines)],fill_comparison=initialization,
        descriptor_extents=[dict(start=hex(ARENA),bytes=ARENA_SIZE),dict(start=hex(INTERNAL),bytes=INTERNAL_SIZE)],
        bounds_bindings=[dict(instruction=hex(a),target=hex(v)) for a,v in bindings],
        limits=['The eleven section-3 initialization functions execute, not a whole camera boot or all runtime consumers.',
                'Only descriptor RAM is supplied; stored image-buffer addresses do not imply allocated or initialized pixels.',
                'Input-marker bytes remain in parts of the descriptor extents; later module initialization is still required.',
                'Helper code is supplied from the previously qualified file-byte relocation; no physical storage or cache operations.',
                'Identical constructor results are bounded evidence against this placement conflict, not general unused-space proof.',
                'No native scheduling, recovery, grain-strength units, additional profiles or hardware loading established.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_placement.py',ROOT/'e120_lab/grain_detour.py',
             ROOT/'e120_lab/grain_isolated.py',ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,candidate_sequences=12,stock_sequences=4,initializers_each=11,negative_controls=3)))


if __name__=='__main__':main()
