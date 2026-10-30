"""Inspect every native selector key and its LUT extents. SPDX-License-Identifier: MIT."""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, require, sha
from e120_lab.native_probe import BASE, REQUEST_SIZE, select_descriptor, ENGINE
from e120_lab.release_candidate import FIELD, TABLE


def source_extents(table):
    # Native generic builder 604b96b3..604b9731 and writer widths, in
    # configuration-pointer order. Word/halfword arrays are interleaved;
    # treating the source as four contiguous word arrays was inaccurate.
    return [(table + offset, size) for offset, size in
            ((336,512),(1680,512),(720,512),(1104,256),(2064,512),
             (2448,256),(1296,256),(2640,256),(1488,256),(2832,256))]


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    keys = [struct.unpack_from("<I", image, 0x60601EC4 - BASE + i * 8)[0] for i in range(64)]
    keys = sorted(k for k in keys if k)
    require(len(keys) == len(set(keys)) == 56, "Native selector inventory changed")
    rows = []
    for key in keys:
        for variant, alternate, selector in product((0, 1), (0, 1), (0, 3)):
            request = bytearray(REQUEST_SIZE)
            request[8], request[9] = key >> 24, (key >> 16) & 255
            struct.pack_into("<H", request, 10, key & 0xFFFF)
            request[1063], request[1067], request[1071] = variant, alternate, selector
            descriptor, table = select_descriptor(image, request)
            require(BASE <= table <= BASE + len(image) - 3088, "Table or full upload tail outside supplied main")
            require(not any(start <= FIELD < start + size for start, size in source_extents(table)),
                    "Revised field lies in a selected LUT read")
            affected = table == TABLE
            require(not affected or (key == 3 and variant == 0), f"Unexpected consumer key={key:#x} variant={variant} alternate={alternate} selector={selector} descriptor={descriptor:#x} table={table:#x}")
            rows.append({"key": hex(key), "variant_1063": variant, "alternate_1067": alternate,
                         "selector_1071": selector, "descriptor": hex(descriptor), "table": hex(table),
                         "candidate_coefficient_consumer": affected, "candidate_in_lut_extent": False})
    require(any(r["candidate_coefficient_consumer"] for r in rows), "Positive table consumer missing")
    return {"passed": True, "selector_keys": len(keys), "cases": len(rows), "rows": rows,
            "distinct_tables": sorted({r["table"] for r in rows}), "main_sha256": sha(image),
            "scope": "Native descriptor selector plus static extents qualified by the generic builder and native LUT writer; no full ART pipelines or arbitrary custom descriptors",
            "camera_accessed": False,
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "e120_lab/release_candidate.py", ROOT / "e120_lab/native_probe.py", ENGINE)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "selector_keys": report["selector_keys"], "cases": report["cases"]}))


if __name__ == "__main__":
    main()
