"""Offline join of original object defaults with the qualified live UI probe.

The default-copy/derive helper is attached at the existing exposure
initialization hook, after the exposure snapshot setup and before the original
live core.  This is a declared firmware-default/fallback branch only: it does
not register or unregister an object and does not provide live object data.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, sha
from e120_lab import myset_live_message_probe as live
from e120_lab.exposure_snapshot import initialize as snapshot_initialize
from e120_lab.object_parameter_defaults import initialize as defaults_initialize, STATUS
from e120_lab.native_probe import ENGINE


def _mapped_status(state):
    """Return the registration word only when the harness has mapped it."""
    try:
        return state.read(STATUS, 4)
    except ValueError:
        return None


def run(stock):
    original_initialize = live.exposure_initialize
    registration = {}
    attachments = {}

    def composed_initialize(state, image, *args, **kwargs):
        result = original_initialize(state, image, *args, **kwargs)
        snapshot = snapshot_initialize(state, image)
        before = _mapped_status(state)
        defaults = defaults_initialize(state, image)
        after = _mapped_status(state)
        if before is not None:
            require(after == before, "Object registration status changed by defaults helper")
        registration.update({
            "address": hex(STATUS),
            "mapped": before is not None,
            "before": None if before is None else before.hex(),
            "after": None if after is None else after.hex(),
            "unchanged": before is None or before == after,
        })
        attachments.update(snapshot=snapshot, object_parameter_defaults=defaults)
        return dict(original=result, exposure_snapshot=snapshot,
                    object_parameter_defaults=defaults)

    live.exposure_initialize = composed_initialize
    try:
        report = live.run(stock)
    finally:
        live.exposure_initialize = original_initialize

    require(report.get("probe_completed") is True,
            "Continuation did not complete its bounded probe")
    require(registration.get("unchanged") is True,
            "Registration status preservation was not established")
    held26 = report.get("exposure_semaphore_held")
    full_contract = bool(
        report.get("core_returned") is True and
        report.get("current_raw") == 2 and
        report.get("active_raw") == 2 and
        held26 is None and
        report.get("record_lock_held") is None
    )
    report.update({
        "continuation": "myset-object-defaults-continuation-v1",
        "snapshot_attached": True,
        "object_defaults_attached": True,
        "registration_status": registration,
        "attachments": attachments,
        "held26": held26,
        "full_specific_contract_proved": full_contract,
        "passed": full_contract,
        "experiments": 1,
        "camera_accessed": False,
        "usb_accessed": False,
        "sd_accessed": False,
        "firmware_exported": False,
        "scope": (
            "Declared firmware-default/fallback branch only: original ROM copy "
            "and derived 512 halfwords are joined before liveCore; no live "
            "registered object, physical parameters or optics are supplied."
        ),
    })
    source_paths = (
        Path(__file__),
        ROOT / "e120_lab/myset_snapshot_continuation.py",
        ROOT / "e120_lab/myset_live_message_probe.py",
        ROOT / "e120_lab/exposure_snapshot.py",
        ROOT / "e120_lab/object_parameter_defaults.py",
        ROOT / "e120_lab/pool_startup.py",
        ROOT / "e120_lab/runtime.py",
        ENGINE,
    )
    report["source_sha256"].update({
        str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in source_paths
    })
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new report path")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = run(args.stock.read_bytes())
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report.get(key) for key in (
        "probe_completed", "passed", "full_specific_contract_proved",
        "core_returned", "current_raw", "active_raw", "held26",
    )}))


if __name__ == "__main__":
    main()
