"""Bounded native exposure-slot continuation on the corrected MULQU engine.

This is deliberately a new, scoped probe.  It joins the already qualified
object-default continuation with the independently qualified native exposure
slot initializer.  A second run is admitted only when the first run stops at
one of the already reviewed native output-copy entries; those output buffers
are write-only until the original copy returns.
"""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

# The repository's emulator is intentionally kept under tools/.  Preserve the
# requested PYTHONPATH=. invocation while making that local module explicit.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import penf_emulator

from e120_lab import myset_live_message_probe as live
from e120_lab.exposure_outputs import ExposureOutputs
from e120_lab.exposure_snapshot import initialize as snapshot_initialize
from e120_lab.exposure_slot_state import initialize as slots_initialize
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import ENGINE
from e120_lab.object_parameter_defaults import STATUS, initialize as defaults_initialize


CORRECTED_ENGINE = ROOT / "generated/mulqu-engine/penf-mn103-corrected"
MANIFEST = ROOT / "generated/mulqu-engine/manifest.json"


def _join_run(stock, with_outputs=False):
    """Run the original live continuation with only native slot setup added."""
    original_initialize = live.exposure_initialize
    registration = {}
    attachments = {}
    outputs_holder = {}

    def composed_initialize(state, image, *args, **kwargs):
        result = original_initialize(state, image, *args, **kwargs)
        snapshot = snapshot_initialize(state, image)
        try:
            before = state.read(STATUS, 4)
        except ValueError:
            before = None
        defaults = defaults_initialize(state, image)
        after = state.read(STATUS, 4) if before is not None else None
        if before is not None:
            require(after == before, "Object registration status changed by defaults helper")
        slots = slots_initialize(state, image)
        if with_outputs:
            outputs_holder["outputs"] = ExposureOutputs(state, image)
        registration.update({
            "address": hex(STATUS),
            "mapped": before is not None,
            "before": None if before is None else before.hex(),
            "after": None if after is None else after.hex(),
            "unchanged": before is None or before == after,
        })
        attachments.update(snapshot=snapshot, object_parameter_defaults=defaults,
                          exposure_slots=slots)
        if with_outputs:
            attachments["exposure_outputs_attached"] = True
        return dict(original=result, exposure_snapshot=snapshot,
                    object_parameter_defaults=defaults, exposure_slots=slots)

    original_lock = live.ExposureLock
    lock_patch = None
    if with_outputs:
        class OutputObservingLock(original_lock):
            def run_until(self, state, stops, limit):
                observed = outputs_holder.get("outputs")
                while True:
                    # After a reviewed copy callsite has been entered, do
                    # not stop at another callsite until its original return
                    # ABI has been checked and the pending copy is cleared.
                    expanded = ({observed.pending["return_pc"]}
                                if observed and observed.pending
                                else set(stops) | (observed.stops() if observed else set()))
                    result = super().run_until(state, expanded, limit)
                    if (result.get("status") == "breakpoint" and observed and
                            observed.observe(state.regs["pc"])):
                        continue
                    return result
        lock_patch = patch.object(live, "ExposureLock", OutputObservingLock)
    live.exposure_initialize = composed_initialize
    try:
        if lock_patch:
            with lock_patch:
                result = live.run(stock)
        else:
            result = live.run(stock)
    finally:
        live.exposure_initialize = original_initialize
    require(result.get("probe_completed") is True, "Slot join did not complete bounded probe")
    require(registration.get("unchanged") is True, "Registration status was not preserved")
    result.update({
        "continuation": "myset-native-slot-join-v1",
        "native_slot_initialization_proven": bool(attachments.get("exposure_slots")),
        "snapshot_attached": True,
        "object_defaults_attached": True,
        "exposure_slots_attached": True,
        "registration_status": registration,
        "attachments": attachments,
        "exposure_output_copies": (outputs_holder["outputs"].events
                                    if outputs_holder.get("outputs") else []),
        "camera_accessed": False,
        "usb_accessed": False,
        "sd_accessed": False,
        "firmware_exported": False,
    })
    return result


