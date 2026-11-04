"""Capture the original post-read range packet before any MMIO service. MIT."""
import argparse
import json
import struct
import tempfile
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_linked as link
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, SAVED, SP, STACK, ENGINE
from e120_lab.runtime import E120State
import penf_emulator

ENTRY, STOP = 0x600420B7, 0x600420F7
CORRECTED = ROOT/'generated/mulqu-engine/penf-mn103-corrected'
MANIFEST = ROOT/'generated/mulqu-engine/manifest.json'


def capture(image, label):
    state = E120State(image, ENTRY, 0, 0)
    state.write(STACK, b'\xa5'*0x10000)
    state.regs = dict(SAVED, pc=ENTRY, sp=SP, psw=0x800, d2=3, a2=3, d3=4)
    result = state.run({STOP}, limit=500)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == STOP and state.regs['sp'] == SP,
            f'Post-read packet stopped: {result.get("status")} {result.get("fault")}')
    raw = state.read(SP+12, 20)
    expected = bytearray(b'\xa5'*20)
    expected[:5] = bytes((0, 0, 8, 1, 1))
    struct.pack_into('<II', expected, 8, 0x61104000, 0x60673000)
    expected[16] = 1
    require(raw == expected, f'Original region-packet bytes differ: {raw.hex()} expected {expected.hex()}')
    require(not any(e.get('kind') == 'model' for e in state.events), 'A service was modeled')
    table = 0x60026CD0+3*12
    following_boundary = struct.unpack_from('<I', image, table-BASE+8)[0]
    require(following_boundary == 0x60673000, 'Following section-table boundary differs')
    return dict(label=label, main_sha256=sha(image), native_instructions=state.steps,
        entry=hex(ENTRY), stop_pc=hex(STOP), packet=raw.hex(), selector=8,
        table_record=hex(table), table_address_field=hex(table+8),
        packet_word8='0x61104000', packet_word12='0x60673000',
        patched_section_end_within_numeric_interval=False,
        extension_ends_before_packet_boundary=0x60665000 < following_boundary,
        mmio_service_entered=False, storage_callback_executed=False,
        scope='Conditional post-read packet fragment before 0x60081056; not the entire loader callback.')


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Wrong stock main')
    manifest = json.loads(MANIFEST.read_text())
    require(sha(CORRECTED.read_bytes()) == manifest['output_sha256'] and
            sha(ENGINE.read_bytes()) == manifest['stock_engine_sha256'], 'Engine identity differs')
    with tempfile.TemporaryDirectory(prefix='e120-region-packet-') as directory:
        built = link.build(image, Path(directory)/'link', cache_force=True)
        candidate = link.candidate(image, built)
    require(sha(candidate) == 'fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede',
            'Candidate identity changed')
    with patch.object(penf_emulator, 'ENGINE', CORRECTED):
        cases = [capture(image, 'stock'), capture(candidate, 'current_exact_candidate')]
    require(cases[0]['packet'] == cases[1]['packet'], 'Candidate changes this original packet')
    return dict(probe_completed=True, passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        candidate_main_sha256=sha(candidate), cases=cases, candidate_packet_byte_equal=True,
        physical_cache_mpu_semantics_proven=False, camera_accessed=False, firmware_exported=False,
        limits=['Selector8 and the following section boundary are native packet arguments, not the patched section3 endpoint.',
                'The extension is outside the numeric interval of these packet words. No permission or cache/DMA meaning is inferred from this.',
                'No MMIO service, readiness bit, physical storage read or whole post-read callback is executed.'],
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
            (Path(__file__), ROOT/'e120_lab/oem_linked.py', ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py', ROOT/'tools/penf_boot_emulator.py',
             ROOT/'tools/penf_emulator.py', CORRECTED, MANIFEST)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=report['passed'], candidate_packet_byte_equal=True,
                         extension_ends_before_packet_boundary=True, physical_cache_mpu_semantics_proven=False)))


if __name__ == '__main__':
    main()
