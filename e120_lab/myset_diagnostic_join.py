"""Bounded live Myset join with the qualified diagnostic reset attached.

This adds only the original default-off diagnostic reset to the already
bounded slot/output join.  It does not enable the diagnostic path or invent
input, queue, sensor, or hardware results.
"""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import penf_emulator

from e120_lab import myset_native_slot_join as slot_join
from e120_lab.exposure_diagnostics import initialize as diagnostic_initialize
from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import ENGINE


CORRECTED_ENGINE = ROOT / "generated/mulqu-engine/penf-mn103-corrected"
MANIFEST = ROOT / "generated/mulqu-engine/manifest.json"


def run(stock):
    stock_sha = sha(stock)
    corrected_sha = sha(CORRECTED_ENGINE.read_bytes())
    default_sha = sha(ENGINE.read_bytes())
    manifest = json.loads(MANIFEST.read_text())
    require(corrected_sha == manifest["output_sha256"], "Corrected engine hash differs from manifest")
    require(default_sha == manifest["stock_engine_sha256"], "Default engine changed")
    require(CORRECTED_ENGINE.resolve() != ENGINE.resolve(), "Experimental engine must be separate")

    diagnostic_proof = {}
    original_initialize = slot_join.live.exposure_initialize

    def composed_initialize(state, image, *args, **kwargs):
        result = original_initialize(state, image, *args, **kwargs)
        proof = diagnostic_initialize(state, image)
        diagnostic_proof.update(proof)
        return dict(original=result, exposure_diagnostic=proof)

    slot_join.live.exposure_initialize = composed_initialize
    try:
        with patch.object(penf_emulator, "ENGINE", CORRECTED_ENGINE):
            first = slot_join._join_run(stock, with_outputs=True)
    finally:
        slot_join.live.exposure_initialize = original_initialize

    final = dict(first)
    fault = final.get("fault") or {}
    final.update({
        "continuation": "myset-diagnostic-join-v1",
        "probe_completed": True,
        "passed": final.get("full_myset_returned") is True,
        "experiments": 1,
        "max_experiments": 1,
        "diagnostic_reset_proven": bool(diagnostic_proof),
        "diagnostic_reset": diagnostic_proof,
        "diagnostic_flags_expected": "0000",
        "diagnostic_branch_enabled": False,
        "actual_core_entry": final.get("core_entry"),
        "current_raw": final.get("current_raw"),
        "active_raw": final.get("active_raw"),
        "record_lock_held": final.get("record_lock_held"),
        "exposure_semaphore_held": final.get("exposure_semaphore_held"),
        "fault_address_hex": None if "address" not in fault else hex(fault["address"]),
        "engine_identity": {
            "path": str(CORRECTED_ENGINE.relative_to(ROOT)),
            "sha256": corrected_sha,
            "manifest": str(MANIFEST.relative_to(ROOT)),
            "manifest_sha256": sha(MANIFEST.read_bytes()),
            "default_engine_path": str(ENGINE.relative_to(ROOT)),
            "default_engine_sha256": default_sha,
            "default_engine_unchanged": True,
        },
        "scope": (
            "One original live-message Core path with qualified slot/output join and "
            "qualified diagnostic reset; no diagnostic input, queue delivery, sensor, "
            "registered-object substitution, or hardware response."
        ),
        "experiments_detail": [dict(first)],
    })
    source_hashes = slot_join._source_hashes()
    source_hashes.update({
        str(Path(__file__).relative_to(ROOT)): sha(Path(__file__).read_bytes()),
        "e120_lab/exposure_diagnostics.py": sha(
            (ROOT / "e120_lab/exposure_diagnostics.py").read_bytes()
        ),
    })
    final["source_sha256"] = source_hashes
    final["stock_sha256"] = stock_sha
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new output path")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = run(args.stock.read_bytes())
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report.get(key) for key in (
        "probe_completed", "passed", "stop_pc", "fault", "fault_address_hex",
        "diagnostic_reset_proven", "current_raw", "active_raw",
    )}))


if __name__ == "__main__":
    main()
