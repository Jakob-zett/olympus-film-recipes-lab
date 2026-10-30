"""Native public-mode dependencies through parameter-refresh preparation.

SPDX-License-Identifier: MIT
Explicit reset/default fixtures. Stops at the first unqualified refresh-state
read, not at a completed edit or an image-processing result.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.current_settings import setup,invoke
from e120_lab.registered_edit import initialize as registries
from e120_lab.record_domains import attach
from e120_lab.runtime_state import initialize as reset_state
from e120_lab.runtime_catalog import initialize as catalog,initialize_edit_controls,initialize_record_caches
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab.runtime_query import GATE,SELECTOR,FLAGS

# Stack layout emitted by 602a38c1, consumed by 602a3dff. Dispatch order
# moves property 307 ahead of 130; the source vector retains this order.
PARAMETER_KEYS=(8,7,59,130,131,105,967,307,362,394,395,396,424,425,593,594,666,667,397)


def prepare(image,bit):
    state,records=setup(image,full_mode=True)
    registry_proof=registries(state,image)
    domains=[attach(state,image),attach(state,image,'store35')]
    runtime,_=startup_data(image);state.ram('native_initialized_data',DATA_RAM,runtime)
    reset=reset_state(state,image)
    lists=catalog(state);controls=initialize_edit_controls(state)
    state.ram('bank_record_pointers',0x61871804,b'\xa5'*12)
    caches=initialize_record_caches(state,image,records)
    state.ram('idle_rule_recursion',0x61863B04,bytes(2))
    state.ram('rule_flags',0x61864CAC,b'\xa5'*2);invoke(state,0x6029E8F1,0,0)
    state.ram('query_gate_fixture',GATE,b'\0')
    state.ram('query_table_fixture',SELECTOR,bytes(4))
    state.ram('query_bits_fixture',FLAGS,struct.pack('<I',bit<<9))
    return state,records,dict(registries=registry_proof,domains=domains,
        runtime_reset=reset,empty_runtime_lists=lists,edit_controls=controls,caches=caches)


def scalar(state,image,records,key):
    record,index=struct.unpack_from('<HH',image,0x603AA9E0-BASE+key*4)
    pointer,size,width=records[record]
    require(index*width+width<=size,'Scalar extent exceeds declared record')
    return int.from_bytes(state.read(pointer+index*width,width),'little')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;cases=[]
    for public,raw in ((1,(2,0)),(3,(5,1))):
        for bit in (0,1):
            state,records,initialization=prepare(image,bit)
            untouched={key:state.read(records[key][0],records[key][1]) for key in (0x85D4,0x8B64)}
            state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
            before=state.steps
            result=state.run({0x602A0CD6,0x600760CA,CALLER+7},limit=500000)
            require(result['status']=='breakpoint' and state.regs['pc']==0x602A0CD6,
                    f'Edit did not reach native refresh: {result.get("fault")}')
            prefix_steps=state.steps-before
            require(tuple(scalar(state,image,records,k) for k in (111,897))==raw,
                    'Compound current mode differs at refresh entry')
            require(tuple(int.from_bytes(state.read(records[0x8B54][0]+4*k,4),'little')
                          for k in (111,897))==raw,'Compound LIVE mode differs')
            result=state.run({0x602A3E09,0x600760CA,CALLER+7},limit=200000)
            require(result['status']=='breakpoint' and state.regs['pc']==0x602A3E09,
                    f'Native parameter vector did not return: {result.get("fault")}')
            values=struct.unpack('<19I',state.read(state.regs['sp']+4,76))
            require(values==tuple(1 if key==105 else 0 for key in PARAMETER_KEYS),
                    'Reviewed stock-reset parameter vector differs')
            vector_steps=state.steps-before-prefix_steps
            result=state.run({0x6029D868,0x600760CA,CALLER+7},limit=10000)
            require(result['status']=='breakpoint' and state.regs['pc']==0x6029D868 and
                    tuple(state.regs[k] for k in ('d0','d1','a0','a1'))==(0,2,8,values[0]),
                    'First native refresh dispatch differs')
            result=state.run({0x602A0CE7,0x600760CA,CALLER+7},limit=200000)
            require(result['status']=='memory_fault' and
                    tuple(result['fault'][k] for k in ('pc','address','size','access'))==
                    (0x60509B3F,0xA1C286F4,2,'read'),
                    'Unqualified refresh-state boundary differs')
            for key,original in untouched.items():
                require(state.read(records[key][0],len(original))==original,
                        'Saved or ACTIVE bank changed in bounded refresh prefix')
            require(all(event['kind']=='execution' for event in state.events),
                    'Unexpected modeled service or scheduled CPU')
            cases.append(dict(public_mode_fixture=public,compound_mode=list(raw),query_bit9_fixture=bit,
                initialization=initialization,dependency_prefix_instructions=prefix_steps,
                refresh_vector_instructions=vector_steps,total_edit_prefix_instructions=state.steps-before,
                parameter_vector=[dict(property=key,value=value) for key,value in zip(PARAMETER_KEYS,values)],
                refresh_entry_reached=True,first_dispatch=dict(context=0,channel=2,property=8,value=values[0]),
                unqualified_read=result['fault'],saved_and_active_banks_unchanged=True,
                modeled_services=0,parameter_refresh_completed=False,transaction_completed=False))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('runtime_catalog','runtime_state','current_settings','registered_edit','record_domains',
         'initialization_probe','runtime_query','runtime','native_probe','settings_schema','pipeline_probe')]]
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),cases=cases,
        limits=['Exact stock defaults and native reset routines do not reproduce full boot or saved user settings.',
                'Idle recursion, cache enable, query selector/flag and empty-list states remain explicit fixtures.',
                'Cache initializer stops before command 3505; pending prefix frame is discarded before edit entry.',
                'The 19-word source vector is prepared, but the first dispatch still stops on unqualified runtime state.',
                'No completed refresh, GUI selection, new profile, persistence, ISP output or visual equivalence.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,refresh_entries=len(report['cases']),completed_edits=0)))


if __name__=='__main__':main()
