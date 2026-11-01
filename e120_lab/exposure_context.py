"""Original three-slot context initializer used by exposure getters. MIT.

Only the reset initializer and getters execute; no later live-context update,
whole module startup, task transport or image result is inferred.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

INIT,GET,PREVIOUS=0x60582ADE,0x60582A87,0x60582A9B
TABLE,RING,INDEX,FLAGS=0x60631CB0,0xA1C47C84,0xA1C47CCC,0xA1C47C34


def initialize(state,image,fill=0xA5):
    require(image[0x60581D9A-BASE:0x60581DA1-BASE]==bytes.fromhex('8003cd420df030'),
            'Original context initialization argument/call differs')
    rows=[image[TABLE-BASE+24*i:TABLE-BASE+24*(i+1)] for i in range(10)]
    require([row[0] for row in rows]==[9,11,17,12,18,21,8,23,157,3],
            'Original context lookup extent or fallback differs')
    state.ram('native_context_ring',RING,bytes([fill])*73)
    state.ram('native_context_flags',FLAGS,bytes([fill])*2)
    _,steps=invoke(state,INIT,0xF0,48,{'d0':3})
    expected=bytearray(rows[9]);expected[1:8]=bytes(7)
    require(state.read(RING,73)==bytes(expected)*3+b'\0' and
            state.read(FLAGS,2)==b'\x03\0','Original context reset differs')
    return dict(entry=hex(INIT),argument_source='0x60581d9a',argument=3,
        table=hex(TABLE),selected_row=9,slot_bytes=24,slots=3,index=0,
        slot_sha256=sha(bytes(expected)),flags=3,fill=fill,native_instructions=steps,
        scope='Original initializer called with its observed startup argument; surrounding module and subsequent live-context writes are not executed.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[]
    for fill in (0xA5,0x5A):
        state=E120State(b'',INIT,0xF0,48,regions=[
            Region('original_context_getters',GET,image[GET-BASE:0x60582ABD-BASE],'rx'),
            Region('original_context_initializer',0x60582AC6,image[0x60582AC6-BASE:0x60582BD0-BASE],'rx'),
            Region('original_context_table',TABLE,image[TABLE-BASE:TABLE-BASE+240],'r')])
        state.regions=[r for r in state.regions if r.name!='main']
        proof=initialize(state,image,fill);getters=[]
        payload=state.read(RING,72)
        for index in (0,1,2):
            state.write(INDEX,bytes((index,)))
            for entry,expected in ((GET,RING+24*index),(PREVIOUS,RING+24*((index-1)%3))):
                _,steps=invoke(state,entry,0,0)
                require(state.regs['a0']==expected and state.read(RING,72)==payload and
                        state.read(INDEX,1)==bytes((index,)), 'Context getter changed data or selected wrong slot')
                getters.append(dict(index=index,entry=hex(entry),pointer=hex(expected),instructions=steps))
        cases.append(dict(initialization=proof,getters=getters))
    return dict(passed=True,stock_sha256=sha(stock),cases=cases,camera_accessed=False,
        full_module_initialized=False,limits=['Index inputs 1/2 are explicit getter cases, not executed live updates.',
            'The reset argument comes from original code. The current camera context and its update ordering remain unknown.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report path')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,reset_cases=2,getter_cases=12)))


if __name__=='__main__':main()
