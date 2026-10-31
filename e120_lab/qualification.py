"""Qualify the revised E120 data edit through full configuration and LUT writes.

SPDX-License-Identifier: MIT
Peripheral addresses are test RAM; two resource-lock services are modeled.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import CALLER, SP, SAVED, Region, ENGINE, memory, differences, candidate
from e120_lab import pipeline_probe as pipeline, release_candidate as patch
from e120_lab.initialization_probe import startup_data, lut_ranges
from e120_lab.runtime import E120State

LUT_BANKS = (0x9E00A400, 0x9E00CC00)
LOCKS = {0x604BC2FB: "resource-4 lock acquired", 0x604BC31D: "resource-4 lock released"}


def upload(image, request, config, context, owned_job, bank, warm=False, *, extra_regions=()):
    config = bytearray(config)
    struct.pack_into("<I", config, 0, (8, 0x10000)[bank])
    context = bytearray(context)
    context[189] = bank
    tag = 0x12345678
    struct.pack_into("<I", context, 52, tag)
    struct.pack_into("<I", context, 100, 0 if warm else 0xFFFFFFFF)
    state = E120State(image, pipeline.BANK_DISPATCH, 0xF0, 24, {"a0": pipeline.CONTEXT},
        [*extra_regions, Region("configuration", pipeline.OUTPUT, config),
         Region("context", pipeline.CONTEXT, context, "rw", True),
         Region("job", pipeline.JOB, owned_job, "rw", True),
         Region("request", pipeline.REQUEST, request),
         Region("lut_cache", 0xA1C2162C, struct.pack("<2I", *([tag if warm else 0] * 2)), "rw", True),
         *[Region(f"coeff{i}", at, b"\xa5" * 0x500, "w", True) for i, at in enumerate(pipeline.BANKS)],
         *[Region(f"lut{i}", at, b"\xa5" * 0x2800, "w", True) for i, at in enumerate(LUT_BANKS)]])
    hooks = set(LOCKS) | {CALLER + 7}
    for _ in range(8):
        result = state.run(hooks, limit=50000)
        if result["status"] != "breakpoint" or state.regs["pc"] == CALLER + 7:
            break
        state.skip_service(LOCKS[state.regs["pc"]])
    require(state.regs["pc"] == CALLER + 7, f"LUT writer stopped: {result.get('fault')}")
    require(state.regs["sp"] == SP and all(state.regs[k] == v for k, v in SAVED.items()), "Upload ABI mismatch")
    require(state.read(pipeline.BANKS[1 - bank], 0x500) == b"\xa5" * 0x500, "Unselected coefficient bank changed")
    require(state.read(LUT_BANKS[1 - bank], 0x2800) == b"\xa5" * 0x2800, "Unselected LUT bank changed")
    return {"coeff": state.read(pipeline.BANKS[bank], 0x500),
            "lut": state.read(LUT_BANKS[bank], 0x2800), "context": state.read(pipeline.CONTEXT, 192),
            "cache": state.read(0xA1C2162C, 8), "instructions": state.steps}


def run(stock):
    _, blocks = select_e120(stock)
    original = blocks[0].payload
    changed = patch.make(original)
    runtime, initialization = startup_data(original)
    helpers, _ = pipeline.load_helpers(original)
    rows, uploads = [], []
    for mode, variant, fmt in product(range(1, 6), (0, 1), (0x100, 0x200)):
        request, owned = pipeline.pack(original, helpers, pipeline.job_fixture(mode, variant, fmt))
        a = pipeline.configure(original, request, 0xFFFFFFFF, owned, initialized_runtime=runtime)
        b = pipeline.configure(changed, request, 0xFFFFFFFF, owned, initialized_runtime=runtime)
        pipeline.returned(a); pipeline.returned(b)
        old, new = memory(a, "configuration"), memory(b, "configuration")
        expected = [patch.CONFIG_FIELD] if mode == 3 and variant == 0 else []
        require(differences(old, new) == expected, "Revised edit affects unexpected configuration bytes")
        require(a["registers"] == b["registers"] and a["completed"] == b["completed"], "Native control flow changed")
        require(memory(a, "job") == memory(b, "job") and memory(a, "context") == memory(b, "context"), "State changed")
        require(not any(s["source"] <= patch.FIELD < s["source"] + s["bytes"] for s in lut_ranges(old)),
                "Revised field still overlaps a LUT read")
        rows.append({"mode": mode, "variant": variant, "source_format": hex(fmt),
                     "changed_configuration_offsets": expected, "instructions": b["completed"]})
        # Both format classes qualify configuration; uploads cover all tested
        # modes/variants and both banks/cache states using the class-2 output.
        if fmt == 0x200:
            for bank, warm in product((0, 1), (False, True)):
                wa = upload(original, request, old, memory(a, "context"), memory(a, "job"), bank, warm)
                wb = upload(changed, request, new, memory(b, "context"), memory(b, "job"), bank, warm)
                expected_bank = [patch.BANK_FIELD] if expected else []
                require(differences(wa["coeff"], wb["coeff"]) == expected_bank, "Coefficient bank differential escaped field")
                require(wa["lut"] == wb["lut"], "LUT output changed")
                require(wa["context"] == wb["context"] and wa["cache"] == wb["cache"], "Upload cache/context changed")
                uploads.append({"mode": mode, "variant": variant, "bank": bank, "warm_cache": warm,
                                "coefficient_bank": hex(pipeline.BANKS[bank]), "lut_bank": hex(LUT_BANKS[bank]),
                                "changed_coefficient_offsets": expected_bank, "lut_byte_identical": True,
                                "other_banks_untouched": True, "instructions": wb["instructions"]})
    # Positive regression witness: the old record-0 edit really changes the
    # preceding table's long hardware-upload tail for mode 2 / variant 1.
    request, owned = pipeline.pack(original, helpers, pipeline.job_fixture(2, 1, 0x200))
    r = pipeline.configure(original, request, 0xFFFFFFFF, owned, initialized_runtime=runtime)
    old_edit = candidate(original)
    normal = upload(original, request, memory(r, "configuration"), memory(r, "context"), memory(r, "job"), 0)
    old = upload(old_edit, request, memory(r, "configuration"), memory(r, "context"), memory(r, "job"), 0)
    witness = differences(normal["lut"], old["lut"])
    require(bool(witness), "Old-candidate overread witness did not trigger")
    return {"passed": True, "patch": patch.specification(), "main_sha256": sha(original),
            "candidate_main_sha256": sha(changed), "startup_data": initialization,
            "configurations": rows, "uploads": uploads,
            "old_candidate_rejected": {"raw_mode": 2, "variant": 1, "changed_lut_offsets": witness,
                                       "reason": "Record-0 byte is copied in a neighboring mode's LUT tail; visual use remains unknown"},
            "modeled_services": list(LOCKS.values()), "camera_accessed": False, "image_pixels_validated": False,
            "limits": ["Complete selected configuration and register/LUT routines, not full capture scheduling or boot.",
                       "RAM supplies peripheral banks and cache state; resource locks succeed immediately.",
                       "No physical image effect, flash reliability or independent recovery proof."],
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "e120_lab/release_candidate.py", ROOT / "e120_lab/runtime.py",
                               ROOT / "e120_lab/initialization_probe.py", ROOT / "e120_lab/pipeline_probe.py", ENGINE)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"configurations": len(report["configurations"]), "uploads": len(report["uploads"]),
                      "old_candidate_lut_differential": report["old_candidate_rejected"]["changed_lut_offsets"]}))


if __name__ == "__main__":
    main()
