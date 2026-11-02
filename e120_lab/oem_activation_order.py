"""Check recipe readiness changing after CREATE in the first image sequence. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_linked as link,oem_linked_boot as boot,oem_reserve_probe as reserve
from e120_lab import oem_mode_recipe_probe as fixture,oem_mode_recipe as oem
from e120_lab import job_owned_preset as own,job_lifecycle as life
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.mode_capture import select
from e120_lab.native_probe import BASE,ENGINE
import penf_emulator


def run(stock,output):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=link.build(image,output/'link',reserve=True)
    modified=link.candidate(image,built)
    cold,_=reserve.stock_boot(image,modified,built,0)
    h=fixture.Harness(image,output/'fixture')
    detached={'oem_mode_bridge','fixed_consumers','job_alloc','fixed_recipe_0','fixed_recipe_1'}
    h.s.regions=[region for region in h.s.regions if region.name not in detached]
    memory=bytearray(modified)
    memory[boot.section.START-BASE:link.END-BASE]=cold.read(boot.section.START,link.END-boot.section.START)
    h.s.write(BASE,bytes(memory));h.gs=h.oem_symbols=built['symbols']
    for base in built['bases']:
        for offset in (4,12,20,140):
            address=base+offset
            h.s.ram(f'recipe_word_{address:x}',address,h.s.read(address,4))
    require(all(h.s.read(base+140,4)==bytes(4) for base in built['bases']),'Recipe already prepared')
    select(h.s,h.rec,1);owner=h.allocate();h.capture_original(owner,2)
    h.construct(owner,2,2)
    first_key=int.from_bytes(h.s.read(life.JOB+12176,4),'little')
    # The actual source-owner producer is called from 60483047. The
    # converter calls its preparation at 604f2a95, after the outer CREATE.
    reserve.runtime_fixture(h.s,(1000,2000,3000))
    prepared=reserve.producer(h.s,built,True)
    first=h.converter_tail(owner,oem.NEUTRAL,(0,0))
    require(first_key==2 and first['marker']==hex(oem.NEUTRAL),'First image changed its original constructor choice')
    h.destroy()
    h.construct(owner,2,fixture.route.KEY)
    second=h.converter_tail(owner,oem.MARKER_A,fixture.PRESETS[0].wb)
    require(second['marker']==hex(oem.MARKER_A),'Next construction did not acquire ready recipe')
    h.destroy();h.release(owner)
    sources=(Path(__file__),ROOT/'e120_lab/oem_reserve_probe.py',ROOT/'e120_lab/oem_linked.py',
             ROOT/'e120_lab/oem_mode_recipe_probe.py',*link.SOURCES[:-1],link.RESERVE_ASM,penf_emulator.ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
                candidate_main_sha256=sha(modified),first_constructor_key=first_key,
                first_image=first,producer=prepared,next_image=second,
                readiness_change_does_not_reclassify_existing_job=True,
                required_before_first_recipe='All channel reservations must finish before the key converter chooses the job.',
                camera_accessed=False,firmware_exported=False,
                limits=['Native entries and the producer tail are composed in the observed caller order.',
                        'The first real capture can already have ready tags from earlier preview or processing; that scheduling is not proved here.',
                        'A cold first donor-mode image can retain its stock look. A complete natural capture workflow remains to qualify.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in sources})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output path')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest=sha(engine.read_bytes());original=sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256'] and original==proof['stock_engine_sha256'],
            'Emulator identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):report=run(args.stock.read_bytes(),args.out)
    require(sha(ENGINE.read_bytes())==original and sha(engine.read_bytes())==digest,'Engine changed')
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('passed','first_constructor_key','readiness_change_does_not_reclassify_existing_job')}))


if __name__=='__main__':main()
