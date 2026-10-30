"""Existing E120 per-mode parameter isolation and public edit routing.

SPDX-License-Identifier: MIT
Test values in existing modes, not new profiles, recipes or pixel results.
The narrow rec_mem semaphore model remains an explicit dependency.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.current_settings import invoke

SOURCES=tuple(range(120,128))
TARGETS=(8,7,59)
INITIAL=(1,2,0,2,0,1,0,1)


def edit(state,lock,key,value):
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=key,d1=value)
    before=state.steps;event_start=len(lock.events)
    result=lock.run_until(state,{0x600760CA,CALLER+7})
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()) and lock.held is None,
            f'Public edit did not return with balanced model: {result.get("fault")}')
    return dict(property=key,requested_public=value,return_d0=state.regs['d0'],
                native_instructions=state.steps-before,model_events=lock.events[event_start:])


def public(state,key):
    return invoke(state,0x6029C1EF,0xF0,20,{'d0':key})[0]


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(tuple(struct.unpack_from('<I',image,0x60359898-BASE+4*m)[0] for m in (1,2,3))==
            (0x602A39AC,0x602A39EB,0x602A3A68),'Mode-specific vector branch table differs')
    scenarios=[]
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit);initialize(state,image);reset_manager_state(state,image,fill)
        lock=RecMemLock();reset_proof=reset(state,lock,fill)
        protected={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
        locations=[]
        for key in SOURCES:
            record,index=struct.unpack_from('<2H',image,0x603AA9E0-BASE+4*key)
            pointer,size,width=records[record]
            locations.append(dict(property=key,record=hex(record),index=index,width=width,
                                  fixture_address=hex(pointer+index*width)))
        expected_sources=list(INITIAL)
        seed=[edit(state,lock,key,value) for key,value in zip(SOURCES,INITIAL)]
        require(tuple(scalar(state,image,records,k) for k in SOURCES)==INITIAL,
                'Public seeding did not preserve the requested source test values')
        operations=[]

        def inspect(operation,expected_mode,expected_targets):
            require(public(state,111)==expected_mode,'Selected mode changed unexpectedly')
            current=tuple(public(state,k) for k in TARGETS)
            require(current==tuple(expected_targets),'Mode target vector differs')
            source_values=tuple(scalar(state,image,records,k) for k in SOURCES)
            require(source_values==tuple(expected_sources),'Another per-mode source changed')
            for key,value in zip(SOURCES,expected_sources):
                require(int.from_bytes(state.read(records[0x8B54][0]+4*key,4),'little')==value,
                        'Source LIVE mirror differs')
            for key,data in protected.items():
                require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE banks changed')
            operation.update(selected_public_mode=expected_mode,public_targets=dict(zip(TARGETS,current)),
                source_values=dict(zip(SOURCES,source_values)),source_live_mirrors_match=True,
                saved_and_active_banks_unchanged=True)
            operations.append(operation)

        for mode,targets in ((1,(1,2,0)),(2,(2,0,1)),(3,(0,1,0)),(1,(1,2,0))):
            inspect(edit(state,lock,111,mode),mode,targets)
        # Edit the active mode's own source, then a source of an inactive mode.
        expected_sources[0]=0
        active=edit(state,lock,120,0);inspect(active,1,(0,2,0))
        require(len(active['model_events'])==2,'Active-source refresh exclusion differs')
        expected_sources[3]=1
        inactive=edit(state,lock,123,1);inspect(inactive,1,(0,2,0))
        require(inactive['model_events']==[],'Inactive source unexpectedly entered rec_mem refresh')
        for mode,targets in ((2,(1,0,1)),(3,(0,1,0)),(1,(0,2,0))):
            inspect(edit(state,lock,111,mode),mode,targets)
        # Counterexample: changing the shared output is not a per-mode edit.
        temporary=edit(state,lock,8,2);inspect(temporary,1,(2,2,0))
        temporary['counterexample']='Shared target changed; all per-mode sources remained unchanged.'
        for mode,targets in ((2,(1,0,1)),(1,(0,2,0))):
            inspect(edit(state,lock,111,mode),mode,targets)
        expected_sources[6]=2
        inspect(edit(state,lock,126,2),1,(0,2,0))
        inspect(edit(state,lock,111,3),3,(2,1,0))
        inspect(edit(state,lock,111,1),1,(0,2,0))
        # Prove the third color-mode source contributes a nonzero value,
        # while the monochrome branch still explicitly supplies target 59 = 0.
        expected_sources[2]=2
        inspect(edit(state,lock,122,2),1,(0,2,2))
        inspect(edit(state,lock,111,3),3,(2,1,0))
        inspect(edit(state,lock,111,1),1,(0,2,2))
        scenarios.append(dict(query_bit9_fixture=bit,reset=reset_proof,source_locations=locations,
            seed_public_edits=seed,operations=operations,
            source_vectors_are_test_inputs_not_recipes=True,consecutive_same_state=True))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('rec_mem_lock','edit_refresh','trace_control','runtime_catalog','runtime_state','current_settings',
         'registered_edit','record_domains','initialization_probe','runtime_query','runtime','native_probe',
         'settings_schema','pipeline_probe')],ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),scenarios=scenarios,
        qualified_source_routes=[dict(public_mode=1,sources=[120,121,122],targets=list(TARGETS)),
            dict(public_mode=2,sources=[123,124,125],targets=list(TARGETS)),
            dict(public_mode=3,sources=[126,127],targets=[8,7],target59_default=0)],
        limits=['Existing modes only. Test values 0/1/2 do not establish full legal ranges or calibrated visual effects.',
                'Explicit uncontended semaphore model, ROM/reset defaults and query-bit fixtures remain in effect.',
                'Mode changes and source edits are function calls, not GUI interaction or capture requests.',
                'LIVE consistency is not nonvolatile persistence; Saved and ACTIVE are deliberately unchanged.',
                'No new mode IDs, menu rows, storage capacity, grain controls or recipes introduced.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,scenarios=2,public_seed_edits=16,
                         checked_operations=sum(len(s['operations']) for s in report['scenarios']))))


if __name__=='__main__':main()
