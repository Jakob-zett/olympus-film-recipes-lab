"""One full-converter control with the original metadata+18598 reset fragment. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_converter_front as front
from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import BASE, ENGINE, SAVED, SP
import penf_emulator


def run(stock, output):
    original = front.fixture.Harness
    observations = []

    class ResetHarness(original):
        def capture_original(self, row, raw):
            super().capture_original(row, raw)
            s = self.s
            require(s.read(0x60236357, 5) == bytes.fromhex('00fa70a648'),
                    'Original clear/store fragment differs')
            metadata = row['pointer']
            before = s.read(metadata+18598, 2)
            s.regs = dict(SAVED, pc=0x60236357, sp=SP, psw=0x800, a0=metadata)
            result = s.run({0x6023635C}, limit=8)
            after = s.read(metadata+18598, 2)
            require(result['status'] == 'breakpoint' and s.regs['pc'] == 0x6023635C
                    and after == bytes(2), 'Original metadata reset did not complete')
            observations.append(dict(entry='0x60236357', stop='0x6023635c',
                                     metadata=hex(metadata), offset=18598,
                                     before=before.hex(), after=after.hex()))

    with patch.object(front.fixture, 'Harness', ResetHarness):
        report = front.run(stock, output, 0x1003, False, True)
    require(len(observations) == 1, 'Unexpected number of reset controls')
    report['native_metadata_reset_fragment'] = observations[0]
    report['limits'].append('Only the original clear/store fragment is executed for metadata+18598; the enclosing producer and active nonzero source values remain unqualified.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock', 'out', 'engine', 'manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output directory')
    engine = args.engine.resolve()
    proof = json.loads(args.manifest.read_text())
    digest, original = sha(engine.read_bytes()), sha(ENGINE.read_bytes())
    require(engine != ENGINE.resolve() and digest == proof['output_sha256']
            and original == proof['stock_engine_sha256'], 'Engine identity differs')
    with patch.object(penf_emulator, 'ENGINE', engine):
        report = run(args.stock.read_bytes(), args.out)
    require(sha(engine.read_bytes()) == digest and sha(ENGINE.read_bytes()) == original,
            'Engine changed')
    print(json.dumps({key:report[key] for key in
                      ('probe_completed', 'reached_prepare', 'full_converter_returned')}))


if __name__ == '__main__':
    main()
