"""Bridge native E120 per-mode edits to three packed image-control fields.

SPDX-License-Identifier: MIT
Executes reviewed metadata producer/consumer excerpts, not their enclosing
capture lifecycle. Unrelated job data remains an explicit fixture.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.mode_parameters import edit
from e120_lab import pipeline_probe as pipeline

SNAPSHOT=0x19E00000
REFERENCE=0x19F00000
EXTENT=0x5000
# Input tuples are contrast, sharpness, saturation; output rows use ISP order.
FIELDS=(dict(name='sharpness',source=121,current=7,record=0x8119,metadata=18442,parameter=5670,request=1058),
        dict(name='contrast',source=120,current=8,record=0x82A9,metadata=18446,parameter=5671,request=1059),
        dict(name='saturation',source=122,current=59,record=0x8889,metadata=18472,parameter=5673,request=1061))
PRODUCERS=((0x602370D6,0x602370EC),(0x60237180,0x60237196),(0x6023721C,0x60237232))
CONSUMERS=((0x604E3135,0x604E3151),(0x604E316F,0x604E317D))


def isp_order(values):
    contrast,sharpness,saturation=values
    return (sharpness,contrast,saturation)


def capture_controls(state,values):
    before=state.read(SNAPSHOT,EXTENT);start_steps=state.steps
    for entry,stop in PRODUCERS:
        state.regs=dict(SAVED,pc=entry,sp=SP,psw=0,d2=SNAPSHOT)
        result=state.run({stop},limit=20000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP,
                f'Metadata producer excerpt failed: {result.get("fault")}')
    expected=bytearray(before)
    for field,value in zip(FIELDS,isp_order(values)):
        struct.pack_into('<H',expected,field['metadata'],value&65535)
    require(state.read(SNAPSHOT,EXTENT)==expected,'Producer changed unreviewed metadata or encoded unexpected values')
    return dict(native_instructions=state.steps-start_steps,
                metadata_words=[value&65535 for value in isp_order(values)],only_three_words_written=True)


def consume_and_pack(state,image,helpers,values):
    before=state.read(pipeline.JOB,0x3A40);snapshot=state.read(SNAPSHOT,EXTENT);start_steps=state.steps
    for entry,stop in CONSUMERS:
        state.write(SP+4,struct.pack('<I',pipeline.JOB+36))
        state.regs=dict(SAVED,pc=entry,sp=SP,psw=0,d3=REFERENCE)
        result=state.run({stop},limit=1000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP,
                f'Metadata consumer excerpt failed: {result.get("fault")}')
    job=state.read(pipeline.JOB,0x3A40);expected=bytearray(before)
    for field,value in zip(FIELDS,isp_order(values)):expected[36+field['parameter']]=value&255
    require(job==expected and state.read(SNAPSHOT,EXTENT)==snapshot,
            'Consumer changed another field or modified source metadata')
    request,_=pipeline.pack(image,helpers,job)
    require(tuple(request[f['request']] for f in FIELDS)==tuple(v&255 for v in isp_order(values)),
            'Packed control bytes differ from native metadata path')
    return request,dict(consumer_native_instructions=state.steps-start_steps,request_bytes=len(request),
        packed_bytes=[request[f['request']] for f in FIELDS],request_sha256=sha(request),
        only_three_job_bytes_written=True,metadata_unchanged=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    for field in FIELDS:
        require(struct.unpack_from('<2H',image,0x603AA9E0-BASE+4*field['current'])==(field['record'],0),
                'Current-property record binding differs')
    helpers,_=pipeline.load_helpers(image);scenarios=[]
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit);initialize(state,image);reset_manager_state(state,image,fill)
        lock=RecMemLock();reset(state,lock,fill)
        state.ram('metadata_control_slice',SNAPSHOT,bytes([fill])*EXTENT,aliases=False)
        state.ram('metadata_reference',REFERENCE,struct.pack('<I',SNAPSHOT),aliases=False)
        state.ram('synthetic_image_job',pipeline.JOB,pipeline.job_fixture(2,0,0x100),aliases=False)
        protected={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
        operations=[]
        initial=(1,2,0)
        for key,value in zip((120,121,122),initial):operations.append(edit(state,lock,key,value))
        operations.append(edit(state,lock,111,1))
        require(scalar(state,image,records,111)==2,'Expected native raw mode 2')
        first=capture_controls(state,initial)
        request_a,pack_a=consume_and_pack(state,image,helpers,initial)
        captured=state.read(SNAPSHOT,EXTENT)
        changed=(0,1,2)
        for key,value in zip((120,121,122),changed):operations.append(edit(state,lock,key,value))
        require(state.read(SNAPSHOT,EXTENT)==captured,'Unbound metadata fixture was altered by settings edits')
        request_old,pack_old=consume_and_pack(state,image,helpers,initial)
        require(request_old==request_a,'Consumer reread changed Current settings instead of supplied metadata')
        second=capture_controls(state,changed)
        request_b,pack_b=consume_and_pack(state,image,helpers,changed)
        expected=bytearray(request_a)
        for field,value in zip(FIELDS,isp_order(changed)):expected[field['request']]=value&255
        require(request_b==expected,'Refreshing metadata changed unrelated request bytes')
        signed=(-2,-1,2)
        for key,value in zip((120,121,122),signed):operations.append(edit(state,lock,key,value&0xFFFFFFFF))
        third=capture_controls(state,signed)
        request_c,pack_c=consume_and_pack(state,image,helpers,signed)
        expected=bytearray(request_b)
        for field,value in zip(FIELDS,isp_order(signed)):expected[field['request']]=value&255
        require(request_c==expected,'Signed controls changed unrelated request bytes')
        for key,data in protected.items():
            require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE settings changed')
        require(lock.held is None,'Semaphore model left held')
        scenarios.append(dict(query_bit9_fixture=bit,metadata_initial_fill=fill,public_edits=operations,
            initial=dict(public_source_values=list(initial),capture=first,pack=pack_a),
            old_metadata_after_edit=dict(current_source_values=list(changed),pack=pack_old,
                                         byte_identical_request=True),
            refreshed=dict(public_source_values=list(changed),capture=second,pack=pack_b),
            signed=dict(public_source_values=list(signed),capture=third,pack=pack_c),
            saved_and_active_banks_unchanged=True))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('mode_parameters','rec_mem_lock','edit_refresh','trace_control','runtime_catalog','runtime_state',
         'current_settings','registered_edit','record_domains','initialization_probe','runtime_query','runtime',
         'native_probe','settings_schema','pipeline_probe')],ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),fields=FIELDS,
        metadata_producer_excerpts=[[hex(a),hex(b)] for a,b in PRODUCERS],
        metadata_consumer_excerpts=[[hex(a),hex(b)] for a,b in CONSUMERS],scenarios=scenarios,
        limits=['Reviewed excerpts are entered with explicit local pointer/frame fixtures; enclosing capture callers are not executed.',
                'Metadata buffer ownership, acquisition timing and locking during a real capture remain unqualified.',
                'Old-buffer stability proves consumer dataflow, not an actual capture snapshot lifecycle.',
                'Raw mode 2 and all unrelated job fields are explicit fixtures; mode identity is not collected by these excerpts.',
                'Other metadata writers/ART/Live Guide/RAW-development routes may override these fields and are not covered.',
                'Only the three named fields are connected here; no full profile registration, pixel result or persistence claim.',
                'Public edit execution retains the explicitly modeled uncontended rec_mem semaphore-100 pairs.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,scenarios=2,metadata_collections=6,packed_requests=8)))


if __name__=='__main__':main()
