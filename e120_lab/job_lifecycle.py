"""Exact-size E120 job constructor/prepare/destructor and owned snapshot tail.

SPDX-License-Identifier: MIT
Malloc/free results are explicit bounded host-heap models. All constructor,
initialization, classification, prepare and cleanup instructions run natively.
The extra tail is initialized storage only; preset binding is not implemented here.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region,differences
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab.wb_shift import expected
from e120_lab import preset_bind as build_tools
from e120_lab.grain_cache import native_key,CACHE,BUILDER

CREATE,PREPARE,DESTROY=0x60485CF0,0x604860E4,0x60486098
MALLOC,FREE=0x600233DF,0x6002341E
JOB,COMPANION,HEADER,ERROR=0x1D000000,0x1D010000,0x1D020000,0x1D020100
JOB_BYTES,COMPANION_BYTES,TAIL_BYTES=14888,5624,32
HOOK=0x1BC00000
ASM=ROOT/'e120_lab/asm/job_snapshot_allocation.s'
HOOK_SHA='491104468df0a7ca00f53013e505513662a34c7e31aafe26ad8f2901cc25b344'


def build(image,directory):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 main')
    require(not directory.exists(),'Choose a new build path');directory.mkdir(parents=True)
    for command in ([str(build_tools.AS),'-o','tail.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={HOOK:#x}','--entry=allocation_hook','--defsym=native_malloc=0x600233df',
         '-o','tail.elf','tail.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','tail.elf','tail.bin']):
        subprocess.run(command,cwd=directory,check=True,capture_output=True,text=True)
    code=(directory/'tail.bin').read_bytes()
    require(sha(code)==HOOK_SHA,'Allocation adapter differs from reviewed bytes')
    return code


def candidate(image):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    require(image[0x60485CF5-BASE:0x60485CFF-BASE]==bytes.fromhex('2c283adde7d6b9ff0004'),
            'Original job-allocation instructions differ')
    out=bytearray(image)
    struct.pack_into('<h',out,0x60485CF6-BASE,JOB_BYTES+TAIL_BYTES)
    struct.pack_into('<i',out,0x60485CF9-BASE,HOOK-0x60485CF8)
    return bytes(out)


def input_header(key):
    require(type(key) is int and key in (3,0x01010068,0x03000003),'Unreviewed constructor header fixture')
    h=bytearray(32)
    h[8:12]=bytes((key>>24,(key>>16)&255,key&255,(key>>8)&255))
    h[19]=1 # Audited nonzero size-selector fixture, not a guessed GUI name.
    return bytes(h)


class Heap:
    def __init__(self,job_bytes,fill,fail_at=None,short_job=False,stops=()):
        require(job_bytes in (JOB_BYTES,JOB_BYTES+TAIL_BYTES),'Unreviewed native allocation size')
        self.job_bytes=job_bytes;self.fill=fill;self.fail_at=fail_at;self.short_job=short_job
        self.attempts=[];self.live={};self.freed=[];self.events=[]
        self.stops=set(stops)

    def handle(self,state):
        if state.regs['pc']==MALLOC:
            position=len(self.attempts)
            require(position<2,'Unexpected third allocation')
            size=state.regs['d0'];wanted=self.job_bytes if position==0 else COMPANION_BYTES
            require(size==wanted,'Native allocation request differs')
            pointer=(JOB,COMPANION)[position];failed=position==self.fail_at
            mapped=size-1 if position==0 and self.short_job else size
            self.attempts.append(dict(bytes=size,return_pc=hex(state.regs['mdr']),failed=failed))
            if not failed:
                state.ram(f'exact_heap_{pointer:x}',pointer,bytes([self.fill])*mapped,aliases=False)
                self.live[pointer]=mapped
            state.skip_service('Explicit exact-size host heap allocation',0)
            state.regs['a0']=0 if failed else pointer
            self.events.append(dict(operation='malloc',requested=size,mapped=0 if failed else mapped,pointer=hex(0 if failed else pointer)))
        else:
            require(state.regs['pc']==FREE,'Unknown heap boundary')
            pointer=state.regs['a0'];require(pointer in self.live,'Unmatched native free')
            self.freed.append(pointer);self.live.pop(pointer)
            state.skip_service('Explicit host heap free with immediate unmap',0)
            state.regions=[r for r in state.regions if r.address!=pointer]
            self.events.append(dict(operation='free',pointer=hex(pointer)))

    def run(self,state):
        for _ in range(16):
            result=state.run({MALLOC,FREE,CALLER+7}|self.stops,limit=200000)
            if result['status']!='breakpoint' or state.regs['pc'] in ({CALLER+7}|self.stops):return result
            self.handle(state)
        raise ValueError('Heap event bound exceeded')


def invoke(state,heap,entry,mask,frame,registers):
    state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**registers)
    result=heap.run(state)
    if result['status']=='breakpoint' and state.regs['pc']==CALLER+7:
        require(state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),'Native lifecycle ABI differs')
    return result


def construct(image,helpers,runtime,code,*,extended,key=3,fill=0xA5,fail_at=None,short_job=False,cold_cache=False):
    s=E120State(candidate(image) if extended else image,CREATE,0xF0,40,
        {'a0':HEADER,'a1':ERROR,'d0':0},[
            Region('helpers',0x47001000,helpers,'rx'),Region('runtime',DATA_RAM,runtime),
            Region('cpu0',0x8050,bytes(4)),Region('input_header',HEADER,input_header(key)),
            Region('constructor_status',ERROR,bytes(2),'rw',True),Region('allocation_adapter',HOOK,code,'rx')])
    s.regs['psw']=0x800
    heap=Heap(JOB_BYTES+TAIL_BYTES if extended else JOB_BYTES,fill,fail_at,short_job,
              (BUILDER,) if cold_cache else ())
    s.ram('resource_lock_state',0x8FF001B0,bytes([fill])*4,aliases=False)
    # Explicit uncontended MMIO-gate scenario. Original bset/bclr instructions
    # execute; no cross-CPU hardware arbitration is inferred from test RAM.
    s.ram('resource_hardware_gate_fixture',0x8FE00006,bytes(1),aliases=False)
    if key==0x01010068:
        if cold_cache:
            s.ram('empty_grain_cache_fixture',CACHE,bytes(400))
        else:
            # Explicit ready cache held by another client. Opaque descriptor
            # bytes are NOT readable, so no invented pixel/geometry data may
            # accidentally make the constructor/Prepare/destructor succeed.
            s.regions.extend((Region('ready_cache_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
                Region('unreadable_cached_texture',CACHE+8,bytes([fill])*88,'w',True),
                Region('ready_cache_reference',CACHE+96,struct.pack('<HBB',1,2,fill),'rw',True)))
    init=invoke(s,heap,0x604BC28A,0x80,4,{})
    require(init['status']=='breakpoint' and s.read(0x8FF001B0,4)==bytes(4),
            'Native resource-lock initialization differs')
    r=invoke(s,heap,CREATE,0xF0,40,{'a0':HEADER,'a1':ERROR,'d0':0})
    return s,heap,r


def completed(state,result):
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7,
            f'Native lifecycle did not return: {result["status"]} {result.get("fault")}')
    require(state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),'Constructor changed caller ABI')


def prepare(state,heap):
    # Explicit post-construction source parameter fixture, no generated result.
    state.write(JOB+36+4942,struct.pack('<4H',512,384,256,256))
    state.write(JOB+36+4950,struct.pack('<4H',384,512,256,256))
    state.write(JOB+36+5668,struct.pack('<2b',-2,3))
    before=state.read(JOB,JOB_BYTES)
    r=invoke(state,heap,PREPARE,0xF0,100,{'d0':JOB});completed(state,r)
    require(state.regs['d0']==0,'Native Prepare returned an error')
    actual=state.read(JOB,JOB_BYTES)
    gains=struct.unpack_from('<4H',actual,12190);thumb=struct.unpack_from('<4H',actual,12198)
    require(gains==expected((512,384,256,256),-2,3) and thumb==expected((384,512,256,256),-2,3),
            'Complete native Prepare WB calculation differs')
    require(actual[36+4942:36+4958]==before[36+4942:36+4958] and actual[5704:5706]==before[5704:5706],
            'Prepare mutated its WB source data')
    return actual,dict(complete_function_executed=True,changed_job_offsets=differences(before,actual),
                       resolved_main=list(gains),resolved_thumbnail=list(thumb))


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    code=build(image,directory);helpers,_=load_helpers(image);runtime,_=startup_data(image)
    rows=[];failures=[];boundaries=[]
    for fill in (0xA5,0x5A):
        for key in (3,0x01010068):
            pair=[]
            for extended in (False,True):
                s,heap,r=construct(image,helpers,runtime,code,extended=extended,key=key,fill=fill)
                completed(s,r);require(s.regs['d0']==JOB and set(heap.live)=={JOB,COMPANION},'Wrong constructed objects')
                require(s.read(ERROR,2)==bytes(2),'Success constructor status differs')
                raw=s.read(JOB,JOB_BYTES);companion=s.read(COMPANION,COMPANION_BYTES)
                require(struct.unpack_from('<I',raw,13328)[0]==COMPANION,'Native companion link differs')
                require(raw[5228:5232]==bytes(4) and raw[13332:13336]==bytes(4),'Constructor unexpectedly binds source/preset')
                if extended:require(s.read(JOB+JOB_BYTES,TAIL_BYTES)==bytes(TAIL_BYTES),'New tail not initialized')
                prepared,prep=prepare(s,heap)
                if extended:require(s.read(JOB+JOB_BYTES,TAIL_BYTES)==bytes(TAIL_BYTES),'Original Prepare touched extension')
                if key==0x01010068:
                    require(s.read(CACHE+96,3)==b'\x02\x00\x02','Native warm cache acquisition differs')
                count=struct.unpack_from('<H',raw,12182)[0]
                entries=[hex(struct.unpack_from('<I',raw,11852+i*12)[0]) for i in range(count)]
                pair.append((raw,companion,prepared))
                r=invoke(s,heap,DESTROY,0xA0,12,{'d0':JOB});completed(s,r)
                require(s.regs['d0']==0 and not heap.live and heap.freed==[COMPANION,JOB],'Native destruction/free order differs')
                require(s.read(0x8FF001B0,4)==bytes(4) and s.read(0x8FE00006,1)==bytes(1),
                        'Native resource locks remained held')
                if key==0x01010068:require(s.read(CACHE+96,3)==b'\x01\x00\x02','Native shared cache release differs')
                rows.append(dict(key=hex(key),initial_fill=fill,extended=extended,allocations=heap.attempts,
                    constructor_bytes=JOB_BYTES,companion_bytes=COMPANION_BYTES,selected_entries=entries,
                    native_prepare=prep,native_free_order=list(map(hex,heap.freed)),
                    input_header_read_only=True,snapshot_tail_zero=extended,
                    ready_cache_fixture=key==0x01010068,opaque_cache_descriptor_never_read=True,
                    heap_model_events=heap.events))
            require(pair[0]==pair[1],'Extension changed any original job, companion or Prepare byte')
    for extended in (False,True):
        for name,key,fail_at,wanted,frees in (
            ('job_allocation',3,0,0x9EC3,[]),('companion_allocation',3,1,0x9EC4,[JOB]),
            ('unsupported_header_group',0x03000003,None,0x9EC2,[COMPANION,JOB])):
            s,heap,r=construct(image,helpers,runtime,code,extended=extended,key=key,fail_at=fail_at)
            completed(s,r)
            require(s.regs['d0']==0 and struct.unpack('<H',s.read(ERROR,2))[0]==wanted and
                    not heap.live and heap.freed==frees,'Native constructor failure cleanup differs')
            failures.append(dict(case=name,extended=extended,status=hex(wanted),freed=list(map(hex,heap.freed)),
                                 all_successful_allocations_released=True))
        s,heap,r=construct(image,helpers,runtime,code,extended=extended,short_job=True)
        require(r['status']=='memory_fault' and r['fault']['access']=='write' and
                JOB<=r['fault']['address']<JOB+heap.job_bytes,'Short mapping did not fail at job write')
        boundaries.append(dict(extended=extended,requested=heap.job_bytes,mapped=heap.job_bytes-1,fault=r['fault']))
    cold=[]
    for extended in (False,True):
        s,heap,r=construct(image,helpers,runtime,code,extended=extended,key=0x01010068,cold_cache=True)
        require(r['status']=='breakpoint' and s.regs['pc']==BUILDER and
                s.regs['a0']==CACHE and s.regs['a1']==JOB+4,'Cold ART construction did not reach real texture builder')
        require(s.read(CACHE,6)==native_key(image,0) and s.read(CACHE+96,3)==b'\x01\x00\x01',
                'Cold cache reservation/key differs')
        cold.append(dict(extended=extended,stop_before=hex(BUILDER),native_key=s.read(CACHE,6).hex(),
                         client_handle='job+4',texture_preparation_executed=False,constructor_completed=False))
    paths=(Path(__file__),ASM,ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
           ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/wb_shift.py',
           ROOT/'e120_lab/preset_bind.py',ROOT/'e120_lab/grain_cache.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        native_job_bytes=JOB_BYTES,legacy_fixture_bytes=0x3A40,legacy_fixture_extra_bytes=0x3A40-JOB_BYTES,
        extended_job_bytes=JOB_BYTES+TAIL_BYTES,snapshot_tail_bytes=TAIL_BYTES,
        adapter_bytes=len(code),adapter_sha256=sha(code),changed_main_offsets=differences(image,candidate(image)),
        lifecycle_cases=rows,failure_cases=failures,strict_allocation_boundaries=boundaries,cold_art_frontiers=cold,
        camera_accessed=False,firmware_exported=False,complete_capture=False,snapshot_binding_implemented=False,
        limits=['Only exact malloc/free results are modeled; native constructor/companion initialization, classification, Prepare and destructor execute.',
            'Input headers, CPU0 and post-construction WB bases/shifts are fixtures, not a whole real capture or metadata conversion.',
            'Resource-lock state is initialized by native code; the hardware gate is an explicitly free test-RAM register, not cross-CPU hardware proof.',
            'Complete ART cases assume an already prepared shared cache entry. Its descriptor is unreadable in this probe; no pixels or descriptor geometry are fabricated.',
            'Cold-cache ART constructors stop at the real texture builder. They are not modeled as successfully completed.',
            '32-byte extension is initialized owned storage only. No preset reference, snapshot, menu or storage behavior is implemented here.',
            'Actual camera heap availability, all constructor consumers, copies and reuse require further qualification.',
            'Companion initialization leaves native padding untouched. Original object bytes are compared without masking.',
            'Original synthetic jobs were padded by 24 bytes; this probe uses the real allocation extent and catches short mappings.',
            'No sensor/ISP image, successful physical frame, flash, code placement or recovery proof.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in paths})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir.resolve());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,lifecycle_cases=8,failure_cases=6,job_bytes=JOB_BYTES,extended_bytes=JOB_BYTES+TAIL_BYTES)))


if __name__=='__main__':main()
