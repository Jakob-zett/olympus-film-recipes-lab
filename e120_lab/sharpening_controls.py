"""E120 stock sharpness selection and register transport. SPDX-License-Identifier: MIT."""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import Region, call, memory, OUTPUT, WRITER, ENGINE
from e120_lab import pipeline_probe as pipeline
from e120_lab.initialization_probe import startup_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    _,blocks = select_e120(args.stock.read_bytes())
    image = blocks[0].payload
    runtime,_ = startup_data(image)
    helpers,_ = pipeline.load_helpers(image)
    cases = []
    for mode,sensitivity,value in product(range(1,6),(1280,2560),range(-2,3)):
        job = bytearray(pipeline.job_fixture(mode,0,0x100))
        struct.pack_into('<b',job,36+5670,value)
        struct.pack_into('<H',job,36+268,sensitivity)
        request,owner = pipeline.pack(image,helpers,bytes(job))
        require(struct.unpack_from('<b',request,1058)[0] == value,'Sharpness request transport failed')
        result = pipeline.configure(image,request,0xFFFFFFFF,owner,initialized_runtime=runtime)
        pipeline.returned(result)
        yc = memory(result,'configuration')[0x20C:0x20C+5212]
        uploads = []
        for address in (0x9E001800,0x9E005800):
            copied = call(image,WRITER,0xF0,24,{'a0':address,'a1':OUTPUT},
                          [Region('YC',OUTPUT,yc),Region('register_bank',address,b'\xa5'*0x500,'w',True)])
            registers = memory(copied,'register_bank')
            require(registers[0x34:0xBC] == yc[:136],'Initial YC register copy differs')
            require(registers[0x40:0x48] == yc[12:20],'Sharpness controls did not reach registers')
            uploads.append({'bank':hex(address),'controls':registers[0x40:0x48].hex(),
                            'instructions':copied['completed']})
        cases.append({'mode':mode,'sensitivity_raw':sensitivity,'sharpness':value,
                      'source_format':'0x0100','control_bytes':list(yc[12:15]),
                      'limit_halfwords':list(struct.unpack_from('<2H',yc,16)),
                      'instructions':result['completed'],'uploads':uploads})
    for mode,sensitivity in product(range(1,6),(1280,2560)):
        selected = [r['control_bytes'] for r in cases if r['mode']==mode and r['sensitivity_raw']==sensitivity]
        require(len({tuple(x) for x in selected}) > 1,'Slider has no effect in the reviewed early path')
    bypass = []
    for value in (-2,0,2):
        job = bytearray(pipeline.job_fixture(3,0,0x200))
        struct.pack_into('<b',job,36+5670,value)
        request,owner = pipeline.pack(image,helpers,bytes(job))
        result = pipeline.configure(image,request,0xFFFFFFFF,owner,initialized_runtime=runtime)
        pipeline.returned(result)
        controls = memory(result,'configuration')[0x20C+12:0x20C+20]
        require(controls == bytes(8),'Reviewed later-path suppression changed')
        bypass.append({'source_format':'0x0200','sharpness':value,'controls':controls.hex()})
    report = {'passed':True,'main_sha256':sha(image),'cases':cases,'later_path_controls':bypass,
              'scope':'Native stock slider and register values; no pixel sharpening, new profile storage, UI setter or independent coring/radius control qualification',
              'camera_accessed':False,'recipes_created':False,'firmware_exported':False,
              'source_sha256':{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                              (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/initialization_probe.py',ENGINE)}}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'sharpness_cases':len(cases),'bank_uploads':2*len(cases),'bypass_cases':len(bypass)}))


if __name__ == '__main__':
    main()
