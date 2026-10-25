"""Host-memory test of a hidden E120 sharpening gain table; never exports firmware.

SPDX-License-Identifier: MIT
Zero gain in this YC control is not claimed to disable every camera edge stage.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import BASE, memory, differences, ENGINE
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data

GAIN_TABLE = 0x605ED404
EXPECTED = (64,96,128,160,208,256,256,256,256,256,256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    _,blocks = select_e120(args.stock.read_bytes())
    original = blocks[0].payload
    offset = GAIN_TABLE-BASE
    require(struct.unpack_from('<11H',original,offset)==EXPECTED,'Gain-table identity differs')
    changed = bytearray(original)
    changed[offset:offset+22] = bytes(22)
    changed = bytes(changed)
    require(all(offset <= i < offset+22 for i in differences(original,changed)),'Edit escaped gain table')
    runtime,_ = startup_data(original)
    helpers,_ = p.load_helpers(original)
    cases = []
    for mode,value in product(range(1,6),(-2,0,2)):
        job = bytearray(p.job_fixture(mode,0,0x100))
        struct.pack_into('<b',job,36+5670,value)
        struct.pack_into('<H',job,36+268,1280)
        request,owner = p.pack(original,helpers,job)
        a = p.configure(original,request,0xFFFFFFFF,owner,initialized_runtime=runtime)
        b = p.configure(changed,request,0xFFFFFFFF,owner,initialized_runtime=runtime)
        p.returned(a);p.returned(b)
        left,right = memory(a,'configuration'),memory(b,'configuration')
        field = 0x20C+14
        require(left[field] != 0 and right[field] == 0,'Zero gain did not reach selected control')
        require(differences(left,right)==[field],'Coring, limits or other configuration changed')
        require(a['registers']==b['registers'] and memory(a,'context')==memory(b,'context'),'Control state changed')
        cases.append({'mode':mode,'sharpness':value,'stock_gain_byte':left[field],
                      'counterfactual_gain_byte':right[field],'changed_configuration_offsets':[field]})
    report = {'passed':True,'main_sha256':sha(original),'gain_table':hex(GAIN_TABLE),
              'stock_gain_values':list(EXPECTED),'counterfactual':'All 11 gains zero in host memory only',
              'cases':cases,'code_bytes_changed':0,'firmware_exported':False,'recipes_created':False,'camera_accessed':False,
              'limits':'One shared YC-gain table in selected native paths. Not per-profile isolation, not a new stored control, not proof that every sharpening stage or demosaicing enhancement is off.',
              'source_sha256':{str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                              (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/initialization_probe.py',ENGINE)}}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'cases':len(cases),'firmware_exported':False}))


if __name__=='__main__':
    main()
