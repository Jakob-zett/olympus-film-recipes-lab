"""Compare firmware-created baseline bytes across admitted format/space pairs. MIT."""
import argparse
from itertools import product
import json
from pathlib import Path

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,ENGINE
from e120_lab import complete_bundle as bundle,preset_publication as pub,preset_transport as pt
from e120_lab import preset_layout as layout,pipeline_probe as pipeline
from e120_lab.initialization_probe import startup_data
from e120_lab.baseline_admission import REQUEST


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    linked=bundle.build(image,directory)
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    rows=[]
    for space,fmt in product((0,1),(0x100,0x200)):
        neutral=pt.WitnessPreset('native baseline oracle')
        binding=pt.prepare(image,helpers,runtime,neutral,space,fmt,0)
        h=pub.Harness(image,helpers,runtime)
        h.s.write(BASE,bundle.candidate(image,linked))
        request=binding['base_request']
        h.s.ram('stock_request',REQUEST,request,aliases=False)
        before=h.s.read(pub.OWNER,pub.OWNER_SIZE)
        h.invoke(linked[1]['preset_baseline'],0xF0,96,
                 {'a0':pub.OWNER,'a1':REQUEST,'d0':len(request)})
        require(h.s.regs['d0']==0,'Native baseline rejected admitted format/space')
        slot=h.s.regs['a0'];actual=h.s.read(slot,layout.SIZE)
        extra,_=layout.native_extra(image,request)
        expected=layout.compile_payload(slot,binding['extras'][0].data,extra,
                                        binding['extras'][1].data,binding['tone'],(0,0),0)
        require(actual==expected and pub.word(h.s,pub.OWNER+pt.SOURCE_CURRENT)==slot and
                pub.word(h.s,pub.OWNER+pub.STAGE)==0 and pub.users(h.s)==0,
                'Native baseline publication or bytes differ')
        require(h.s.read(REQUEST,len(request))==request,'Request mutated')
        after=h.s.read(pub.OWNER,pub.OWNER_SIZE)
        allowed=set(range(slot-pub.OWNER,slot-pub.OWNER+layout.SIZE))|set(range(pt.SOURCE_CURRENT,pt.SOURCE_CURRENT+4))
        require(all(i in allowed or a==b for i,(a,b) in enumerate(zip(before,after))),
                'Baseline touched unrelated owner bytes')
        rows.append(dict(color_space=space,source_format=hex(fmt),payload_sha256=sha(actual),
                         source_request_sha256=sha(request),stock_oracle_byte_equal=True,
                         native_publication=True,host_payload_written=False,
                         native_instructions=h.s.steps))
        print(json.dumps(rows[-1]),flush=True)
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(linked[0]),cases=rows,
                camera_accessed=False,
                limits=['Original request bytes originate from the bounded packer fixture, not an actual camera event.',
                        'Only a neutral mode-3 request in the two admitted formats and color-space values is covered.',
                        'SourceOwner allocation is modeled; original constructor, selectors, copy and publication execute.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/asm/preset_baseline.s',Path(bundle.__file__),
                     Path(pt.__file__),Path(pub.__file__),ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out/'build')
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']))))


if __name__=='__main__':main()
