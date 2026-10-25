"""Revised-field reuse and gain controls. SPDX-License-Identifier: MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import memory, differences, ENGINE
from e120_lab import pipeline_probe as p, release_candidate as patch
from e120_lab.initialization_probe import startup_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    _, blocks = select_e120(args.stock.read_bytes())
    image = blocks[0].payload
    altered = patch.make(image)
    runtime, _ = startup_data(image)
    helpers, _ = p.load_helpers(image)
    rows = []
    for fmt in (0x100, 0x200):
        left = right = bytes(8192)
        for mode in (3, 2, 3, 4, 3, 1):
            request, owner = p.pack(image, helpers, p.job_fixture(mode, 0, fmt))
            a = p.configure(image, request, 0xFFFFFFFF, owner, previous=left, initialized_runtime=runtime)
            b = p.configure(altered, request, 0xFFFFFFFF, owner, previous=right, initialized_runtime=runtime)
            p.returned(a); p.returned(b)
            left, right = memory(a, "configuration"), memory(b, "configuration")
            expected = [patch.CONFIG_FIELD] if mode == 3 else []
            require(differences(left, right) == expected, "Stale or unexpected coefficient after reuse")
            rows.append({"kind": "reused_output", "format": hex(fmt), "mode": mode, "changed_offsets": expected})
        for gain in (0, 1280, 1408, 4096, 5000):
            job = bytearray(p.job_fixture(3, 0, fmt))
            struct.pack_into("<H", job, 36 + 268, gain)
            request, owner = p.pack(image, helpers, bytes(job))
            require(struct.unpack_from("<H", request, 1038)[0] == gain, "Native gain input transport differs")
            a = p.configure(image, request, 0xFFFFFFFF, owner, initialized_runtime=runtime)
            b = p.configure(altered, request, 0xFFFFFFFF, owner, initialized_runtime=runtime)
            p.returned(a); p.returned(b)
            left, right = memory(a, "configuration"), memory(b, "configuration")
            require(differences(left, right) == [patch.CONFIG_FIELD], "Gain differential escaped field")
            require(struct.unpack_from("<h", right, patch.CONFIG_FIELD)[0] == patch.AFTER, "Wrong revised coefficient")
            rows.append({"kind": "gain", "format": hex(fmt), "input": gain, "output_coefficient": patch.AFTER})
    report = {"passed": True, "cases": rows, "candidate_main_sha256": sha(altered),
              "camera_accessed": False, "scope": "Native configured outputs, no task scheduling or pixels",
              "source_sha256": {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                                (Path(__file__), ROOT / "e120_lab/release_candidate.py", ROOT / "e120_lab/pipeline_probe.py", ENGINE)}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "cases": len(rows)}))


if __name__ == "__main__":
    main()
