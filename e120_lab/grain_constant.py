"""Reject a shared ICM immediate as an isolated grain-strength control.

SPDX-License-Identifier: MIT
Host-memory counterfactual only; no changed firmware file or pixel model.
The constant's photometric meaning remains unknown.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE, differences
from e120_lab.control_surface import grain_configuration, grain_upload, ICM_OFFSET

IMMEDIATE=0x604ACC56
SCENARIOS=[('grain_I',0x01010068,0x100,0,1),('grain_II',0x01020068,0x100,0,1),
           ('grain_I_kind3',0x01010068,0x100,3,1),('grain_II_kind3',0x01020068,0x100,3,1),
           ('default_no_combiner',5,0,0,0),('other_key_119',0x01010077,0x504,0,4),
           ('other_key_120_stage600',0x01010078,0x600,3,5),
           ('other_key_120_stage602',0x01010078,0x602,3,6),
           ('other_stage_f00f',5,0xF00F,3,18)]


def changed_image(image,value):
    offset=IMMEDIATE-BASE
    require(image[offset:offset+3]==b'\x2f\x00\x04','Reviewed immediate differs')
    require(type(value) is int and value in (0,512),'Unreviewed counterfactual value')
    data=bytearray(image);struct.pack_into('<h',data,offset+1,value)
    delta=differences(image,data)
    require(delta and all(offset+1<=i<offset+3 for i in delta),'Change escaped immediate')
    return bytes(data)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    candidates={value:changed_image(image,value) for value in (0,512)}
    rows=[];stock_grain={}
    for name,key,stage,kind,selector in SCENARIOS:
        request,context,configuration,baseline=grain_configuration(image,key,stage,kind)
        require(baseline['selected_combiner']==selector,'Unexpected native route')
        original=configuration[ICM_OFFSET:ICM_OFFSET+164]
        if selector==1:stock_grain[name]=original
        for value,modified in candidates.items():
            req,ctx,cfg,result=grain_configuration(modified,key,stage,kind)
            require(req==request and ctx==context and result['selected_combiner']==selector,
                    'Counterfactual changed request/context/selector')
            delta=differences(configuration,cfg)
            require(delta and all(ICM_OFFSET<=i<ICM_OFFSET+164 for i in delta),
                    'Unexpected counterfactual field footprint')
            changed_words=[]
            for i in range(0,164,4):
                before=struct.unpack_from('<I',original,i)[0]
                after=struct.unpack_from('<I',cfg,ICM_OFFSET+i)[0]
                if before!=after:changed_words.append(dict(block_offset=i,before=before,after=after))
            uploads=[]
            if selector==1:
                for bank in (0,1):uploads.append(grain_upload(modified,req,ctx,cfg,bank))
            rows.append(dict(scenario=name,key=hex(key),stage=hex(stage),kind=kind,
                selected_combiner=selector,host_immediate=value,changed_words=changed_words,
                isolated_writer_checks=uploads))
    require(len(set(stock_grain.values()))==1,'Grain variants differ in the reviewed ICM block')
    require(any(x['selected_combiner'] not in (0,1) and x['changed_words'] for x in rows),
            'No active non-grain shared use was observed')
    return dict(passed=True,main_sha256=sha(image),immediate_site=hex(IMMEDIATE),stock_value=1024,
        cases=rows,grain_I_II_block_equal=True,isolated_grain_control=False,
        decision='Reject an unguarded change of this shared immediate as a per-profile grain control.',
        limits=['Counterfactual code bytes exist only in host memory; no candidate firmware exported.',
                'Changed ICM words and native writer transfers do not prove strength units, clipping, neutral value or pixel effect.',
                'Equal I/II combiner blocks do not prove identical full ART rendering.',
                'Other scenario names are internal keys/stages, not inferred GUI feature names.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),isolated_grain_control=False)))


if __name__=='__main__':main()
