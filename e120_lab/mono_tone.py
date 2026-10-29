"""Native monochrome filter/tint combinations and gradation table selection.

SPDX-License-Identifier: MIT
Internal field values and native byte effects, not recipes or GUI labels.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE, call, memory, differences
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data


def configuration(image, helpers, runtime, mode, fmt, space, filt=0, tint=0, tone=0, previous=None):
    job=bytearray(p.job_fixture(mode,space,fmt))
    # Nonzero arithmetic fixture, not a calibrated camera color matrix.
    struct.pack_into('<9h',job,36+4974,256,0,0,0,256,0,0,0,256)
    struct.pack_into('<b',job,36+5672,tone)
    job[36+5676]=filt;job[36+5677]=tint
    request,owner=p.pack(image,helpers,job)
    require((request[1065],request[1066],struct.unpack_from('<b',request,1060)[0]) ==
            (filt,tint,tone),'Native field transport differs')
    result=p.configure(image,request,0xFFFFFFFF,owner,initialized_runtime=runtime,previous=previous)
    p.returned(result)
    return memory(result,'configuration')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    selectors=[]
    for value in (0,1,2,3,4,255):
        result=call(image,0x604B6A95,0,0,{'d0':value},[])
        pointer=result['registers']['a0']
        expected=0x605ECECA+18*(value-1) if 1<=value<=4 else 0
        require(pointer==expected,'Filter matrix selector differs')
        selectors.append(dict(value=value,pointer=hex(pointer)))
    mono=[];warm=[]
    for mode,fmt,space in product((2,5),(0x100,0x200),(0,1)):
        outputs={}
        for filt,tint in product(range(5),repeat=2):
            outputs[filt,tint]=configuration(image,helpers,runtime,mode,fmt,space,filt,tint)
        base=outputs[0,0]
        for (filt,tint),output in outputs.items():
            fdelta=differences(base,outputs[filt,0]);tdelta=differences(base,outputs[0,tint])
            require(not set(fdelta)&set(tdelta),'Filter and tint config fields overlap')
            expected=bytearray(outputs[filt,0])
            for i in tdelta:expected[i]=outputs[0,tint][i]
            require(output==expected,'Combined filter/tint configuration is not separable')
            mono.append(dict(mode=mode,format=hex(fmt),color_space=space,
                filter=filt,tint=tint,filter_offsets=fdelta,tint_offsets=tdelta,
                tint_word=hex(struct.unpack_from('<I',output,0x20C+76)[0]),
                filter_matrix_halfwords=list(struct.unpack_from('<10H',output,0x20C+88)),
                configuration_sha256=sha(output),combination_separable=True))
        current=outputs[4,4]
        for filt,tint in ((0,0),(2,3),(0,0)):
            current=configuration(image,helpers,runtime,mode,fmt,space,filt,tint,previous=current)
            require(current[0x20C+76:0x20C+108]==outputs[filt,tint][0x20C+76:0x20C+108],
                    'Stale monochrome control bytes in reused configuration')
            warm.append(dict(mode=mode,format=hex(fmt),color_space=space,filter=filt,tint=tint,
                             compared_range=[0x20C+76,0x20C+108],passed=True))
    require(any(x['filter_offsets'] for x in mono), 'Nonzero matrix fixture produced no filter effect')
    curves={};tones=[]
    for mode,fmt,space,tone in product((2,3,5),(0x100,0x200),(0,1),(-1,0,1,2)):
        output=configuration(image,helpers,runtime,mode,fmt,space,tone=tone)
        pointer=struct.unpack_from('<I',output,0x20C+0x1230)[0]
        require(BASE<=pointer<=BASE+len(image)-512,'Tone table outside verified main')
        if hex(pointer) not in curves:
            data=image[pointer-BASE:pointer-BASE+512];values=struct.unpack('<256H',data)
            curves[hex(pointer)]=dict(bytes=512,sha256=sha(data),minimum=min(values),maximum=max(values),
                monotonic=all(a<=b for a,b in zip(values,values[1:])),
                samples={str(i):values[i] for i in (0,16,32,64,128,192,224,240,255)})
        tones.append(dict(mode=mode,format=hex(fmt),color_space=space,chTone=tone,
            tone_table=hex(pointer),configuration_sha256=sha(output)))
    return dict(passed=True,main_sha256=sha(image),filter_selector=selectors,
        mono_cases=mono,reused_configuration_cases=warm,tone_cases=tones,tone_tables=curves,
        source_color_matrix_fixture=dict(native_label='ashCMX',parameter_offset=4974,values=[256,0,0,0,256,0,0,0,256],calibrated=False),
        limits=['Mode/value numbers are internal; GUI color-filter and toning names are not mapped.',
                'Separable configuration bytes do not prove perceptually independent image effects.',
                'Reused-buffer comparison is limited to bytes 600..631, not full lifecycle/storage.',
                'Tone-table samples do not specify the complete pixel transfer; other stages remain active.',
                'No new profile IDs, persistence, menus, recipes, camera or firmware exports.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,mono_cases=len(report['mono_cases']),tone_cases=len(report['tone_cases']),
                         reused_cases=len(report['reused_configuration_cases']),tone_tables=len(report['tone_tables']))))


if __name__=='__main__':main()
