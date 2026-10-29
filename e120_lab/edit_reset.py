"""Advance E120 mode edits with complete Mode defaults and native STB reset state.

SPDX-License-Identifier: MIT
No worker/device startup is claimed; runtime-object reads beyond the reviewed
reset state remain unmapped.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,ENGINE
from e120_lab.current_settings import setup,invoke
from e120_lab.registered_edit import initialize
from e120_lab.record_domains import attach
from e120_lab.runtime_state import initialize as reset_state
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab.runtime_query import ENTRY,GATE,SELECTOR,FLAGS


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;cases=[]
    for bit in (0,1):
        state,records=setup(image,full_mode=True);initialize(state,image)
        domains=[attach(state,image),attach(state,image,'store35')]
        runtime,_=startup_data(image);state.ram('native_initialized_data',DATA_RAM,runtime)
        reset=reset_state(state,image)
        state.ram('bank_record_pointers',0x61871804,
            struct.pack('<3I',*(records[k][0] for k in (0x85D4,0x8B64,0x8B54))))
        state.ram('idle_rule_recursion',0x61863B04,bytes(2))
        state.ram('rule_flags',0x61864CAC,b'\xa5'*2);invoke(state,0x6029E8F1,0,0)
        state.ram('query_gate_fixture',GATE,b'\0')
        state.ram('query_table_fixture',SELECTOR,bytes(4))
        state.ram('query_bits_fixture',FLAGS,struct.pack('<I',bit<<9))
        state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
        state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=1)
        queries=[]
        for _ in range(8):
            result=state.run({ENTRY,0x600760CA,0x602A0CD6,CALLER+7},limit=500000)
            if result['status']!='breakpoint':break
            require(state.regs['pc']==ENTRY and state.regs['d0']==0x1215,
                    'Edit reached an unreviewed query/phase')
            queries.append(hex(state.regs['d0']))
            step=state.run(set(),limit=1)
            require(step['status']=='instruction_limit' and step['completed']==1,'Query entry did not advance')
        require(result['status']=='memory_fault' and result['fault']['pc']==0x60548D88 and
                result['fault']['address']==0xA1C46794 and result['fault']['access']=='read' and
                queries==['0x1215'],'Post-reset edit frontier differs')
        cases.append(dict(public_mode_fixture=1,query_bit9_fixture=bit,
            mode_defaults=dict(type='0x2c',header='0x600fb168',record_source='0x600fb170',records=len(records)),
            additional_domains=domains,native_runtime_reset=reset,
            queries_executed_natively=queries,next_unqualified_read=result['fault'],
            refresh_callback_reached=False,transaction_completed=False))
    return dict(passed=True,main_sha256=sha(image),cases=cases,
        limits=['Complete declared Mode defaults are not saved user settings or a full boot.',
                'Native software reset uses unregistered object slots, not measured physical attachment state.',
                'Query bit states remain explicit independent fixtures; cross-module event coherence is not asserted.',
                'Further runtime-object ownership, refresh, GUI completion, images and persistence remain open.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime_state.py',ROOT/'e120_lab/record_domains.py',
             ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/registered_edit.py',
             ROOT/'e120_lab/runtime_query.py',ROOT/'e120_lab/initialization_probe.py',
             ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=2,completed_edits=0)))


if __name__=='__main__':main()
