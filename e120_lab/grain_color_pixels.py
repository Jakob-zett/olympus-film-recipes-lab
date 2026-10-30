"""Cross-check E120 color-grain coefficients with original desktop ICM arithmetic.

SPDX-License-Identifier: MIT
Explicit 8-to-16-bit parameter bridge, not a physical E120 ISP emulator.
"""
import argparse
import ctypes as C
from itertools import product
import json
import os
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE
from e120_lab.control_surface import ICM_OFFSET
from e120_lab.grain_color import candidate
from e120_lab.grain_isolated import configure
from e120_lab.workspace_color_probe import LIB_SHA

GUARD=64


def unpack_gains(block,offset):
    return struct.unpack_from('<3h',block,offset)


def bridge(block):
    """Map the reviewed ICM word layout to named desktop tagICM_PARAM fields.

    Pixel offsets/limits use an explicit normalized 8-bit -> 16-bit fixture.
    Its scaling is not presented as independently measured silicon behavior.
    """
    require(len(block)==164,'Expected original ICM block extent')
    word=lambda at:struct.unpack_from('<I',block,at)[0]
    require(word(4)==0x0EEE2001 and word(64)==word(108)==0x002A0000,
            'Unreviewed mixer operation or gain selectors')
    result=bytearray(256)
    result[0x30:0x33]=bytes((14,14,14))
    for source,base in ((0,0),(1,0x3C)):
        source_at=56 if source==0 else 100
        mins_at=80 if source==0 else 124
        maxs_at=88 if source==0 else 132
        offsets=unpack_gains(block,source_at)
        minimum=unpack_gains(block,mins_at)
        maximum=unpack_gains(block,maxs_at)
        require(offsets==minimum==(0,-128,-128) and maximum==(255,127,127),
                'Unreviewed source offsets/limits')
        struct.pack_into('<3i',result,base+0x47,*[v*256 for v in offsets])
        result[base+0x59:base+0x5C]=bytes((2,2,2))
        struct.pack_into('<3h',result,base+0x5C,*unpack_gains(block,68 if source==0 else 112))
        struct.pack_into('<3i',result,base+0x65,*[v*256 for v in minimum])
        struct.pack_into('<3i',result,base+0x71,*[v*256+255 for v in maximum])
    offsets=unpack_gains(block,140)
    require(offsets==(0,128,128),'Unexpected final mixer offsets')
    struct.pack_into('<3i',result,0xB9,*[v*256 for v in offsets])
    return bytes(result)


class ICM:
    def __init__(self,library,parameters):
        require(platform.system()=='Darwin' and platform.machine()=='arm64','Native macOS ARM64 required')
        require(sha(library.read_bytes())==LIB_SHA,'Unreviewed desktop library')
        self.lib=C.CDLL(str(library.resolve()))
        base=C.cast(self.lib.OlyPomegranateInitialize,C.c_void_p).value-0x2DE0
        self.selected=C.CFUNCTYPE(None,C.c_void_p,*([C.POINTER(C.c_int)]*6),
                                 *([C.POINTER(C.c_uint16)]*3),C.c_ubyte)(base+0x10F034)
        self.multiply=C.CFUNCTYPE(None,C.c_void_p,*([C.POINTER(C.c_int)]*6),
                                 C.POINTER(C.c_uint16),*([C.POINTER(C.c_int)]*6))(base+0x10F1C8)
        self.mix=C.CFUNCTYPE(None,C.c_void_p,*([C.POINTER(C.c_uint16)]*3),
                            *([C.POINTER(C.c_int)]*6))(base+0x10F564)
        self.obj=C.create_string_buffer(bytes([0xA5])*(64+2*GUARD))
        self.prm=C.create_string_buffer(bytes([0x5A])*(256+2*GUARD))
        self.op=C.addressof(self.obj)+GUARD;self.pp=C.addressof(self.prm)+GUARD
        C.memset(self.op,0,64);C.memmove(self.pp,parameters,256)
        struct.pack_into('<Q',self.obj,GUARD+8,self.pp)
        self.obj_before=self.obj.raw;self.prm_before=self.prm.raw
        self.calls=0

    def pixel(self,source,noise):
        require(all(type(v) is int and 0<=v<=65535 for v in (*source,noise)),'Invalid unsigned pixel')
        incoming=[C.c_uint16(v) for v in source]
        texture=[C.c_uint16(v) for v in (noise,32768,32768)]
        a=[C.c_int() for _ in range(3)];b=[C.c_int() for _ in range(3)];random=[C.c_int() for _ in range(3)]
        self.selected(self.op,*[C.byref(v) for v in a+random+incoming],0)
        self.selected(self.op,*[C.byref(v) for v in b+random+texture],1)
        gains=[C.c_int() for _ in range(6)];coefficient=C.c_uint16(0)
        self.multiply(self.op,*[C.byref(v) for v in gains+[coefficient]+a+b])
        out=[C.c_uint16() for _ in range(3)]
        self.mix(self.op,*[C.byref(v) for v in out+gains]);self.calls+=4
        require(tuple(v.value for v in incoming)==source and
                tuple(v.value for v in texture)==(noise,32768,32768),'Native function changed source pixels')
        require(self.obj.raw==self.obj_before and self.prm.raw==self.prm_before,
                'Native code changed parameter objects or guard bytes')
        return tuple(v.value for v in out)


