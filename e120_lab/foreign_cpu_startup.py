"""Qualify distinct foreign-CPU binding and conditional inbox-writer excerpts. MIT."""
import argparse
import json
import struct
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, SAVED, SP, ENGINE, Region
from e120_lab.runtime import E120State
import penf_emulator

SPECS = {
    1: dict(entry=0x60033920, bound=0x60033946, config=0x6004159C,
            load=0x6003398D, loaded=0x60033999, clear=0x600339AC, cleared=0x600339BA,
            inbox=0xA1C64B70, count=64),
    2: dict(entry=0x600339D0, bound=0x600339F6, config=0x60041728,
            load=0x60033A3D, loaded=0x60033A49, clear=0x60033A5C, cleared=0x60033A6A,
            inbox=0xA1C64D98, count=16),
}
CORRECTED = ROOT/'generated/mulqu-engine/penf-mn103-corrected'
MANIFEST = ROOT/'generated/mulqu-engine/manifest.json'


def _case(image, cpu, fill, *, inbox_writer=True):
    require(sha(image) == MAIN_SHA and cpu in SPECS, 'Wrong image/CPU scenario')
    spec = SPECS[cpu]
    slot = 0x8FF00004+4*cpu
    state = E120State(image, spec['entry'], 0, 0, regions=(
        Region('declared_cpu_index', 0x8050, struct.pack('<I', cpu), 'r'),
        Region('slot_guard_before', slot-4, b'\x69'*4, 'r'),
        Region('native_binding_output', slot, bytes((fill,))*4, 'w', True),
        Region('slot_guard_after', slot+4, b'\x96'*4, 'r'),
    ))
    state.regs = dict(SAVED, pc=spec['entry'], sp=SP, psw=0xF00)
    result = state.run({spec['bound'], 0x60039230}, limit=40)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == spec['bound'],
            'CPU guard/binding did not reach the original common-initializer call')
    data = state.read(slot, 4)
    require(data == struct.pack('<I', spec['config']), 'Wrong distinct CPU configuration')
    require(state.read(slot-4, 4) == b'\x69'*4 and state.read(slot+4, 4) == b'\x96'*4,
            'Binding changed neighboring slots')
    proof = dict(cpu=cpu, initial_fill=hex(fill), entry=hex(spec['entry']),
        binding_stop=hex(spec['bound']), slot=hex(slot), slot_data=data.hex(),
        config=hex(spec['config']), binding_native_instructions=state.steps,
        slot_guards_preserved=True, gate_admission_executed=False,
        common_initializer_executed=False, physical_peer_started=False)
    if not inbox_writer:
        return proof, data
    state.regions = [replace(r, permissions='r') if r.name == 'native_binding_output'
                     else r for r in state.regions]
    count = struct.unpack_from('<I', image, spec['config']-BASE+320)[0]
    inbox = struct.unpack_from('<I', image, spec['config']-BASE+332)[0]
    require((inbox, count) == (spec['inbox'], spec['count']), 'ROM inbox contract differs')
    size = count*4
    state.regions.extend((Region('inbox_guard_before', inbox-4, b'\x39'*4, 'r'),
        Region('native_inbox_output', inbox, bytes((fill,))*size, 'w', True),
        Region('inbox_guard_after', inbox+size, b'\x93'*4, 'r')))
    state.regs['pc'] = spec['load']
    result = state.run({spec['loaded']}, limit=20)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == spec['loaded']
            and state.regs['a2'] == inbox, 'Original inbox-pointer derivation failed')
    # Only the post-gate writer is composed. The gate is not acknowledged and
    # this output is never copied into the live wait as a peer-state claim.
    state.regs['pc'] = spec['clear']
    start = state.steps
    result = state.run({spec['cleared']}, limit=1000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == spec['cleared']
            and state.read(inbox, size) == b'\xff'*size, 'Native inbox writer differs')
    require(state.read(inbox-4, 4) == b'\x39'*4 and state.read(inbox+size, 4) == b'\x93'*4,
            'Inbox write extent differs')
    proof.update(inbox=hex(inbox), inbox_bytes=size, count=count,
        writer_entry=hex(spec['clear']), writer_stop=hex(spec['cleared']),
        writer_native_instructions=state.steps-start, output_sha256=sha(state.read(inbox, size)),
        inbox_guards_preserved=True, native_conditional_inbox_writer=True,
        diagnostic_excerpt_composition=True, live_inbox_contents_proven=False)
    return proof, data


def initialize_binding(state, image, cpu=1):
    """Admit only a native binding output; deliberately leave inbox unmapped."""
    require(Path(penf_emulator.ENGINE).resolve() == CORRECTED.resolve(), 'Wrong engine')
    proof, data = _case(image, cpu, 0xA5, inbox_writer=False)
    slot = int(proof['slot'], 16)
    require(not any(r.address < slot+4 and slot < r.address+len(r.data) for r in state.regions),
            'Foreign slot overlaps existing state')
    before = dict(state.regs)
    state.regions.append(Region(f'native_cpu{cpu}_binding', slot, data, 'r'))
    require(state.regs == before, 'Output transfer changed current CPU registers')
    return dict(**proof, binding_transferred_bytes=4, inbox_transferred_bytes=0,
                physical_peer_lifecycle_proven=False)


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    manifest = json.loads(MANIFEST.read_text())
    original_engine = sha(ENGINE.read_bytes())
    require(sha(CORRECTED.read_bytes()) == manifest['output_sha256'] and
            original_engine == manifest['stock_engine_sha256'], 'Engine identity differs')
    with patch.object(penf_emulator, 'ENGINE', CORRECTED):
        cases = [_case(image, cpu, fill)[0] for cpu in (1, 2) for fill in (0xA5, 0x5A)]
    require(sha(ENGINE.read_bytes()) == original_engine, 'Default engine changed')
    return dict(probe_completed=True, passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        cases=cases, camera_accessed=False, firmware_exported=False,
        full_foreign_cpu_startup_proven=False, live_peer_lifecycle_proven=False,
        physical_inbox_contents_proven=False,
        limits=['Native guarded per-CPU binding plus separate ROM-pointer and post-gate writer excerpts.',
                'The common initializer, gate admission/release and scheduler are not executed.',
                'Native cold-start FF output does not prove a running peer inbox is empty.'],
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
            (Path(__file__), ROOT/'e120_lab/runtime.py', ROOT/'e120_lab/native_probe.py',
             ROOT/'tools/penf_boot_emulator.py', ROOT/'tools/penf_emulator.py', CORRECTED, MANIFEST)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    result = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(passed=result['passed'], cases=len(result['cases']),
                         live_peer_lifecycle_proven=False)))


if __name__ == '__main__':
    main()
