"""Test raw grain-mixer edits independently of final ART tone configuration.

SPDX-License-Identifier: MIT
Synthetic ordering of real routines; pixels and hardware completion are absent.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (CALLER, SP, SAVED, Region, ENGINE, REQUEST, OUTPUT,
                                 CONTEXT, differences)
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
from e120_lab.initialization_probe import startup_data, DATA_RAM
from e120_lab.control_surface import ICM_BUILDER, ICM_OFFSET, grain_upload
from e120_lab.grain_isolated import HOOK, assert_footprint
from e120_lab.grain_detour import injection
from e120_lab.grain_variants import (finalize, context, FINAL_CALLBACK, CURVE_FIELD,
                                    CURVES, OVERRIDE_CURVE)
from e120_lab import pipeline_probe as p


def sequence(image, runtime, key, fmt, fill, override, hook=None):
    # Stock callback fixture supplies descriptors, not processed image data.
    request, _ = finalize(image, key, fmt=fmt)
    request = bytearray(request)
    struct.pack_into('<H', request, 12, 0x100)
    struct.pack_into('<H', request, 576, override)
    ctx = context(request, key)
    regions = [Region('initialized_data', DATA_RAM, runtime),
               Region('request', REQUEST, request, 'rw', True),
               Region('context', CONTEXT, ctx, 'rw', True),
               Region('configuration', OUTPUT, bytes([fill])*8192, 'rw', True),
               Region('job', p.JOB, bytes(0x3A40))]
    if hook is not None:
        regions.append(Region('emulator_only_detour', HOOK, hook, 'rx'))
    state = E120State(image, ICM_BUILDER, 0xF0, 20, {'a0':CONTEXT}, regions)
    result = state.run({CALLER+7}, limit=30000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7 and
            state.regs['sp'] == SP and all(state.regs[k] == v for k,v in SAVED.items()),
            'Mixer builder failed')
    first = state.read(OUTPUT, 8192)
    snapshots = [dict(state.regs)]
    # Fresh ABI frames over preserved memory; deliberately NOT a production
    # capture/scheduler continuation or fake successful pixel-completion call.
    invoke(state, FINAL_CALLBACK, 0, 0, {'a0':p.JOB, 'a1':REQUEST})
    snapshots.append(dict(state.regs))
    expected_request = bytearray(request)
    struct.pack_into('<H', expected_request, 12, 0x101)
    require(state.read(REQUEST, len(request)) == expected_request,
            'Final callback changed more than stage')
    invoke(state, p.CONFIGURE, 0x20, 8, {'a0':CONTEXT})
    snapshots.append(dict(state.regs))
    final = state.read(OUTPUT, 8192)
    require(final[ICM_OFFSET:ICM_OFFSET+164] == first[ICM_OFFSET:ICM_OFFSET+164],
            'Final tone configuration overwrote mixer block')
    curve = struct.unpack_from('<I', final, CURVE_FIELD)[0]
    wanted = OVERRIDE_CURVE if override else CURVES[(key >> 16) & 255]
    require(curve == wanted, 'Wrong final tone curve')
    return dict(first=first, final=final, curve=curve, snapshots=snapshots,
                request=state.read(REQUEST,len(request)), context=state.read(CONTEXT,192),
                steps=state.steps, source_request=bytes(request), source_context=bytes(ctx))


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    runtime, _ = startup_data(image)
    candidates = {value:injection(image,value) for value in (0,512,1024)}
    cases, uploads = [], []
    for variant, fmt, fill, override in product((1,2),(0x300,0x304,0x400),(0,0xA5),(0,0x101)):
        key = 0x01000068 | variant << 16
        baseline = sequence(image,runtime,key,fmt,fill,override)
        for value,(modified,hook) in candidates.items():
            changed = sequence(modified,runtime,key,fmt,fill,override,hook)
            for field in ('request','context','curve','snapshots'):
                require(changed[field] == baseline[field], f'Grain edit changed {field}')
            assert_footprint(baseline['first'], changed['first'], 1, value)
            delta = assert_footprint(baseline['final'], changed['final'], 1, value)
            cases.append(dict(variant=variant,format=hex(fmt),initial_fill=fill,
                              tone_override=hex(override),raw_mixer_value=value,
                              selected_curve=hex(changed['curve']),changed_offsets=delta,
                              tone_and_all_other_configuration_bytes_unchanged=True,
                              registers_equal_at_all_three_returns=True))
            if fmt == 0x304 and fill == 0 and override == 0:
                # Check the stage-0x100 mixer independently in both banks.
                for bank in (0,1):
                    row = grain_upload(modified,changed['source_request'],changed['source_context'],
                                       changed['first'],bank)
                    uploads.append(dict(variant=variant,raw_value=value,**row))
    paths = [Path(__file__), ROOT/'e120_lab/grain_detour.py', ROOT/'e120_lab/grain_isolated.py',
             ROOT/'e120_lab/grain_variants.py', ROOT/'e120_lab/control_surface.py',
             ROOT/'e120_lab/current_settings.py', ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/pipeline_probe.py', ROOT/'e120_lab/native_probe.py',
             ROOT/'e120_lab/initialization_probe.py', ROOT/'e120_lab/lab.py',
             ROOT/'tools/penf_emulator.py', ROOT/'tools/penf_boot_emulator.py', ENGINE]
    return dict(passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
                cases=cases, coefficient_bank_cases=uploads,
                camera_accessed=False, firmware_exported=False, pixels_validated=False,
                independent_visual_grain_strength_proved=False,
                independent_visual_grain_size_proved=False,
                color_preserving_grain_proved=False,
                limits=['Original mixer builder, final callback and tone configuration run in synthetic order with fresh ABI frames and preserved buffers.',
                        'No pixel job was run or falsely completed; this does not qualify actual scheduling or a complete capture.',
                        'Values 0/512/1024 are raw test coefficients, not Off/Weak/Strong or a measured neutral point.',
                        'Tone selectors and remaining configuration bytes stay unchanged; this does not prove constant image contrast after pixel mixing.',
                        'Only existing Grainy Film I/II paths are covered; grain on a Classic Chrome color path is not established.',
                        'The 18-byte detour is host/emulator-only; no camera placement or profile binding is validated.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(),'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),
                         bank_checks=len(report['coefficient_bank_cases']),pixels_validated=False)))


if __name__ == '__main__':
    main()
