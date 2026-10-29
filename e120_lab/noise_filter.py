"""Native chNf transport and configuration differentials, not visual NR claims.

SPDX-License-Identifier: MIT
Internal signed values -2,-1,0,1 occur in E120 consumer branches. Their GUI
labels and complete image/ISO semantics are not inferred from this probe.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import memory, differences, ENGINE
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    rows=[]
    for mode,fmt,sensitivity in product((2,5),(0x100,0x200),(1280,2560,5120)):
        outputs={}
        for value in (-2,-1,0,1):
            job=bytearray(p.job_fixture(mode,0,fmt))
            struct.pack_into('<b',job,36+5674,value)
            struct.pack_into('<H',job,36+268,sensitivity)
            request,owner=p.pack(image,helpers,job)
            require(struct.unpack_from('<b',request,1062)[0]==value,'chNf transport differs')
            result=p.configure(image,request,0xFFFFFFFF,owner,initialized_runtime=runtime)
            p.returned(result)
            outputs[value]=memory(result,'configuration')
        for value,output in outputs.items():
            delta=differences(outputs[0],output)
            rows.append(dict(mode=mode,source_format=hex(fmt),sensitivity_input=sensitivity,
                chNf=value,request_offset=1062,configuration_sha256=sha(output),
                changed_offsets_vs_zero=delta,
                changed_bytes_vs_zero=[dict(offset=i,before=outputs[0][i],after=output[i]) for i in delta]))
    require(any(x['changed_offsets_vs_zero'] for x in rows if x['chNf']==1),
            'No observed consumer effect for chNf=1')
    return dict(passed=True,main_sha256=sha(image),cases=rows,
        native_consumer_sites=['0x604b55d5','0x604b55e8','0x604b6070'],
        limits=['Internal numeric scenarios; GUI mapping not verified.',
                'Transport and configuration effects only; no pixel denoising or strength units.',
                'An unchanged configuration does not prove absence of NR in other pipeline stages.',
                'Long-exposure dark-frame processing is a separate, untested path.',
                'No profile isolation, persistence or interaction with ART grain proved.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),pixels_executed=False)))


if __name__=='__main__':main()
