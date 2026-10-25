"""Exact-stock E120/PEN-F comparison; candidate locations are not executable proof.

SPDX-License-Identifier: MIT
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import (ROOT, PENF_SHA, PENF_TABLE_OFFSET, TABLE_SIZE, inventory,
                         validate_stock, select_e120, exact_matches, sha, require)

BASE_HYPOTHESIS = 0x60021020


def compare(stock, reference):
    entry, e120 = select_e120(stock)
    penf_entry = next(e for e in inventory() if e["sha256"] == PENF_SHA)
    penf = validate_stock(reference, penf_entry)
    profile = json.loads((ROOT / "analysis/profile_tables/profile-tables.json").read_text())
    require(profile["source_sha256"] == sha(penf[0].payload), "Wrong profile evidence source")
    addresses = sorted({int(r["table"], 0) for r in profile["generic_descriptors"]}
                       | {BASE_HYPOTHESIS + PENF_TABLE_OFFSET})
    tables = []
    for address in addresses:
        table = penf[0].payload[address - BASE_HYPOTHESIS:address - BASE_HYPOTHESIS + TABLE_SIZE]
        require(len(table) == TABLE_SIZE, "Reference outside main")
        matches = []
        for block in e120:
            for offset in exact_matches(block.payload, table):
                # Only candidate references under the supplied flat main mapping.
                pointers = exact_matches(e120[0].payload, struct.pack("<I", BASE_HYPOTHESIS + offset)) if block.index == 0 else []
                matches.append({"component": block.index, "decoded_offset": hex(offset),
                                "flat_mapping_address_hypothesis": hex(BASE_HYPOTHESIS + offset) if block.index == 0 else None,
                                "pointer_candidate_main_offsets": [hex(p) for p in pointers]})
        tables.append({"penf_address": hex(address), "table_sha256": sha(table),
                       "penf_color_table": address == BASE_HYPOTHESIS + PENF_TABLE_OFFSET,
                       "e120_matches": matches})
    code = []
    for start, size, name in [(0x604f747f, 32, "HSL selector prefix"),
                              (0x604b5006, 64, "coefficient writer prefix")]:
        reference_bytes = penf[0].payload[start - BASE_HYPOTHESIS:start - BASE_HYPOTHESIS + size]
        code.append({"name": name, "penf_address": hex(start), "bytes": size,
                     "sha256": sha(reference_bytes),
                     "e120_main_offsets": [hex(p) for p in exact_matches(e120[0].payload, reference_bytes)]})
    return {"schema_version": 1, "stock_sha256": sha(stock), "reference_sha256": sha(reference),
            "e120_main_sha256": sha(e120[0].payload), "penf_main_sha256": sha(penf[0].payload),
            "tables": tables, "code_prefix_candidates": code,
            "matched_reference_tables": sum(bool(t["e120_matches"]) for t in tables),
            "runtime_mapping_assumption": hex(BASE_HYPOTHESIS),
            "limits": ["Exact byte matches only; caller identity and reachability require disassembly/native tests.",
                       "No match does not prove absence of a different COLOR/HSL implementation.",
                       "Flat main addresses are hypotheses until the section loading contract is established."],
            "camera_accessed": False, "firmware_modified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.stock.read_bytes(), args.reference.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"matched_reference_tables": report["matched_reference_tables"],
                      "report": str(args.out / "report.json")}, indent=2))


if __name__ == "__main__":
    main()
