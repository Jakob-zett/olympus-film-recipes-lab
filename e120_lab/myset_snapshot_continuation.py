"""Bounded continuation attaching the qualified post-startup-clear snapshots.

This is an offline composition only: the existing live message probe remains
the UI/core path, while the already-qualified snapshot initializer contributes
its declared 10-byte exposure and 36-byte processing clear effect.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, sha
from e120_lab import myset_live_message_probe as live
from e120_lab.exposure_snapshot import initialize as snapshot_initialize
from e120_lab.native_probe import ENGINE


def run(stock):
    original_initialize = live.exposure_initialize

    def composed_initialize(state, image, *args, **kwargs):
        result = original_initialize(state, image, *args, **kwargs)
        snapshot = snapshot_initialize(state, image)
        return dict(original=result, exposure_snapshot=snapshot)

    # live.run invokes this global at the same startup point as the qualified
    # exposure fixture; no alternate core, ABI, register, or R0 model is added.
    live.exposure_initialize = composed_initialize
    try:
        report = live.run(stock)
    finally:
        live.exposure_initialize = original_initialize

    require(report.get("probe_completed") is True, "Continuation did not complete its bounded probe")
    report.update({
        "continuation": "myset-snapshot-continuation-v1",
        "snapshot_attached": True,
        "snapshot_scope": (
            "Declared successful startup-clear effect for exact STATE618A9E44 (10 bytes) "
            "and SPEC618A1D18 (36 bytes), bounded by pool_startup.prove; not actual "
            "startup/live metering."
        ),
        "experiments": 1,
        "camera_accessed": False,
        "usb_accessed": False,
        "sd_accessed": False,
        "firmware_exported": False,
    })
    # Keep the report provenance explicit for this composed continuation.
    source_paths = (
        Path(__file__),
        ROOT / "e120_lab/myset_live_message_probe.py",
        ROOT / "e120_lab/exposure_snapshot.py",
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
        "probe_completed", "core_returned", "stop_pc", "fault",
        "current_raw", "active_raw", "exposure_semaphore_held",
    )}))


if __name__ == "__main__":
    main()
