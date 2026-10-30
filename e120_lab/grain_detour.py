"""Return-preserving host-only detour for selector-1 ICM coefficients.

SPDX-License-Identifier: MIT
Keeps the native helper call at its original site. No camera placement or
photometric meaning is established by these emulator checks.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,CALLER,SP,SAVED,Region,ENGINE,REQUEST,OUTPUT,CONTEXT
from e120_lab.grain_isolated import HOOK,ROW,FIELDS,configure,assert_footprint
from e120_lab.grain_constant import SCENARIOS
from e120_lab.control_surface import art_request,ICM_BUILDER,ICM_BANKS,ICM_OFFSET
from e120_lab.pipeline_probe import BANK_DISPATCH
from e120_lab.runtime import E120State

SITE=0x604ACCA3
JOIN=0x604AD1AD


def injection(image,value):
    require(sha(image)==MAIN_SHA,'Requires exact stock E120 main')
    require(type(value) is int and value in (0,512,1024),'Unreviewed coefficient test value')
    require(struct.unpack_from('<2I',image,ROW-BASE)==(1,0x604ACC95),'Selector-1 dispatch row differs')
    original=bytes.fromhex('fccc0120ee0ecc0405')
    require(image[SITE-BASE:SITE-BASE+9]==original,'Original selector-1 continuation differs')
    code=bytearray(original[:6])
    code+=b'\x2f'+struct.pack('<h',value)+bytes.fromhex('fa1e9800')
    code+=b'\xdc'+struct.pack('<i',JOIN-(HOOK+len(code)))
    require(len(code)==18,'Return-preserving code extent differs')
    modified=bytearray(image)
    modified[SITE-BASE:SITE-BASE+5]=b'\xdc'+struct.pack('<i',HOOK-SITE)
    require(modified[:SITE-BASE]==image[:SITE-BASE] and modified[SITE-BASE+5:]==image[SITE-BASE+5:],
            'Detour changed bytes outside the five-byte jump')
    require(modified[ROW-BASE:ROW-BASE+8]==image[ROW-BASE:ROW-BASE+8],
            'Detour changed the dispatch table')
    return bytes(modified),bytes(code)


def composed(image,key,kind,bank,hook=None):
    request=art_request(key,0x100,kind)
    ctx=bytearray(192);struct.pack_into('<3I',ctx,4,REQUEST,OUTPUT,OUTPUT+0x20C)
    struct.pack_into('<I',ctx,48,key);struct.pack_into('<I',ctx,56,0xFFFFFFFF)
    cfg=bytearray(8192);struct.pack_into('<I',cfg,0,(0x200,0x400000)[bank])
    regions=[Region('request',REQUEST,request),Region('context',CONTEXT,ctx,'rw',True),
             Region('configuration',OUTPUT,cfg,'rw',True),
             *[Region(f'bank{i}',address,b'\xa5'*256,'w',True) for i,address in enumerate(ICM_BANKS)]]
    if hook is not None:regions.append(Region('host_only_detour',HOOK,hook,'rx'))
    state=E120State(image,ICM_BUILDER,0xF0,20,{'a0':CONTEXT},regions)
    program=b'\xdd'+struct.pack('<i',ICM_BUILDER-CALLER)+bytes((0xF0,20))
    program+=b'\xfc\xdc'+struct.pack('<I',CONTEXT)
    program+=b'\xdd'+struct.pack('<i',BANK_DISPATCH-(CALLER+len(program)))+bytes((0xF0,24))
    require(len(program)==20,'Composed caller length differs')
    state.regions[1]=Region('composed_caller',CALLER,program,'rx')
    first=state.run({CALLER+7},limit=30000)
    require(first['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            'Composed builder did not return')
    first_regs=dict(state.regs)
    # Resume the same native register and memory state; no invoke/reset between
    # builder return and the next native function call.
    second=state.run({CALLER+20},limit=30000)
    require(second['status']=='breakpoint' and state.regs['pc']==CALLER+20 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Composed writer did not restore caller')
    configuration=state.read(OUTPUT,8192);block=configuration[ICM_OFFSET:ICM_OFFSET+164]
    wanted=bytearray(b'\xa5'*256);wanted[12:16]=block[:4];wanted[56:216]=block[4:164]
    require(state.read(ICM_BANKS[bank],256)==wanted and state.read(ICM_BANKS[1-bank],256)==b'\xa5'*256,
            'Composed register-bank copy differs')
    return configuration,state.read(CONTEXT,192),first_regs,dict(state.regs),dict(
        native_instructions=state.steps,bank=bank,register_bytes_sha256=sha(bytes(wanted)),
        two_native_calls_same_state=True,unselected_bank_unchanged=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    candidates={v:injection(image,v) for v in (0,512,1024)}
    inputs=[(n,k,s,t,c,None) for n,k,s,t,c in SCENARIOS]
    inputs += [('wrong_stage',0x01010068,0x101,3,0,None),
               ('bypass1070',0x01010068,0x100,0,0,1070),('bypass1098',0x01010068,0x100,0,0,1098)]
    rows=[]
    for name,key,stage,kind,selected,bypass in inputs:
        req,ctx,baseline,actual,original=configure(image,key,stage,kind,bypass=bypass)
        require(actual==selected,'Original selection differs')
        for value,(modified,code) in candidates.items():
            r,c,data,selection,result=configure(modified,key,stage,kind,hook=code,bypass=bypass)
            require((r,c,selection)==(req,ctx,selected) and result['registers']==original['registers'],
                    'Return-preserving detour changed registers/request/context/selector')
            delta=assert_footprint(baseline,data,selected,value)
            rows.append(dict(scenario=name,raw_value=value,selected=selected,
                             changed_offsets=delta,all_final_registers_equal=True))
    reused=[];chain=[]
    for value,(modified,code) in candidates.items():
        original=changed=bytes(8192)
        for key,stage,kind in ((0x01010068,0x100,0),(0x01010077,0x504,0),
                               (0x01020068,0x100,3),(5,0,0),(0x01010068,0x100,0)):
            _,_,original,selection,stock_result=configure(image,key,stage,kind,previous=original)
            _,_,changed,actual,result=configure(modified,key,stage,kind,hook=code,previous=changed)
            require(actual==selection and result['registers']==stock_result['registers'],
                    'Reused detour call changed register or selector state')
            delta=assert_footprint(original,changed,selection,value)
            reused.append(dict(key=hex(key),stage=hex(stage),kind=kind,raw_value=value,
                               changed_offsets=delta,all_final_registers_equal=True))
        for key in (0x01010068,0x01020068):
            for kind in (0,3):
                for bank in (0,1):
                    a=composed(image,key,kind,bank)
                    b=composed(modified,key,kind,bank,code)
                    require(a[1:4]==b[1:4],'Composed call changed context or either return-register snapshot')
                    delta=assert_footprint(a[0],b[0],1,value)
                    chain.append(dict(key=hex(key),kind=kind,raw_value=value,changed_offsets=delta,
                                      all_registers_equal_at_both_returns=True,**b[4]))
    return dict(passed=True,main_sha256=sha(image),patch_site=hex(SITE),host_target=hex(HOOK),
        unchanged_dispatch_pointer=hex(ROW+4),join=hex(JOIN),
        thunks={str(v):dict(bytes=len(code),hex=code.hex(),sha256=sha(code)) for v,(_,code) in candidates.items()},
        direct_cases=rows,reused_cases=reused,composed_cases=chain,
        limits=['Five-byte branch and 18-byte target exist in host/emulator memory only; no camera code-space placement is qualified.',
                'The unused sixth byte of the original immediate remains unchanged and is unreachable on the patched jump path.',
                'Synthetic caller sequences exercise native builder/writer composition, not every production call site or capture lifecycle.',
                'Raw coefficient values retain unknown grain-strength/neutral/size/pixel semantics.',
                'No profile registration, calibrated recipe, persistent settings or camera operation.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/grain_isolated.py',ROOT/'e120_lab/grain_constant.py',
             ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/pipeline_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,direct_cases=36,reused_cases=15,composed_cases=24,all_registers_preserved=True)))


if __name__=='__main__':main()
