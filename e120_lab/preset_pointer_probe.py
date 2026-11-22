"""Native check for the fenykl Muted-table redirection: descriptor pointer -> recipe copy.

SPDX-License-Identifier: MIT

The planned fenykl plugin does not edit firmware bytes. It stores one aligned
word: the Muted (key 3, sRGB) descriptor word 0x60600cf8 that points at the H/S/L
table 0x605eeff0 is pointed at a private copy with recipe coefficients. This
probe runs the original E120 1.4 configuration builder with exactly that change
and requires that only the H/S/L output fields follow the copy, that the stock
pointer gives the stock configuration back, and that other modes are untouched.
Emulator evidence only; no camera, no firmware export.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import require, select_e120, sha
from e120_lab.native_probe import BASE, TABLE, MAIN_SHA, memory, select_descriptor
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data

DESCRIPTOR_WORD = 0x60600CF8
COPY = 0x6005E800          # inside the unused 0xFF boot1 padding (stand-in for the plugin's buffer)
TABLE_BYTES = 3088         # 12 records (336) + LUT sources up to +2832+256, read relative to the table
OUTPUT_FIELDS = 0x20C + 676  # packed H/S/L output records (24 bytes each, fields +18/+20/+22)


def redirected(image, coefficients):
    """Image with a recipe copy at COPY and the Muted descriptor pointing at it."""
    require(sha(image) == MAIN_SHA, 'Requires exact E120 1400 main')
    require(struct.unpack_from('<I', image, DESCRIPTOR_WORD - BASE)[0] == TABLE, 'Unexpected descriptor')
    require(set(image[COPY - BASE:COPY - BASE + TABLE_BYTES]) == {0xFF}, 'Copy area is not free padding')
    out = bytearray(image)
    table = bytearray(image[TABLE - BASE:TABLE - BASE + TABLE_BYTES])
    for record, (h, s, l) in coefficients.items():
        struct.pack_into('<3h', table, record * 28 + 12, h, s, l)
    out[COPY - BASE:COPY - BASE + len(table)] = table
    struct.pack_into('<I', out, DESCRIPTOR_WORD - BASE, COPY)
    return bytes(out)


def hsl_fields(configuration):
    return [struct.unpack_from('<3h', configuration, OUTPUT_FIELDS + r * 24 + 18) for r in range(12)]


def configure(image, runtime, request, job):
    result = p.configure(image, request, 0xFFFFFFFF, job, initialized_runtime=runtime)
    p.returned(result)
    return memory(result, 'configuration')


def run(stock, coefficients):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    helpers, _ = p.load_helpers(image)
    runtime, _ = startup_data(image)
    changed = redirected(image, coefficients)
    stock_rows = [struct.unpack_from('<3h', image, TABLE - BASE + r * 28 + 12) for r in range(12)]
    cases = []
    for key, fmt in ((3, 0x100), (3, 0x200), (2, 0x100)):
        request, job = p.pack(image, helpers, p.job_fixture(key, 0, fmt))
        descriptor, table = select_descriptor(changed, request)
        baseline = configure(image, runtime, request, job)
        actual = configure(changed, runtime, request, job)
        if key == 3:
            require(descriptor == DESCRIPTOR_WORD and table == COPY, 'Muted did not select the copy')
            want = [coefficients.get(r, stock_rows[r]) for r in range(12)]
            require(hsl_fields(baseline) == stock_rows, 'Stock output fields differ from the stock table')
            require(hsl_fields(actual) == want, 'Recipe coefficients did not reach the configuration')
            in_hsl = lambda i: OUTPUT_FIELDS <= i < OUTPUT_FIELDS + 12 * 24 and (i - OUTPUT_FIELDS) % 24 >= 18
            words = sorted({i & ~3 for i, (a, b) in enumerate(zip(baseline, actual)) if a != b and not in_hsl(i)})
            moved = []
            for w in words:
                old, new = struct.unpack_from('<I', baseline, w)[0], struct.unpack_from('<I', actual, w)[0]
                require(TABLE <= old < TABLE + TABLE_BYTES and new == old - TABLE + COPY,
                        f'Unexpected change at configuration +{w:#x}: {old:#x} -> {new:#x}')
                moved.append(dict(offset=hex(w), stock=hex(old), copy=hex(new)))
        else:
            require(actual == baseline, 'A mode without the Muted descriptor changed')
        cases.append(dict(key=key, format=hex(fmt), descriptor=hex(descriptor), table=hex(table),
                          changed_bytes=sum(a != b for a, b in zip(baseline, actual)),
                          relocated_pointers=moved if key == 3 else []))
    # Restoring the stock word must give the stock configuration back.
    restored = bytearray(changed)
    struct.pack_into('<I', restored, DESCRIPTOR_WORD - BASE, TABLE)
    request, job = p.pack(image, helpers, p.job_fixture(3, 0, 0x100))
    require(configure(bytes(restored), runtime, request, job) == configure(image, runtime, request, job),
            'Restored pointer does not give the stock configuration')
    return dict(passed=True, descriptor_word=hex(DESCRIPTOR_WORD), stock_table=hex(TABLE), copy=hex(COPY),
                coefficients={str(k): v for k, v in coefficients.items()}, cases=cases,
                restore_gives_stock=True, camera_accessed=False, firmware_exported=False,
                limits=['Emulator: configuration builder only, no ISP/pixel output.',
                        'The plugin buffer address and uncached alias are not modelled; COPY stands in.',
                        'Whether the camera rebuilds the configuration per shot is not shown here.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    # Deliberately different values in every usable record (2..10); records 0/1 left stock.
    coefficients = {r: (100 * r - 500, -40 - 5 * r, 3 * r - 15) for r in range(2, 11)}
    report = run(args.stock.read_bytes(), coefficients)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=report['cases'])))


if __name__ == '__main__':
    main()
