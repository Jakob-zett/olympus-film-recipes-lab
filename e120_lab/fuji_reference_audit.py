"""Audit downloaded Fuji color references and published grain comparison JPEGs.

SPDX-License-Identifier: MIT
No photo recoloring, LUT-to-firmware conversion, camera access or external upload.
"""
import argparse
import json
from pathlib import Path
import zipfile

import numpy as np
from PIL import Image, ImageFilter, JpegImagePlugin

from e120_lab.lab import ROOT, require, sha

LOOKS=('PROVIA','CLASSIC-CHROME','CLASSIC-Neg.','ACROS')
PREFIX='gfx-eterna-55-3d-lut-v110'


def cube(data):
    text=data.decode('utf-8-sig');size=None;rows=[];comments=[]
    for line in text.splitlines():
        line=line.strip()
        if not line:continue
        if line.startswith('#'):comments.append(line[1:]);continue
        if line.startswith('TITLE'):continue
        if line.startswith('LUT_3D_SIZE'):
            require(size is None,'Repeated grid declaration');size=int(line.split()[1]);continue
        if line.startswith('DOMAIN_'):
            key,*values=line.split()
            require(key in ('DOMAIN_MIN','DOMAIN_MAX') and
                    list(map(float,values))==([0.0]*3 if key=='DOMAIN_MIN' else [1.0]*3),
                    'Only normalized input domains are supported')
            continue
        row=list(map(float,line.split()));require(len(row)==3,'Expected RGB triples');rows.append(row)
    require(size in (2,33,65) and len(rows)==size**3,'Invalid cube dimensions/row count')
    array=np.array(rows,dtype=np.float64).reshape(size,size,size,3)
    require(np.isfinite(array).all(),'Non-finite LUT sample')
    return array,comments


