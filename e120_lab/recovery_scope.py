"""Bound native updater independence after entry; no physical recovery claim.

SPDX-License-Identifier: MIT
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import Region, TABLE, ENGINE
from e120_lab import update_probe, release_candidate
from e120_lab.runtime import E120State


class WithoutColorTable(E120State):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        regions = []
        for region in self.regions:
            end = region.address + len(region.data)
            if region.address <= TABLE < TABLE + 3028 <= end:
                regions.append(Region(region.name + "_before_color", region.address,
                                      region.data[:TABLE - region.address], region.permissions))
                regions.append(Region(region.name + "_after_color", TABLE + 3028,
                                      region.data[TABLE + 3028 - region.address:], region.permissions))
            else:
                regions.append(region)
        self.regions = regions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    _, blocks = select_e120(args.stock.read_bytes())
    image = release_candidate.make(blocks[0].payload)
    control = update_probe.synthetic_block(kind=0x100, model=0x1200, address=0x40300000)
    original_class = update_probe.E120State
    try:
        update_probe.E120State = WithoutColorTable
        report, _ = update_probe.probe(image, control)
    finally:
        update_probe.E120State = original_class
    require(report["returned"] and report["result"] == 0 and len(report["writes"]) == 1, "Updater depends on excluded table")
    output = {"passed": True, "excluded_runtime_range": [hex(TABLE), hex(TABLE + 3028)],
              "runtime_candidate_main_sha256": sha(image), "native_probe": report,
              "scope": "Starts at updater function with synthetic caller/package; never demonstrates OK-button entry, failed-boot recovery or NAND restoration",
              "physical_recovery_proven": False,
              "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                                (Path(__file__), ROOT / "e120_lab/update_probe.py", ROOT / "e120_lab/runtime.py", ENGINE)}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(output, indent=2) + "\n")
    print(json.dumps({"passed": True, "physical_recovery_proven": False}))


if __name__ == "__main__":
    main()