def _source_hashes(*extra):
    paths = [
        Path(__file__),
        ROOT / "e120_lab/myset_live_message_probe.py",
        ROOT / "e120_lab/myset_message_contract.py",
        ROOT / "e120_lab/myset_recall.py",
        ROOT / "e120_lab/exposure_state.py",
        ROOT / "e120_lab/exposure_snapshot.py",
        ROOT / "e120_lab/object_parameter_defaults.py",
        ROOT / "e120_lab/exposure_slot_state.py",
        ROOT / "e120_lab/exposure_outputs.py",
        ROOT / "e120_lab/pool_startup.py",
        ROOT / "e120_lab/runtime.py",
        ROOT / "e120_lab/native_probe.py",
        ROOT / "tools/penf_boot_emulator.py",
        ROOT / "tools/penf_emulator.py",
        CORRECTED_ENGINE,
        MANIFEST,
    ]
    paths.extend(extra)
    return {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths}


def run(stock):
    stock_sha = sha(stock)
    corrected_sha = sha(CORRECTED_ENGINE.read_bytes())
    default_sha = sha(ENGINE.read_bytes())
    manifest = json.loads(MANIFEST.read_text())
    require(corrected_sha == manifest["output_sha256"], "Corrected engine hash differs from manifest")
    require(default_sha == manifest["stock_engine_sha256"], "Default engine changed")
    require(CORRECTED_ENGINE.resolve() != ENGINE.resolve(), "Experimental engine must be separate")

    with patch.object(penf_emulator, "ENGINE", CORRECTED_ENGINE):
        first = _join_run(stock, with_outputs=False)

    experiments = [first]
    fault = first.get("fault") or {}
    exact_output_fault = (
        first.get("stop_pc") == "0x47001cab" and
        fault.get("address") == 0x618A1D40
    )
    if exact_output_fault:
        # Repeat the same live-message path, adding only the reviewed native
        # output-copy observer at initialization. Never substitute prestage.
        with patch.object(penf_emulator, "ENGINE", CORRECTED_ENGINE):
            second = _join_run(stock, with_outputs=True)
        experiments.append(second)

    final = dict(experiments[-1])
    # A stopped probe is useful evidence but is not a successful full return.
    passed = final.get("full_myset_returned") is True
    final.update({
        "continuation": "myset-native-slot-join-v1",
        "probe_completed": True,
        "passed": passed,
        "experiments": len(experiments),
        "max_experiments": 2,
        "second_experiment_triggered": exact_output_fault,
        "engine_identity": {
            "path": str(CORRECTED_ENGINE.relative_to(ROOT)),
            "sha256": corrected_sha,
            "manifest": str(MANIFEST.relative_to(ROOT)),
            "manifest_sha256": sha(MANIFEST.read_bytes()),
            "default_engine_path": str(ENGINE.relative_to(ROOT)),
            "default_engine_sha256": default_sha,
            "default_engine_unchanged": True,
        },
        "actual_core_entry": final.get("core_entry"),
        "current_raw": final.get("current_raw"),
        "active_raw": final.get("active_raw"),
        "lock_state": final.get("record_lock_held"),
        "fault": final.get("fault"),
        "native_initialization_proof": {
            "slot_initializer": "0x605a1ed7",
            "slot_state": final.get("initialization", {}).get("exposure_slots") or
                final.get("attachments", {}).get("exposure_slots"),
            "registration_unchanged": final.get("registration_status", {}).get("unchanged"),
            "output_copies": final.get("exposure_output_copies", []),
        },
        "scope": "Native slot join only; no display/quiet peer, notifications, modeled RPC, filename or hardware response.",
        "source_sha256": _source_hashes(),
        "experiments_detail": [dict(item) for item in experiments],
    })
    # Preserve the exact engine identity and all parent hashes in the report.
    final["source_sha256"].update(_source_hashes())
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
        "probe_completed", "passed", "experiments", "stop_pc", "full_myset_returned",
        "full_prestage_returned", "actual_core_entry", "current_raw", "active_raw",
    )}))


if __name__ == "__main__":
    main()
