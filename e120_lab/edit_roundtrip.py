"""Complete E120 public-mode setter calls under a narrow semaphore model.

SPDX-License-Identifier: MIT
Function-level round trips, not GUI transactions, native scheduling or pixels.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar,PARAMETER_KEYS
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.current_settings import invoke,GET


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;sequences=[]
    require(struct.unpack_from('<H',image,0x60040E0C-BASE)[0]==100,
            'Native rec_mem semaphore identifier differs')
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit)
        trace=initialize(state,image);manager=reset_manager_state(state,image,fill)
        lock=RecMemLock();rec_reset=reset(state,lock,fill)
        original={key:state.read(records[key][0],records[key][1]) for key in (0x85D4,0x8B64)}
        cases=[]
        for public,expected_raw in ((1,(2,0)),(3,(5,1)),(1,(2,0))):
            start=state.steps;event_start=len(lock.events)
            state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
            for target in (0x602A0CD6,0x602A3E09):
                result=lock.run_until(state,{target,0x600760CA,CALLER+7})
                require(result['status']=='breakpoint' and state.regs['pc']==target,
                        f'Native refresh preparation stopped: {result.get("fault")}')
            values=struct.unpack('<19I',state.read(state.regs['sp']+4,76))
            result=lock.run_until(state,{0x602A0CE7,0x600760CA,CALLER+7})
            require(result['status']=='breakpoint' and state.regs['pc']==0x602A0CE7,
                    f'Parameter refresh did not return: {result.get("fault")}')
            result=lock.run_until(state,{0x600760CA,CALLER+7})
            require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and
                    state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
                    f'Public setter did not restore caller: {result.get("fault")}')
            require(state.regs['d0']==111 and lock.held is None,
                    'Setter return or semaphore balance differs')
            edit_steps=state.steps-start
            raw=tuple(scalar(state,image,records,k) for k in (111,897))
            require(raw==expected_raw,'Compound mode after return differs')
            decoded,_=invoke(state,0x6029C1EF,0xF0,20,{'d0':111})
            require(decoded==public,'Native mode getter did not round-trip requested mode')
            parameters=[]
            for key,value in zip(PARAMETER_KEYS,values):
                readback,_=invoke(state,0x6029C1EF,0xF0,20,{'d0':key})
                raw_value,_=invoke(state,GET,0,4,{'d0':key})
                live=int.from_bytes(state.read(records[0x8B54][0]+4*key,4),'little')
                require(readback==value,'Native public parameter readback differs from prepared vector')
                require(raw_value==live,'Native raw parameter and LIVE storage differ')
                parameters.append(dict(property=key,prepared_public=value,readback_public=readback,
                                       current_raw=raw_value,live_raw=live))
            for key,data in original.items():
                require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE bank changed')
            events=lock.events[event_start:]
            require(len(events)==4 and [e['operation'] for e in events]==['wait','release']*2,
                    'Expected two balanced modeled semaphore pairs per mode edit')
            cases.append(dict(requested_public=public,readback_public=decoded,compound_current=list(raw),
                native_instructions_in_edit=edit_steps,return_d0=111,stack_and_saved_registers_restored=True,
                parameter_refresh_returned=True,public_setter_returned=True,parameters=parameters,
                semaphore_model_events=events,saved_and_active_banks_unchanged=True))
        sequences.append(dict(query_bit9_fixture=bit,trace=trace,manager_reset=manager,
            rec_mem_reset=rec_reset,initialization_model_events=lock.events[:2],
            consecutive_calls_same_state=True,cases=cases))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('rec_mem_lock','edit_refresh','trace_control','runtime_catalog','runtime_state','current_settings',
         'registered_edit','record_domains','initialization_probe','runtime_query','runtime','native_probe',
         'settings_schema','pipeline_probe')],ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),sequences=sequences,
        limits=['Only reviewed semaphore-100 wait/release pairs are modeled as uncontended; scheduler is not executed.',
                'All post-boundary firmware functions execute normally, but these results depend on the exclusion model.',
                'ROM/default and reset fixtures do not reproduce a running camera or full memory-manager startup.',
                'Three consecutive setter calls per query-bit scenario, not arbitrary modes or concurrency.',
                'Prepared public parameters can encode differently in raw records; numeric equality is not assumed.',
                'No GUI, additional profile registration, persistent commit, pixel output or hardware safety established.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,mode_roundtrips=6,parameter_readbacks=114,semaphore_model=True)))


if __name__=='__main__':main()
