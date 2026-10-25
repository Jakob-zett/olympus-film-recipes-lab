"""Bind E120 diagnostic field names to native request packing. SPDX-License-Identifier: MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import BASE, ENGINE
from e120_lab import pipeline_probe as pipeline

# Diagnostic excerpts contain an original field load and matching name string.
# Packer excerpts independently copy that parameter offset into the request.
FIELDS = [
    ('chSharp',5670,1058,0x604F5337,0x604870DB),
    ('chContrast',5671,1059,0x604F534A,0x604870E3),
    ('chTone',5672,1060,0x604F535D,0x604870EB),
    ('chSaturation',5673,1061,0x604F5370,0x604870F3),
    ('chNf',5674,1062,0x604F5383,0x604870FB),
    ('ucRGBColorSpace',5675,1063,0x604F5396,0x60487103),
    ('ucMonoFilter',5676,1065,0x604F53A9,0x60487110),
    ('ucMonoColor',5677,1066,0x604F53BC,0x60487118),
]


def run(stock):
    _,blocks = select_e120(stock)
    image = blocks[0].payload
    rows = []
    for name,source,target,diagnostic,packer in FIELDS:
        code = image[diagnostic-BASE:diagnostic-BASE+19]
        require(code[:4]==bytes.fromhex('5c04fa40') and code[6:8]==bytes.fromhex('fcdc'), 'Unexpected diagnostic instruction shape')
        require(struct.unpack_from('<H',code,4)[0]==source,'Diagnostic source offset differs')
        string = struct.unpack_from('<I',code,8)[0]
        require(BASE<=string<BASE+len(image),'Diagnostic label outside main')
        label = image[string-BASE:string-BASE+80].split(b'\0',1)[0].decode('ascii').strip()
        require(label==name,'Diagnostic label differs')
        copy = image[packer-BASE:packer-BASE+8]
        require(copy[:2]==bytes.fromhex('fa43') and copy[4:6]==bytes.fromhex('fa52'),'Unexpected packer instruction shape')
        require(struct.unpack_from('<H',copy,2)[0]==source and struct.unpack_from('<H',copy,6)[0]==target,'Packer offsets differ')
        rows.append({'native_name':name,'parameter_offset':source,'job_offset':36+source,
                     'request_offset':target,'diagnostic_entry':hex(diagnostic),'packer_entry':hex(packer),
                     'field_bytes':1,'ui_value_names_and_full_ranges_qualified':False})
    helpers,_ = pipeline.load_helpers(image)
    job = bytearray(pipeline.job_fixture(5,0,0x200))
    markers = (0xFE,2,1,0xFF,0xFF,1,2,3)
    for row,value in zip(rows,markers):
        job[row['job_offset']] = value
    request,_ = pipeline.pack(image,helpers,bytes(job))
    for row,value in zip(rows,markers):
        require(request[row['request_offset']]==value,'Native parameter transport differs')
        row['transport_witness_raw_byte']=value
    return {'passed':True,'main_sha256':sha(image),'fields':rows,
            'rgb_color_space_finding':'Previously called variant_1063 in isolated tests; native diagnostics name it ucRGBColorSpace',
            'scope':'Native diagnostic names, instruction offsets and packet transport. Marker bytes are not recipes; noise/filter/tint pixel effects, GUI enum meanings and persistence remain separate work.',
            'camera_accessed':False,'recipes_created':False,'firmware_exported':False,
            'source_sha256':{str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ENGINE)}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    report=run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'named_fields':len(report['fields'])}))


if __name__=='__main__':
    main()
