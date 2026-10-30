"""Verify full 16-bit OM Workspace renders against an unchanged RAW control.

SPDX-License-Identifier: MIT
Reads explicit exports, never edits original photos or camera data.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from e120_lab.lab import ROOT, require, sha
from e120_lab.orf_reference import E120Reference, witness


def pixels(path):
    data=path.read_bytes()
    require(data[:4] in (b'II*\0',b'MM\0*'),'Expected classic TIFF')
    with Image.open(path) as im:
        t=im.tag_v2
        require(t[259]==1 and t[258]==(16,16,16) and t[284]==1 and t[262]==2 and t[277]==3,
                'Expected uncompressed contiguous 16-bit RGB TIFF')
        require(t.get(339,(1,1,1)) in (1,(1,),(1,1,1)),'Expected unsigned samples')
        offsets,sizes=t[273],t[279]
        require(len(offsets)==len(sizes) and all(n>0 and 0<=a<a+n<=len(data) for a,n in zip(offsets,sizes)),
                'Invalid strip extents')
        raw=b''.join(data[a:a+n] for a,n in zip(offsets,sizes))
        require(len(raw)==im.width*im.height*6,'Unexpected TIFF pixel extent')
        array=np.frombuffer(raw,dtype='<u2' if data[:2]==b'II' else '>u2').reshape(im.height,im.width,3)
        profile=t.get(34675,b'')
        metadata=dict(file_sha256=sha(data),pixel_sha256=sha(raw),width=im.width,height=im.height,
                      bits_per_channel=16,software=t.get(305,''),icc_sha256=sha(bytes(profile)))
    return array,metadata


def compare(source,control_raw,baseline_path,control_path,witness_dir,preview_path):
    layout=E120Reference(source.read_bytes())
    require(control_raw.read_bytes()==layout.data,'Control RAW differs from original')
    baseline,bmeta=pixels(baseline_path);control,cmeta=pixels(control_path)
    require(baseline.shape==control.shape and np.array_equal(baseline,control),
            'Unchanged export is not pixel-identical: isolate baseline variation first')
    require(bmeta['icc_sha256']==cmeta['icc_sha256'],'Color profiles differ')
    rows=[];previews=[]
    base_signed=baseline.astype(np.int32)
    for name,delta in (('record1-minus',-256),('record1-plus',256)):
        expected,audit=witness(layout,delta)
        require((witness_dir/(name+'.ORF')).read_bytes()==expected,'Witness input differs from audited metadata edit')
        actual,meta=pixels(witness_dir/(name+'.tif'))
        require(actual.shape==baseline.shape and meta['icc_sha256']==bmeta['icc_sha256'],
                'Output geometry/color profile differs')
        diff=actual.astype(np.int32)-base_signed
        mask=np.any(diff!=0,axis=2)
        require(np.any(mask),'No parameter-consumption witness in output')
        rows.append(dict(case=name,raw_delta=delta,metadata_edit=audit,export=meta,
                         changed_pixels=int(mask.sum()),total_pixels=int(mask.size),
                         changed_pixel_fraction=float(mask.mean()),
                         maximum_absolute_channel_delta=int(np.abs(diff).max()),
                         mean_absolute_channel_delta=float(np.abs(diff).mean())))
        im=Image.fromarray((actual>>8).astype(np.uint8));im.thumbnail((600,450))
        previews.append((name,im))
    original=Image.fromarray((baseline>>8).astype(np.uint8));original.thumbnail((600,450))
    chart=Image.new('RGB',(1800,500),'#f3f1ec');draw=ImageDraw.Draw(chart)
    images=[('Originalentwicklung',original),('Ein Farbparameter: -256 (Rohwert)',previews[0][1]),
            ('Ein Farbparameter: +256 (Rohwert)',previews[1][1])]
    draw.text((12,8),'E120-RAW durch OM Workspace - technischer Kontrollversuch, kein Filmrezept',fill='black')
    for i,(label,im) in enumerate(images):
        draw.text((i*600+12,30),label,fill='black');chart.paste(im,(i*600,50))
    require(not preview_path.exists(),'Preview already exists')
    preview_path.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(baseline_path) as original_file:
        profile=original_file.info.get('icc_profile',b'')
    chart.save(preview_path,icc_profile=profile)
    return dict(passed=True,source_sha256=sha(layout.data),recorded_firmware=layout.software,
                source_model=layout.model.decode(),baseline=bmeta,control=cmeta,
                unchanged_control_pixel_identical=True,cases=rows,
                preview=dict(path=str(preview_path.resolve()),sha256=sha(preview_path.read_bytes())),
                camera_accessed=False,firmware_exported=False,calibrated_recipe=False,
                limits=['Tests one raw coefficient in two output-space slots of this E120 CMIO-P layout.',
                        'Both slots change together; this does not identify which output color-space slot was consumed.',
                        'A complete desktop render responds; exact internal module/call path and physical camera equivalence remain untraced.',
                        'Changed-pixel fraction is sensitivity evidence, not perceived strength or Fuji-look similarity.',
                        'Counterfactual values are not camera-safe bounds or presets. Images and RAW copies stay private/ignored.'],
                source_code_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/orf_reference.py',ROOT/'tools/penf_orf_controls.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source','control-raw','baseline','control','witness-dir','preview','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=compare(args.source,args.control_raw,args.baseline,args.control,args.witness_dir,args.preview)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,control_pixel_identical=True,
                         changed_pixels=[r['changed_pixels'] for r in report['cases']])))


if __name__=='__main__':main()
