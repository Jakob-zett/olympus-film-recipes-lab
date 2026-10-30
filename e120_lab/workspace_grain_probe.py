"""Run the original desktop GrainyFilmDC9 filter on bounded synthetic image data.

SPDX-License-Identifier: MIT
Not an E120 firmware renderer; no camera, installer, updater or full RAW pipeline.
"""
import argparse
import ctypes as C
import json
import os
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.grain_source import package_read, ASSET_SHA

LIB_SHA='7c3076736e1c61ff6abb3ad5dcbad55e65966dfbc069461786c780fe35a1cb1e'
PNG_SHA='9919777a2e1ec910567ddd462405c2a30c56b2f131ab0733be3121547d318316'
OFFSETS={'anchor':0x33D8,'constructor':0x1E3B0,'scale':0x20068,'noise':0x1DAC4,
         'gamma':0x1FEBC,'render':0x1F73C}
GUARD=64


def guarded(size,fill):
    buf=C.create_string_buffer(bytes([fill])*(size+2*GUARD))
    return buf,C.addressof(buf)+GUARD


def canary(buf,size,fill):
    require(buf.raw[:GUARD]==bytes([fill])*GUARD and
            buf.raw[GUARD+size:GUARD*2+size]==bytes([fill])*GUARD,'Native buffer boundary crossed')


