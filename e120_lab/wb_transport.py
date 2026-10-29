"""Distinguish E120 source WB settings from resolved gains consumed by packing.

SPDX-License-Identifier: MIT
Markers are deliberately uncalibrated transport witnesses, not white balances.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE
from e120_lab.pipeline_probe import job_fixture, pack, load_helpers


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    helpers,_=load_helpers(image)
    labels=[(0x60606136,'ausWBGain[0]'),(0x60606186,'ausWBGainThumb[0]'),
            (0x606061D6,'ausWBGain5300K[0]'),(0x60606226,'ausWBGain7500K[0]'),
            (0x606063BA,'chWBShiftRB'),(0x606063CE,'chWBShiftGM')]
    for pointer,name in labels:
        actual=image[pointer-BASE:pointer-BASE+40].split(b'\0')[0].decode('ascii').strip()
        require(actual==name,'Native WB diagnostic label differs')
    for entry,offset in ((0x604DBC68,4942),(0x604DBCA4,4950),
                         (0x604DBCE0,4958),(0x604DBD1C,4966)):
        require(image[entry-BASE:entry-BASE+7] ==
                b'\x26'+struct.pack('<H',offset)+b'\xf1\x6e\xf0\x62',
                'Diagnostic WB array load differs')
    for entry,offset in ((0x604DBE39,5668),(0x604DBE4A,5669)):
        require(image[entry-BASE:entry-BASE+4] == b'\xfa\x40'+struct.pack('<H',offset),
                'Diagnostic WB-shift load differs')
    job=bytearray(job_fixture(2,0,0x100))
    arrays=[('source_WB',36+4942,(0x101,0x102,0x103,0x104)),
            ('source_thumb',36+4950,(0x401,0x402,0x403,0x404)),
            ('resolved_WB',12190,(0x201,0x202,0x203,0x204)),
            ('resolved_thumb',12198,(0x301,0x302,0x303,0x304)),
            ('reference_5300K',36+4958,(0x501,0x502,0x503,0x504)),
            ('reference_7500K',36+4966,(0x601,0x602,0x603,0x604))]
    for _,offset,values in arrays:struct.pack_into('<4H',job,offset,*values)
    request,_=pack(image,helpers,job)
    rows=[]
    for name,source,target in [('resolved_WB',12190,988),('resolved_thumb',12198,996),
                               ('reference_5300K',36+4958,1004),('reference_7500K',36+4966,1012)]:
        require(request[target:target+8]==job[source:source+8],'WB gain transport differs')
        rows.append(dict(name=name,job_offset=source,request_offset=target,
                         values=list(struct.unpack_from('<4H',request,target))))
    altered=bytearray(job)
    struct.pack_into('<4H',altered,36+4942,0x701,0x702,0x703,0x704)
    struct.pack_into('<4H',altered,36+4950,0x801,0x802,0x803,0x804)
    struct.pack_into('<2b',altered,36+5668,-7,7)
    second,_=pack(image,helpers,altered)
    require(request==second,'Source settings unexpectedly changed the packer output directly')
    return dict(passed=True,main_sha256=sha(image),native_labels=[name for _,name in labels],
        gain_transfers=rows,source_only_change_packet_unchanged=True,
        source_settings=dict(WB_parameter_offset=4942,thumb_parameter_offset=4950,
                             shift_RB_parameter_offset=5668,shift_GM_parameter_offset=5669),
        limits=['Resolved job gains were supplied explicitly; their derivation from AWB, shifts, CWB or presets was not executed.',
                'An unchanged packet after source-only edits describes this isolated packer, not camera behavior.',
                'No GUI ranges, gain channel order/scaling, pixel effect or profile persistence proven.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,gain_vectors=4,source_only_negative_control=True)))


if __name__=='__main__':main()
