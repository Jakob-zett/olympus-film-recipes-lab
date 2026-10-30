"""Inspect E120 ORFs and make bounded, metadata-only desktop witness copies.

SPDX-License-Identifier: MIT
Uses upstream bounded TIFF reads, never its PEN-F patcher or camera functions.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, sha, select_e120, exact_matches
from e120_lab.native_probe import MAIN_SHA, BASE
from penf_orf_controls import ORF

T_SHA='62db1127c17b51f309977f332f9efd4644c496880192a90c3cdb5fd81a2e902f'


class E120Reference(ORF):
    def __init__(self,data):
        self.data=data
        require(data[:4] in (b'IIRO',b'IIRS'),'Expected little-endian ORF')
        self.ifd0=self.ifd(self.u32(4),0)
        self.model=self.value(self.ifd0[0x110]).rstrip(b'\0 ')
        require(self.model==b'E-M10MarkII','Expected E-M10 Mark II, not a PEN-F')
        self.software=self.value(self.ifd0[0x131]).rstrip(b'\0 ').decode('ascii')
        self.exif=self.ifd(self.ints(self.ifd0[0x8769])[0],0)
        maker=self.exif[0x927C];self.maker_base=maker['offset']
        require(self.value(maker)[:12]==b'OLYMPUS\0II\x03\0','Unsupported MakerNote')
        self.maker=self.ifd(self.maker_base+12,self.maker_base)
        self.camera=self.ifd(self.maker_base+self.ints(self.maker[0x2020])[0],self.maker_base)
        self.ip=self.ifd(self.maker_base+self.ints(self.maker[0x2040])[0],self.maker_base)
        self.parameters=self.value(self.ip[0x635]);self.tables=self.value(self.ip[0x636])
        require(len(self.parameters)==5764 and self.parameters[:8]==b'CMIO\x01\0\x11\xdc',
                'Unreviewed E120 parameter block')
        require(len(self.tables)==103552 and sha(self.tables)==T_SHA,'Unreviewed E120 tuning block')
        starts,lengths=self.ints(self.ifd0[0x111]),self.ints(self.ifd0[0x117])
        require(len(starts)==len(lengths) and bool(starts),'Invalid RAW strip layout')
        self.strips=list(zip(starts,lengths))
        for start,length in self.strips:
            require(length>0,'Empty RAW strip');self.read(start,length)
            for tag in (0x635,0x636):
                at=self.ip[tag]['offset'];size=self.ip[tag]['bytes']
                require(not (at<start+length and at+size>start),'CMIO overlaps RAW pixels')

    def summary(self):
        return dict(model=self.model.decode(),recorded_software=self.software,
                    recorded_version_is_not_current_camera_confirmation=True,
                    iso=self.ints(self.exif[0x8827]),picture_mode=self.ints(self.camera[0x520]),
                    source_sha256=sha(self.data),source_bytes=len(self.data),
                    parameter_sha256=sha(self.parameters),table_sha256=sha(self.tables),
                    parameter_bytes=len(self.parameters),table_bytes=len(self.tables),
                    strips=[dict(offset=a,bytes=n,sha256=sha(self.data[a:a+n])) for a,n in self.strips])


def witness(layout,delta):
    """A single raw coefficient in both output-space slots; not a film recipe.

    Offsets are explicitly tested as a desktop-consumption hypothesis. The
    surrounding E120 block/hash guards replace assumptions about PEN-F tables.
    """
    require(type(delta) is int and delta in (-256,256),'Only reviewed witness deltas')
    out=bytearray(layout.data);allowed=set();edits=[]
    for slot in (0x398,0x3E0):
        field=slot+6+2  # record 1, second component of its H/S/L-shaped triplet
        before=struct.unpack_from('<h',layout.parameters,field)[0]
        require(before==-16,'This witness requires the observed original record-1 coefficient -16')
        at=layout.ip[0x635]['offset']+field
        struct.pack_into('<h',out,at,before+delta)
        allowed.update((at,at+1))
        edits.append(dict(parameter_offset=hex(field),before=before,after=before+delta))
    changed=[i for i,(a,b) in enumerate(zip(layout.data,out)) if a!=b]
    require(bool(changed) and set(changed)<=allowed and len(out)==len(layout.data),'Unexpected edit footprint')
    checked=E120Reference(bytes(out))
    require(checked.strips==layout.strips and checked.tables==layout.tables and
            all(layout.data[a:a+n]==out[a:a+n] for a,n in layout.strips),'RAW/table data changed')
    return bytes(out),dict(raw_delta=delta,edits=edits,changed_offsets=changed,
                          raw_strips_byte_identical=True,table_byte_identical=True,
                          all_other_file_bytes_identical=True,output_sha256=sha(out))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--witness-dir',type=Path)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    source=args.input.read_bytes();layout=E120Reference(source)
    _,blocks=select_e120(args.stock.read_bytes());main_image=blocks[0].payload
    require(sha(main_image)==MAIN_SHA,'Requires exact official E120 1.4')
    matches=exact_matches(main_image,layout.tables)
    require(matches==[0x601ADE40-BASE],'Tuning block does not match the reviewed firmware location')
    report=layout.summary();report.update(table_firmware_14_match=dict(address='0x601ade40',bytes=103552),
        photo_content_committed=False,camera_accessed=False,firmware_exported=False,witnesses=[],
        limits=['Matching tuning bytes do not prove all firmware versions or entire pipelines identical.',
                'A new TIFF export proves RAW development, not yet the internal module/branch selection.',
                'Witnesses test two E120 CMIO parameter offsets; they are not calibrated recipe values.'])
    if args.witness_dir:
        require(not args.witness_dir.exists(),'Choose a new witness directory')
        args.witness_dir.mkdir(parents=True)
        for label,delta in (('record1-minus',-256),('record1-plus',256)):
            data,row=witness(layout,delta);path=args.witness_dir/(label+'.ORF')
            with path.open('xb') as out:out.write(data)
            row['file']=path.name;report['witnesses'].append(row)
    require(args.input.read_bytes()==source,'Original input changed')
    report['source_unchanged']=True
    report['source_code_sha256']={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
        (Path(__file__),ROOT/'tools/penf_orf_controls.py',ROOT/'e120_lab/lab.py')}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(model=report['model'],iso=report['iso'],
                         firmware_table_match=True,witnesses=len(report['witnesses']),source_unchanged=True)))


if __name__=='__main__':main()
