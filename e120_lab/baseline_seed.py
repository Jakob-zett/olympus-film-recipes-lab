"""Immutable selector-only authoring seed, never an image-processing request. MIT.

No image owner, operation record, image buffer or private descriptor pointer is
supplied. Only preset_baseline's read-only selectors may consume this seed.
It must never be submitted to the image job queue or ISP.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import ENGINE
from e120_lab import complete_bundle as bundle,preset_runtime as managed
from e120_lab import recipe_bank_native as native,recipe_bank as bank
from e120_lab import preset_publication as pub,preset_transport as pt,preset_layout as layout
from e120_lab import pipeline_probe as pipeline,image_job_bridge as bridge
from e120_lab.initialization_probe import startup_data


def selector_seed(source_format=0x200,color_space=0):
    require(type(source_format) is int and source_format in (0x100,0x200),
            'Only reviewed selector formats')
    require(type(color_space) is int and color_space in (0,1),'Only reviewed color spaces')
    data=bytearray(1116)
    struct.pack_into('<H',data,10,3)
    struct.pack_into('<H',data,28,source_format)
    data[1063]=color_space
    return bytes(data)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    linked=bundle.build(image,directory/'linked');previous=native.build(image,directory/'fixtures')
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    tone=tuple(i*1023//255 for i in range(256));edits=[0]*33;edits[1]=17
    recipes=(bank.Recipe(1,'Selector seed grain',(-2,3),256,tuple(edits),tone),
             bank.Recipe(2,'Selector seed plain',(1,-1),0,(0,)*33,tone),
             bank.Recipe(3,'Reserved',(0,0),0,(0,)*33,tone))
    data=bank.encode(recipes,31)
    h=managed.Harness(image,previous,data,linked);s=h.s
    cases=[];processing=[]
    for fmt,space in ((0x100,0),(0x100,1),(0x200,1),(0x200,0)):
        reference=pt.prepare(image,helpers,runtime,pt.WitnessPreset('seed oracle'),space,fmt,0)
        seed=selector_seed(fmt,space)
        require(h.start(seed)==0,'Native baseline rejected selector-only seed')
        slot=pub.word(s,pub.OWNER+pt.SOURCE_CURRENT)
        extra,_=layout.native_extra(image,reference['base_request'])
        expected=layout.compile_payload(slot,reference['extras'][0].data,extra,
            reference['extras'][1].data,reference['tone'],(0,0),0)
        actual=s.read(slot,layout.SIZE)
        differences=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
        require(not differences,f'Selector-only seed differs from native packed oracle: {differences[:24]}')
        require(s.read(managed.REQUEST,1116)==seed,'Immutable selector seed changed')
        require(h.install(data)==0 and h.choose_owned(1)==0,'Seed-based bank activation failed')
        if fmt==0x200 and space==0:
            # Preserve one grain-bearing image across destruction of the seed,
            # bank and authoring owners, then follow its native consumers.
            row=h.allocate();h.capture_selected(row)
            require(h.runtime('stop')==0,'Seed-based runtime stop failed')
            s.regions=[r for r in s.regions if r.address not in (managed.REQUEST,native.BANK)]
            h.construct_job(row);require(h.caller_prepare()==(0,1),'Captured seeded recipe lost')
            witness=pt.WitnessPreset(recipes[0].name,((0,'s',17),),recipes[0].wb,tone)
            processing.append(bridge.check_processing(h,dict(reference,tone=struct.pack('<256H',*tone)),
                                                     witness,recipes[0].grain))
            h.release(row)
        else:
            require(h.runtime('stop')==0,'Seed-based runtime stop failed')
        require(not h.live,'Seed-based lifecycle leaked an allocation')
        cases.append(dict(source_format=hex(fmt),color_space=space,seed_sha256=sha(seed),
            native_packed_oracle_equal=True,baseline_bytes=layout.SIZE,
            only_nonzero_seed_offsets=[i for i,v in enumerate(seed) if v],final_owned_allocations=0))
        print(json.dumps(cases[-1]),flush=True)
    sources=[Path(__file__),Path(bundle.__file__),Path(managed.__file__),Path(pt.__file__),
             Path(layout.__file__),ROOT/'e120_lab/asm/preset_baseline.s',
             ROOT/'e120_lab/asm/preset_runtime.s',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE]
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(linked[0]),cases=cases,
        processing=processing,seed_unmapped_before_processing=True,native_instructions=s.steps-h.start_steps,
        camera_request_required_for_baseline=False,automatic_start_hook_installed=False,
        camera_accessed=False,firmware_exported=False,
        limits=['The immutable seed specifies a fixed neutral authoring baseline, not current camera exposure or WB.',
                'The seed is accepted only by the baseline selectors; it is not a valid queued image operation.',
                'Original runtime globals, CPU0/task context, allocation, cache and service assumptions remain those of the linked harness.',
                'Native consumers execute under explicit fixtures; full camera scheduling and ISP/JPEG pixels remain unproved.',
                'Automatic start event, physical placement and Myset binding remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    result=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,seed_cases=len(result['cases']),grain_processing_cases=len(result['processing']))))


if __name__=='__main__':main()
