"""Native grain-source reserve/free/reuse and two-client isolation.

SPDX-License-Identifier: MIT
Explicit exclusion model and bounded native-selected heap headers. Builder
prefixes supply descriptors; complete jobs, target textures and pixels do not run.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,ENGINE
from e120_lab.grain_allocation_client import setup,ALLOC,META_BIND,META_OUT,CLIENT
from e120_lab.grain_source import directory_state,JOB,SLOT,BUILDER
from e120_lab.pipeline_probe import load_helpers
from e120_lab.grain_native_reservation import provision_headers,HEADER_STORE,WAIT
from e120_lab.memory_exclusion import MemoryExclusion
from e120_lab.section3_initializers import ARENA,ARENA_SIZE

FREE=0x60482B6F
SPLIT_STORE=0x605095D7
AUX_SP=SP-0x6000
OWNER=0xA1C2B4E8


class Lifetime:
    def __init__(self,image,regions,helpers,fill,fmt):
        self.state,self.initialization=setup(image,regions,helpers,fill,fmt,'active')
        s=self.state;s.ram('allocation_dump_disabled_fixture',0x6188EE8A,bytes(2))
        self.fill=fill;self.fmt=fmt;self.model=MemoryExclusion()
        self.headers=set();self.header_events=[];self.live={};self.descriptors={}
        self.clients={1:(JOB,SLOT,SP)}
        self.arena_initial=s.read(ARENA,ARENA_SIZE)
        self.call(META_BIND,0xE0,12,{'d0':2,'a0':0,'a1':META_OUT})
        pointer=struct.unpack('<I',s.read(META_OUT,4))[0]
        require(pointer==0x6188EF68,'Second client metadata row differs')
        job2,slot2=0x19100000,0x19110000
        data=bytearray(0x3A40);struct.pack_into('<2I',data,0,CLIENT,pointer)
        s.ram('second_callback_job',job2,data,aliases=False)
        slot=bytearray(100);struct.pack_into('<H',slot,0,fmt)
        s.ram('second_grain_slot',slot2,slot,aliases=False)
        self.clients[2]=(job2,slot2,SP-0x4000)

    def header(self,address):
        if address not in self.headers:
            self.state.ram('native_lifetime_header_'+hex(address),address,bytes([self.fill])*64)
            self.headers.add(address)

    def selected_header(self):
        s=self.state
        if s.regs['pc']==HEADER_STORE:
            require(not self.live,'Fresh pool initialization with a live reservation')
            row=provision_headers(s,self.active_descriptor,self.fill,False)
            allocated=int(row['allocated_header'],16)
            free=int(row['free_header'],16)
            self.header(allocated);self.header(free)
            row.update(kind='initial_headers',only_metadata_mapped=True)
        else:
            owner=struct.unpack('<I',s.read(s.regs['sp']+8,4))[0]
            free=struct.unpack('<I',s.read(s.regs['sp']+4,4))[0]
            blocks=struct.unpack('<H',s.read(s.regs['sp']+24,2))[0]
            require(owner==OWNER and free in self.headers,'Unreviewed pool/free header in split')
            base,last,stride=struct.unpack('<3I',s.read(owner,12))
            count=struct.unpack('<H',s.read(owner+16,2))[0]
            first,available,flag=struct.unpack('<3H',s.read(free+28,6))
            require((base,stride,count)==(0xAAED1C00,48640,4096) and
                    last==base+(count-1)*stride and blocks==49 and flag==0 and available>=blocks,
                    'Native free-range split contract differs')
            index=first+available-blocks;allocated=s.regs['a3']
            require(allocated==base+index*stride and first<=index<index+blocks<=count,
                    'Native split header escaped its free range')
            require(all(index+blocks<=x['index'] or x['index']+x['blocks']<=index for x in self.live.values()),
                    'Native split overlaps another live reservation')
            self.header(allocated)
            row=dict(kind='split_header',owner_descriptor=hex(owner),free_header=hex(free),
                     allocated_header=hex(allocated),allocated_first_block=index,allocated_blocks=blocks,
                     only_metadata_mapped=True)
        self.header_events.append(row)
        result=s.run(set(),limit=1)
        require(result['status']=='instruction_limit' and result['completed']==1,'Header store did not execute')

    def advance(self,stops):
        s=self.state
        for _ in range(100):
            result=s.run(set(stops)|self.model.hooks|{HEADER_STORE,SPLIT_STORE,WAIT},limit=200000)
            require(result['status']=='breakpoint',f'Lifetime execution stopped: {result.get("fault")}')
            pc=s.regs['pc']
            if pc in self.model.hooks:self.model.handle(s);continue
            if pc in (HEADER_STORE,SPLIT_STORE):self.selected_header();continue
            require(pc!=WAIT,'Unexpected contention in available lifetime fixture')
            return result
        raise ValueError('Lifetime event bound exceeded')

    def call(self,entry,mask,frame,registers,stack=AUX_SP):
        s=self.state
        s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        s.regs=dict(SAVED,pc=CALLER,sp=stack,psw=0,**registers)
        before=s.steps;events=len(self.model.events)
        self.advance({CALLER+7})
        require(s.regs['sp']==stack and all(s.regs[k]==v for k,v in SAVED.items()),
                'Isolated lifecycle caller state was not restored')
        return dict(entry=hex(entry),return_d0=hex(s.regs['d0']),native_instructions=s.steps-before,
                    exclusion_events=self.model.events[events:])

    def free_count(self):return struct.unpack('<H',self.state.read(OWNER+80,2))[0]

    def check_pool_scope(self):
        s=self.state;after=s.read(ARENA,ARENA_SIZE)
        require(all(a==b or OWNER-ARENA<=i<OWNER-ARENA+84
                    for i,(a,b) in enumerate(zip(self.arena_initial,after))),
                'Lifetime operation changed another pool descriptor')
        require(self.model.phase==0 and s.read(0xA1C2B734,4)==bytes(4),
                'Lifetime operation left an exclusion/software gate active')

    def allocate(self,client):
        require(client not in self.live,'Client already holds a test reservation')
        s=self.state;job,slot,stack=self.clients[client];count=self.free_count()
        s.write(CALLER,b'\xdd'+struct.pack('<i',BUILDER-CALLER)+bytes((0xF0,16)))
        s.regs=dict(SAVED,pc=CALLER,sp=stack,psw=0,a0=slot,a1=job)
        self.advance({ALLOC});self.active_descriptor=s.regs['a1']
        return_site=s.regs['mdr'];entry_sp=s.regs['sp'];saved={k:s.regs[k] for k in SAVED}
        require(return_site==0x6049CF2F and struct.unpack('<2I',s.read(self.active_descriptor+72,8))==(0x240400,0x11100),
                'Native source allocation contract differs')
        start=s.steps;events=len(self.model.events)
        self.advance({return_site})
        require(s.regs['d0']==0 and s.regs['sp']==entry_sp+8 and all(s.regs[k]==v for k,v in saved.items()),
                'Native allocation did not return')
        pointer=struct.unpack('<I',s.read(self.active_descriptor+64,4))[0];header=pointer-64
        require(header in self.headers and s.read(self.active_descriptor,4)==struct.pack('<I',pointer),
                'Native allocation pointer does not identify a mapped native header')
        index,blocks,flag=struct.unpack('<3H',s.read(header+28,6))
        require((blocks,flag)==(49,1) and self.free_count()==count-blocks,'Native block accounting differs')
        require(all(index+blocks<=v['index'] or v['index']+v['blocks']<=index for v in self.live.values()),
                'Native live allocations overlap')
        self.live[client]=dict(pointer=pointer,header=header,index=index,blocks=blocks)
        self.descriptors[client]=self.active_descriptor
        self.check_pool_scope()
        return dict(client=client,pointer=hex(pointer),header=hex(header),index=index,blocks=blocks,
                    free_blocks=self.free_count(),native_instructions=s.steps-start,
                    exclusion_events=self.model.events[events:])

    def free(self,client,missing_callback=False):
        s=self.state;job,_,_=self.clients[client];descriptor=self.descriptors[client]
        count=self.free_count();was_live=client in self.live;events=len(self.model.events)
        others={k:s.read(self.descriptors[k],84) for k in self.live if k!=client}
        if missing_callback:s.write(job,bytes(4))
        operation=self.call(FREE,0x20,8,{'a0':job,'a1':descriptor})
        require(s.read(descriptor,84)==bytes(84),'Native free wrapper did not clear descriptor')
        if was_live and not missing_callback:
            require(self.free_count()==count+self.live[client]['blocks'],'Freed blocks were not reclaimed')
            del self.live[client]
        else:
            require(self.free_count()==count and len(self.model.events)==events,
                    'No-callback/empty-descriptor case unexpectedly reclaimed pool blocks')
        for key,data in others.items():
            require(s.read(self.descriptors[key],84)==data,'Free changed another live descriptor')
            row=self.live[key]
            require(struct.unpack('<3H',s.read(row['header']+28,6))==(row['index'],row['blocks'],1),
                    'Free invalidated another live native header')
        self.check_pool_scope()
        return dict(client=client,missing_callback=missing_callback,was_live=was_live,
                    descriptor_cleared=True,blocks_reclaimed=was_live and not missing_callback,
                    free_blocks=self.free_count(),other_live_descriptors_preserved=True,**operation)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    regions,directory=directory_state(image,blocks);helpers,_=load_helpers(image);cases=[]
    for fill in (0xA5,0x5A):
        for fmt in (2,3,4):
            h=Lifetime(image,regions,helpers,fill,fmt)
            a=h.allocate(1);b=h.allocate(2)
            require(a['pointer']!=b['pointer'] and h.free_count()==3998,'Two live reservations differ from expected accounting')
            free_a=h.free(1);again=h.free(1);free_b=h.free(2)
            require(h.free_count()==4096 and not h.live,'Pool not reclaimed after both frees')
            require(struct.unpack('<3H',h.state.read(0xAAED1C00+28,6))==(0,4096,0),
                    'Native free ranges did not coalesce into the whole pool')
            reused=h.allocate(1)
            require(reused['pointer']==a['pointer'],'Native allocator did not reuse the coalesced top range')
            final=h.free(1)
            require(h.free_count()==4096 and not h.live,'Final reservation remained live')
            require(struct.unpack('<3H',h.state.read(0xAAED1C00+28,6))==(0,4096,0),
                    'Final free range is not the complete pool')
            cases.append(dict(initial_fill=fill,format_code=fmt,allocations=[a,b,reused],
                frees=[free_a,again,free_b,final],native_header_events=h.header_events,
                final_free_blocks=4096,native_free_range=[0,4096],all_test_reservations_reclaimed=True,
                empty_descriptor_free_was_noop=True,pixel_payload_mapped=False))
    h=Lifetime(image,regions,helpers,0xA5,3);allocated=h.allocate(1);bad=h.free(1,missing_callback=True)
    require(h.free_count()==4047 and 1 in h.live,'Missing-callback counterexample no longer retains blocks')
    require(struct.unpack('<H',h.state.read(h.live[1]['header']+32,2))[0]==1,
            'Missing callback nevertheless cleared native allocation state')
    negative=dict(allocation=allocated,free_attempt=bad,allocated_blocks_remain=49,
                  descriptor_clear_is_not_reclamation=True,real_camera_leak_claimed=False)
    return dict(passed=True,main_sha256=sha(image),cases=cases,missing_callback_control=negative,
        resource_directory_provenance=directory,
        limits=['Serial calls from explicit separate test stacks; no simultaneous hardware execution or real job scheduling.',
                'Each builder stops after its source reservation; suspended outer builder frames are not completed.',
                'The original produced descriptor is freed in place; no fabricated replacement pointer or allocator success.',
                'Exclusion and prior callback/diagnostic/resource fixtures remain; only native-selected 64-byte headers are mapped.',
                'Target-texture allocation, storage transfer, ISP pixels and complete cache/image lifecycle remain open.',
                'The missing-callback case deliberately loses its descriptor in a private fixture; it is not a real-camera leak report.',
                'No new profile, calibrated grain control, firmware export or camera operation.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_native_reservation.py',ROOT/'e120_lab/memory_exclusion.py',
             ROOT/'e120_lab/grain_allocation_client.py',ROOT/'e120_lab/grain_source.py',
             ROOT/'e120_lab/section3_initializers.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,lifecycle_cases=6,completed_reservations=18,completed_reclaims=18,
                         empty_descriptor_controls=6,missing_callback_controls=1)))


if __name__=='__main__':main()
