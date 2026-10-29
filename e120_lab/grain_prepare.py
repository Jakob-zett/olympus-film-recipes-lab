"""Execute grain preparation through native configuration, stopping before submit.

SPDX-License-Identifier: MIT
No peripheral banks or target pixels are mapped. The actual builder request,
native context and original E120 preparation/configuration code are retained.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.grain_source import builder_prefix, directory_state, until, ASSET_SHA
from e120_lab.grain_context import bind, POOL, STRIDE
from e120_lab.native_probe import ENGINE
from e120_lab.pipeline_probe import load_helpers
from e120_lab.initialization_probe import startup_data, DATA_RAM


def prepare(state, report, runtime, *, observer=None):
    context = struct.unpack('<I', state.read(state.regs['a0'], 4))[0]
    request = struct.unpack('<I', state.read(context + 4, 4))[0]
    before = state.read(request, 624)
    other = state.read(POOL + STRIDE, STRIDE)
    start = state.steps
    require(until(state, {0x604B500E, 0x6046AC67}) == 0x604B500E,
            'Native grain preparation did not reach configuration')
    require(state.regs['a0'] == context, 'Configuration uses a different context')
    state.ram('native_startup_data', DATA_RAM, runtime)
    require(until(state, {0x6046AC67, 0x60477F4C}) == 0x6046AC67,
            'Unexpected submission before preparation returned')
    require(state.regs['d0'] == 0, 'Native preparation returned an error')
    require(state.read(POOL + STRIDE, STRIDE) == other, 'Occupied pool slot changed')
    require(sha(state.read(0x20000000, 1536*1536)) == ASSET_SHA,
            'Preparation modified the source texture')
    after = state.read(request, 624)
    require(before == after, 'Preparation changed its original image request')
    report['preparation'] = dict(native_instructions=state.steps-start,
        return_site='0x6046ac67', return_code=0, native_configuration_executed=True,
        request_unchanged=True, source_texture_unchanged=True,
        occupied_slot_unchanged=True,
        configuration_sha256=sha(state.read(POOL+524, 5212)),
        pool_control_words=[hex(v) for v in struct.unpack('<40I',state.read(POOL,160))],
        context_sha256=sha(state.read(context,192)),
        target_pixels_mapped=False, peripheral_banks_mapped=False,
        submitted=False, completed_pixels=False)
    return observer(state, report) if observer is not None else report


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    regions, _ = directory_state(image, blocks)
    helpers, _ = load_helpers(image)
    runtime, provenance = startup_data(image)
    cases = []
    for cached in (False,True):
        for fmt in (2,3,4):
            cases.append(builder_prefix(image,blocks,regions,helpers,fmt,
                observer=lambda s,r:bind(s,r,cached,native_ids=True,
                    observer=lambda s,r:prepare(s,r,runtime))))
    for index in range(3):
        require(cases[index]['preparation']['configuration_sha256'] ==
                cases[index+3]['preparation']['configuration_sha256'],
                'Free/cached pool preparation differs')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        cases=cases,startup_data_provenance=provenance,
        limits=['Inherited explicit CPU/task/lock/availability/storage/allocation scenarios remain.',
                'Native identifier allocator uses a scoped manual-backed BSCH correction.',
                'Successful native preparation is not peripheral submission, pixel execution or visual grain validation.',
                'No independent strength/size control or profile storage is implemented by this probe.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_context.py',ROOT/'e120_lab/instructions.py',
             ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/grain_dispatch.py',
             ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),pixels_executed=False)))


if __name__ == '__main__':main()
