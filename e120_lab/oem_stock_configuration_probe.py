"""Bound the same kind0 configuration on a byte-exact stock command22 job. MIT."""
import argparse,json
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_completion_stock_control as stock_control
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import BASE,ENGINE
import penf_emulator


def run(stock,output):
    front=stock_control.completion.processing.logger.task.scratch.reset.front
    original=front.fixture.Harness;instances=[]
    class Observed(original):
        def __init__(self,image,directory):
            super().__init__(image,directory);instances.append(self)
    with patch.object(front.fixture,'Harness',Observed):
        report=stock_control.run(stock,output)
    require(len(instances)==1,'Unexpected stock configuration job count')
    h=instances[0];image=h.image
    require(sha(h.s.read(BASE,len(image)))==report['main_sha256'],
            'Stock configuration starts from altered code')
    stage=None;boundary=None
    try:
        stage,_,_=h.configure(0,0,bank=0)
    except ValueError as error:
        require(str(error).startswith('Native lifecycle did not return:'),
                f'Unexpected stock configuration failure: {error}')
        boundary=dict(error=str(error),pc=hex(h.s.regs['pc']),
                      registers={k:hex(h.s.regs[k]) for k in
                                 ('d0','d1','d2','d3','a0','a1','a2','a3','sp','mdr')})
    finally:
        # The diagnostic helper reinstalls candidate hooks in its finally;
        # restore those exact original bytes for this stock-only control.
        for address,_,raw in front.fixture.grain.SITES:
            h.s.write(address,raw)
    require(sha(h.s.read(BASE,len(image)))==report['main_sha256'],
            'Stock control failed to restore diagnostic-helper hook bytes')
    report['passed']=False
    report['stock_configuration']=dict(returned=boundary is None,stage=stage,boundary=boundary,
                                        stock_main_bytes_preserved=True)
    actual_engine=Path(penf_emulator.ENGINE).resolve()
    manifest=ROOT/'generated/mulqu-engine/manifest.json'
    report['engine_identity']=dict(path=str(actual_engine.relative_to(ROOT)),
        sha256=sha(actual_engine.read_bytes()),default_engine_sha256=sha(ENGINE.read_bytes()),
        manifest_sha256=sha(manifest.read_bytes()))
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__).read_bytes())
    for source in (actual_engine,manifest):
        report['source_sha256'][str(source.relative_to(ROOT))]=sha(source.read_bytes())
    report['limits'].append('Same explicit kind0 diagnostic configuration as the candidate; stage format/destination and cache-ID boundaries retain the existing declared fixture scopes.')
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
    print(json.dumps(report['stock_configuration']))


if __name__=='__main__':main()
