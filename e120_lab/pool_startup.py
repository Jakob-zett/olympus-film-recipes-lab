"""Prove native startup clear intent covering the E120 processing pool.

SPDX-License-Identifier: MIT
Stops before the first DMA status read. Does not model a completed DMA,
whole boot, cross-core ordering, or subsequent pool lifetime.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, STACK, SP, Region, execute, ENGINE
from e120_lab.runtime import E120State
from e120_lab.grain_source import until
from e120_lab.grain_context import POOL, STRIDE

CLEAR = 0x60027851
POLL = 0x600278F1
FIFO_STORES = (0x600278D1,0x600278D4,0x600278D7,0x600278DA,0x600278DD,0x600278E0)


def prove(image, clock_initial=0):
    request=execute([Region('native_clear_callsite',0x60027086,image[0x60027086-BASE:0x60027097-BASE],'rx'),
                     Region('stack',STACK,bytes(65536),'rw')],
                    {'pc':0x60027086,'sp':SP},CLEAR,limit=30)
    require(request['status']=='returned','Startup did not request the reviewed clear')
    start,end=(request['registers'][r] for r in ('d0','d1'))
    require((start,end)==(0x61829000,0x61B83A40),'Startup clear range differs')
    bulk=(end-start)&~8191
    require(start <= POOL < POOL+2*STRIDE <= start+bulk,
            'Processing pool is outside the bulk clear request')
    state=E120State(image,CLEAR,0xF0,80,{'d0':start,'d1':end},
        [Region('clock_control_scenario',0x988000D0,struct.pack('<I',clock_initial),'rw',True),
         Region('dma_command_capture',0x9C100000,b'\xa5'*48,'w',True)])
    fifo=[]
    for _ in range(7):
        pc=until(state,{POLL,*FIFO_STORES})
        if pc==POLL:break
        require(pc==FIFO_STORES[len(fifo)] and state.regs['a0']==0x9C100028,
                'Unreviewed DMA FIFO write sequence')
        fifo.append(state.regs['d0'])
        step=state.run(set(),limit=1)
        require(step['status']=='instruction_limit' and step['completed']==1,
                'FIFO store did not execute exactly once')
    require(pc==POLL and len(fifo)==6,'Did not reach first DMA completion poll')
    expected=[0x510,0,(start<<3)&0xFFFFFFFF,0x203FF800|((end-start)>>13)-1,0xFF,0]
    require(fifo==expected,'Native clear command words differ')
    require(state.read(0x988000D0,4)==struct.pack('<I',clock_initial|0x20000),
            'Clock request failed to preserve prior control bits')
    require(state.read(0x9C100024,4)==struct.pack('<I',2),'DMA start command missing')
    # Hardware status is intentionally absent. Replaying one load must stop.
    missing=state.run(set(),limit=1)
    require(missing['status']=='memory_fault' and
            missing['fault']['address']==0x9C100004 and missing['fault']['access']=='read',
            'Unknown DMA completion was silently supplied')
    return dict(startup_callsite='0x60027086',clear_function=hex(CLEAR),
        requested_start=hex(start),requested_end_exclusive=hex(end),
        bulk_bytes=bulk,remainder_bytes=end-start-bulk,
        processing_pool_start=hex(POOL),processing_pool_bytes=2*STRIDE,
        pool_within_bulk_clear=True,clock_initial=hex(clock_initial),
        fifo_words=[hex(v) for v in fifo],native_instructions=state.steps,
        completion_status_not_modeled=True,expected_status_read_fault=missing['fault'],
        scope='Native startup intent and command construction; successful hardware clearing and later memory lifetime remain assumptions.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[prove(image,value) for value in (0,0x400001)]
    return dict(passed=True,main_sha256=sha(image),cases=cases,
        dma_completed=False,pool_bytes_actually_cleared=False,camera_accessed=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),dma_completed=False)))


if __name__=='__main__':main()
