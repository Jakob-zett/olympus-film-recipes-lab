"""Validate the exact three-component OEM recipe candidate with the stock E120 parser. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab.build_package import read_evidence
from e120_lab.lab import ROOT, container, require, select_e120, sha
from e120_lab import oem_linked as link
from e120_lab.native_probe import ENGINE
from e120_lab.update_probe import probe
import penf_emulator


def run(stock, evidence_path, output):
    evidence = read_evidence(evidence_path)
    require(sha(stock) == evidence['stock_sha256'], 'Wrong source package')
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    strategy = evidence.get('initialization_strategy','native_reservation')
    built = link.build(image, output/'link', reserve=strategy=='native_reservation',
                       cache_force=strategy=='per_request_rebuild')
    modified = link.candidate(image,built)
    main = container.replace_payload(blocks[0],modified)
    candidate = container.reconstruct((main,*blocks[1:]))
    require(sha(candidate) == evidence['package']['candidate_full_container_sha256'] and
            sha(modified) == evidence['candidate_main_sha256'], 'Rebuilt candidate differs')
    positive, _ = probe(image,candidate,mode=2)
    require(positive['returned'] and positive['result'] == 0 and not positive['writes'],
            'Stock validation-only parser rejected the candidate or requested storage')
    print(json.dumps({'candidate_validation':True,'instructions':positive['instructions']}),flush=True)
    damaged = bytearray(candidate)
    damaged[blocks[1].offset-4:blocks[1].offset] = blocks[0].trailer[28:32]
    require(damaged != candidate, 'Checksum negative control is unchanged')
    negative, _ = probe(image,bytes(damaged),mode=2)
    require(negative['returned'] and negative['result'] == 0x3211 and not negative['writes'],
            'Stale original checksum was accepted or requested storage')
    sources = (Path(__file__),ROOT/'e120_lab/update_probe.py',ROOT/'e120_lab/runtime.py',
               ROOT/'e120_lab/oem_linked.py',ROOT/'tools/oly_container.py',*link.SOURCES[:-1],
               link.CACHE_ASM if strategy=='per_request_rebuild' else link.RESERVE_ASM,penf_emulator.ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
                candidate_main_sha256=sha(modified),candidate_full_container_sha256=sha(candidate),
                candidate_validation=positive,stale_checksum_control=negative,
                camera_accessed=False,storage_backend_executed=False,firmware_exported=False,
                limits=['The stock updater entry executes with the exact candidate and validation-only mode.',
                        'File selection, physical update mode, NAND operations and failed-boot recovery require separate evidence.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','evidence','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    require(not args.out.exists(),'Choose a new output directory')
    manifest=json.loads(args.manifest.read_text())
    engine=args.engine.resolve()
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==manifest['output_sha256'] and
            original==manifest['stock_engine_sha256'] and manifest['default_engine_unchanged'],
            'Unexpected emulator identity')
    with patch.object(penf_emulator,'ENGINE',engine):
        report=run(args.stock.read_bytes(),args.evidence,args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'container_sha256':report['candidate_full_container_sha256']}))


if __name__=='__main__':
    main()
