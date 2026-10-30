"""Host-only selector-1 ICM coefficient injection with native scope checks.

SPDX-License-Identifier: MIT
Executable thunk lives only in emulator-owned memory. No camera code-space,
photometric grain-strength semantics, profile storage or firmware export.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,Region,call,memory,differences,ENGINE,REQUEST,OUTPUT,CONTEXT
from e120_lab.control_surface import art_request,grain_upload,ICM_OFFSET,ICM_SELECTOR,ICM_BUILDER
from e120_lab.grain_constant import SCENARIOS

HOOK=0x1B000000
ROW=0x605F9D24
FIELDS=(68,112,152)


def injection(image,value):
    require(sha(image)==MAIN_SHA,'Requires exact stock E120 main')
    require(type(value) is int and value in (0,512,1024),'Unreviewed raw coefficient test value')
    require(struct.unpack_from('<2I',image,ROW-BASE)==(1,0x604ACC95),'Selector-1 dispatch row differs')
    require(image[0x604ACC95-BASE:0x604ACCA3-BASE]==bytes.fromhex('f8030826a817f16298cda7fcc008'),
            'Original selector-1 prologue differs')
    code=bytearray(bytes.fromhex('f8030826a817f16298'))
    code+=b'\xdd'+struct.pack('<i',0x604AC945-(HOOK+len(code)))+bytes((0xC0,8))
    code+=bytes.fromhex('fccc0120ee0e')
    code+=b'\x2f'+struct.pack('<h',value)
    code+=bytes.fromhex('fa1e9800')
    code+=b'\xdc'+struct.pack('<i',0x604AD1AD-(HOOK+len(code)))
    require(len(code)==34,'Host thunk extent differs')
    modified=bytearray(image);struct.pack_into('<I',modified,ROW-BASE+4,HOOK)
    require(modified[:ROW-BASE+4]==image[:ROW-BASE+4] and modified[ROW-BASE+8:]==image[ROW-BASE+8:],
            'Change escaped the single dispatch pointer')
    return bytes(modified),bytes(code)


def configure(image,key,stage,kind,hook=None,previous=None,bypass=None):
    request=bytearray(art_request(key,stage,kind))
    if bypass is not None:
        require(kind==0 and bypass in (1070,1098),'Unreviewed bypass field')
        request[bypass]=2 if bypass==1070 else 1
    context=bytearray(192)
    struct.pack_into('<3I',context,4,REQUEST,OUTPUT,OUTPUT+0x20C)
    struct.pack_into('<I',context,48,key);struct.pack_into('<I',context,56,0xFFFFFFFF)
    regions=[Region('request',REQUEST,request),Region('context',CONTEXT,context,'rw',True),
             Region('configuration',OUTPUT,bytes(8192) if previous is None else previous,'rw',True)]
    if hook is not None:regions.append(Region('host_only_thunk',HOOK,hook,'rx'))
    selected=call(image,ICM_SELECTOR,0x20,8,{'a0':CONTEXT},regions)['registers']['d0']
    result=call(image,ICM_BUILDER,0xF0,20,{'a0':CONTEXT},regions)
    return bytes(request),memory(result,'context'),memory(result,'configuration'),selected,result


def assert_footprint(stock,changed,selected,value):
    expected=bytearray(stock)
    if selected==1:
        for offset in FIELDS:struct.pack_into('<I',expected,ICM_OFFSET+offset,value)
    require(changed==expected,'Selector-isolated coefficient footprint differs')
    return differences(stock,changed)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    candidates={value:injection(image,value) for value in (0,512,1024)}
    scenarios=[dict(name=n,key=k,stage=s,kind=t,expected=c,bypass=None) for n,k,s,t,c in SCENARIOS]
    scenarios += [dict(name='grain_wrong_stage',key=0x01010068,stage=0x101,kind=3,expected=0,bypass=None),
                  dict(name='grain_bypass1070',key=0x01010068,stage=0x100,kind=0,expected=0,bypass=1070),
                  dict(name='grain_bypass1098',key=0x01010068,stage=0x100,kind=0,expected=0,bypass=1098)]
    cases=[]
    for scenario in scenarios:
        args=[scenario[k] for k in ('key','stage','kind')]
        req,ctx,baseline,selected,original=configure(image,*args,bypass=scenario['bypass'])
        require(selected==scenario['expected'],'Native scenario selection differs')
        for value,(modified,hook) in candidates.items():
            actual_req,actual_ctx,output,actual_selected,result=configure(modified,*args,hook=hook,bypass=scenario['bypass'])
            require(actual_req==req and actual_ctx==ctx and actual_selected==selected,
                    'Injection changed request/context/selector')
            register_delta={k:[v,result['registers'][k]] for k,v in original['registers'].items()
                            if v!=result['registers'][k]}
            expected_register_delta={'mdr':[0x604ACCA3,HOOK+16]} if selected==1 else {}
            require(register_delta==expected_register_delta,
                    'Injection changed registers beyond the relocated helper-call link')
            delta=assert_footprint(baseline,output,selected,value)
            uploads=[]
            if selected==1:
                for bank in (0,1):uploads.append(grain_upload(modified,actual_req,actual_ctx,output,bank))
            cases.append(dict(scenario=scenario['name'],key=hex(scenario['key']),stage=hex(scenario['stage']),
                kind=scenario['kind'],selected_combiner=selected,raw_value=value,
                changed_configuration_offsets=delta,register_copy_checks=uploads,
                register_differences={k:[hex(v) for v in values] for k,values in register_delta.items()},
                stack_callee_saved_and_result_registers_preserved=True))
    reused=[]
    for value,(modified,hook) in candidates.items():
        original=changed=bytes(8192)
        for key,stage,kind in ((0x01010068,0x100,0),(0x01010077,0x504,0),
                               (0x01020068,0x100,3),(5,0,0),(0x01010068,0x100,0)):
            _,_,original,selected,_=configure(image,key,stage,kind,previous=original)
            _,_,changed,actual,_=configure(modified,key,stage,kind,hook=hook,previous=changed)
            require(actual==selected,'Reused-buffer selector differs')
            delta=assert_footprint(original,changed,selected,value)
            reused.append(dict(raw_value=value,key=hex(key),stage=hex(stage),kind=kind,
                               selected_combiner=selected,changed_offsets=delta))
    return dict(passed=True,main_sha256=sha(image),dispatch_pointer=hex(ROW+4),original_target='0x604acc95',
        emulator_only_target=hex(HOOK),thunks={str(v):dict(bytes=len(code),hex=code.hex(),sha256=sha(code))
            for v,(_,code) in candidates.items()},changed_block_words=list(FIELDS),cases=cases,reused_cases=reused,
        pixel_strength_semantics_proved=False,independent_size_control_proved=False,
        limits=['The dispatch pointer and executable bytes exist only in host/emulator memory, not an exported firmware image.',
                'The relocated nested call changes MDR to its new return address; other final registers match in the tested direct calls.',
                'No real-camera code/data placement or executable-memory permission is established for the host address.',
                'Only selector 1 is redirected; native scenario coverage is listed and is not every possible request.',
                'Raw coefficient values 0/512/1024 have no proved grain-strength units, neutral point or pixel interpretation.',
                'No recipe binding, additional profiles, persistent settings, pixel processing or flashing.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/grain_constant.py',ROOT/'e120_lab/control_surface.py',
             ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),reused_cases=len(report['reused_cases']),
                         grain_strength_semantics=False,firmware_exported=False)))


if __name__=='__main__':main()
