"""Observe the exact live Core/display-RPC fault frame without admitting it. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import myset_repeated_exposure_probe as repeated
from e120_lab import myset_native_slot_join as slots
from e120_lab import myset_display_rpc as rpc
from e120_lab.lab import ROOT, require, sha


def run(stock):
    captured = {}
    original = slots.live.ExposureLock

    class FrameObserver(original):
        def run_until(self, state, stops, limit):
            result = super().run_until(state, stops, limit)
            fault = result.get('fault') or {}
            if state.regs['pc'] == 0x602CA76E and fault.get('address') == 0x618717FA:
                require(not captured, 'More than one journal-fault capture')
                registers = dict(state.regs)
                address = fault['address']
                overlaps = [r for r in state.regions
                            if r.address <= address < r.address+len(r.data)]
                captured.update(
                    boundary_registers={k: hex(v) for k, v in registers.items()},
                    boundary_stack=dict(address=hex(registers['sp']),
                                        hex=state.read(registers['sp'], 512).hex()),
                    exposure_semaphore_events=list(self.exposure_events),
                    journal_regions=[dict(name=r.name, address=hex(r.address),
                        size=len(r.data), permissions=r.permissions, alias_of=r.alias_of,
                        fault_byte=r.data[address-r.address:address-r.address+1].hex()) for r in overlaps],
                    state_mutated_by_observer=False,
                )
            return result

    with patch.object(slots.live, 'ExposureLock', FrameObserver):
        report = repeated.run(stock)
    require(captured and report['stop_pc'] == '0x602ca76e', 'Expected live RPC frame absent')
    require(not report['core_returned'] and not report['queue_delivered'], 'Unexpected Core/queue scope')
    report.update(captured)
    # Adapt only the old analyzer's input label; it reads this captured frame,
    # checks original call bytes and never supplies a transport result.
    analysis_input = dict(report, full_prestage_returned=False)
    report['rpc_frame_analysis'] = rpc.analyze(stock, analysis_input)
    report['continuation'] = 'myset-rpc-frame-v1'
    report['passed'] = False
    for path in (Path(__file__), Path(rpc.__file__)):
        report['source_sha256'][str(path.relative_to(ROOT))] = sha(path.read_bytes())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(stop_pc=report['stop_pc'], journal_regions=report['journal_regions'],
                         rpc=report['rpc_frame_analysis'])))


if __name__ == '__main__':
    main()
