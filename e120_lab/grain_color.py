"""E120-only experimental color-grain configuration in emulator memory.

SPDX-License-Identifier: MIT
No firmware export. Redirects existing Grainy Film entries, not new profiles.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import (BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region,
                                 REQUEST,OUTPUT,CONTEXT,differences)
from e120_lab import pipeline_probe as p,grain_variants as g
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
from e120_lab.control_surface import ICM_BUILDER,ICM_OFFSET,grain_upload
from e120_lab.grain_isolated import HOOK,configure as direct_mixer
from e120_lab.grain_constant import SCENARIOS

KEYS=(0x01010068,0x01020068)
POINTERS=(0x60602554,0x6060255C)
SITE=0x604ACCA3
TINT=0x20C+76


def candidate(image,*,gate=True,mixer=True):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    for key,address in zip(KEYS,POINTERS):
        require(struct.unpack_from('<2I',image,address-BASE-4)==(key-4,0x604BA53D),
                'Reviewed Grainy Film dispatch entry differs')
    require(image[0x604BA604-BASE:0x604BA609-BASE]==bytes.fromhex('9000dee010'),
            'Existing null-selector return differs')
    require(image[SITE-BASE:SITE-BASE+9]==bytes.fromhex('fccc0120ee0ecc0405'),
            'Mixer hook site differs')
    out=bytearray(image)
    if gate:
        for address in POINTERS:struct.pack_into('<I',out,address-BASE,0x604BA604)
    # Original helper call remains at 604acc9e. Replay its original continuation
    # and common tail, replacing source-0 Cb/Cr gains after their stock writes.
    code=(image[SITE-BASE:0x604ACCA9-BASE]+
          image[0x604AD1AD-BASE:0x604AD1C6-BASE]+
          bytes.fromhex('fccc00040004f81244f81e48')+
          image[0x604AD1C6-BASE:0x604AD1CD-BASE])
    require(len(code)==50,'Unexpected color mixer thunk length')
    if mixer:out[SITE-BASE:SITE-BASE+5]=b'\xdc'+struct.pack('<i',HOOK-SITE)
    return bytes(out),code if mixer else None


def inputs(image,helpers,key,kind,fmt,stage,space):
    if kind==0:
        job=bytearray(p.job_fixture(2,space,fmt))
        struct.pack_into('<9h',job,36+4974,256,0,0,0,256,0,0,0,256)
        request,job=p.pack(image,helpers,job);request=bytearray(request)
        request[8:12]=bytes((key>>24,(key>>16)&255,key&255,(key>>8)&255))
        struct.pack_into('<H',request,12,stage)
    else:
        request,_=g.finalize(image,key,fmt=fmt)
        request=bytearray(request);struct.pack_into('<H',request,12,stage)
        request[584]=space
        job=bytes(0x3A40)
    return bytes(request),job


def sequence(image,runtime,request,job,key,fill,hook=None,previous=None):
    regions=[Region('runtime',DATA_RAM,runtime),Region('request',REQUEST,request),
             Region('job',p.JOB,job,'rw',True),
             Region('context',CONTEXT,g.context(request,key),'rw',True),
             Region('config',OUTPUT,previous if previous is not None else bytes([fill])*8192,'rw',True)]
    if hook is not None:regions.append(Region('emulator_only_color_thunk',HOOK,hook,'rx'))
    state=E120State(image,ICM_BUILDER,0xF0,20,{'a0':CONTEXT},regions)
    result=state.run({CALLER+7},limit=30000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Mixer did not restore ABI')
    mixer_regs=dict(state.regs)
    invoke(state,p.CONFIGURE,0x20,8,{'a0':CONTEXT})
    return state.read(OUTPUT,8192),state.read(CONTEXT,192),state.read(p.JOB,len(job)),mixer_regs,state.steps


def expected_mixer(before):
    out=bytearray(before)
    struct.pack_into('<II',out,ICM_OFFSET+68,0x04000400,1024)
    return bytes(out)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    changed,hook=candidate(image);gate_only,_=candidate(image,mixer=False)
    runtime,_=startup_data(image);helpers,_=p.load_helpers(image)
    direct=[]
    for name,key,stage,kind,selector in SCENARIOS:
        a=direct_mixer(image,key,stage,kind)
        b=direct_mixer(changed,key,stage,kind,hook=hook)
        require(a[0:2]==b[0:2] and a[3]==b[3]==selector and a[4]['registers']==b[4]['registers'],
                'Mixer hook changed selector/context/return registers')
        require(b[2]==(expected_mixer(a[2]) if selector==1 else a[2]),'Mixer footprint escaped source-0 chroma gains')
        direct.append(dict(name=name,selector=selector,changed_offsets=differences(a[2],b[2]),all_return_registers_equal=True))
    specs=((0,0x100,0x100),(0,0x200,0x100),(3,0x302,0x100),(3,0x302,0x101),
           (3,0x304,0x101),(3,0x3A4,0xF002),(3,0x400,0x101))
    cases=[];banks=[]
    for key,(kind,fmt,stage),space,fill in product(KEYS,specs,(0,1),(0,0xA5)):
        q,j=inputs(image,helpers,key,kind,fmt,stage,space)
        a=sequence(image,runtime,q,j,key,fill)
        b=sequence(changed,runtime,q,j,key,fill,hook)
        expected=bytearray(a[0])
        grain_active=stage==0x100
        if grain_active:expected=bytearray(expected_mixer(expected))
        protected=fmt in (0x304,0x3A4)
        if not protected:struct.pack_into('<I',expected,TINT,0)
        require(b[0]==expected and a[1:4]==b[1:4],'Combined color-grain edit escaped reviewed fields or state')
        # Prove that disabling only the mono selector leaves the mixer chroma gains zero.
        if space==0 and fill==0:
            c=sequence(gate_only,runtime,q,j,key,fill)
            require(c[0][ICM_OFFSET:ICM_OFFSET+164]==a[0][ICM_OFFSET:ICM_OFFSET+164],
                    'Gate-only control unexpectedly changes the mixer')
        cases.append(dict(key=hex(key),kind=kind,format=hex(fmt),stage=hex(stage),space=space,fill=fill,
                          old_tint_word=hex(struct.unpack_from('<I',a[0],TINT)[0]),
                          new_tint_word=hex(struct.unpack_from('<I',b[0],TINT)[0]),
                          format_forced_mono_preserved=protected,
                          changed_offsets=differences(a[0],b[0]),tone_pointer_unchanged=a[0][5180:5184]==b[0][5180:5184]))
        if space==0 and fill==0:
            for bank in (0,1):
                yc=p.register_prefix(changed,q,b[0],b[1],bank)
                require(yc[128:132]==b[0][TINT:TINT+4],'Native YC mono-word upload differs')
                upload=grain_upload(changed,q,b[1],b[0],bank)
                banks.append(dict(key=hex(key),kind=kind,format=hex(fmt),stage=hex(stage),bank=bank,
                                  uploaded_tint=yc[128:132].hex(),icm_upload=upload))
    controls=[]
    for key,kind,fmt,stage in ((2,0,0x100,0),(5,0,0x100,0),(2,0,0x200,0),(5,0,0x200,0),
                               (2,3,0x302,0),(5,3,0x302,0xF001),(2,3,0x3A4,0xF002)):
        q,j=inputs(image,helpers,key,kind,fmt,stage,0)
        a=sequence(image,runtime,q,j,key,0xA5);b=sequence(changed,runtime,q,j,key,0xA5,hook)
        require(a[:4]==b[:4],'Non-grain or protected-mask control changed')
        controls.append(dict(key=hex(key),kind=kind,format=hex(fmt),stage=hex(stage),unchanged=True))
    # Reuse one configuration across color-grain, ordinary color, mono, then color-grain.
    reused=[];left=right=bytes(8192)
    for key,kind,fmt,stage in ((KEYS[0],0,0x100,0x100),(2,0,0x100,0),(5,0,0x100,0),
                              (KEYS[1],3,0x302,0x101),(KEYS[0],0,0x100,0x100)):
        q,j=inputs(image,helpers,key,kind,fmt,stage,0)
        a=sequence(image,runtime,q,j,key,0,previous=left)
        b=sequence(changed,runtime,q,j,key,0,hook,previous=right)
        left,right=a[0],b[0];wanted=bytearray(left)
        if key in KEYS:
            struct.pack_into('<I',wanted,TINT,0)
            if stage==0x100:wanted=bytearray(expected_mixer(wanted))
        require(right==wanted,'Stale values across reused processing configurations')
        reused.append(dict(key=hex(key),format=hex(fmt),stage=hex(stage),changed_offsets=differences(left,right)))
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
                selector_pointers=[hex(x) for x in POINTERS],old_target='0x604ba53d',new_target='0x604ba604',
                hook_site=hex(SITE),emulator_only_target=hex(HOOK),thunk_bytes=len(hook),thunk_hex=hook.hex(),
                changed_main_offsets=differences(image,changed),direct_mixer_cases=direct,
                configuration_cases=cases,bank_cases=banks,unchanged_controls=controls,reused_cases=reused,
                camera_accessed=False,firmware_exported=False,camera_pixels_executed=False,
                limits=['Two existing Grainy Film selector entries are changed in emulator memory, not new profile slots.',
                        'The 50-byte hook has no qualified physical camera placement in this probe.',
                        'Named chroma-gain interpretation is cross-checked separately with desktop arithmetic; no silicon pixel equivalence claim.',
                        'Synthetic source/owner/matrix fixtures and separate ABI calls; no whole capture, real storage, DMA or JPEG completion.',
                        'Format-forced monochrome paths 0x304/0x3a4 remain untouched; actual source formats/lifetimes still require end-to-end qualification.',
                        'Tone curves remain stock Grainy Film. This is not neutral grain on top of a finished Classic Chrome profile.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                    (Path(__file__),ROOT/'e120_lab/grain_variants.py',ROOT/'e120_lab/grain_isolated.py',
                     ROOT/'e120_lab/grain_constant.py',ROOT/'e120_lab/control_surface.py',ROOT/'e120_lab/current_settings.py',
                     ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',
                     ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,configurations=len(report['configuration_cases']),
                         bank_checks=len(report['bank_cases']),camera_pixels_executed=False)))


if __name__=='__main__':main()
