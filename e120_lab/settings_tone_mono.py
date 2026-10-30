"""E120 tone/NR/monochrome records through distinct native consumer routes.

SPDX-License-Identifier: MIT
Route-local excerpts and explicit object classifiers; no capture lifecycle,
GUI labels, pixel result or cross-route equivalence is assumed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.mode_parameters import edit
from e120_lab.current_settings import invoke,GET
from e120_lab.settings_request import SNAPSHOT,REFERENCE,EXTENT
from e120_lab import pipeline_probe as p

SCENE=0x19F01000
PRODUCERS=((0x60237196,0x602371C2),(0x602371F0,0x60237206),(0x602372F8,0x60237324))
OFFSETS=(5672,5674,5676,5677)
REQUEST_OFFSETS=(1060,1062,1065,1066)


def current(state):
    return tuple(invoke(state,GET,0,4,{'d0':key})[0] for key in (105,159,143,130,131))


def capture(state,raw):
    before=state.read(SNAPSHOT,EXTENT);steps=state.steps
    for entry,stop in PRODUCERS:
        state.regs=dict(SAVED,pc=entry,sp=SP,psw=0,d2=SNAPSHOT)
        result=state.run({stop},limit=20000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP,
                f'Extended producer failed: {result.get("fault")}')
    tone,flag,nr,filt,tint=raw;expected=bytearray(before)
    struct.pack_into('<H',expected,18448,tone&65535)
    for offset,value in ((18450,flag),(18462,nr),(18476,filt),(18477,tint)):
        expected[offset]=value&255
    require(state.read(SNAPSHOT,EXTENT)==expected,'Extended producer changed unexpected bytes')
    return dict(native_instructions=state.steps-steps,only_declared_metadata_fields_written=True)


def consume(state,image,helpers,raw,route):
    require(route in ('flag_aware_clear_mono','direct_copy_mono','direct_suppress_mono'),'Unreviewed route')
    scene=bytearray(0x114);struct.pack_into('<I',scene,188,SNAPSHOT)
    if route=='direct_suppress_mono':
        struct.pack_into('<H',scene,68,0x1003);struct.pack_into('<H',scene,272,9);scene[223]=1
    state.write(SCENE,scene)
    before=state.read(p.JOB,0x3A40);metadata=state.read(SNAPSHOT,EXTENT);steps=state.steps
    if route=='flag_aware_clear_mono':
        excerpts=((0x604E3151,0x604E316F),(0x604E317D,0x604E318C),(0x604E319A,0x604E31A7))
    else:
        excerpts=((0x604F15DE,0x604F15EA),(0x604F15F6,0x604F1602),(0x604F160E,0x604F1698))
    for entry,stop in excerpts:
        state.write(SP+4,struct.pack('<I',p.JOB+36))
        state.write(SP+16,struct.pack('<I',p.JOB+36))
        state.write(SP+20,struct.pack('<I',SNAPSHOT))
        state.write(SP+36,struct.pack('<I',SCENE))
        state.regs=dict(SAVED,pc=entry,sp=SP,psw=0,d3=REFERENCE)
        result=state.run({stop},limit=20000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP,
                f'Extended consumer failed: {result.get("fault")}')
    tone,flag,nr,filt,tint=raw
    if route=='flag_aware_clear_mono':tone=2 if flag else tone
    if route!='direct_copy_mono':filt=tint=0
    values=(tone&255,nr&255,filt,tint)
    job=state.read(p.JOB,0x3A40);expected=bytearray(before)
    for offset,value in zip(OFFSETS,values):expected[36+offset]=value
    require(job==expected and state.read(SNAPSHOT,EXTENT)==metadata,
            'Consumer changed another job field or source metadata')
    request,_=p.pack(image,helpers,job)
    require(tuple(request[o] for o in REQUEST_OFFSETS)==values,'Extended packed controls differ')
    return dict(route=route,excerpts=[[hex(a),hex(b)] for a,b in excerpts],
        native_consumer_instructions=state.steps-steps,packed_control_bytes=list(values),
        request_sha256=sha(request),metadata_unchanged=True,only_four_job_bytes_written=True,
        classifier_fixture=dict(format=0x1003 if route=='direct_suppress_mono' else 0,
                                kind=9 if route=='direct_suppress_mono' else 0,
                                subkind=1 if route=='direct_suppress_mono' else 0))


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;helpers,_=p.load_helpers(image)
    require(image[0x6038F433-BASE:0x6038F437-BASE]==bytes((254,255,0,1)),
            'Native signed NR choice table differs')
    require(image[0x6038F3AA-BASE:0x6038F3B4-BASE]==bytes(range(5))*2,
            'Native mono choice tables differ')
    scenarios=[]
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit);initialize(state,image);reset_manager_state(state,image,fill)
        lock=RecMemLock();reset(state,lock,fill)
        state.ram('extended_metadata',SNAPSHOT,bytes([fill])*EXTENT,aliases=False)
        state.ram('extended_reference',REFERENCE,struct.pack('<I',SNAPSHOT),aliases=False)
        state.ram('explicit_object_classifier',SCENE,bytes(0x114),aliases=False)
        state.ram('synthetic_mono_job',p.JOB,p.job_fixture(5,0,0x100),aliases=False)
        # Classifier inputs are explicit, not supplied by the producer excerpts.
        state.write(SNAPSHOT+18475,b'\x05')
        state.write(SNAPSHOT+4288,struct.pack('<I',8));state.write(SNAPSHOT+19965,b'\0')
        protected={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
        edit(state,lock,111,3);rows=[]
        for tone,nr,filt,tint in ((0,-2,0,4),(1,-1,1,3),(2,0,2,2),(3,1,4,1)):
            edits=[edit(state,lock,key,value&0xFFFFFFFF) for key,value in
                   ((316,tone),(143,nr),(128,filt),(129,tint))]
            raw=current(state)
            expected=((-1,0,1,0)[tone]&0xFFFFFFFF,int(tone==3),nr&0xFFFFFFFF,filt,tint)
            require(raw==expected,'Public-to-current control mapping differs')
            collection=capture(state,raw)
            routes=[consume(state,image,helpers,raw,route) for route in
                    ('flag_aware_clear_mono','direct_copy_mono','direct_suppress_mono')]
            rows.append(dict(public_inputs=dict(tone=tone,noise_filter=nr,mono_filter=filt,mono_tint=tint),
                             public_edits=edits,current_u32=list(raw),capture=collection,routes=routes))
        # Distinct per-mode tone values; NR is the same current setting across
        # these transitions. This does not assert globally universal scope.
        edit(state,lock,313,0)
        switches=[]
        for mode,expected in ((1,(0xFFFFFFFF,0,1,0,0)),(3,(0,1,1,4,1))):
            operation=edit(state,lock,111,mode);raw=current(state)
            require(raw==expected,'Mode-specific tone/mono or cross-mode NR retention differs')
            switches.append(dict(edit=operation,current_u32=list(raw)))
        for key,data in protected.items():
            require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE banks changed')
        require(lock.held is None,'Semaphore model remained held')
        scenarios.append(dict(query_bit9_fixture=bit,metadata_initial_fill=fill,cases=rows,
                              mode_switches=switches,saved_and_active_banks_unchanged=True))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('settings_request','mode_parameters','rec_mem_lock','edit_refresh','trace_control','runtime_catalog',
         'runtime_state','current_settings','registered_edit','record_domains','initialization_probe',
         'runtime_query','runtime','native_probe','settings_schema','pipeline_probe')],ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),scenarios=scenarios,
        source_properties=dict(mono_tone=316,color_mode1_tone=313,mono_filter=128,mono_tint=129,noise_filter=143),
        current_properties=[105,159,143,130,131],current_records=['0x8eb9','0x9961','0x9719','0x9651','0x9661'],
        producer_excerpts=[[hex(a),hex(b)] for a,b in PRODUCERS],request_offsets=list(REQUEST_OFFSETS),
        limits=['Routes are distinct original excerpts; the enclosing callers and route eligibility are not executed.',
                'The raw-mode-5 job, metadata mode byte and object-classifier fields are explicit independent fixtures.',
                'A raw tone plus flag is not interpreted as a universal GUI name or universal processing behavior.',
                'Four joint input combinations per query bit; not a full Cartesian interaction matrix.',
                'Uncontended semaphore modeling remains; native scheduling, capture ownership and pixel behavior are unproven.',
                'Other modes, WB, full snapshots, persistent storage and three new profiles remain outside this probe.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,control_cases=8,packed_route_cases=24,mode_switches=4)))


if __name__=='__main__':main()
