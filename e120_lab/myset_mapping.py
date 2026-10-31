"""Execute the E120 MyMode resolver with its original initialized table. MIT.

This proves argument translation, not a Myset recall, UI event or storage write.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,BASE,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.initialization_probe import startup_data,DATA_RAM

TABLE,ENTRY,BEGIN,END,OUTPUT=0x615DD294,0x60299123,0x602990F8,0x60299171,0x19F40000


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    runtime,provenance=startup_data(image);table=[]
    for i in range(256):
        key,bank,mode,aux,reserved=struct.unpack_from('<H4B',runtime,TABLE-DATA_RAM+6*i)
        table.append(dict(key=key,bank=bank,mode=mode,aux=aux,reserved=reserved))
        if key==0:break
    require(len(table)==23 and table[-1]==dict(key=0,bank=0,mode=1,aux=0,reserved=0),
            'Original resolver table changed')
    data=runtime[TABLE-DATA_RAM:TABLE-DATA_RAM+6*len(table)]
    cases=[]
    for style in (1,2):
        for key in [r['key'] for r in table]+[65535]:
            original=next((r for r in table if r['key']==key),table[-1])
            index=original['bank']
            expected=bytes((index+4 if style!=1 and 1<=index<=4 else index,
                            original['mode'],original['aux'],0))
            s=E120State(b'',ENTRY,0xE0,16,{'a0':OUTPUT,'d0':key,'d1':style},[
                Region('original_resolver',BEGIN,image[BEGIN-BASE:END-BASE],'rx'),
                Region('original_mapping_table',TABLE,data,'r'),
                Region('result',OUTPUT,b'\xa5'*4,'rw',True)])
            s.regions=[r for r in s.regions if r.name!='main']
            result=s.run({CALLER+7},limit=1000)
            require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
                    all(s.regs[k]==v for k,v in SAVED.items()) and s.read(OUTPUT,4)==expected,
                    f'MyMode resolver mismatch: {key}/{style}')
            cases.append(dict(mode_key=key,style=style,result=list(expected),instructions=s.steps))
    mysets=[r for r in cases if 53<=r['mode_key']<=56]
    require([r['result'][0] for r in mysets]==[1,2,3,4,5,6,7,8],'Myset paired-bank mapping differs')
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        original_table=table,cases=cases,myset_mode_keys=[53,54,55,56],
        styles={'1':'bank 1..4; used by core 0x602992e7','2':'bank 5..8; used by core 0x60299225'},
        unknown_key_falls_back_without_error=True,camera_accessed=False,recall_executed=False,
        startup_table_provenance=provenance,
        limits=['The table maps mode keys, not user-facing button IDs. The UI-to-core conversion still needs qualification.',
                'Style 1 versus 2 is established by original call operands; full menu, shortcut, return and failed-recall behavior remains open.',
                'Unknown keys use the terminating fallback row. A hook must not infer a recipe ID merely from a successful resolver return.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes())
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']))))


if __name__=='__main__':main()
