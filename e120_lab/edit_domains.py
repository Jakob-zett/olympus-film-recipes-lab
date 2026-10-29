"""Advance public mode edits using the verified native parameter-record domain.

SPDX-License-Identifier: MIT
Stops at an unqualified runtime query; does not supply a guessed response.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import CALLER, SP, SAVED, ENGINE
from e120_lab.current_settings import setup, invoke
from e120_lab.registered_edit import initialize, dependency_frontier
from e120_lab.initialization_probe import startup_data, DATA_RAM
from e120_lab.record_domains import attach


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    baseline=dependency_frontier(image);rows=[]
    for public in (1,3,7):
        state,records=setup(image);initialize(state,image)
        domain=attach(state,image)
        runtime,_=startup_data(image);state.ram('native_initialized_data',DATA_RAM,runtime)
        state.ram('native_bank_record_pointers',0x61871804,
            struct.pack('<3I',*(records[k][0] for k in (0x85D4,0x8B64,0x8B54))))
        state.ram('no_active_rule_recursion_scenario',0x61863B04,bytes(2))
        state.ram('rule_flags',0x61864CAC,b'\xa5'*2);invoke(state,0x6029E8F1,0,0)
        state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
        state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
        start=state.steps
        result=state.run({0x6017F252,0x600760CA,0x602A0CD6,CALLER+7},limit=500000)
        require(result['status']=='breakpoint' and state.regs['pc']==0x6017F252 and
                state.regs['d0']==0x1215,'Enriched edit frontier differs')
        require(state.regs['mdr']==0x602AA4BF,'Unexpected runtime-query caller')
        require(state.read(int(domain['required_record']['fixture_payload'],16),2)==b'\0\0',
                'Default record was modified')
        # The original query prefix then encounters an unmapped runtime flag.
        # Preserve that boundary instead of filling it with a convenient value.
        unknown=state.run({0x602A0CD6,CALLER+7},limit=30)
        require(unknown['status']=='memory_fault' and unknown['fault']['pc']==0x6017F25B and
                unknown['fault']['address']==0xA1C1801D and unknown['fault']['access']=='read',
                'Runtime-query read frontier differs')
        rows.append(dict(public_mode=public,parameter_domain=domain,
            native_edit_instructions=state.steps-start,missing_record_boundary_resolved=True,
            next_query_entry='0x6017f252',query_code='0x1215',query_caller_return='0x602aa4bf',
            unknown_runtime_read=unknown['fault'],query_result_modeled=False,
            refresh_callback_reached=False,transaction_completed=False))
    return dict(passed=True,main_sha256=sha(image),without_parameter_domain=baseline,cases=rows,
        limits=['Only exact ROM default record bytes; device-specific overrides and completed startup are unmeasured.',
                'The new runtime flag/query semantics are not assigned a name or response.',
                'No full dependency completion, refresh, GUI selection, profile creation or persistence claimed.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/record_domains.py',ROOT/'e120_lab/current_settings.py',
             ROOT/'e120_lab/registered_edit.py',ROOT/'e120_lab/initialization_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,modes=3,runtime_query_unqualified=True)))


if __name__=='__main__':main()
