"""Native settings-envelope checksum/type checks on synthetic host buffers.

SPDX-License-Identifier: MIT
This is not a structurally valid camera settings file. Acceptance here proves
only the checked checksum/type contract, not a usable store or persistence.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import Region, CALLER, SP, SAVED, ENGINE
from e120_lab.runtime import E120State

BUFFER=0x19400000


def native(image,data,write=False,expected_type=0x2C):
    require(len(data)>=8 and len(data)%2==0 and len(data)<=0x20000,'Unreviewed envelope size')
    entry,mask,frame=(0x60075015,0x20,8) if write else (0x60074FB8,0xF0,20)
    state=E120State(image,entry,mask,frame,{'a0':BUFFER,'d0':len(data),'d1':expected_type},
        [Region('envelope',BUFFER,data,'rw' if write else 'r',write)])
    logs=[]
    for _ in range(3):
        result=state.run({CALLER+7,0x60023E27},limit=1000000)
        require(result['status']=='breakpoint','Checksum/validator stopped unexpectedly')
        if state.regs['pc']==CALLER+7:break
        require(state.regs['a0'] in (0x6009E8B4,0x6009E8B8),'Unexpected diagnostic call')
        logs.append(hex(state.regs['a0']))
        state.skip_service('Diagnostic output omitted; validation code executes')
    require(state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Checksum call frame differs')
    return state.read(BUFFER,len(data)),state.regs['d0'],dict(instructions=state.steps,diagnostic_models=logs)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    store_type=struct.unpack_from('<H',image,0x600FB168-0x60021020)[0]
    require(store_type==0x2C,'E120 Mode-store type differs')
    rows=[]
    for size in (64,512,0x20000):
        original=bytearray((i*37+11)&255 for i in range(size))
        struct.pack_into('<HH',original,0,store_type,0xA5A5)
        checked,_,writer=native(image,original,True)
        require(checked[:2]==original[:2] and checked[4:]==original[4:],
                'Checksum writer changed payload or type')
        require(sum(struct.unpack(f'<{size//2}H',checked))&65535==0,'Checksum sum is not zero')
        _,result,validator=native(image,checked)
        require(result==0,'Correct type/checksum rejected')
        broken=bytearray(checked);broken[16]^=1
        _,bad_sum,_=native(image,broken,expected_type=store_type)
        require(bad_sum==1,'Corrupted envelope accepted')
        _,bad_type,_=native(image,checked,expected_type=store_type^1)
        require(bad_type==1,'Wrong store type accepted')
        repaired,_,_=native(image,broken,True)
        _,accepted,_=native(image,repaired,expected_type=store_type)
        require(accepted==0 and repaired[4:]==broken[4:],'Rechecksummed payload was not preserved')
        rows.append(dict(bytes=size,writer=writer,validator=validator,
            correct_checksum_accepted=True,corruption_rejected=True,wrong_type_rejected=True,
            repaired_payload_accepted=True,only_checksum_word_written=True,
            observation='Rechecksummed arbitrary payload passes this validator; semantic record validity is not established.'))
    return dict(passed=True,main_sha256=sha(image),cases=rows,tested_store_type=hex(store_type),native_type_source='0x600fb168',
        checksum_writer='0x60075015',validator='0x60074fb8',
        camera_accessed=False,nonvolatile_backend_executed=False,settings_file_exported=False,
        limits=['Synthetic opaque data, not a camera settings file or migration artifact.',
                'Only type and additive checksum validation; no authentication, record schema, effective settings or recovery test.',
                'Diagnostic output is modeled; all checksum arithmetic and type branches execute natively.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,sizes=3,nonvolatile_write=False)))


if __name__=='__main__':main()
