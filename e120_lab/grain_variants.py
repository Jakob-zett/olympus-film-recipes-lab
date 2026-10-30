"""Qualify native Grainy Film variant tone selection at the final kind-3 stage.

SPDX-License-Identifier: MIT
No pixel execution or independent grain strength/size control is asserted.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,call,differences,ENGINE,REQUEST,OUTPUT,CONTEXT
from e120_lab.runtime import E120State
from e120_lab.control_surface import art_request,grain_configuration,ICM_OFFSET
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab import pipeline_probe as p

FINAL_CALLBACK=0x6048C4F4
CURVE_SELECTOR=0x604B9D29
CURVE_FIELD=0x20C+0x1230
CURVES={1:0x605E1F4E,2:0x605E2F4E}
OVERRIDE_CURVE=0x605E4D4E


def context(request,key):
    ctx=bytearray(192)
    struct.pack_into('<3I',ctx,4,REQUEST,OUTPUT,OUTPUT+0x20C)
    struct.pack_into('<I',ctx,20,REQUEST+20)
    struct.pack_into('<I',ctx,48,key);struct.pack_into('<I',ctx,56,0xFFFFFFFF)
    return ctx


def finalize(image,key,kind=3,fmt=0x304):
    request=bytearray(art_request(key,0x100,kind))
    struct.pack_into('<H',request,28,fmt)
    # Explicit descriptor/terminal-callback fixtures; source pixels stay unmapped.
    struct.pack_into('<I',request,20,0x40000000)
    struct.pack_into('<4H',request,30,640,480,640,480)
    state=E120State(image,FINAL_CALLBACK,0,0,{'a0':p.JOB,'a1':REQUEST},
        [Region('final_callback_job',p.JOB,bytes(0x3A40)),
         Region('request',REQUEST,request,'rw',True)])
    result=state.run({CALLER+7},limit=20000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Final callback did not return')
    expected=bytearray(request)
    if kind==3:struct.pack_into('<H',expected,12,0x101)
    actual=state.read(REQUEST,len(request))
    require(actual==expected,'Final callback changed more than its reviewed stage word')
    return actual,dict(kind=kind,format=hex(fmt),native_instructions=state.steps,
        before_stage='0x100',after_stage=hex(struct.unpack_from('<H',actual,12)[0]),
        only_stage_word_changed=kind==3,terminal_callback_slot_empty=True)


def select(image,request,key):
    result=call(image,CURVE_SELECTOR,0x20,4,{'a0':CONTEXT},
                [Region('request',REQUEST,request),Region('context',CONTEXT,context(request,key))])
    return result['registers']['a0']


def configure(image,runtime,request,key,fill):
    state=E120State(image,p.CONFIGURE,0x20,8,{'a0':CONTEXT},
        [Region('initialized_data',DATA_RAM,runtime),Region('request',REQUEST,request),
         Region('config',OUTPUT,bytes([fill])*8192,'rw',True),
         Region('context',CONTEXT,context(request,key),'rw',True)])
    result=state.run({CALLER+7},limit=100000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),
            f'Kind-3 configuration failed: {result.get("fault")}')
    data=state.read(OUTPUT,8192)
    return data,state.steps


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;runtime,_=startup_data(image)
    selectors=[];callbacks=[];pairs=[]
    for variant in (1,2):
        key=0x01000068|(variant<<16)
        for kind in (0,3):
            _,row=finalize(image,key,kind);callbacks.append(dict(variant=variant,**row))
        for stage in (0,0x100,0x101):
            for override in (0,0x101):
                req=bytearray(art_request(key,stage,3));struct.pack_into('<H',req,576,override)
                pointer=select(image,req,key)
                wanted=OVERRIDE_CURVE if override else CURVES[variant] if stage==0x101 else 0
                require(pointer==wanted,'Grain variant/override curve selection differs')
                selectors.append(dict(variant=variant,stage=hex(stage),request_halfword_576=override,
                                      curve=hex(pointer)))
    for fmt in (0x300,0x304,0x400):
        for fill in (0,0xA5):
            for override in (0,0x101):
                outputs=[];rows=[]
                for variant in (1,2):
                    key=0x01000068|(variant<<16)
                    req,callback=finalize(image,key,fmt=fmt);req=bytearray(req)
                    struct.pack_into('<H',req,576,override)
                    config,steps=configure(image,runtime,req,key,fill)
                    wanted=OVERRIDE_CURVE if override else CURVES[variant]
                    require(struct.unpack_from('<I',config,CURVE_FIELD)[0]==wanted,
                            'Native configuration did not consume selected grain curve')
                    outputs.append(config);rows.append(dict(variant=variant,callback=callback,
                        native_config_instructions=steps,curve=hex(wanted),configuration_sha256=sha(config)))
                delta=differences(*outputs)
                require(delta==([] if override else [CURVE_FIELD+1]),
                        'Variant differential escaped the reviewed curve pointer')
                pairs.append(dict(format=hex(fmt),initial_fill=fill,request_halfword_576=override,
                                  variants=rows,changed_configuration_offsets=delta))
    icm=[]
    for variant in (1,2):
        _,_,configuration,_=grain_configuration(image,0x01000068|(variant<<16),0x100,3)
        icm.append(configuration[ICM_OFFSET:ICM_OFFSET+164])
    require(icm[0]==icm[1],'Previously reviewed I/II mixer equality differs')
    tables={}
    for ptr in (*CURVES.values(),OVERRIDE_CURVE):
        data=image[ptr-BASE:ptr-BASE+512];values=struct.unpack('<256H',data)
        require(min(values)==0 and max(values)==1023 and all(a<=b for a,b in zip(values,values[1:])),
                'Reviewed tone table shape differs')
        tables[hex(ptr)]=dict(bytes=512,sha256=sha(data),minimum=0,maximum=1023,monotonic=True,
                             samples={str(i):values[i] for i in (0,16,32,64,128,192,224,255)})
    first=struct.unpack_from('<256H',image,CURVES[1]-BASE)
    second=struct.unpack_from('<256H',image,CURVES[2]-BASE)
    return dict(passed=True,main_sha256=sha(image),final_stage_callback=hex(FINAL_CALLBACK),
        callback_cases=callbacks,selector_cases=selectors,configuration_pairs=pairs,tone_tables=tables,
        variant_table_different_samples=sum(a!=b for a,b in zip(first,second)),
        grain_mixer_stage100_equal=True,independent_grain_strength_or_size_proved=False,
        decision='Variant I/II selection changes a final-stage tone table in the reviewed route; it is not qualified as an isolated grain-strength/size control.',
        limits=['Complete final callback uses an explicit empty continuation slot; preceding image jobs and completion are not executed.',
                'Kind-3 descriptors/formats and override halfword are controlled fixtures, not proved camera route eligibility.',
                'Configuration comparison covers these inputs, not every ART parameter combination or other stages.',
                'Raw table samples are not a rendered photograph or proof of perceptual contrast/grain intensity.',
                'Equal mixer blocks plus different tone tables do not prove the entire I/II pipeline differs only by tone.',
                'No patch, added profile, grain strength/size calibration, camera access or firmware export.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/initialization_probe.py',
             ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p_=argparse.ArgumentParser(description=__doc__)
    p_.add_argument('--stock',type=Path,required=True);p_.add_argument('--out',type=Path,required=True)
    args=p_.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,selector_cases=12,configuration_pairs=12,independent_grain_control=False)))


if __name__=='__main__':main()
