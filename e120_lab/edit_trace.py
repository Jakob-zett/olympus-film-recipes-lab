"""Qualify E120 diagnostic trace controls and preserve the next OS boundary.

SPDX-License-Identifier: MIT
No scheduler success, locking success, firmware export or image result modeled.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar
from e120_lab.trace_control import initialize,reset_manager_state,qualify

SEM_WAIT=0x60069606


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    qualification=qualify(image);cases=[]
    require(image[0x60614A58-BASE:0x60614A58-BASE+10]==b'rec_mem.c\0',
            'Native caller source label differs')
    for public,raw,bit,fill in ((1,(2,0),0,0xA5),(3,(5,1),1,0x5A)):
        for enabled,mode in ((0,2),(1,1),(1,2)):
            state,records,_=prepare(image,bit)
            trace=initialize(state,image,enabled,mode)
            manager=reset_manager_state(state,image,fill)
            unchanged={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
            state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
            start=state.steps
            result=state.run({0x602A0CD6,0x600760CA,CALLER+7},limit=500000)
            require(result['status']=='breakpoint' and state.regs['pc']==0x602A0CD6,
                    'Edit did not reach original refresh')
            result=state.run({SEM_WAIT,0x602A0CE7,0x600760CA,CALLER+7},limit=200000)
            sem=None
            if (enabled,mode)!=(1,2):
                require(result['status']=='breakpoint' and state.regs['pc']==SEM_WAIT,
                        f'Expected native semaphore boundary: {result.get("fault")}')
                require(tuple(state.regs[k] for k in ('d0','d1','mdr'))==(100,0xFFFFFFFF,0x604FB872),
                        'Reviewed semaphore caller/arguments differ')
                sem=dict(entry=hex(SEM_WAIT),identifier=100,timeout_u32='0xffffffff',
                         wrapper_return='0x604fb872',caller_return='0x604fa161',result_modeled=False)
                # Continue the actual original OS wrapper until its first missing
                # per-core context read; no success result or thread pointer supplied.
                result=state.run({0x602A0CE7,0x600760CA,CALLER+7},limit=200000)
                expected_pc=0x6003921E
            else:
                expected_pc=0x60031BEC
            require(result['status']=='memory_fault' and
                    tuple(result['fault'][k] for k in ('pc','address','size','access'))==
                    (expected_pc,0x8FF00004,4,'read'),
                    'Expected uninitialized per-core context boundary differs')
            require(tuple(scalar(state,image,records,k) for k in (111,897))==raw,
                    'Compound mode was lost before the OS boundary')
            for key,original in unchanged.items():
                require(state.read(records[key][0],len(original))==original,
                        'Saved/ACTIVE bank changed in the observed prefix')
            require(all(event['kind']=='execution' for event in state.events),'Unexpected modeled service')
            cases.append(dict(public_mode_fixture=public,query_bit9_fixture=bit,trace=trace,
                manager_state_reset=manager,refresh_entered=True,semaphore_wait=sem,
                unqualified_read=result['fault'],native_edit_prefix_instructions=state.steps-start,
                saved_and_active_banks_unchanged=True,transaction_completed=False,modeled_services=0))
    sources=[Path(__file__),ROOT/'e120_lab/trace_control.py',ENGINE]
    # Preserve the complete source closure declared by the previous refresh probe,
    # plus the new implementation; the JSON itself is evidence, not executable input.
    from e120_lab import edit_refresh
    sources += [Path(edit_refresh.__file__),*[ROOT/f'e120_lab/{name}.py' for name in
        ('runtime_catalog','runtime_state','current_settings','registered_edit','record_domains',
         'initialization_probe','runtime_query','runtime','native_probe','settings_schema','pipeline_probe')]]
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        diagnostic_control_cases=qualification,edit_cases=cases,
        limits=['Trace enable/filter states are explicit test inputs set through native code, not measured boot defaults.',
                'The six-byte manager reset does not initialize its full object graph or the operating system.',
                'Two selected mode/query-bit combinations cover three trace states each; not every cross-product is tested.',
                'No semaphore acquisition, scheduler/thread-context result or logging timestamp is synthesized.',
                'Prepared parameters are not proof of completed refresh, added profiles, persisted settings or pixel effects.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,diagnostic_queries=40,edit_cases=6,completed_edits=0)))


if __name__=='__main__':main()
