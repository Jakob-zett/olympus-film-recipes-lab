"""Native source/target reservations and exact texture transfer to pixel boundary.

SPDX-License-Identifier: MIT
Memory/resource exclusion and file transfer remain explicit models. Neither
allocator results nor pixel processing/completion are modeled as successful.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import SAVED,CALLER,ENGINE
from e120_lab.grain_allocation_client import setup,ALLOC
from e120_lab.grain_source import directory_state,storage_model,STORAGE,PIXEL_WORK,ASSET_SHA,SLOT,JOB,descriptor
from e120_lab.pipeline_probe import load_helpers
from e120_lab.grain_native_reservation import provision_headers,HEADER_STORE,WAIT
from e120_lab.grain_reservation_lifetime import SPLIT_STORE,OWNER
from e120_lab.memory_exclusion import MemoryExclusion

RESOURCE_LOCK,RESOURCE_UNLOCK=0x6049C554,0x6049C570
TARGET_BYTES={2:860160,3:2260992,4:4734976}


def execute(image,blocks,regions,helpers,fill,fmt,condition):
    state,initialization=setup(image,regions,helpers,fill,fmt,'active')
    state.ram('allocation_dump_disabled_fixture',0x6188EE8A,bytes(2))
    model=MemoryExclusion();header_addresses=set();header_events=[]
    allocations=[];pending=None;transfer=None;resource_events=[];resource_held=False
    start=state.steps
    for _ in range(100):
        stops=model.hooks|{ALLOC,HEADER_STORE,SPLIT_STORE,WAIT,STORAGE,RESOURCE_LOCK,RESOURCE_UNLOCK,PIXEL_WORK,CALLER+7}
        if pending:stops.add(pending['return_site'])
        result=state.run(stops,limit=200000)
        if result['status']!='breakpoint':break
        pc=state.regs['pc']
        if pc in model.hooks:model.handle(state);continue
        if pc in (RESOURCE_LOCK,RESOURCE_UNLOCK):
            require(state.regs['mdr']==(0x6049C5AF if pc==RESOURCE_LOCK else 0x6049C5C7) and
                    resource_held==(pc==RESOURCE_UNLOCK),'Unreviewed resource-lock sequence')
            resource_held=pc==RESOURCE_LOCK
            resource_events.append(dict(entry=hex(pc),caller_return=hex(state.regs['mdr'])))
            state.skip_service('Reviewed single-thread grain-resource lock fixture',0);continue
        if pc==ALLOC:
            require(pending is None and len(allocations)<2 and state.regs['a0']==JOB,'Unexpected allocation owner/count')
            position=len(allocations);desc=state.regs['a1']
            size,tag=struct.unpack('<2I',state.read(desc+72,8))
            expected=(0x240400,0x11100,0x6049CF2F) if position==0 else (TARGET_BYTES[fmt],0x1104,0x6049CFDB)
            require((size,tag,state.regs['mdr'])==expected,'Native source/target request differs')
            pending=dict(descriptor=desc,size=size,tag=tag,return_site=state.regs['mdr'],
                         entry_sp=state.regs['sp'],saved={k:state.regs[k] for k in SAVED},position=position)
            if position==1 and condition=='deny_target_gate':model.allow_acquire=False
            step=state.run(set(),limit=1)
            require(step['status']=='instruction_limit' and step['completed']==1,'Allocator entry did not advance')
            continue
        if pc in (HEADER_STORE,SPLIT_STORE):
            require(pending is not None,'Header construction outside allocation')
            if pc==HEADER_STORE:
                require(not allocations,'Fresh header initialization after existing allocation')
                row=provision_headers(state,pending['descriptor'],fill,False)
                addresses=[int(row['allocated_header'],16),int(row['free_header'],16)]
                index,number=row['allocated_first_block'],row['allocated_blocks']
            else:
                owner=struct.unpack('<I',state.read(state.regs['sp']+8,4))[0]
                free=struct.unpack('<I',state.read(state.regs['sp']+4,4))[0]
                number=struct.unpack('<H',state.read(state.regs['sp']+24,2))[0]
                require(owner==OWNER and free in header_addresses,'Unreviewed split owner/free header')
                base,last,stride=struct.unpack('<3I',state.read(owner,12))
                first,available,flag=struct.unpack('<3H',state.read(free+28,6))
                index=first+available-number;address=state.regs['a3']
                require((base,stride)==(0xAAED1C00,48640) and last==base+4095*stride and
                        number==(pending['size']+64+stride-1)//stride and flag==0 and
                        first<=index<index+number<=first+available<=4096 and address==base+index*stride,
                        'Native target split/extent differs')
                require(all(index+number<=a['index'] or a['index']+a['blocks']<=index for a in allocations),
                        'Target reservation overlaps source')
                addresses=[address];row=dict(allocated_header=hex(address),allocated_first_block=index,
                                             allocated_blocks=number,free_header=hex(free))
            pending.update(index=index,blocks=number,header=int(row['allocated_header'],16))
            missing=pending['position']==1 and condition=='missing_target_header'
            if not missing:
                for address in addresses:
                    if address not in header_addresses:
                        state.ram('native_buffer_header_'+hex(address),address,bytes([fill])*64)
                        header_addresses.add(address)
            header_events.append(dict(position=pending['position'],mapped=not missing,**row))
            result=state.run(set(),limit=1)
            if missing:break
            require(result['status']=='instruction_limit' and result['completed']==1,'Header store did not execute')
            continue
        if pending and pc==pending['return_site']:
            pointer=struct.unpack('<I',state.read(pending['descriptor']+64,4))[0]
            require(state.regs['d0']==0 and state.regs['sp']==pending['entry_sp']+8 and
                    all(state.regs[k]==v for k,v in pending['saved'].items()) and
                    pointer==pending['header']+64,'Native allocation did not return its selected pointer')
            allocations.append(dict(role='source' if pending['position']==0 else 'target',pointer=pointer,
                requested_bytes=pending['size'],tag=hex(pending['tag']),index=pending['index'],blocks=pending['blocks']))
            pending=None
            # Execute the first caller instruction to avoid intercepting the same return twice.
            step=state.run(set(),limit=1)
            require(step['status']=='instruction_limit' and step['completed']==1,'Allocation return did not advance')
            continue
        if pc==STORAGE:
            require(resource_held and transfer is None and len(allocations)==1,'Unexpected texture transfer phase')
            source=allocations[0]
            require((state.regs['a0'],state.regs['a1'],state.regs['d0'],state.regs['d1'])==
                    (0x43160800,source['pointer'],1536*1536,0x101) and
                    1536*1536<=source['requested_bytes']<=source['blocks']*48640-64,
                    'Texture transfer escaped native reservation')
            transfer=storage_model(state,blocks)
            require(transfer['sha256']==ASSET_SHA,'Transferred texture is not exact stock asset')
            continue
        break
    else:raise ValueError('Native-buffer event bound exceeded')
    require(transfer is not None and sha(state.read(allocations[0]['pointer'],1536*1536))==ASSET_SHA,
            'Source texture absent or modified by subsequent allocation')
    require(not resource_held and len(resource_events)==2 and model.phase==0,'Resource/exclusion boundary unbalanced')
    if condition=='available':
        require(result['status']=='breakpoint' and state.regs['pc']==PIXEL_WORK and len(allocations)==2 and pending is None,
                f'Did not reach pixel-work boundary: {result.get("fault")}')
        request=state.read(state.regs['a0'],624)
        require(request[16]==3 and struct.unpack_from('<H',request,12)[0]==0xF002,'Unexpected native pixel request')
        require(struct.unpack_from('<I',request,20)[0]==allocations[0]['pointer'] and
                struct.unpack_from('<I',request,276)[0]==allocations[1]['pointer'],'Request lost allocated buffers')
        require(struct.unpack('<H',state.read(OWNER+80,2))[0]==4096-sum(a['blocks'] for a in allocations) and
                state.read(0xA1C2B734,4)==bytes(4),'Native pool/gate accounting differs')
        try:state.read(allocations[1]['pointer'],1)
        except ValueError:pass
        else:raise ValueError('Unprocessed destination pixels unexpectedly mapped')
        outcome=dict(stop_before=hex(PIXEL_WORK),request_kind=3,stage='0xf002',
            source=descriptor(request[20:84]),destination=descriptor(request[276:340]),
            slot_descriptor=descriptor(state.read(SLOT+8,64)),native_allocations_completed=2,
            target_pixels_mapped=False,pixel_work_executed=False)
    elif condition=='deny_target_gate':
        require(result['status']=='breakpoint' and state.regs['pc']==WAIT and state.regs['mdr']==0x6050C15D and
                len(allocations)==1 and pending is not None and state.read(pending['descriptor']+64,4)==bytes(4),
                'Denied target gate did not stop at reviewed wait')
        outcome=dict(stop_before=hex(WAIT),native_allocations_completed=1,target_allocated=False,wait_executed=False)
    else:
        require(result['status']=='memory_fault' and pending is not None and len(allocations)==1 and
                result['fault']['address']==pending['header'] and result['fault']['access']=='write' and
                state.read(pending['descriptor']+64,4)==bytes(4) and state.read(0xA1C2B737,1)==b'\x20',
                'Missing target header control differs')
        outcome=dict(fault=result['fault'],native_allocations_completed=1,target_allocated=False,
                     software_gate_still_held=True)
    return dict(format_code=fmt,initial_fill=fill,condition=condition,initialization=initialization,
        allocations=[dict(a,pointer=hex(a['pointer'])) for a in allocations],header_events=header_events,
        exact_asset_transfer=transfer,source_asset_unchanged=True,resource_lock_models=resource_events,
        memory_exclusion_models=model.events,native_builder_instructions=state.steps-start,**outcome)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    regions,directory=directory_state(image,blocks);helpers,_=load_helpers(image)
    cases=[execute(image,blocks,regions,helpers,fill,fmt,'available')
           for fill in (0xA5,0x5A) for fmt in (2,3,4)]
    controls=[execute(image,blocks,regions,helpers,0xA5,3,c) for c in ('deny_target_gate','missing_target_header')]
    return dict(passed=True,main_sha256=sha(image),cases=cases,negative_controls=controls,
        resource_directory_provenance=directory,
        limits=['Native reservations and live builder stack; memory/resource exclusion and exact file transfer remain modeled.',
                'Source pixels are the unchanged stock texture bytes; destination pixels are never mapped or fabricated.',
                'Stops before the first pixel-work call, not after texture preparation, completion or cache readiness.',
                'Both reservations remain live at the pixel boundary; full builder cleanup/lifetime is not claimed.',
                'Negative cases retain the source reservation and may hold the software gate; no successful cleanup is invented.',
                'Prior CPU0, job callback/metadata-owner and diagnostic/reset fixture assumptions remain.',
                'No calibrated grain size/strength, new profiles, firmware export or camera access.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_allocation_client.py',ROOT/'e120_lab/grain_source.py',
             ROOT/'e120_lab/grain_native_reservation.py',ROOT/'e120_lab/grain_reservation_lifetime.py',
             ROOT/'e120_lab/memory_exclusion.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_buffer_pairs=6,negative_controls=2,pixel_work_executed=False)))


if __name__=='__main__':main()
