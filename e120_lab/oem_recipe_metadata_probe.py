"""Use native captured recipe controls before the connected A/B configuration. MIT."""
import argparse,json,struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_connected_recipes_probe as connected
from e120_lab import settings_request,settings_tone_mono
from e120_lab.current_settings import invoke,GET
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import ENGINE,SAVED,SP
import penf_emulator


def capture(h,owner):
    state=h.s;metadata=owner['pointer']
    keys=(7,8,59,105,159,143,130,131)
    values={key:invoke(state,GET,0,4,{'d0':key})[0] for key in keys}
    before=state.read(metadata,0xA400);start=state.steps
    for entry,stop in (*settings_request.PRODUCERS,*settings_tone_mono.PRODUCERS):
        state.regs=dict(SAVED,pc=entry,sp=SP,psw=0x800,d2=metadata)
        result=state.run({stop},limit=20000)
        require(result['status']=='breakpoint' and state.regs['pc']==stop and state.regs['sp']==SP,
                'Original recipe-control metadata producer stopped')
    expected=bytearray(before)
    for field in settings_request.FIELDS:
        struct.pack_into('<H',expected,field['metadata'],values[field['current']]&0xFFFF)
    struct.pack_into('<H',expected,18448,values[105]&0xFFFF)
    for offset,key in ((18450,159),(18462,143),(18476,130),(18477,131)):
        expected[offset]=values[key]&255
    require(state.read(metadata,len(expected))==expected,
            'Native producer changed other metadata or encoded the wrong Current value')
    return dict(current_u32={str(k):v for k,v in values.items()},native_instructions=state.steps-start,
                only_expected_metadata_fields_written=True,metadata=hex(metadata),
                scope='Original producer excerpts after actual public mode selection; other capture fields keep their declared limits.')


def run(stock,output):
    front=connected.completion.processing.logger.task.scratch.reset.front
    original=front.fixture.Harness;captures=[]
    class MetadataHarness(original):
        def capture_original(self,owner,raw):
            super().capture_original(owner,raw)
            captures.append(capture(self,owner))
    with patch.object(front.fixture,'Harness',MetadataHarness):
        cases=[connected.one(stock,output/f'recipe-{index}',index) for index in range(2)]
    require(len(captures)==2,'Unexpected metadata capture count')
    sources={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__).read_bytes()),
             'e120_lab/settings_request.py':sha(Path(settings_request.__file__).read_bytes()),
             'e120_lab/settings_tone_mono.py':sha(Path(settings_tone_mono.__file__).read_bytes()),
             'e120_lab/oem_connected_recipes_probe.py':sha(Path(connected.__file__).read_bytes())}
    for case in cases:sources.update(case['full_converter']['source_sha256'])
    engine=Path(penf_emulator.ENGINE).resolve()
    manifest=ROOT/'generated/mulqu-engine/manifest.json'
    for path in (engine,manifest):
        sources[str(path.relative_to(ROOT))]=sha(path.read_bytes())
    passed=all(row['stage_boundary'] is None and len(row['stages'])==3 for row in cases)
    report=dict(probe_completed=True,passed=passed,stock_sha256=sha(stock),
        main_sha256=cases[0]['full_converter']['main_sha256'],
        candidate_main_sha256=cases[0]['full_converter']['candidate_main_sha256'],
        cases=cases,native_control_captures=captures,camera_accessed=False,firmware_exported=False,
        pixel_job_completed=False,source_sha256=sources,
        engine_identity=dict(path=str(engine.relative_to(ROOT)),sha256=sha(engine.read_bytes()),
            default_engine_sha256=sha(ENGINE.read_bytes()),manifest_sha256=sha(manifest.read_bytes())),
        limits=['Recipe-group metadata comes from original Current readers/producers; no selected zeros are supplied.',
                'Full command22 converter then explicit diagnostic kind0/kind3 stages retain their documented frame/texture/cache-ID inputs.',
                'Other metadata, actual capture/queue execution and pixel hardware remain unqualified.'])
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,old=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256']
            and old==proof['stock_engine_sha256'],'Engine identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):report=run(args.stock.read_bytes(),args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==old,'Engine changed')
    print(json.dumps({'passed':report['passed'],'captures':len(report['native_control_captures']),
                      'boundaries':[x['stage_boundary']['pc'] if x['stage_boundary'] else None for x in report['cases']]}))


if __name__=='__main__':main()