def grain(files):
    images={};metadata=[];qtables=[]
    for kind in ('no','weak','strong'):
        path=files/f'acros-{kind}.JPG'
        with Image.open(path) as im:
            require(im.size==(6000,4000) and im.mode=='RGB','Unexpected grain image shape')
            rgb=np.asarray(im)
            require(np.array_equal(rgb[:,:,0],rgb[:,:,1]) and np.array_equal(rgb[:,:,0],rgb[:,:,2]),
                    'Reference is not neutral monochrome')
            images[kind]=rgb[:,:,0].astype(np.float32)
            exif=im.getexif();q={str(k):v for k,v in im.quantization.items()};qtables.append(q)
            metadata.append(dict(kind=kind,width=6000,height=4000,file_sha256=sha(path.read_bytes()),
                                 exif_entries=len(exif),icc_bytes=len(im.info.get('icc_profile',b'')),
                                 jpeg_subsampling=JpegImagePlugin.get_sampling(im),quantization=q))
    require(qtables[0]==qtables[1]==qtables[2],'JPEG quantization tables differ')
    original=images['no']
    low=np.asarray(Image.fromarray(original.astype(np.uint8)).resize((600,400),Image.Resampling.BOX),dtype=float)
    smooth=np.asarray(Image.fromarray(original.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)),dtype=np.float32)
    h,w=original.shape;bh,bw=h//64,w//64
    def blocks(data):return data[:bh*64,:bw*64].reshape(bh,64,bw,64).transpose(0,2,1,3)
    block_mean=blocks(smooth).mean(axis=(2,3));block_std=blocks(smooth).std(axis=(2,3))
    selected=(block_std<2)&(block_mean>16)&(block_mean<240)
    rows=[]
    for kind in ('weak','strong'):
        current=images[kind]
        other=np.asarray(Image.fromarray(current.astype(np.uint8)).resize((600,400),Image.Resampling.BOX),dtype=float)
        cross=np.fft.fft2(low-low.mean())*np.conj(np.fft.fft2(other-other.mean()))
        phase=np.fft.ifft2(cross/np.maximum(abs(cross),1e-9)).real
        at=np.unravel_index(np.argmax(phase),phase.shape)
        shift=[int(v if v<=s//2 else v-s) for v,s in zip(at,phase.shape)]
        require(shift==[0,0],'Coarse image alignment failed')
        residual=current-original;tiles=blocks(residual)
        by_tone=[]
        for lower,upper in ((16,64),(64,128),(128,192),(192,240)):
            take=selected&(block_mean>=lower)&(block_mean<upper)
            values=tiles[take]
            by_tone.append(dict(display_luma_range=[lower,upper],patches=int(take.sum()),
                                rms_residual=float(np.sqrt(np.mean(values*values))) if values.size else None,
                                mean_residual=float(values.mean()) if values.size else None))
        rows.append(dict(kind=kind,coarse_alignment_shift_at_600x400=shift,
                         low_resolution_mean_absolute_difference=float(abs(other-low).mean()),
                         full_image_mean_residual=float(residual.mean()),
                         full_image_rms_residual=float(np.sqrt(np.mean(residual*residual))),
                         flat_patch_residuals=by_tone))
    require(rows[1]['full_image_rms_residual']>rows[0]['full_image_rms_residual']>0,
            'Expected ordering of observed grain residuals missing')
    return dict(files=metadata,comparisons=rows,selected_flat_patches=int(selected.sum()),
                same_jpeg_quantization=True,source_model_and_iso='X-T2 / ISO 3200 according to source article; not independently verified from EXIF',
                limitations=['JPEG residuals include compression and any processing differences; these are not isolated sensor/grain ground truth.',
                             'Zero coarse shift does not prove subpixel registration or identical RAW provenance.',
                             'No EXIF/ICC in these downloaded files; no RAF, small/large comparison or color-grain reference in this set.',
                             'ACROS grain at ISO 3200 is not a universal reference for Classic Chrome or low-ISO Fuji grain.'])


def run(directory):
    downloads=json.loads((directory/'downloads-verified.json').read_text())
    require(len(downloads)==4,'Expected official archive and three grain JPEGs')
    for row in downloads:
        require(sha((directory/row['file']).read_bytes())==row['sha256'],'Downloaded input changed')
    archive=directory/'gfx-eterna-55-3d-lut-v110.zip'
    lut_rows=[];arrays={}
    with zipfile.ZipFile(archive) as z:
        all_cubes=[name for name in z.namelist() if name.endswith('.cube') and not name.startswith('__MACOSX/')]
        for look in LOOKS:
            pair={}
            for n in (33,65):
                name=f'{PREFIX}/{n}Grid/F-Log2C/FLog2C_to_{look}_{n}grid_V.1.00.cube'
                data=z.read(name);a,comments=cube(data)
                require(a.shape==(n,n,n,3),'Unexpected declared LUT grid')
                require('Gamut:F-GamutC to ITU-R BT.709' in comments,'Unexpected source/output gamut')
                if look=='ACROS':require(np.array_equal(a[:,:,:,0],a[:,:,:,1]) and
                                         np.array_equal(a[:,:,:,0],a[:,:,:,2]),'ACROS LUT is not monochrome')
                pair[n]=a
                lut_rows.append(dict(look=look,grid=n,samples=n**3,file_in_archive=name,
                                     sha256=sha(data),headers=comments,
                                     minimum=float(a.min()),maximum=float(a.max())))
            error=float(abs(pair[65][::2,::2,::2]-pair[33]).max())
            require(error<=0.000002,'33/65 common grid samples disagree')
            lut_rows[-1]['max_difference_at_shared_33_grid_nodes']=error
            arrays[look]=pair[65]
    differences={look:dict(max_absolute_output_delta=float(abs(arrays[look]-arrays['PROVIA']).max()),
                           mean_absolute_output_delta=float(abs(arrays[look]-arrays['PROVIA']).mean()))
                 for look in LOOKS if look!='PROVIA'}
    return dict(passed=True,downloads=downloads,official_archive_cube_count=len(all_cubes),
                audited_luts=lut_rows,shared_input_difference_vs_provia=differences,
                grain=grain(directory),
                official_lut_source='https://www.fujifilm-x.com/global/support/download/lut/',
                grain_source='https://www.imaging-resource.com/news/fujifilm-film-simulations-definitive-guide/',
                camera_accessed=False,user_photos_uploaded=False,olympus_look_rendered=False,
                constraints=['Official GFX ETERNA 55 video LUTs, not a dump of an X-series still-photo ISP.',
                             'F-Log2C / F-Gamut C input required. A tone-mapped sRGB Olympus export is not equivalent input.',
                             'A pointwise 3D LUT cannot encode spatial grain, demosaicing, sharpening or noise reduction.',
                             'The grain photos and the LUTs come from different cameras/pipelines; they are separate targets, not a matched complete Fuji profile.',
                             'Downloads remain ignored reference inputs, not redistributed firmware or project-owned source code.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                               (Path(__file__),ROOT/'e120_lab/lab.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.directory);args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,luts=len(report['audited_luts']),grain_images=3,
                         flat_patches=report['grain']['selected_flat_patches'])))


if __name__=='__main__':main()
