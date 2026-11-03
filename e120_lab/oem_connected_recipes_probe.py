"""Connect full native conversion and explicit A/B configuration stages on one job. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_completion_context_probe as completion
from e120_lab import preset_layout as layout,preset_cache as cache
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import ENGINE
import penf_emulator


def one(stock,output,index):
    front=completion.processing.logger.task.scratch.reset.front
    original=front.fixture.Harness;original_select=front.fixture.select
    public,raw,marker,wb,gain=((1,2,0xE120FE01,(-2,3),256),
                               (5,4,0xE120FD02,(1,-1),768))[index]
    instances=[];owners=[]
    class ObservedHarness(original):
        def __init__(self,image,directory):
            super().__init__(image,directory);instances.append(self)
        def capture_original(self,owner,requested_raw):
            require(requested_raw==2,'Unexpected front-probe mode input')
            super().capture_original(owner,raw);owners.append(owner)
    def selected(state,lock,requested_public):
        require(requested_public==1,'Unexpected public mode input')
        return original_select(state,lock,public)
    with patch.object(front.fixture,'Harness',ObservedHarness),patch.object(front.fixture,'select',selected):
        report=completion.run(stock,output)
    require(len(instances)==1 and len(owners)==1,'Unexpected connected job count')
    h=instances[0];state=h.s;job=front.life.JOB
    require(report['full_converter_returned'] and report['converter_entry']['return_d0']==0,
            'Full converter failed before connected configuration')
    require(int.from_bytes(state.read(job+front.life.JOB_BYTES,4),'little')==marker
            and state.read(job+5704,2)==bytes((6,250)), 'Wrong recipe marker or source WB not restored')
    base_main=struct.unpack('<4H',state.read(job+4978,8))
    base_thumb=struct.unpack('<4H',state.read(job+4986,8))
    main=struct.unpack('<4H',state.read(job+12190,8))
    thumb=struct.unpack('<4H',state.read(job+12198,8))
    require(main==front.fixture.pt.expected_wb(base_main,*wb)
            and thumb==front.fixture.pt.expected_wb(base_thumb,*wb),
            'Full converter did not resolve the selected recipe WB')
    descriptor=front.link.RESERVE_BASES[index]
    immutable=state.read(front.link.START,front.link.END-front.link.START)
    stages=[];stage_boundary=None
    for kind,stage in ((0,0),(3,0x100),(3,0x101)):
        try:
            record,color,_=h.configure(kind,stage,bank=0)
        except ValueError as error:
            require(str(error).startswith('Native lifecycle did not return:'),
                    f'Unexpected connected-probe failure: {error}')
            stage_boundary=dict(kind=kind,stage=hex(stage),error=str(error),
                pc=hex(state.regs['pc']),registers={k:hex(state.regs[k]) for k in
                    ('d0','d1','d2','d3','a0','a1','a2','a3','sp','mdr')})
            break
        require(record['mono']==0,'Connected recipe lost color preservation')
        if kind==0:
            require(int.from_bytes(state.read(cache.REQUEST+960,4),'little')==descriptor,
                    'Connected packer lost the immutable recipe descriptor')
            for sector,axis,_ in front.fixture.PRESETS[index].edits:
                source,destination=front.fixture.pt.AXES[axis]
                require(color[676+24*sector+destination:678+24*sector+destination]==
                        state.read(descriptor+layout.TABLE_OFFSET+28*sector+source,2),
                        'Connected HSL output differs')
        if stage==0x100:
            require(record['source1'][0]==gain and record['source0']==[1024]*3,
                    'Connected native grain configuration differs')
        if stage==0x101:
            require(record['tone']==hex(descriptor+layout.TONE_OFFSET),
                    'Connected final tone source differs')
        require(state.read(job+5704,2)==bytes((6,250)), 'Repeated Prepare lost source WB')
        stages.append(record)
    require(state.read(front.link.START,len(immutable))==immutable,
            'Connected stages changed immutable definitions/code')
    if stage_boundary is None:
        h.destroy();h.release(owners[0])
    return dict(public_mode=public,raw_mode=raw,marker=hex(marker),wb=list(wb),
                main_gains=list(main),thumbnail_gains=list(thumb),source_wb_restored=True,
                full_converter=report,stages=stages,stage_boundary=stage_boundary,definitions_immutable=True,
                original_job_destroyed=stage_boundary is None,metadata_released=stage_boundary is None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256']
            and original==proof['stock_engine_sha256'],'Engine identity differs')
    stock=args.stock.read_bytes()
    with patch.object(penf_emulator,'ENGINE',engine):
        cases=[one(stock,args.out/f'recipe-{index}',index) for index in range(2)]
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')
    sources={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__).read_bytes())}
    for case in cases:sources.update(case['full_converter']['source_sha256'])
    passed=all(row['stage_boundary'] is None and len(row['stages'])==3 for row in cases)
    report=dict(passed=passed,probe_completed=True,stock_sha256=sha(stock),main_sha256=cases[0]['full_converter']['main_sha256'],
        candidate_main_sha256=cases[0]['full_converter']['candidate_main_sha256'],cases=cases,
        camera_accessed=False,firmware_exported=False,pixel_job_completed=False,
        limits=['Command22 input and native completion producer are declared; complete queue receiver remains unexecuted.',
                'Each job runs complete converter/Prepare, followed by explicit kind0/kind3 diagnostic stages on the same job.',
                'Stage source formats, destination pointers and ready texture geometry retain the documented lab fixtures.',
                'Cache context-ID and uncontended boundary models retain their existing explicit scopes; no pixel hardware/JPEG execution.'],
        source_sha256=sources)
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':passed,'connected_recipes':len(cases),'native_stages':sum(len(x['stages']) for x in cases),
                      'boundaries':[x['stage_boundary']['pc'] if x['stage_boundary'] else None for x in cases]}))


if __name__=='__main__':main()