def run(stock,library):
    _,blocks=select_e120(stock);image=blocks[0].payload
    modified,hook=candidate(image)
    original=configure(image,0x01010068,0x100,0)[2][ICM_OFFSET:ICM_OFFSET+164]
    changed=configure(modified,0x01010068,0x100,0,hook=hook)[2][ICM_OFFSET:ICM_OFFSET+164]
    a=ICM(library,bridge(original));b=ICM(library,bridge(changed))
    require(unpack_gains(original,68)==(1024,0,0) and unpack_gains(changed,68)==(1024,1024,1024),
            'Unexpected first-source gains')
    require(unpack_gains(original,112)==unpack_gains(changed,112)==(1024,0,0),
            'Noise source gained chroma')
    count=0;examples=[]
    for y,cb,cr,noise in product((0,16384,32768,60000,65535),
                                 (0,10000,32768,50000,65535),(0,10000,32768,50000,65535),(0,1028,7967,16191)):
        source=(y,cb,cr)
        before=a.pixel(source,noise);after=b.pixel(source,noise)
        expected_y=min(y+noise,65535)
        require(before==(expected_y,32768,32768),'Stock arithmetic differs from the monochrome control')
        require(after==(expected_y,cb,cr),'Color arithmetic failed exact chroma retention')
        count+=1
        if y==32768 and cb==10000 and cr==50000:examples.append(dict(source=source,noise=noise,stock=before,color_candidate=after))
    # Counterexamples: preserve only one chroma gain; it must not pass as color.
    negatives=[]
    for retained in (1,2):
        incomplete=bytearray(changed)
        struct.pack_into('<h',incomplete,68+2*(3-retained),0)
        probe=ICM(library,bridge(incomplete));value=probe.pixel((20000,48000,7000),2000)
        require(value!=(22000,48000,7000),'Incomplete correction unexpectedly preserves both chroma channels')
        negatives.append(dict(retained_chroma_component=retained,result=value))
    return dict(passed=True,samples=count,native_desktop_calls=a.calls+b.calls+8,
                stock_sha256=sha(stock),desktop_library_sha256=LIB_SHA,
                native_mixer_blocks=dict(stock_sha256=sha(original),candidate_sha256=sha(changed)),
                source0_gains=dict(stock=unpack_gains(original,68),candidate=unpack_gains(changed,68)),
                source1_gains=unpack_gains(changed,112),examples=examples,incomplete_controls=negatives,
                exact_chroma_retention_in_desktop_arithmetic=True,luminance_response_equal_to_stock=True,
                camera_accessed=False,firmware_exported=False,camera_pixel_equivalence_proved=False,
                limits=['The emulator produces real E120 coefficient bytes, but translation to tagICM_PARAM uses an explicit normalized 8-to-16-bit model.',
                        'Native desktop source selection, gain multiplication and mixing execute; source preparation, random generation, final tone curve and full capture do not.',
                        'Texture sample amplitudes include 8-bit asset values multiplied by 257, as observed in desktop resource preparation, not measured E120 ISP precision.',
                        'This is a cross-check of the mixer mechanism, not proof of a working physical camera color-grain mode or calibrated grain strength.',
                        'Only unity source-color gains were added; independent grain strength/size and neutral-tone overlay remain open.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/grain_color.py',ROOT/'e120_lab/grain_isolated.py',
                     ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/native_probe.py',
                     ROOT/'e120_lab/workspace_color_probe.py',ROOT/'e120_lab/lab.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--frameworks',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True);parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    if not args.worker:
        env=dict(os.environ,DYLD_FRAMEWORK_PATH=str(args.frameworks.resolve()))
        result=subprocess.run([sys.executable,'-m','e120_lab.grain_color_pixels',*sys.argv[1:],'--worker'],cwd=ROOT,env=env,timeout=120)
        require(result.returncode==0,'Isolated native pixel worker failed');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report=run(args.stock.read_bytes(),args.frameworks/'OlyPomegranate_arm.framework/Versions/A/OlyPomegranate_arm')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,samples=report['samples'],exact_desktop_chroma_retention=True,camera_pixel_equivalence=False)))


if __name__=='__main__':main()
