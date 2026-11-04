"""Qualify the original write-only journal marker up to Semaphore54 wait. MIT."""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, ENGINE, Region
from e120_lab.runtime import E120State

ENTRY, WAIT, MARKER = 0x602CA762, 0x60069606, 0x618717FA


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Wrong stock main')
    prefix = bytes.fromhex('8216f1eafcd2f81787618a02f05a14a000')
    require(image[ENTRY-BASE:ENTRY-BASE+len(prefix)] == prefix,
            'Journal marker prefix changed')
    require(image[0x602CA793-BASE:0x602CA79A-BASE].hex() == 'dd73eed9ffe014',
            'Original semaphore call changed')
    cases = []
    for fill in (0xA5, 0x5A):
        state = E120State(image, ENTRY, 0xA0, 12,
            registers={'d0': 2, 'd1': 0xFFFFFFFF}, regions=(
                Region('before_marker_guard', MARKER-1, b'\x69', 'r'),
                Region('journal_marker_output', MARKER, bytes((fill,)), 'w', True),
                Region('after_marker_guard', MARKER+1, b'\x96', 'r'),
            ))
        result = state.run({WAIT}, limit=100)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == WAIT,
                f'Journal prefix stopped before semaphore: {result}')
        require((state.regs['d0'], state.regs['d1'], state.regs['mdr']) ==
                (54, 0xFFFFFFFF, 0x602CA79A), 'Native Semaphore54 tuple differs')
        require(state.read(MARKER, 1) == b'\x02' and
                state.read(MARKER-1, 1) == b'\x69' and state.read(MARKER+1, 1) == b'\x96',
                'Marker write extent/data differs')
        require(not any(e.get('kind') == 'model' for e in state.events), 'A service was modeled')
        cases.append(dict(initial_fill=hex(fill), native_instructions=state.steps,
            marker_output=state.read(MARKER, 1).hex(), output_permissions='w',
            semaphore=state.regs['d0'], timeout=hex(state.regs['d1']),
            wait_return_pc=hex(state.regs['mdr']), sp=hex(state.regs['sp']),
            guards_preserved=True, semaphore_wait_executed=False))
    return dict(probe_completed=True, passed=True, stock_sha256=sha(stock),
        main_sha256=sha(image), entry=hex(ENTRY), stop_pc=hex(WAIT),
        marker=hex(MARKER), cases=cases, camera_accessed=False, firmware_exported=False,
        initial_marker_value_supplied_to_native_code=False,
        semaphore_wait_executed=False, queue_delivered=False, core_returned=False,
        limits=[
            'Isolated original writer prefix. Only marker byte is write-only; adjacent bytes remain read-only guards.',
            'Neither zero initialization, successful semaphore acquisition, queue transport nor reply is supplied.',
            'This output contract does not prove journal ownership/startup, full Myset completion or camera execution.',
        ],
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                       (Path(__file__), ROOT/'e120_lab/runtime.py', ROOT/'e120_lab/native_probe.py',
                        ROOT/'tools/penf_boot_emulator.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    result = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(passed=result['passed'], stop_pc=result['stop_pc'], cases=len(result['cases']))))


if __name__ == '__main__':
    main()
