"""Run selected existing probes with a separately built, hash-checked engine. MIT.

The default executable and all firmware input files stay unchanged. Engine
selection is local to this process and recorded in each resulting report.
"""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import ENGINE
import penf_emulator

MYSET_MODES=('myset','myset-outputs','myset-diagnostic-off','myset-saved-current',
             'myset-display-peer','myset-quiet-peer','myset-notifications','myset-write-defined',
             'myset-inactive-charge','myset-filename-output')


def run(stock,engine,manifest,mode,directory):
    engine=engine.resolve();proof=json.loads(manifest.read_text())
    require(engine!=ENGINE.resolve(),'Use a separate experimental engine')
    digest=sha(engine.read_bytes());old_digest=sha(ENGINE.read_bytes())
    require(digest==proof['output_sha256'] and old_digest==proof['stock_engine_sha256'] and
            proof['default_engine_unchanged'] is True,'Engine identity/provenance differs')
    require(not directory.exists(),'Choose a new result directory');directory.mkdir(parents=True)
    with patch.object(penf_emulator,'ENGINE',engine):
        if mode=='slots':
            from e120_lab.exposure_slot_state import run as probe
            result=probe(stock,engine)
        elif mode=='baseline':
            from e120_lab.baseline_seed import run as probe
            result=probe(stock,directory)
        elif mode in MYSET_MODES:
            from e120_lab.myset_ui_route import prestage
            depth=MYSET_MODES.index(mode)
            result=prestage(stock,continue_exposure=True,exposure_startup_clear=True,
                exposure_context=True,charge_reset=True,selector_startup=True,
                focus_trace_reset=True,focus_object=True,kernel_context=True,
                snapshot_startup=True,object_defaults=True,exposure_slots=True,
                exposure_outputs=depth>=1,diagnostic_reset=depth>=2,seed_current_bank=depth>=3,
                display_peer=depth>=4,quiet_input=depth>=5,notifications=depth>=6,
                first_writes=depth>=7,inactive_charge=depth>=8,filename_output=depth>=9)
        else:raise ValueError('Unknown qualification mode')
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==old_digest,
            'An engine changed during the probe')
    sources=result.setdefault('source_sha256',{})
    sources.pop(str(ENGINE.relative_to(ROOT)),None)
    key=str(engine.relative_to(ROOT)) if engine.is_relative_to(ROOT) else str(engine)
    sources[key]=digest;sources[str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__).read_bytes())
    result['engine_override']=dict(path=key,sha256=digest,default_engine_sha256=old_digest,
        build_manifest_sha256=sha(manifest.read_bytes()),mode=mode,default_engine_unchanged=True,
        scope='Scoped rerun only; unrelated historical reports are not requalified.')
    (directory/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--engine',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--mode',choices=('slots','baseline',*MYSET_MODES),required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    report=run(args.stock.read_bytes(),args.engine,args.manifest,args.mode,args.out)
    print(json.dumps({key:report[key] for key in ('passed','stop_pc','full_prestage_returned') if key in report}))


if __name__=='__main__':main()
