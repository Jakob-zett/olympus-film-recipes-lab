"""Native save preparation and reload around an explicitly modeled RAM transfer.

SPDX-License-Identifier: MIT
Stops at the real transfer entry, records arguments, and optionally models a
whole-buffer copy or failure. No storage backend or device is executed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import Region, CALLER, SP, SAVED, ENGINE
from e120_lab.runtime import E120State
from e120_lab.settings_checksum import native as checksum_call

OBJECT,WORK,BACK0,BACK1=0x19500000,0x19600000,0x19700000,0x19800000
TRANSFER=0x60073B90


def state_for(image,entry,mask,frame,descriptor,work,back0,back1):
    return E120State(image,entry,mask,frame,{'a0':OBJECT},
        [Region('cpu0',0x8050,bytes(4)),Region('object',OBJECT,descriptor,'rw',True),
         Region('work',WORK,work,'rw',True),Region('back0',BACK0,back0,'rw',True),
         Region('back1',BACK1,back1,'rw',True)])


def drive(state,allow_transfer=False,fail=False):
    transfers=[];logs=[]
    for _ in range(12):
        result=state.run({CALLER+7,TRANSFER,0x60023E27},limit=2000000)
        require(result['status']=='breakpoint',f"Store call stopped: {result['status']} {result.get('fault')}")
        pc=state.regs['pc']
        if pc==CALLER+7:break
        if pc==TRANSFER:
            require(allow_transfer and not transfers,'Unexpected transfer')
            source,destination,size,flags=(state.regs[k] for k in ('a0','a1','d0','d1'))
            require(source==WORK and destination in (BACK0,BACK1) and flags==0,
                    'Unreviewed save-transfer contract')
            data=state.read(source,size)
            require(sum(struct.unpack(f'<{size//2}H',data))&65535==0,'Transfer source checksum invalid')
            transfers.append(dict(source=hex(source),destination=hex(destination),bytes=size,
                                  flags=flags,sha256=sha(data),modeled_result=int(fail)))
            if not fail:state.write(destination,data)
            state.skip_service('Explicit RAM whole-buffer transfer model; no physical backend',int(fail))
        else:
            require(state.regs['a0'] in (0x6009E8B4,0x6009E8B8,0x6009E8BC,0x6009E8C0),'Unreviewed diagnostic output')
            logs.append(hex(state.regs['a0']))
            state.skip_service('Diagnostic output omitted')
    require(state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Store call did not restore its frame')
    return transfers,logs


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    store_type=struct.unpack_from('<H',image,0x600FB168-0x60021020)[0]
    require(store_type==0x2C,'E120 Mode-store type differs')
    rows=[]
    scenarios=[('unchanged',512,False,0,False),('single',512,True,0,False),
               ('dual_0',512,True,0,False),('dual_1',512,True,1,False),
               ('transfer_failure',512,True,0,True),('full_size',0x20000,True,0,False)]
    for name,size,dirty,selected,fail in scenarios:
        blob=bytearray((i*13+5)&255 for i in range(size))
        struct.pack_into('<HHI',blob,0,store_type,0,7)
        stock_blob,_,_=checksum_call(image,blob,True)
        older=bytearray(stock_blob);struct.pack_into('<I',older,4,6)
        old_blob,_,_=checksum_call(image,older,True)
        initial_back0,initial_back1=(stock_blob,old_blob) if selected==0 else (old_blob,stock_blob)
        work=bytearray(stock_blob)
        if dirty:work[32]^=0x40
        dual=name!='single'
        descriptor=bytearray(struct.pack('<7I',store_type,BACK0,BACK1 if dual else 0,0,WORK,size,1))
        descriptor[2]=selected
        state=state_for(image,0x60074EAD,0xF0,24,descriptor,work,initial_back0,initial_back1)
        transfers,_=drive(state,allow_transfer=True,fail=fail)
        require(len(transfers)==int(dirty),'Unchanged/dirty save decision differs')
        require(state.regs['d0']==int(fail),'Transfer status was not propagated')
        updated=state.read(WORK,size)
        require(struct.unpack_from('<I',updated,4)[0]==7+int(dirty),'Save counter differs')
        if dirty:
            target=(1-selected) if dual else 0
            require(transfers[0]['destination']==hex((BACK0,BACK1)[target]),'Wrong backing selected')
            require(state.read(OBJECT+2,1)==bytes([target]),'Backing selector not updated')
            require(updated[8:]==work[8:],'Save preparation changed the payload')
            if fail:
                require(state.read(BACK0,size)==initial_back0 and state.read(BACK1,size)==initial_back1,
                        'Failed transfer model modified backing bytes')
        else:require(updated==stock_blob,'No-op save changed the working store')
        # Native loader revalidates supplied RAM copies and restores a fresh
        # working buffer. This is not a reset, power-loss or physical-flash test.
        loader=state_for(image,0x60074E13,0xB0,20,state.read(OBJECT,28),
            b'\xa5'*size,state.read(BACK0,size),state.read(BACK1,size))
        loads,logs=drive(loader)
        require(not loads and loader.regs['d0']==0,'Native RAM reload failed')
        expected=stock_blob if fail or not dirty else updated
        require(loader.read(WORK,size)==expected,'Reload did not restore the expected full buffer')
        rows.append(dict(name=name,bytes=size,dirty=dirty,dual_backing=dual,initial_selector=selected,
            transfer_failed_scenario=fail,transfers=transfers,save_instructions=state.steps,
            reload_instructions=loader.steps,reload_diagnostic_models=logs,
            save_result=state.regs['d0'],reload_result=loader.regs['d0'],reload_bytes_verified=True))
    counters=[]
    for left,right,wanted in ((7,7,254),(7,10,254),(0,0xFFFFFFFF,0),(0xFFFFFFFF,0,1)):
        def envelope(counter):
            data=bytearray(512);struct.pack_into('<HHI',data,0,store_type,0,counter)
            return checksum_call(image,data,True)[0]
        descriptor=struct.pack('<7I',store_type,BACK0,BACK1,0,WORK,512,1)
        selector=state_for(image,0x60074CB5,0xF0,28,descriptor,bytes(512),envelope(left),envelope(right))
        _,logs=drive(selector)
        require(selector.regs['d0']==wanted,'Native counter selection differs')
        counters.append(dict(back0_counter=left,back1_counter=right,native_selection_result=wanted,
                             diagnostic_models=logs,accepted=wanted<2))
    # The outer loader computes a pointer using the rejection code before its
    # bounds check. Preserve the narrow descriptor map and record that frontier.
    tied=envelope(7)
    rejected=state_for(image,0x60074E13,0xB0,20,descriptor,b'\xa5'*512,tied,tied)
    for _ in range(8):
        result=rejected.run({CALLER+7,0x60023E27},limit=100000)
        if result['status']!='breakpoint':break
        require(rejected.regs['pc']==0x60023E27 and
                rejected.regs['a0'] in (0x6009E8B4,0x6009E8B8),
                'Unexpected rejected-loader path')
        rejected.skip_service('Diagnostic output omitted')
    require(result['status']=='memory_fault' and result['fault']['address']==OBJECT+0x3FC and
            result['fault']['access']=='read' and rejected.read(WORK,512)==b'\xa5'*512,
            'Rejected selection did not stop at the reviewed out-of-object read')
    return dict(passed=True,main_sha256=sha(image),cases=rows,tested_store_type=hex(store_type),native_type_source='0x600fb168',
        counter_selection_cases=counters,rejected_loader_frontier=result['fault'],
        camera_accessed=False,physical_backend_executed=False,settings_file_exported=False,
        limits=['Opaque synthetic stores; no record-schema completeness or camera settings validity claimed.',
                'Backend outcome is modeled as all-or-nothing RAM copy/failure; real partial writes and power loss are untested.',
                'Native selection, comparison, counter, checksum, validation and copying execute around that model.',
                'Equal/nonconsecutive counters are rejected; the outer loader performs an out-of-object pointer read. The bounded model stops there and does not claim a physical crash or complete recovery.',
                'GUI notifications, image snapshots, migration and new profile storage remain separate work.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/settings_checksum.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),physical_backend=False)))


if __name__=='__main__':main()
