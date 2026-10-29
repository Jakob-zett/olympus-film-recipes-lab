"""Resolve E120 query 0x1215 to its native bit test, without a response stub.

SPDX-License-Identifier: MIT
Runtime bytes are explicit test states, not measured camera state. No semantic
feature name is inferred solely from this numeric query and bit position.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, Region, call, ENGINE
from e120_lab.initialization_probe import startup_data,DATA_RAM

ENTRY=0x6017F252
SELECTOR=0xA1C17C1C
GATE=0xA1C1801D
FLAGS=0xA1C1802C


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    runtime,provenance=startup_data(image)
    table,flags,metadata=struct.unpack_from('<3I',image,0x601A90EC-BASE+12)
    require((table,flags,metadata)==(0x615DCB48,FLAGS,0xA0802),'Query-group descriptor differs')
    pointers=struct.unpack_from('<4I',runtime,table-DATA_RAM)
    require(pointers==(0x601A8DB4,)*4,'Inspected query-table pointers differ')
    record=struct.unpack_from('<I4B',image,pointers[0]-BASE+9*8)
    require(record==(0x1215,1,0,0,0),'Query record differs')
    rows=[]
    for selector,gate,mask in product(range(4),(0,1,255),(0,1,0x200,0xFFFFFDFF,0xFFFFFFFF)):
        result=call(image,ENTRY,0xE0,24,{'d0':0x1215},
            [Region('startup_data',DATA_RAM,runtime),
             Region('table_selector_scenario',SELECTOR,struct.pack('<I',selector)),
             Region('gate_scenario',GATE,bytes([gate])),
             Region('flag_scenario',FLAGS,struct.pack('<I',mask))])
        expected=int(bool(mask&0x200))
        require(result['registers']['d0']==expected,'Native query does not match inspected bit')
        rows.append(dict(table_selector_fixture=selector,gate_fixture=gate,
            flag_word=hex(mask),native_result=expected,instructions=result['completed']))
    return dict(passed=True,main_sha256=sha(image),entry=hex(ENTRY),query='0x1215',
        startup_provenance=provenance,group=1,entry_index=9,flag_address=hex(FLAGS),bit=9,
        cases=rows,response_modeled=False,
        limits=['Only this query and the four inspected table positions are qualified; selector values are not GUI modes.',
                'Actual runtime flag contents and the event/setter path that owns bit 9 remain unqualified.',
                'Gate independence is established for 0x1215 in these states, not every query.',
                'No completed mode edit, hardware state, pixel processing or profile creation claimed.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),response_stub=False)))


if __name__=='__main__':main()
