"""Pair the native command22 context with an exact stock converter/WB control. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_completion_context_probe as completion
from e120_lab import oem_stock_converter_control as control
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import ENGINE
import penf_emulator


def run(stock,output):
    front=completion.processing.logger.task.scratch.reset.front
    original_task=control.task.continuation;original_harness=front.fixture.Harness
    instances=[]
    class ObservedHarness(original_harness):
        def __init__(self,image,directory):
            super().__init__(image,directory);instances.append(self)
    def with_completion(source,directory):
        with patch.object(control.task,'continuation',original_task):
            return completion.run(source,directory)
    with patch.object(front.fixture,'Harness',ObservedHarness), \
            patch.object(control.task,'continuation',with_completion):
        report=control.run(stock,output)
    require(report['byte_exact_stock_control'] and report['full_converter_returned']
            and report['converter_entry']['return_d0']==0 and len(instances)==1,
            'Exact stock converter did not complete')
    state=instances[0].s;job=front.life.JOB
    main=struct.unpack('<4H',state.read(job+12190,8))
    thumb=struct.unpack('<4H',state.read(job+12198,8))
    base_main=struct.unpack('<4H',state.read(job+4978,8))
    base_thumb=struct.unpack('<4H',state.read(job+4986,8))
    require(state.read(job+5704,2)==bytes((6,250))
            and main==front.fixture.pt.expected_wb(base_main,6,-6)
            and thumb==front.fixture.pt.expected_wb(base_thumb,6,-6),
            'Stock converter WB differs from original source shift')
    report['stock_wb_control']=dict(main_gains=list(main),thumbnail_gains=list(thumb),
                                   source_shift=[6,-6],source_unchanged=True)
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256']
            and original==proof['stock_engine_sha256'],'Engine identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):
        report=run(args.stock.read_bytes(),args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')
    print(json.dumps({'stock_converter_returned':report['full_converter_returned'],
                      'stock_wb_control':report['stock_wb_control']}))


if __name__=='__main__':main()
