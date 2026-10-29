"""Native E120 WB-shift preprocessing through packed resolved gain vectors.

SPDX-License-Identifier: MIT
Base gains are explicit synthetic inputs; AWB estimation and GUI enum/ranges
are not modeled. Executes the no-live-guide excerpt of the original caller.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, SP, Region, ENGINE
from e120_lab.runtime import E120State
from e120_lab.grain_source import until
from e120_lab import pipeline_probe as p


def expected(gains, rb, gm):
    """Independent arithmetic check for bounded fixtures and no ART modifiers."""
    if rb==gm==0:return gains
    low=min(gains[2:])
    first=min(65535,max(1,(gains[0]*128)//low))
    second=min(65535,max(1,(gains[1]*128)//low))
    first=((first*(100+2*rb))//100*(100-2*gm))//100
    second=((second*(100-2*rb))//100*(100-2*gm))//100
    return (min(65535,(first*low)>>7),min(65535,(second*low)>>7),*gains[2:])


def preprocess(image, gains, thumb, rb, gm):
    require(len(gains)==len(thumb)==4,'WB vectors must have four elements')
    require(all(type(v) is int and 1<=v<=4096 for v in (*gains,*thumb)),
            'Probe gain inputs must be nonzero bounded markers')
    require(all(max(v[:2])*128//min(v[2:])<=32767 for v in (gains,thumb)),
            'Normalized gain ratio outside reviewed non-wrapping arithmetic')
    require(all(type(v) is int and -7<=v<=7 for v in (rb,gm)),
            'Shift outside reviewed probe domain')
    job=bytearray(p.job_fixture(2,0,0x100))
    struct.pack_into('<4H',job,36+4942,*gains)
    struct.pack_into('<4H',job,36+4950,*thumb)
    struct.pack_into('<2b',job,36+5668,rb,gm)
    original=bytes(job)
    state=E120State(image,0x60486294,0,0,{'a3':p.JOB+36},
                    [Region('job',p.JOB,job,'rw',True)])
    state.write(SP+44,struct.pack('<I',p.JOB))
    state.write(SP+52,struct.pack('<I',p.JOB+4))
    until(state,{0x6048631D})
    require(state.regs['sp']==SP,'Caller excerpt did not restore its nested call frames')
    output=state.read(p.JOB,len(job))
    require(output[:12190]==original[:12190] and output[12206:]==original[12206:],
            'WB excerpt changed data outside the two resolved vectors')
    actual=struct.unpack_from('<4H',output,12190)
    small=struct.unpack_from('<4H',output,12198)
    require(actual==expected(gains,rb,gm) and small==expected(thumb,rb,gm),
            f'WB arithmetic mismatch: gains={gains}, shifts={(rb,gm)}, actual={actual}, expected={expected(gains,rb,gm)}, thumbnail={small}, expected_thumbnail={expected(thumb,rb,gm)}')
    return output,dict(source=list(gains),source_thumbnail=list(thumb),shift_RB=rb,shift_GM=gm,
        resolved=list(actual),resolved_thumbnail=list(small),instructions=state.steps,
        source_settings_unchanged=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(struct.unpack_from('<4h',image,0x605EC9B4-BASE)==(-2,100,2,100),
            'Native shift constants differ')
    helpers,_=p.load_helpers(image)
    rows=[]
    for gains,rb,gm in product(((512,384,256,256),(640,512,256,320),(1024,768,512,512)),
                               (-7,-1,0,1,7),(-7,-1,0,1,7)):
        thumb=(384,512,256,256)
        job,row=preprocess(image,gains,thumb,rb,gm)
        request,_=p.pack(image,helpers,job)
        require(request[988:996]==job[12190:12198] and request[996:1004]==job[12198:12206],
                'Computed gains did not reach the image request')
        row['native_packer_gain_vectors_match']=True
        rows.append(row)
    return dict(passed=True,main_sha256=sha(image),cases=rows,
        caller_excerpt=['0x60486294','0x6048631d'],gain_calculation='0x604bde9d',
        native_constants=[-2,100,2,100],
        limits=['Explicit source gains and no-live-guide branch; AWB/preset estimation and preceding dispatch not executed.',
                'Mode metadata 2, no ART-specific WB modifier; extra parameters 5682/5683 remain zero.',
                'Numeric shift grid is a test domain, not a confirmed GUI limit or photographic unit.',
                'No gain channel naming, visual color calibration, complete pipeline or profile persistence proven.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),camera_accessed=False)))


if __name__=='__main__':main()
