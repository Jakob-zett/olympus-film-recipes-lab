"""Compare the complete processing-table input on the original job route. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_processing_tables_probe as processing
from e120_lab import oem_stock_converter_control as control
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import ENGINE
import penf_emulator


def run(stock,output):
    original=control.task.continuation
    def with_processing_tables(source,directory):
        # The outer stock control selects exact stock code/heap/header guards.
        # Restore the original task driver inside the new table composition.
        with patch.object(control.task,'continuation',original):
            return processing.run(source,directory)
    with patch.object(control.task,'continuation',with_processing_tables):
        report=control.run(stock,output)
    require(report['byte_exact_stock_control'] and
            report['candidate_main_sha256']==report['main_sha256'],
            'Processing control did not use exact stock code')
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
    print(json.dumps({key:report[key] for key in
                      ('probe_completed','reached_prepare','full_converter_returned','byte_exact_stock_control')}))


if __name__=='__main__':main()
