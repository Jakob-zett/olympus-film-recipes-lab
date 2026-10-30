"""Native first grain-source reservation under explicit exclusion assumptions.

SPDX-License-Identifier: MIT
Native-chosen header locations get bounded RAM; no returned buffer pointer
or successful allocator result is supplied by the host.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import SAVED,ENGINE
from e120_lab.grain_allocation_client import setup,ALLOC
from e120_lab.grain_source import directory_state
from e120_lab.pipeline_probe import load_helpers
from e120_lab.section3_initializers import ARENA,ARENA_SIZE
from e120_lab.memory_exclusion import MemoryExclusion

HEADER_STORE=0x60509379
WAIT=0x6003172B


def provision_headers(state,descriptor,fill,map_ram):
    owner=struct.unpack('<I',state.read(state.regs['sp']+16,4))[0]
    require(ARENA<=owner<=ARENA+ARENA_SIZE-84,'Native pool descriptor escaped constructed arena')
    base,last,stride=struct.unpack('<3I',state.read(owner,12))
    count=struct.unpack('<H',state.read(owner+16,2))[0]
    index,blocks,free_index=struct.unpack('<3H',state.read(state.regs['sp']+36,6))
    size=struct.unpack('<I',state.read(descriptor+72,4))[0]
    require((base,stride,count)==(0xAAED1C00,48640,4096) and last==base+(count-1)*stride,
            'Constructed pool layout differs')
    require((index,blocks,free_index)==(4047,49,0) and index+blocks==count and
            size==0x240400 and size+64<=blocks*stride,'Native first-allocation selection differs')
    allocated,free=state.regs['a0'],state.regs['a2']
    require((allocated,free)==(base+index*stride,base+free_index*stride),
            'Native selected header addresses differ')
    for address in (allocated,free):
        require(base<=address<=base+count*stride-64,'Selected header escapes pool extent')
        if map_ram:state.ram('native_pool_header_'+hex(address),address,bytes([fill])*64)
    return dict(owner_descriptor=hex(owner),pool_base=hex(base),block_bytes=stride,block_count=count,
        requested_bytes=size,allocated_first_block=index,allocated_blocks=blocks,free_first_block=free_index,
        allocated_header=hex(allocated),free_header=hex(free),mapped_header_bytes=128 if map_ram else 0,
        pixel_payload_mapped=False)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    regions,directory=directory_state(image,blocks);helpers,_=load_helpers(image)
    rows=[]
    scenarios=[(fill,fmt,'available') for fill in (0xA5,0x5A) for fmt in (2,3,4)]
    scenarios += [(0xA5,3,c) for c in ('hardware_gate_denied','software_gate_busy','headers_absent')]
    for fill,fmt,condition in scenarios:
        state,initialization=setup(image,regions,helpers,fill,fmt,'active')
        state.ram('allocation_dump_disabled_fixture',0x6188EE8A,bytes(2))
        if condition=='software_gate_busy':state.write(0xA1C2B737,b'\x20')
        arena_before=state.read(ARENA,ARENA_SIZE)
        exclusion=MemoryExclusion(allow_acquire=condition!='hardware_gate_denied')
        result=state.run({ALLOC},limit=50000)
        require(result['status']=='breakpoint' and state.regs['pc']==ALLOC,'Allocation wrapper entry missing')
        descriptor=state.regs['a1'];return_site=state.regs['mdr'];entry_sp=state.regs['sp']
        saved={key:state.regs[key] for key in SAVED}
        require(return_site==0x6049CF2F,'First source-allocation callsite differs')
        headers=None;start=state.steps
        for _ in range(40):
            result=state.run(exclusion.hooks|{HEADER_STORE,WAIT,return_site},limit=200000)
            if result['status']!='breakpoint':break
            pc=state.regs['pc']
            if pc in exclusion.hooks:exclusion.handle(state);continue
            if pc==HEADER_STORE:
                require(headers is None,'Unreviewed second header-construction pass')
                headers=provision_headers(state,descriptor,fill,condition!='headers_absent')
                result=state.run(set(),limit=1)
                if condition=='headers_absent':break
                require(result['status']=='instruction_limit' and result['completed']==1,
                        'First native header store did not execute')
                continue
            break
        else:raise ValueError('Reservation event bound exceeded')
        pointer=struct.unpack('<I',state.read(descriptor+64,4))[0]
        if condition=='available':
            require(result['status']=='breakpoint' and state.regs['pc']==return_site and
                    state.regs['d0']==0 and state.regs['sp']==entry_sp+8 and
                    all(state.regs[k]==v for k,v in saved.items()),'Native allocation wrapper did not return successfully')
            require(headers is not None and pointer==int(headers['allocated_header'],16)+64 and
                    state.read(descriptor,4)==struct.pack('<I',pointer),'Native returned pointer differs')
            require(exclusion.phase==0 and len(exclusion.events)==8 and state.read(0xA1C2B734,4)==bytes(4),
                    'Exclusion/software gate not restored after native reservation')
            owner=int(headers['owner_descriptor'],16)
            after=state.read(ARENA,ARENA_SIZE)
            require(all(a==b or owner-ARENA<=i<owner-ARENA+84
                        for i,(a,b) in enumerate(zip(arena_before,after))),
                    'Native reservation changed another constructed descriptor')
            for address in (int(headers['allocated_header'],16),int(headers['free_header'],16)):
                require(struct.unpack('<I',state.read(address,4))[0]==0x12345678,
                        'Native allocation header signature differs')
            require(struct.unpack('<3H',state.read(int(headers['allocated_header'],16)+28,6))==(4047,49,1),
                    'Native allocated header block range/state differs')
            outcome=dict(wrapper_returned=True,return_code=0,allocated_pointer=hex(pointer),
                pointer_chosen_by_native_code=True,software_gate_cleared=True,
                owner_descriptor_sha256=sha(state.read(owner,84)),
                header_sha256={hex(address):sha(state.read(address,64)) for address in
                    (int(headers['allocated_header'],16),int(headers['free_header'],16))})
        elif condition=='headers_absent':
            require(result['status']=='memory_fault' and result['fault']['address']==int(headers['allocated_header'],16)
                    and result['fault']['access']=='write' and pointer==0,'Missing-header control differs')
            require(exclusion.phase==0 and len(exclusion.events)==4 and
                    state.read(0xA1C2B737,1)==b'\x20','Missing-header lock state differs')
            outcome=dict(wrapper_returned=False,allocated_pointer=None,fault=result['fault'],
                         software_gate_still_held=True)
        else:
            expected_return=0x6050C15D if condition=='hardware_gate_denied' else 0x6050C100
            require(result['status']=='breakpoint' and state.regs['pc']==WAIT and
                    state.regs['mdr']==expected_return and state.regs['d0']==0 and pointer==0,
                    'Contended reservation did not reach reviewed wait boundary')
            require(state.read(ARENA,ARENA_SIZE)==arena_before and headers is None and exclusion.phase==0,
                    'Contended reservation mutated pool descriptors or provisioned headers')
            require(len(exclusion.events)==(3 if condition=='hardware_gate_denied' else 0),
                    'Contended exclusion sequence differs')
            outcome=dict(wrapper_returned=False,allocated_pointer=None,stop_before=hex(WAIT),
                         wait_executed=False,descriptor_state_unchanged=True)
        require(all(e['kind']=='execution' or e['kind']=='model' and
                    e['name']=='Scoped memory-manager exclusion fixture' for e in state.events),
                'Unreviewed service result was modeled')
        rows.append(dict(format_code=fmt,initial_fill=fill,condition=condition,initialization=initialization,
            native_reservation_instructions=state.steps-start,header_provision=headers,
            exclusion_model_events=exclusion.events,**outcome))
    return dict(passed=True,main_sha256=sha(image),cases=rows,resource_directory_provenance=directory,
        limits=['Interrupt/task exclusion and hardware gate outcomes are models with an opaque saved-state witness, not native synchronization.',
                'Native code chooses pool, blocks, headers and returned pointer; the host maps only two 64-byte selected header slices.',
                'No pixel payload is mapped, filled or processed, and no allocation result/address is fabricated.',
                'Only the first fresh source-texture reservation is covered, not destination allocation, free, reuse or concurrent clients.',
                'Job callback pair/owner and diagnostic/resource flags retain explicit prior fixture assumptions.',
                'A header-fault case stops with the software gate held; it is not a completed cleanup or real leaked camera allocation.',
                'No camera operation, firmware export, independent grain control or additional profiles.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/memory_exclusion.py',ROOT/'e120_lab/grain_allocation_client.py',
             ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/section3_initializers.py',
             ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_reservations=6,negative_controls=3,exclusion_modeled=True,pixels_mapped=False)))


if __name__=='__main__':main()
