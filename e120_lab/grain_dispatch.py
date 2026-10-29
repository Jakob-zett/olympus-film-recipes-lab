"""Native continuation from actual grain builders to processing context binding.

SPDX-License-Identifier: MIT
No successful processing result is modeled. Stops before context acquisition,
or at native failure cleanup in the explicitly modeled guard_nonzero scenario.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, require, sha
from e120_lab.native_probe import ENGINE
from e120_lab.pipeline_probe import load_helpers
from e120_lab.grain_source import directory_state, builder_prefix, until

THREAD_GUARD = 0x60039214
CONTEXT_BIND = 0x60477961
FAILURE_CLEANUP = 0x60482D51


def continue_dispatch(state, report, guard_nonzero):
    request_pointer = state.regs['a0']
    original = state.read(request_pointer, 624)
    start = state.steps
    pc = until(state, {0x60482C79, THREAD_GUARD, CONTEXT_BIND, FAILURE_CLEANUP})
    require(pc == 0x60482C79, 'Expected native operation-token reservation')
    state.skip_service('Successful synthetic operation-token reservation', 1)
    pc = until(state, {THREAD_GUARD, CONTEXT_BIND, FAILURE_CLEANUP})
    require(pc == THREAD_GUARD, 'Dispatcher did not reach the reviewed thread-state guard query')
    state.skip_service('Processing thread-state guard query; explicit scenario', int(guard_nonzero))
    pc = until(state, {THREAD_GUARD, CONTEXT_BIND, FAILURE_CLEANUP})
    expected = FAILURE_CLEANUP if guard_nonzero else CONTEXT_BIND
    require(pc == expected, 'Unexpected processing dispatch branch')
    current = state.read(request_pointer, 624)
    # The native wrapper installs its callback and operation owner. Source,
    # destination, stage, kind and all remaining request bytes must survive.
    require(current[8:] == original[8:], 'Image request data changed during dispatch')
    callback, owner = struct.unpack_from('<2I', current)
    require(callback == 0x60487EDF, 'Unexpected native completion callback')
    require(struct.unpack('<I', state.read(owner + 8, 4))[0] == request_pointer,
            'Native owner/request link not established')
    if guard_nonzero:
        require(state.regs['d3'] == 0x9E05, 'Thread-state guard error code was not propagated')
    else:
        require(state.regs['a1'] == request_pointer, 'Context binder received a different request')
        require(state.read(state.regs['a0'], 192) == bytes(192),
                'Context was not initialized by native code')
    report['dispatch'] = dict(guard_nonzero_scenario=guard_nonzero,
        native_instructions=state.steps-start, stop=hex(pc),
        callback=hex(callback), owner_link_valid=True,
        request_data_unchanged=True, native_error='0x9e05' if guard_nonzero else None,
        processing_context_initialized=not guard_nonzero,
        context_acquisition_executed=False, pixel_processing_executed=False)
    return report


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    regions, directories = directory_state(image, blocks)
    helpers, _ = load_helpers(image)
    rows = []
    for guard_nonzero in (False, True):
        for fmt in (2, 3, 4):
            rows.append(builder_prefix(image, blocks, regions, helpers, fmt,
                observer=lambda state, report: continue_dispatch(state, report, guard_nonzero)))
    return dict(passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        cases=rows, directory_provenance=directories,
        limits=['Continues the actual native builder state; no synthetic replacement request.',
                'Storage, allocation and lock models from grain_source remain in effect; operation token is modeled as 1.',
                'Thread-state guard query is modeled in two scenarios; actual camera state is unknown.',
                'Stops before context acquisition or before failure cleanup; no completion/IRQ/pixels.',
                'Correct request dispatch does not establish grain strength or size semantics.'],
        camera_accessed=False, firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(),'Choose a new output path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),pixels_executed=False)))


if __name__ == '__main__':
    main()
