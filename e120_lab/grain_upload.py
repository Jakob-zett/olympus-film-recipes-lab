"""Capture E120 grain-preparation register writes and reject dirty-pool inputs.

SPDX-License-Identifier: MIT
All peripheral regions are write-only host buffers. Never starts hardware or
invents readable hardware status. Stops before job registration at 6047a678.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import Region, ENGINE
from e120_lab.grain_source import builder_prefix, directory_state
from e120_lab.grain_context import bind
from e120_lab.grain_prepare import prepare
from e120_lab.pipeline_probe import load_helpers
from e120_lab.initialization_probe import startup_data
from e120_lab.pool_startup import prove as startup_clear_proof

REGISTER_JOB = 0x6047A678
CAPTURES = [('engine',0x9E000000,65536),('clock',0x988000D4,8),
            ('clock_aux',0x988000E0,8),('lut_cache',0xA1C2162C,8)]


def upload(state, report, fill):
    for name,address,size in CAPTURES:
        state.regions.append(Region(name,address,b'\xa5'*size,'w',True))
    # Explicit reference-count scenario; not a claim about real clock state.
    state.ram('engine_reference_count_scenario',0x8FF00198,b'\x01'+bytes(11),aliases=False)
    locks, start = [], state.steps
    for _ in range(16):
        result=state.run({0x604BC2C1,0x604BC34B,0x604BC37D,0x604BC31D,REGISTER_JOB},limit=50000)
        pc=state.regs['pc']
        if result['status']!='breakpoint' or pc==REGISTER_JOB:
            break
        argument=state.regs['d0']
        allowed={0x604BC2C1:(4,16),0x604BC34B:(8,),0x604BC37D:(8,),0x604BC31D:(4,)}
        require(pc in allowed and argument in allowed[pc],'Unreviewed resource-lock boundary')
        locks.append(dict(entry=hex(pc),argument=argument))
        state.skip_service('Single-thread resource lock scenario',1 if pc==0x604BC2C1 else 0)
    if fill == 0:
        require(result['status']=='breakpoint' and pc==REGISTER_JOB,
                f"Register upload failed: {result['status']} {result.get('fault')}")
        width,height=report['source']['geometry_halfwords'][1:3]
        require(report['destination']['geometry_halfwords'][1:3]==[width,height],
                'Source/destination request rectangles differ')
        for address,value in ((0x9E009C9C,0x20000000),(0x9E009CB0,0x21000000),
                              (0x9E009C94,(height<<16)|width),
                              (0x9E009CE0,(height<<16)|width),
                              (0x9E009CE4,report['destination']['geometry_halfwords'][0])):
            require(struct.unpack('<I',state.read(address,4))[0]==value,
                    'Request pointer/geometry did not reach observed hardware field')
    else:
        require(result['status']=='memory_fault' and pc==0x604799FA and
                result['fault']['address']==int.from_bytes(bytes([fill])*4,'little') and
                result['fault']['access']=='read','Dirty-pool negative control changed')
    captures=[]
    for name,address,size in CAPTURES:
        data=state.read(address,size)
        # Sentinel differences are observed values, not a complete store trace.
        words={hex(address+i):hex(struct.unpack_from('<I',data,i)[0])
               for i in range(0,size,4) if data[i:i+4]!=b'\xa5'*4}
        captures.append(dict(name=name,base=hex(address),sha256=sha(data),
                             observed_non_sentinel_words=words))
    report['register_upload']=dict(initial_pool_fill=hex(fill),
        native_instructions=state.steps-start,stop=hex(pc),status=result['status'],
        fault=result.get('fault'),locks=locks,captures=captures,
        reached_job_registration=fill==0,job_registration_executed=False,
        peripheral_reads_permitted=False,pixel_processing_executed=False,
        precondition='Zero-initialized pool scenario required here; camera boot/pool lifetime not yet replayed.')
    return report


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    regions,_=directory_state(image,blocks);helpers,_=load_helpers(image)
    runtime,_=startup_data(image)
    cases=[]
    for fill in (0,0xA5,0x5A):
        for fmt in (2,3,4):
            cases.append(builder_prefix(image,blocks,regions,helpers,fmt,
                observer=lambda s,r:bind(s,r,False,native_ids=True,pool_fill=fill,
                    observer=lambda s,r:prepare(s,r,runtime,
                        observer=lambda s,r:upload(s,r,fill)))))
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),cases=cases,
        startup_clear_intent=startup_clear_proof(image),
        complete_register_upload_scenarios=3,dirty_pool_negative_controls=6,
        limits=['Inherited storage/allocation/CPU/task/lock/BSCH models remain.',
                'Native startup commands cover the pool; positive cases assume their successful DMA completion and no intervening corruption. Whole boot/lifetime is not replayed.',
                'Six dirty-pool controls prove the earlier preparation-return test alone does not qualify upload.',
                'No readable peripheral state, job registration, IRQ, engine start, pixel conversion, or visual effect.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_context.py',ROOT/'e120_lab/grain_prepare.py',
             ROOT/'e120_lab/grain_dispatch.py',ROOT/'e120_lab/grain_source.py',
             ROOT/'e120_lab/instructions.py',ROOT/'e120_lab/pool_startup.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new output path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,upload_cases=3,negative_controls=6,pixels_executed=False)))


if __name__=='__main__':main()
