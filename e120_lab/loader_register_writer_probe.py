"""Bound the controller's first read and its independent range-pair writer. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, SAVED, SP, Region, ENGINE
from e120_lab.runtime import E120State
import penf_emulator

ENTRY, WRITER, STOP = 0x60080B75, 0x60080B87, 0x60080C53
PACKET = 0x19000000
REGPAIR = 0x99700058
CORRECTED = ROOT/'generated/mulqu-engine/penf-mn103-corrected'
MANIFEST = ROOT/'generated/mulqu-engine/manifest.json'


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Exact E1201.4 required')
    path = ROOT/'e120_lab/evidence/loader-region-packet.json'
    packet_proof = json.loads(path.read_text())
    require(packet_proof['passed'] and packet_proof['candidate_packet_byte_equal'], 'Packet scope differs')
    for name, expected in packet_proof['source_sha256'].items():
        require(sha((ROOT/name).read_bytes()) == expected, f'Stale packet source: {name}')
    packet = bytes.fromhex(packet_proof['cases'][0]['packet'])
    require(len(packet) == 20 and packet[:5] == bytes((0, 0, 8, 1, 1)), 'Unexpected packet')
    manifest = json.loads(MANIFEST.read_text())
    require(sha(CORRECTED.read_bytes()) == manifest['output_sha256'] and
            sha(ENGINE.read_bytes()) == manifest['stock_engine_sha256'], 'Engine identity differs')
    # Strict entry: do not supply a controller value. Identify the real first
    # prerequisite, which is outside the packet and the original image.
    state = E120State(image, ENTRY, 0xF0, 56, registers={'a0': PACKET},
                      regions=(Region('original_packet', PACKET, packet, 'r'),))
    with patch.object(penf_emulator, 'ENGINE', CORRECTED):
        initial = state.run(set(), limit=20)
    require(initial['status'] == 'memory_fault' and state.regs['pc'] == ENTRY and
            initial['fault']['address'] == 0x99700000 and initial['fault']['access'] == 'read',
            'Strict controller boundary changed')
    cases = []
    for fill in (0xA5, 0x5A):
        state = E120State(image, WRITER, 0, 0, regions=(
            Region('original_packet', PACKET, packet, 'r'),
            Region('range_before_guard', REGPAIR-4, b'\x69'*4, 'r'),
            Region('range_pair_output', REGPAIR, bytes((fill,))*8, 'w', True),
            Region('range_after_guard', REGPAIR+8, b'\x96'*4, 'r')))
        state.regs = dict(SAVED, pc=WRITER, sp=SP, psw=0x800, a0=PACKET)
        with patch.object(penf_emulator, 'ENGINE', CORRECTED):
            result = state.run({STOP}, limit=100)
        expected = struct.pack('<II', 0x60673000, 0x61104000)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == STOP and
                state.read(REGPAIR, 8) == expected, 'Original range-pair writer differs')
        require(state.read(REGPAIR-4, 4) == b'\x69'*4 and
                state.read(REGPAIR+8, 4) == b'\x96'*4, 'Range writer extent differs')
        require(state.read(PACKET, 20) == packet, 'Input packet modified')
        cases.append(dict(fill=hex(fill), entry=hex(WRITER), stop_pc=hex(STOP),
            native_instructions=state.steps, output_register_addresses=[hex(REGPAIR), hex(REGPAIR+4)],
            output_words=['0x60673000', '0x61104000'], guards_preserved=True,
            prior_register_data_read=False, controller_admission_executed=False,
            excerpt_composition=True))
    sources = dict(packet_proof['source_sha256'])
    for source in (Path(__file__), path):
        sources[str(source.relative_to(ROOT))] = sha(source.read_bytes())
    return dict(probe_completed=True, passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        strict_entry=dict(pc=hex(ENTRY), status=initial['status'], fault=initial['fault'],
                          controller_value_supplied=False, native_instructions=initial['completed']),
        writer_cases=cases, complete_controller_returned=False,
        physical_cache_mpu_semantics_proven=False, real_mmio_access=False,
        camera_accessed=False, firmware_exported=False, source_sha256=sources,
        limits=['A strict original entry faults at its first controller-state read; no zero, ready bit or controller state is supplied.',
                'The separately composed post-admission range writer executes only until its two write-only outputs complete.',
                'Register-address/value flow is proved. Grant/deny/cache meaning and physical hardware effect are not.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=report['passed'], strict_fault='0x99700000',
                         writer_cases=len(report['writer_cases']), complete_controller_returned=False)))


if __name__ == '__main__':
    main()
