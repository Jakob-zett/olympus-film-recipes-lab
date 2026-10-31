"""Original Myset core paths with native-address settings and explicit boundaries. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar
from e120_lab.current_settings import invoke,SET
from e120_lab.mode_parameters import edit
from e120_lab.trace_control import initialize as trace_init,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.record_domains import attach
from e120_lab.staged_settings import STAGED,EXTENT
from e120_lab.settings_native_layout import initialize as native_layout

NORMAL,SHORTCUT=0x602992E7,0x60299225
EXPOSURE=(0x605B3285,0x605B32D1)
OBSERVE=(0x6029EDF2,0x6029ED00,0x602CB9AD,0x602CB9E9,0x6029E129)


def setup(image):
    s,records,initial=prepare(image,0)
    trace_init(s,image);reset_manager_state(s,image)
    lock=RecMemLock();reset(s,lock)
    domains=[attach(s,image,d) for d in ('store9','parameters_primary','store0e')]
    s.ram('myset_staged_and_shadow',STAGED,b'\xa5'*(2*EXTENT))
    require(image[0x6029E203-BASE:0x6029E215-BASE]==
            bytes.fromhex('fcde7042866198002d3c0add893bd6e6a008'),
            'Original change-vector clear extent differs')
    s.ram('myset_change_vector',0x61864270,b'\xa5'*2620)
    records,layout=native_layout(s,image,records)
    seed=edit(s,lock,111,2)
    require(scalar(s,image,records,111)==3,'Current picture-mode seed differs')
    initial['current_mode_seed']=seed
    return s,records,lock,dict(initial=initial,domains=domains,native_layout=layout)


def run(stock,*,take_reset=False,only_case=None):
    _,blocks=select_e120(stock);image=blocks[0].payload
    s,records,lock,initialization=setup(image)
    if take_reset:
        from e120_lab.take_state import attach_reset_flags
        initialization['declared_take_reset']=attach_reset_flags(s,image)
    base=list(s.regions);rows=[]
    scenarios=[('normal_1',NORMAL,53,0,0),('normal_4',NORMAL,56,0,0),
               ('shortcut_first',SHORTCUT,53,0,0),('shortcut_switch',SHORTCUT,54,5,0),
               ('shortcut_return',SHORTCUT,0,5,0),('normal_inhibited',NORMAL,53,0,1),
               ('shortcut_inhibited',SHORTCUT,53,0,1)]
    if only_case is not None:
        scenarios=[case for case in scenarios if case[0]==only_case]
        require(bool(scenarios),'Unknown recall case')
    for name,entry,key,current,inhibit in scenarios:
        s.regions=list(base);lock.held=None;lock.events=[]
        invoke(s,SET,0xC0,12,{'d0':41,'d1':current})
        s.write(0x61874628,bytes((inhibit,)))
        saved=s.read(records[0x85D4][0],records[0x85D4][1])
        active=s.read(records[0x8B64][0],records[0x8B64][1])
        before_current={k:scalar(s,image,records,k) for k in (26,41,109,111,362,569)}
        s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((0xC0,20 if entry==NORMAL else 16)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=key)
        begin=s.steps;events=[];checkpoints=[];pending=None;copies=[]
        # Continue the same state across bounded execution quanta; never restart
        # because an observation quantum ends.
        while s.steps-begin<32000000:
            result=lock.run_until(s,{CALLER+7,0x600760CA,*EXPOSURE,*OBSERVE}|({pending['return_pc']} if pending else set()),limit=1000000)
            pc=s.regs['pc']
            if result['status']=='instruction_limit':
                checkpoints.append(dict(instructions=s.steps-begin,pc=hex(pc)))
                continue
            if result['status']=='breakpoint' and pending and pc==pending['return_pc']:
                actual=s.read(pending['destination'],len(pending['expected']))
                require(actual==pending['expected'],'Original Myset bank copy differs')
                copies.append(dict(operation=pending['operation'],bank=pending['bank'],
                                   bytes_verified=len(actual),sha256=sha(actual)))
                pending=None
                continue
            if result['status']=='breakpoint' and pc in OBSERVE:
                events.append(dict(entry=hex(pc),d0=hex(s.regs['d0']),d1=hex(s.regs['d1']),
                                   a0=hex(s.regs['a0']),native_instructions=s.steps-begin))
                if pc in (0x602CB9AD,0x602CB9E9):
                    require(pending is None,'Unexpected nested bank copy')
                    identifier=s.regs['d0'];require(0<=identifier<=8,'Bank escaped original extent')
                    old_saved=s.read(records[0x85D4][0],records[0x85D4][1])
                    old_active=s.read(records[0x8B64][0],records[0x8B64][1])
                    stride=2056*4
                    if pc==0x602CB9AD:
                        expected=old_saved[identifier*stride:(identifier+1)*stride]+old_active[stride:]
                        destination=records[0x8B64][0];operation='load'
                    else:
                        expected=bytearray(old_saved);expected[identifier*stride:(identifier+1)*stride]=old_active[:stride]
                        destination=records[0x85D4][0];operation='save'
                    pending=dict(return_pc=s.regs['mdr'],expected=bytes(expected),destination=destination,
                                 operation=operation,bank=identifier)
                one=s.run(set(),limit=1)
                require(one['status']=='instruction_limit','Cannot advance observed original entry')
                continue
            break
        require(lock.held is None and pending is None,'Stopped inside an outstanding lock or bank copy')
        returned=result['status']=='breakpoint' and s.regs['pc']==CALLER+7
        if inhibit:
            require(returned and s.regs['d0']==1 and s.regs['sp']==SP and
                    all(s.regs[k]==v for k,v in SAVED.items()) and not events and
                    s.read(records[0x85D4][0],len(saved))==saved and
                    s.read(records[0x8B64][0],len(active))==active,
                    'Inhibited Myset call changed banks or lost its original status')
        if not inhibit:
            if entry==NORMAL:
                require(result['status']=='breakpoint' and s.regs['pc']==EXPOSURE[0],
                        'Normal Myset exposure boundary changed')
            elif not take_reset:
                require(result['status']=='memory_fault' and result['fault']==
                        dict(kind=1,pc=0x6021ED2A,map=0,address=0x61844144,size=4,access='read'),
                        'Shortcut state-query frontier changed')
            expected_calls={
                'normal_1':[('load',1)],'normal_4':[('load',4)],
                'shortcut_first':[('save',0),('load',0),('load',5)],
                'shortcut_switch':[('load',0),('load',6)],'shortcut_return':[('load',0)]}[name]
            require([(r['operation'],r['bank']) for r in copies]==expected_calls,
                    'Original Myset save/restore ordering differs')
        row=dict(case=name,entry=hex(entry),mode_key=key,previous_bank=current,inhibited=bool(inhibit),
            result_status=result['status'],stop_pc=hex(s.regs['pc']),fault=result.get('fault'),boundary_registers={k:hex(s.regs[k]) for k in ('d0','d1','a0','a1','mdr')},
            native_instructions=s.steps-begin,core_returned=returned,
            stopped_before_exposure=s.regs['pc'] in EXPOSURE,
            current_before=before_current,current_after={k:scalar(s,image,records,k) for k in before_current},
            active_bank_sha256=sha(s.read(records[0x8B64][0],len(active))),
            saved_banks_unchanged=s.read(records[0x85D4][0],len(saved))==saved,
            observed_original_calls=events,quantum_checkpoints=checkpoints,
            semaphore_models=lock.events,verified_bank_copies=copies)
        rows.append(row)
        print(json.dumps({k:row[k] for k in ('case','result_status','stop_pc','native_instructions','core_returned')}),flush=True)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),initialization=initialization,cases=rows,
        full_recall_qualified=all(r['core_returned'] for r in rows),custom_recipe_hook_installed=False,
        camera_accessed=False,storage_backend_executed=False,declared_take_reset=take_reset,
        limits=['Original core callers, mode/shortcut resolver, record access, bank copies and callbacks run until the recorded boundary.',
                'Exposure entries stop before executing the exposure subsystem. Faults and bounded instruction limits are reported, not converted into successful recalls.',
                'Defaults, idle runtime state, initial free descriptors and the previously reviewed uncontended rec_mem semaphore remain fixtures.',
                'This does not execute UI button events, durable storage, additional recipe activation or a successful image pipeline.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/settings_native_layout.py',ROOT/'e120_lab/edit_refresh.py',
             ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/rec_mem_lock.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--take-reset',action='store_true',help='Declare only the flags produced by the original reset excerpt')
    parser.add_argument('--case',help='Run one named scenario')
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes(),take_reset=args.take_reset,only_case=args.case)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(cases=len(report['cases']),full_recall_qualified=report['full_recall_qualified'])))


if __name__=='__main__':main()