def run(stock,frameworks,outdir):
    require(platform.system()=='Darwin' and platform.machine()=='arm64','Native macOS ARM64 required')
    root=frameworks/'OlyMuse_arm.framework'
    library=root/'Versions/A/OlyMuse_arm'
    png=root/'Versions/A/Resources/Noise.PNG'
    require(sha(library.read_bytes())==LIB_SHA and sha(png.read_bytes())==PNG_SHA,
            'Unreviewed library/resource version')
    _,blocks=select_e120(stock)
    asset=package_read(blocks,0x43160800,1536*1536)
    require(sha(asset)==ASSET_SHA,'Original E120 grain asset differs')
    with Image.open(png) as im:
        source=np.array(im)
    require(source.shape==(1536,1536,3) and
            all(source[:,:,i].tobytes()==asset for i in range(3)),
            'Desktop PNG channels do not exactly match the E120 resource')
    # Register only the extracted framework so its native resource lookup can
    # locate Noise.PNG. No installation or application launch is performed.
    cf=C.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    cf.CFURLCreateFromFileSystemRepresentation.argtypes=[C.c_void_p,C.c_char_p,C.c_long,C.c_bool]
    cf.CFURLCreateFromFileSystemRepresentation.restype=C.c_void_p
    cf.CFBundleCreate.argtypes=[C.c_void_p,C.c_void_p];cf.CFBundleCreate.restype=C.c_void_p
    raw=str(root.resolve()).encode()
    url=cf.CFURLCreateFromFileSystemRepresentation(None,raw,len(raw),True)
    bundle=cf.CFBundleCreate(None,url)
    require(bool(bundle),'Framework resource registration failed')
    lib=C.CDLL(str(library.resolve()))
    base=C.cast(lib.OlyGetRawArtFilter,C.c_void_p).value-OFFSETS['anchor']
    ctor=C.CFUNCTYPE(None,C.c_void_p)(base+OFFSETS['constructor'])
    setscale=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_double)(base+OFFSETS['scale'])
    noise_fn=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.POINTER(C.c_uint32),
                        C.POINTER(C.c_uint32),C.c_double)(base+OFFSETS['noise'])
    gamma_fn=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_int)(base+OFFSETS['gamma'])
    render=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p)(base+OFFSETS['render'])
    obj,objptr=guarded(0x80,0xA5);C.memset(objptr,0,0x80);ctor(objptr)
    width,height=256,64
    incoming=np.empty((height,width,3),dtype=np.uint16)
    incoming[:,:,0]=np.linspace(0,65535,width,dtype=np.uint16)[None,:]
    # Deliberately colored chroma witnesses: native monochrome behavior is tested.
    incoming[:,:,1]=10000;incoming[:,:,2]=50000
    src,srcptr=guarded(incoming.nbytes,0x6B);C.memmove(srcptr,incoming.tobytes(),incoming.nbytes)
    info,ip=guarded(0x80,0x3C)
    rows=[];previews=[]
    for scale in (0.5,1.0,2.0):
        require(setscale(objptr,scale)==0,'Native scale setter failed')
        vec=C.create_string_buffer(24);w=C.c_uint32();h=C.c_uint32()
        require(noise_fn(objptr,vec,C.byref(w),C.byref(h),1.0)==0,'Native noise preparation failed')
        require((w.value,h.value)==(int(1536*scale),int(1536*scale)),
                'Unexpected native noise geometry')
        begin,end,capacity=struct.unpack('<3Q',vec.raw[:24])
        require(0<begin<=end<=capacity and (end-begin)==(w.value*h.value*2+20)*2,
                'Unexpected native vector extent')
        noise=np.frombuffer(C.string_at(begin,end-begin),dtype='<u2').copy()
        require(not np.any(noise[1:w.value*h.value*2:2]),'Noise padding lane changed')
        noise=noise[:w.value*h.value*2:2].reshape(h.value,w.value)
        if scale==1.0:
            require(noise.tobytes()==(source[:,:,0].astype(np.uint16)*257).tobytes(),
                    'Native 16-bit texture is not the exact original resource scaled by 257')
        gamma_vec=C.create_string_buffer(24)
        require(gamma_fn(objptr,gamma_vec,0)==0,'Native default gamma preparation failed')
        gb,ge,gc=struct.unpack('<3Q',gamma_vec.raw[:24])
        require(0<gb<=ge<=gc and ge-gb==65536*4,'Unexpected gamma vector')
        gamma=np.frombuffer(C.string_at(gb,ge-gb),dtype='<i4').copy()
        require(gamma.min()>=0 and gamma.max()<=65535,'Gamma output outside 16-bit range')
        dst,dp=guarded(incoming.nbytes,0xD7)
        C.memset(ip,0,0x80)
        struct.pack_into('<QQ',info,GUARD,dp,srcptr)
        struct.pack_into('<2I',info,GUARD+0x10,width,height)
        struct.pack_into('<I',info,GUARD+0x20,width*6)
        struct.pack_into('<2I',info,GUARD+0x28,3,4)
        struct.pack_into('<d',info,GUARD+0x30,1.0)
        descriptor_before=C.string_at(ip,0x80)
        require(render(objptr,ip,None,None)==0,'Native grain renderer failed')
        actual=np.frombuffer(C.string_at(dp,incoming.nbytes),dtype='<u2').reshape(height,width,3).copy()
        expected=gamma[np.minimum(incoming[:,:,0].astype(np.uint32)+noise[:height,:width],65535)]
        require(np.array_equal(actual[:,:,0],expected),'Native pixels differ from the independent mix/lookup check')
        require(np.all(actual[:,:,1:]==32768),'Expected native forced monochrome was not observed')
        require(C.string_at(srcptr,incoming.nbytes)==incoming.tobytes() and
                C.string_at(ip,0x80)==descriptor_before,'Source pixels or descriptor changed')
        for b,n,f in ((src,incoming.nbytes,0x6B),(dst,incoming.nbytes,0xD7),(info,0x80,0x3C),(obj,0x80,0xA5)):
            canary(b,n,f)
        # Repeat independently; the original resource must give deterministic results.
        C.memset(dp,0,incoming.nbytes)
        require(render(objptr,ip,None,None)==0 and
                C.string_at(dp,incoming.nbytes)==actual.tobytes(),'Repeated render differs')
        canary(dst,incoming.nbytes,0xD7)
        previews.append((scale,Image.fromarray((actual[:,:,0]>>8).astype(np.uint8))))
        rows.append(dict(noise_scale=scale,noise_dimensions=[w.value,h.value],
                         native_output_sha256=sha(actual.tobytes()),gamma_sha256=sha(gamma.tobytes()),
                         exact_formula_match=True,repeat_identical=True,source_and_guards_unchanged=True,
                         forced_neutral_chroma=True,pixels=width*height))
    # Diagnostic swatches from native outputs, not a made-up film simulation.
    chart=Image.new('RGB',(800,420),'#f4f1e9');draw=ImageDraw.Draw(chart)
    draw.text((20,12),'OM Workspace: originaler Grainy-Film-Baustein',fill='black')
    draw.text((20,30),'Synthetischer Verlauf - keine E120-Kameravorschau, kein Fuji-Rezept',fill='black')
    images=[('Eingang: Helligkeitsverlauf',Image.fromarray((incoming[:,:,0]>>8).astype(np.uint8)))]
    images += [(f'Desktop-Texturskalierung {scale:g}',im) for scale,im in previews]
    for i,(label,im) in enumerate(images):
        y=58+i*88;draw.text((20,y),label,fill='black')
        chart.paste(im.resize((768,64),Image.Resampling.NEAREST).convert('RGB'),(16,y+18))
    outdir.mkdir(parents=True,exist_ok=True)
    chart_path=outdir/'workspace-grain-swatches.png';require(not chart_path.exists(),'Preview already exists')
    chart.save(chart_path)
    return dict(passed=True,library_sha256=LIB_SHA,resource_png_sha256=PNG_SHA,
                firmware_asset_sha256=ASSET_SHA,stock_sha256=sha(stock),
                resource_pixels_identical=1536*1536,rows=rows,native_entrypoints={k:hex(v) for k,v in OFFSETS.items()},
                chart=dict(path=str(chart_path.resolve()),sha256=sha(chart_path.read_bytes())),
                native_desktop_grain_pixels_executed=True,camera_pixels_validated=False,
                camera_accessed=False,firmware_exported=False,
                limits=['Original desktop GrainyFilmDC9 filter with default desktop gamma and synthetic 16-bit YCbCr input, not a complete E120 RAW/JPEG path.',
                        'Noise scale changes texture resampling; no firmware size control or mapping to E120 raw mixer values 0/512/1024 has been proved.',
                        'The native filter forces constant chroma; it cannot be called a color-preserving grain overlay.',
                        'The reference pixel equation is checked against native noise/gamma preparation, not an independently calibrated camera response.',
                        'C++ temporary vectors are confined to the short-lived worker process; no installer or camera helper is run.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/lab.py',ROOT/'e120_lab/grain_source.py',ROOT/'tools/oly_container.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--frameworks',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--preview-dir',type=Path,required=True)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    if not args.worker:
        env=dict(os.environ,DYLD_FRAMEWORK_PATH=str(args.frameworks.resolve()))
        r=subprocess.run([sys.executable,'-m','e120_lab.workspace_grain_probe',*sys.argv[1:],'--worker'],
                         cwd=ROOT,env=env,timeout=120)
        require(r.returncode==0,'Isolated grain worker failed');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report=run(args.stock.read_bytes(),args.frameworks,args.preview_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['rows']),pixels_per_case=16384,
                         camera_pixels_validated=False,preview=report['chart']['path'])))


if __name__=='__main__':main()
