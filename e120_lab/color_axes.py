"""Measure E120 H/S/L record independence, including adjacent LUT contamination.

SPDX-License-Identifier: MIT
Raw witness values only; no color names, pixel emulator, recipe or firmware export.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (BASE, TABLE, MAIN_SHA, ENGINE, memory,
                                 differences, select_descriptor)
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data, lut_ranges
from e120_lab.profile_audit import source_extents
from e120_lab.qualification import upload

AXES = {"h": (12, 18), "s": (14, 20), "l": (16, 22)}


def mutate(image, edits):
    require(sha(image) == MAIN_SHA, "Requires exact E120 1400 main")
    out = bytearray(image)
    seen = set()
    for record, axis, delta in edits:
        require(type(record) is int and 0 <= record < 12, "Record outside 0..11")
        require(axis in AXES, "Unknown coefficient axis")
        require(type(delta) is int and delta in (-17, 17), "Unreviewed raw witness delta")
        require((record, axis) not in seen, "Duplicate coefficient edit")
        seen.add((record, axis))
        offset = TABLE - BASE + record * 28 + AXES[axis][0]
        value = struct.unpack_from('<h', image, offset)[0] + delta
        require(-32768 <= value <= 32767, "Coefficient overflow")
        struct.pack_into('<h', out, offset, value)
    return bytes(out)


def expected_configuration(original, edits):
    out = bytearray(original)
    for record, axis, delta in edits:
        offset = 0x20C + 676 + record * 24 + AXES[axis][1]
        struct.pack_into('<h', out, offset, struct.unpack_from('<h', out, offset)[0] + delta)
    return bytes(out)


def configured(image, runtime, request, job, previous=None):
    result = p.configure(image, request, 0xFFFFFFFF, job,
                         previous=previous, initialized_runtime=runtime)
    p.returned(result)
    return memory(result, 'configuration'), result


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    helpers, _ = p.load_helpers(image)
    runtime, _ = startup_data(image)
    records = [image[TABLE-BASE+i*28:TABLE-BASE+(i+1)*28] for i in range(12)]
    require(records[11] == bytes(28) and all(any(x[:12]) for x in records[:11]),
            "Expected 11 nonempty records and zero record 11")
    cases, banks = [], []
    for fmt in (0x100, 0x200):
        request, job = p.pack(image, helpers, p.job_fixture(3, 0, fmt))
        descriptor, table = select_descriptor(image, request)
        require(table == TABLE, "Target table changed")
        gain_pointers = struct.unpack_from('<12I', image, descriptor-BASE+4)
        require(all(struct.unpack_from('<11H', image, at-BASE) == (256,)*11
                    for at in gain_pointers), "Identity gain assumption invalid")
        baseline, result = configured(image, runtime, request, job)
        require([(row['source'],row['bytes']) for row in lut_ranges(baseline)] ==
                source_extents(table), 'Static extents disagree with native LUT pointers/widths')
        for record, axis, delta in product(range(12), AXES, (-17, 17)):
            edits = [(record, axis, delta)]
            changed = mutate(image, edits)
            actual, rr = configured(changed, runtime, request, job)
            require(actual == expected_configuration(baseline, edits),
                    "Single coefficient escaped its packed destination")
            register_delta = {k:[v, rr['registers'][k]] for k,v in result['registers'].items()
                              if v != rr['registers'][k]}
            # Last multiply in the loop: negative L in the normally empty last
            # record leaves a signed high product word in caller-clobbered MDRQ.
            expected_delta = {'mdrq':[0, 0xFFFFFFFF]} if (record, axis, delta) == (11, 'l', -17) else {}
            require(register_delta == expected_delta and
                    memory(result, 'context') == memory(rr, 'context') and
                    memory(result, 'job') == memory(rr, 'job') and
                    result['completed'] == rr['completed'], "Configuration side effect")
            cases.append(dict(record=record, axis=axis, raw_delta=delta,
                              format=hex(fmt), changed_offsets=differences(baseline, actual),
                              register_delta=register_delta))
            if fmt == 0x200 and delta == 17:
                for bank in (0, 1):
                    data = p.register_prefix(changed, request, actual, memory(rr, 'context'), bank)
                    require(data[728:1020] == actual[0x20C+676:0x20C+968],
                            "Native coefficient-bank copy differs")
                    banks.append(dict(record=record, axis=axis, bank=bank, exact_copy=True))

    # Re-evaluate the complete native selector inventory, not just ordinary modes.
    keys = sorted(struct.unpack_from('<I', image, 0x60601EC4-BASE+i*8)[0]
                  for i in range(64))
    keys = [key for key in keys if key]
    require(len(keys) == len(set(keys)) == 56, "Selector inventory differs")
    consumers, table_owners = [], {}
    for key, variant, alternate, selector in product(keys, (0, 1), (0, 1), (0, 3)):
        req = bytearray(p.REQUEST_SIZE)
        req[8], req[9] = key >> 24, (key >> 16) & 255
        struct.pack_into('<H', req, 10, key & 65535)
        req[1063], req[1067], req[1071] = variant, alternate, selector
        _, table = select_descriptor(image, req)
        require(BASE <= table <= BASE+len(image)-3088, "Source table out of bounds")
        owner = dict(key=hex(key), variant=variant, alternate=alternate, selector=selector)
        table_owners.setdefault(table, []).append(owner)
        if table == TABLE:
            require(key == 3 and variant == 0, "Unexpected target table consumer")
            consumers.append(owner)
    overlaps = []
    for record, axis in product(range(12), AXES):
        field = TABLE + record*28 + AXES[axis][0]
        for table, owners in table_owners.items():
            if any(field < start+length and field+2 > start
                   for start, length in source_extents(table)):
                overlaps.append(dict(record=record, axis=axis, table=hex(table), owners=owners))
    require({(r['record'], r['axis']) for r in overlaps} ==
            {(r, a) for r in (0, 1) for a in AXES}, "Unexpected LUT overlap set")

    # Native witness: all six colliding fields reach a neighboring LUT upload.
    dangerous = [(r, a, 17) for r in (0, 1) for a in AXES]
    changed = mutate(image, dangerous)
    request, job = p.pack(image, helpers, p.job_fixture(2, 1, 0x200))
    baseline, result = configured(image, runtime, request, job)
    other, rr = configured(changed, runtime, request, job)
    require(other == baseline, "Neighbor configuration unexpectedly changed")
    wa = upload(image, request, baseline, memory(result, 'context'), job, 0)
    wb = upload(changed, request, other, memory(rr, 'context'), job, 0)
    require(wa['coeff'] == wb['coeff'] and wa['lut'] != wb['lut'],
            "Missing native neighboring LUT contamination witness")
    collision = dict(mode=2, variant=1, edits=dangerous,
                     changed_lut_offsets=differences(wa['lut'], wb['lut']))

    # A combined vector avoids both colliding records and the empty geometry.
    # It is arbitrary witness data, explicitly not a Classic Chrome recipe.
    edits = [(r, a, 17 if (r+i)%2 else -17)
             for r in range(2, 11) for i, a in enumerate(AXES)]
    changed = mutate(image, edits)
    combinations, reused = [], []
    for mode, variant, fmt in product(range(1, 6), (0, 1), (0x100, 0x200)):
        request, job = p.pack(image, helpers, p.job_fixture(mode, variant, fmt))
        baseline, result = configured(image, runtime, request, job)
        actual, rr = configured(changed, runtime, request, job)
        wanted = expected_configuration(baseline, edits) if (mode, variant) == (3, 0) else baseline
        require(actual == wanted, "Combined edits affected other config fields/modes")
        if fmt == 0x200:
            for bank in (0, 1):
                wa = upload(image, request, baseline, memory(result, 'context'), job, bank)
                wb = upload(changed, request, actual, memory(rr, 'context'), job, bank)
                require(wa['lut'] == wb['lut'], "Combined vector altered a LUT")
                require(wb['coeff'][728:1020] == actual[0x20C+676:0x20C+968], "Combined register copy")
        combinations.append(dict(mode=mode, variant=variant, format=hex(fmt),
                                 changed_offsets=differences(baseline, actual)))
    for fmt in (0x100, 0x200):
        left = right = bytes(8192)
        for mode in (3, 2, 3, 4, 1, 3):
            req, job = p.pack(image, helpers, p.job_fixture(mode, 0, fmt))
            left, _ = configured(image, runtime, req, job, left)
            right, _ = configured(changed, runtime, req, job, right)
            require(right == (expected_configuration(left, edits) if mode == 3 else left),
                    "Stale combined coefficients after mode change")
            reused.append(dict(mode=mode, format=hex(fmt), changed_offsets=differences(left, right)))
    paths = [Path(__file__), ROOT/'e120_lab/native_probe.py', ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/initialization_probe.py', ROOT/'e120_lab/profile_audit.py',
             ROOT/'e120_lab/qualification.py', ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/lab.py', ROOT/'tools/penf_emulator.py',
             ROOT/'tools/penf_boot_emulator.py', ENGINE]
    return dict(passed=True, main_sha256=sha(image), stock_sha256=sha(stock),
                table=hex(TABLE), record_count=12, nonzero_geometry_records=11,
                empty_record=11, native_gain=256, gain_divisor=256,
                raw_hsl_records=[struct.unpack_from('<3h', r, 12) for r in records],
                source_axis_offsets={k:v[0] for k,v in AXES.items()},
                packed_axis_offsets={k:v[1] for k,v in AXES.items()},
                single_axis_cases=cases, coefficient_bank_cases=banks,
                selector_cases=448, table_consumers=consumers, lut_collisions=overlaps,
                native_collision_witness=collision, combined_edits=edits,
                combined_cases=combinations, reused_cases=reused,
                camera_accessed=False, firmware_exported=False, pixels_validated=False,
                limits=['Coefficients are signed raw fields, not degrees, percentages or calibrated recipe values.',
                        'Record numbers are not validated E120 color names; record 11 has zero geometry.',
                        'Independent packed fields do not establish independent or non-overlapping pixel response.',
                        'Records 0/1 contaminate adjacent LUT transfers; direct edits there are rejected.',
                        'Combined vector is an offline witness in existing internal mode 3, not a new saved profile.',
                        'LUT writes target emulator RAM; qualification.upload models two resource-lock services.',
                        'No ISP pixel execution, image-quality judgment, hardware placement or load qualification.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=True, single_axis_cases=len(report['single_axis_cases']),
                         combined_cases=len(report['combined_cases']),
                         colliding_records=[0,1], pixels_validated=False)))


if __name__ == '__main__':
    main()
