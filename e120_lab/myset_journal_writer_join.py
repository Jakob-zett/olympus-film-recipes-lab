"""Join the original live Myset journal writer, stopping before Semaphore54. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import myset_repeated_exposure_probe as repeated
from e120_lab import myset_native_slot_join as slots
from e120_lab import myset_display_rpc as rpc
from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import Region


class WaitBoundary(Exception):
    """An observed native stop, never a substitute firmware return."""


def run(stock):
    baseline_path = ROOT/'e120_lab/evidence/myset-rpc-frame.json'
    writer_path = ROOT/'e120_lab/evidence/journal-wait-front.json'
    baseline = json.loads(baseline_path.read_text())
    writer = json.loads(writer_path.read_text())
    sources = {}
    for report in (baseline, writer):
        for name, expected in report['source_sha256'].items():
            require(sha((ROOT/name).read_bytes()) == expected, f'Stale source: {name}')
        sources.update(report['source_sha256'])
    require(writer['passed'] and not writer['semaphore_wait_executed'], 'Writer scope changed')
    captured = {}
    original = slots.live.ExposureLock

    class WriterObserver(original):
        def run_until(self, state, stops, limit):
            result = super().run_until(state, stops, limit)
            fault = result.get('fault') or {}
            if state.regs['pc'] != 0x602CA76E or fault.get('address') != 0x618717FA:
                return result
            require(not captured and result['status'] == 'memory_fault', 'Unexpected writer frontier')
            require({k: hex(v) for k, v in state.regs.items()} == baseline['boundary_registers'],
                    'Live journal register frame differs from the qualified capture')
            stack = state.read(state.regs['sp'], 512)
            require(stack.hex() == baseline['boundary_stack']['hex'], 'Live journal stack differs')
            marker = 0x618717FA
            require(not any(r.address <= marker < r.address+len(r.data) for r in state.regions),
                    'Journal byte already has an owner in this fixture')
            analysis_input = dict(baseline,
                boundary_registers={k: hex(v) for k, v in state.regs.items()},
                boundary_stack=dict(address=hex(state.regs['sp']), hex=stack.hex()),
                exposure_semaphore_events=list(self.exposure_events), full_prestage_returned=False)
            identity = rpc.analyze(stock, analysis_input)
            # Admit only the previously qualified output byte. It cannot be
            # read, and no neighboring RAM or semaphore result is supplied.
            state.regions.append(Region('live_journal_marker_output', marker, b'\xa5', 'w', True))
            before = state.steps
            next_result = state.run({0x60069606}, limit=100)
            require(next_result['status'] == 'breakpoint' and state.regs['pc'] == 0x60069606,
                    f'Live journal did not reach native wait: {next_result}')
            require((state.regs['d0'], state.regs['d1'], state.regs['mdr']) ==
                    (54, 0xFFFFFFFF, 0x602CA79A), 'Live semaphore tuple differs')
            require(state.read(marker, 1) == b'\x02', 'Original live marker output differs')
            prior_sp = int(baseline['boundary_stack']['address'], 16)
            require(state.regs['sp'] == prior_sp-20 and
                    state.read(prior_sp, 4) == struct.pack('<I', 0x602CA79A) and
                    state.read(prior_sp+4, 508) == stack[4:],
                    'Native wait CALL frame or untouched caller bytes differ')
            captured.update(rpc_frame_analysis=identity, marker_output='02',
                output_permissions='w', native_writer_instructions=state.steps-before,
                native_wait_call_frame_verified=True,
                stop_pc=hex(state.regs['pc']), native_boundary_registers={k: hex(v) for k, v in state.regs.items()},
                native_wait_stack=dict(address=hex(state.regs['sp']), hex=state.read(state.regs['sp'], 256).hex()),
                exposure_semaphore_events=list(self.exposure_events),
                exposure_semaphore_held=self.exposure_held, record_lock_held=self.held)
            raise WaitBoundary()

    with patch.object(slots.live, 'ExposureLock', WriterObserver):
        try:
            repeated.run(stock)
        except WaitBoundary:
            pass
        else:
            raise ValueError('Expected native wait boundary was not observed')
    require(captured and captured['exposure_semaphore_held'] is None and
            captured['record_lock_held'] is None, 'Prior locks were not released')
    for path in (Path(__file__), baseline_path, writer_path):
        sources[str(path.relative_to(ROOT))] = sha(path.read_bytes())
    return dict(probe_completed=True, passed=False, stock_sha256=sha(stock),
        main_sha256=baseline['main_sha256'], core_entry='0x602991f1', **captured,
        semaphore_wait_executed=False, semaphore_result_supplied=False,
        queue_delivered=False, reply_delivered=False, core_returned=False, full_myset_returned=False,
        camera_accessed=False, firmware_exported=False, source_sha256=sources,
        limits=['Actual live Core frame matches the independently captured frame before admitting one write-only output.',
                'Only the original marker write and ROM-ID selection execute; the native semaphore wait is not entered.',
                'No journal zero initialization, semaphore count, acknowledgement, reply or queue success is supplied.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    result = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ('probe_completed', 'passed', 'stop_pc', 'marker_output',
                                           'native_writer_instructions', 'semaphore_wait_executed')}))


if __name__ == '__main__':
    main()
