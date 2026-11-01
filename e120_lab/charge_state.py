"""Native software charge-state reset/getter, without physical readiness. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

STATE,ERRORS=0x61869788,0x6186978E
GET,RESET,END=0x602B5C27,0x602B5C30,0x602B5C40


def initialize(state,image,fill=0xA5):
    label=b'  charge_state         =\0'
    require(image[0x603983F1-BASE:0x603983F1-BASE+len(label)]==label,
            'Charge diagnostic label differs')
    state.ram('declared_charge_state',STATE,bytes([fill])*2)
    state.ram('declared_charge_error_counter',ERRORS,bytes([fill])*2)
    _,steps=invoke(state,RESET,0,0)
    require(state.read(STATE,2)==bytes(2) and state.read(ERRORS,2)==bytes(2),
            'Original charge software reset differs')
    value,getter_steps=invoke(state,GET,0,0)
    require(value==0,'Charge getter did not read the reset value')
    # These are only observed post-reset values. Do not synthesize later device
    # events or let another routine quietly overwrite them in this scenario.
    names={'declared_charge_state','declared_charge_error_counter'}
    state.regions=[r for r in state.regions if r.name not in names and r.alias_of not in names]
    state.regions.extend([Region('readonly_post_reset_charge_state',STATE,bytes(2),'r'),
                          Region('readonly_post_reset_charge_errors',ERRORS,bytes(2),'r')])
    return dict(reset=hex(RESET),getter=hex(GET),native_instructions=steps+getter_steps,
                state=0,error_counter=0,read_only=True,initial_fill=fill,
                hardware_readiness_proven=False,scope='Native software reset/getter only; no physical charge operation, status response or full subsystem startup.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[]
    for fill in (0xA5,0x5A):
        state=E120State(b'',RESET,0,0,regions=[
            Region('original_charge_code',GET,image[GET-BASE:END-BASE],'rx')])
        state.regions=[r for r in state.regions if r.name!='main']
        proof=initialize(state,image,fill);cases.append(proof)
    getters=[]
    for value in (0,1,2,65535):
        state=E120State(b'',GET,0,0,regions=[
            Region('original_charge_getter',GET,image[GET-BASE:RESET-BASE],'rx'),
            Region('explicit_software_state',STATE,struct.pack('<H',value),'r')])
        state.regions=[r for r in state.regions if r.name!='main']
        actual,steps=invoke(state,GET,0,0)
        require(actual==value and state.read(STATE,2)==struct.pack('<H',value),
                'Charge getter transformed or mutated its raw state')
        getters.append(dict(input=value,result=actual,native_instructions=steps))
    return dict(passed=True,stock_sha256=sha(stock),reset_cases=cases,getter_cases=getters,
        camera_accessed=False,physical_charge_state_known=False,
        limits=['Only raw software words are qualified. No meaning such as physically charged is assigned to nonzero values.',
                'The caller may declare the native post-reset state for a bounded run; real hardware and later state transitions remain unknown.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report path')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,resets=2,getters=4)))


if __name__=='__main__':main()
