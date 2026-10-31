"""Scalar arithmetic cross-check of native per-preset grain gain blocks. MIT.

Runs pinned Olympus desktop mixer routines, not OM Workspace UI or photo edits.
This is not physical E120 ISP/JPEG equivalence or visual grain calibration.
"""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
from e120_lab.lab import ROOT,require,sha
from e120_lab.preset_grain_bind import CODE_SHA
from e120_lab.grain_color_pixels import bridge,ICM
from e120_lab.workspace_color_probe import LIB_SHA


def run(report_path,library):
    report=json.loads(report_path.read_text())
    require(report['passed'] and report['build']['grain_code_sha256']==CODE_SHA,'Unqualified native grain report')
    samples=[];count=0
    for raw,encoded in report['mixer_blocks'].items():
        gain=int(raw);block=bytes.fromhex(encoded)
        require(0<=gain<=1024 and struct.unpack_from('<3h',block,68)==(1024,1024,1024) and
                struct.unpack_from('<3h',block,112)==(gain,0,0),'Unexpected native source gains')
        mixer=ICM(library,bridge(block))
        for y,(cb,cr),noise in product((0,10000,32768,65000),((10000,50000),(45000,12000)),(0,1,257,7967,16191)):
            source=(y,cb,cr);actual=mixer.pixel(source,noise)
            expected=(min(65535,y+(noise*gain)//1024),cb,cr)
            require(actual==expected,f'Native scalar gain arithmetic differs at {gain}: {actual} != {expected}')
            count+=1
            if y==10000 and cb==10000 and noise==7967:
                samples.append(dict(raw_gain=gain,source=list(source),texture=noise,result=list(actual)))
    return dict(passed=True,scalar_cases=count,native_desktop_calls=count*4,examples=samples,
        native_report_sha256=sha(report_path.read_bytes()),desktop_library_sha256=LIB_SHA,
        camera_accessed=False,camera_pixel_equivalence=False,photographs_edited=False,
        scope='Original desktop ICM arithmetic under the explicit normalized 8-to-16-bit bridge. No texture scaling, full image, final tone or physical grain-strength calibration.',
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/preset_grain_bind.py',ROOT/'e120_lab/grain_color_pixels.py',
             ROOT/'e120_lab/workspace_color_probe.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-report',type=Path,required=True)
    parser.add_argument('--frameworks',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    if not args.worker:
        env=dict(os.environ,DYLD_FRAMEWORK_PATH=str(args.frameworks.resolve()))
        result=subprocess.run([sys.executable,'-m','e120_lab.preset_grain_pixels',*sys.argv[1:],'--worker'],cwd=ROOT,env=env,timeout=120)
        require(result.returncode==0,'Scalar native mixer worker failed');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    r=run(args.native_report,args.frameworks/'OlyPomegranate_arm.framework/Versions/A/OlyPomegranate_arm')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(passed=True,scalar_cases=r['scalar_cases'],camera_pixel_equivalence=False)))


if __name__=='__main__':main()
