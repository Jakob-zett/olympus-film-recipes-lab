"""Native grain cache identity, reference counts and preparation boundaries.

SPDX-License-Identifier: MIT
Prepared slots are explicit fixtures, not produced pixels. Cache locks are
modeled as uncontended; builder, wait and free boundaries never fake success.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,Region,call,ENGINE
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers
from e120_lab.grain_source import geometry

CACHE=0xA1C21674
KEY=0x19010000
JOB=0x19030000
PARENT=0x19040000
LOCK,UNLOCK=0x6049C52B,0x6049C547
BUILDER,WAIT,FREE=0x6049CE75,0x6003172B,0x60482B6F


def native_key(image,fmt,field2=0,field3=0,field5=0):
    parent=bytearray(32);struct.pack_into('<H',parent,16,fmt)
    parent[21]=field2;parent[20]=field3;parent[30]=field5
    state=E120State(image,0x6048A41D,0,0,{'a3':PARENT,'a0':PARENT+16},
                    [Region('key_source_fixture',PARENT,parent)])
    state.regs['pc']=0x6048A41D
    result=state.run({0x6048A447},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x6048A447 and state.regs['sp']==SP,
            'Native cache-key construction failed')
    key=state.read(SP+40,6)
    require(key[:4]==struct.pack('<HBB',fmt,field2,field3) and key[5]==field5,
            'Native key field transport differs')
    return key


def compare(image,left,right):
    result=call(image,0x6049C5CB,0x30,12,{'a0':KEY,'a1':KEY+16},
                [Region('keys',KEY,left+bytes(10)+right)])
    return result['registers']['d0']&255


def run_cache(image,helpers,slots,key,release=False):
    entry,mask,frame=(0x6049C30C,0x30,12) if release else (0x6049BAB7,0xF0,28)
    state=E120State(image,entry,mask,frame,{'a0':JOB,'a1':CACHE if release else KEY},
        [Region('cache',CACHE,slots,'rw',True),Region('requested_key',KEY,key),
         Region('helpers',0x47001000,helpers,'rx')])
    events=[];held=False
    allowed={LOCK:{0x6049BAC2,0x6049BB19,0x6049BB96,0x6049C313},
             UNLOCK:{0x6049BB07,0x6049BB60,0x6049BB76,0x6049BBA2,0x6049C338}}
    for _ in range(16):
        result=state.run({CALLER+7,LOCK,UNLOCK,BUILDER,WAIT,FREE},limit=10000)
        require(result['status']=='breakpoint',f'Cache stopped unexpectedly: {result.get("fault")}')
        pc=state.regs['pc']
        if pc not in (LOCK,UNLOCK):break
        require(state.regs['mdr'] in allowed[pc] and held==(pc==UNLOCK),
                'Unreviewed or unbalanced cache lock call')
        held=pc==LOCK
        events.append(dict(entry=hex(pc),caller_return=hex(state.regs['mdr']),modeled=True))
        state.skip_service('Explicit uncontended texture-cache lock model',0)
    else:raise ValueError('Cache model call bound exceeded')
    if pc==CALLER+7:
        require(state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
                'Cache call did not restore caller')
    return state,dict(stop=hex(pc),native_instructions=state.steps,lock_events=events,lock_held=held)


def ready(key,refs=1,status=2):
    slot=bytearray(100);slot[:6]=key
    slot[8:96]=b'\x6b'*88  # opaque prepared descriptor; never consumed as pixels
    struct.pack_into('<H',slot,96,refs);slot[98]=status
    return slot


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;helpers,_=load_helpers(image)
    baseline=native_key(image,3)
    mutations=[('same',baseline,1),('format',native_key(image,4),0),
        ('field2',native_key(image,3,field2=1),0),
        ('field3_ignored_for_format3',native_key(image,3,field3=2),1),
        ('field5_ignored_for_format3',native_key(image,3,field5=12),1)]
    changed=bytearray(baseline);changed[4]^=1
    mutations.append(('raw_derived_field4_counterexample',bytes(changed),0))
    comparisons=[]
    for label,key,wanted in mutations:
        actual=compare(image,key,baseline);require(actual==wanted,'Native cache equality differs')
        comparisons.append(dict(case=label,left_key=key.hex(),right_key=baseline.hex(),matches=bool(actual)))
    for field5 in (0,12):
        a=native_key(image,0x33,field5=field5);b=native_key(image,0x33,field3=2,field5=field5)
        require(compare(image,a,b)==0,'Conditional field3 comparison was lost')
        comparisons.append(dict(case='field3_compared_for_format33',field5=field5,
                                left_key=a.hex(),right_key=b.hex(),matches=False))
    old=native_key(image,0x33,field5=0);fresh=native_key(image,0x33,field5=12)
    stale=bytearray(fresh);stale[4]=old[4]
    require(compare(image,fresh,old)==0 and compare(image,stale,old)==1,
            'Derived-key coherence counterexample differs')
    comparisons.append(dict(case='stale_derived_field4_false_reuse_counterexample',
        old_key=old.hex(),native_new_key=fresh.hex(),inconsistent_key=stale.hex(),
        native_new_matches=False,inconsistent_matches=True,
        inconsistent_key_is_host_counterfactual=True))
    geometries=[geometry(image,fmt,field3=f3,field5=f5)
                for fmt,f3,f5 in ((2,0,0),(3,0,0),(4,0,0),(3,2,12),(0x33,0,0),
                                 (0x33,2,0),(0x33,0,12),(0x33,2,12))]
    cases=[]
    # Reuse and reference increment; descriptor contents remain opaque.
    original=ready(baseline)+bytearray(300)
    state,row=run_cache(image,helpers,original,baseline)
    expected=bytearray(original);struct.pack_into('<H',expected,96,2)
    require(state.regs['pc']==CALLER+7 and state.regs['a0']==CACHE and
            state.read(CACHE,400)==expected and not row['lock_held'],'Ready hit differs')
    cases.append(dict(case='ready_hit',**row,only_reference_incremented=True))
    # Different key keeps existing ready entry and reserves the next empty slot.
    key=native_key(image,4);state,row=run_cache(image,helpers,original,key)
    expected=bytearray(original);expected[100:200]=bytes(100);expected[100:106]=key
    struct.pack_into('<H',expected,196,1);expected[198]=1
    require(state.regs['pc']==BUILDER and (state.regs['a0'],state.regs['a1'])==(CACHE+100,JOB) and
            state.read(CACHE,400)==expected and not row['lock_held'],'Miss reservation differs')
    cases.append(dict(case='different_key_prepare_next_slot',**row,existing_ready_slot_preserved=True,
                      builder_entered=False,pixels_prepared=False))
    full=b''.join(ready(native_key(image,3,field2=i+1)) for i in range(4))
    state,row=run_cache(image,helpers,full,baseline)
    require(state.regs['pc']==CALLER+7 and state.regs['a0']==0 and
            state.read(CACHE,400)==full and not row['lock_held'],'Full cache did not return null unchanged')
    cases.append(dict(case='full_cache_no_eviction',**row))
    busy=ready(baseline,status=1)+bytearray(300);state,row=run_cache(image,helpers,busy,baseline)
    expected=bytearray(busy);struct.pack_into('<H',expected,96,2)
    require(state.regs['pc']==WAIT and state.regs['d0']==3 and
            state.read(CACHE,400)==expected and not row['lock_held'],'Pending-entry wait differs')
    cases.append(dict(case='pending_entry_wait',**row,wait_executed=False,completion_modeled=False))
    multiple=ready(baseline,refs=2)+bytearray(300);state,row=run_cache(image,helpers,multiple,baseline,True)
    expected=bytearray(multiple);struct.pack_into('<H',expected,96,1)
    require(state.regs['pc']==CALLER+7 and state.read(CACHE,400)==expected and not row['lock_held'],
            'Release of one of multiple references differs')
    cases.append(dict(case='release_retains_shared_entry',**row))
    state,row=run_cache(image,helpers,original,baseline,True)
    require(state.regs['pc']==FREE and (state.regs['a0'],state.regs['a1'])==(JOB,CACHE+8) and
            state.read(CACHE,400)==original and row['lock_held'],'Last-reference free boundary differs')
    cases.append(dict(case='last_reference_free_boundary',**row,free_executed=False,
                      release_completed=False))
    return dict(passed=True,main_sha256=sha(image),cache_slots=4,slot_bytes=100,key_bytes=6,
        native_key_excerpt=['0x6048a41d','0x6048a447'],comparisons=comparisons,
        geometry_cases=geometries,cache_cases=cases,
        limits=['Ready/pending cache slots are synthetic state fixtures, not products of successful texture rendering.',
                'Only cache lock wrappers are modeled as uncontended; builder, delay and free are explicit stops.',
                'Matching fields are native identity rules; their camera UI meaning is not inferred.',
                'Geometry differences do not establish independent grain-size units or pixel scaling behavior.',
                'No actual concurrent wait, completed allocation/free, grain-strength control or new profile implemented.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,key_comparisons=9,geometry_cases=8,cache_cases=6)))


if __name__=='__main__':main()
