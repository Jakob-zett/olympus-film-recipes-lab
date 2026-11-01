"""Read-only acceptance audit for the first camera-preset candidate.

This intentionally distinguishes transport evidence from an executed camera
pixel path.  It consumes existing reports; it does not run the native emulator,
touch a camera, or create firmware.  SPDX-License-Identifier: MIT.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha


CONTROL_MATRIX = {
    "hsl": ("transported", "embedded-start.json", "processing_after_embedded_data_and_runtime_removed"),
    "tone_curve": ("transported", "embedded-start.json", "processing_after_embedded_data_and_runtime_removed"),
    "white_balance_shift": ("transported", "embedded-start.json", "processing_after_embedded_data_and_runtime_removed"),
    "grain": ("native_consumers", "embedded-start.json", "processing_after_embedded_data_and_runtime_removed"),
    "grain_strength_and_size": ("unknown", "grain-tone-independence.json",
                                 "independent_visual_grain_strength_proved"),
    "sharpening": ("mapped_only", "", ""),
    "noise_reduction": ("mapped_only", "", ""),
    "dynamic_range": ("unknown", "", ""),
    "fuji_visual_match": ("unknown", "", ""),
}

MANDATORY = (
    ("private_selection", "preset-unbind.json", "passed"),
    ("transaction_rollback", "preset-transaction-unbind-regression.json", "passed"),
    ("capture_order", "preset-capture-order.json", "full_capture_qualified"),
    ("grain_path", "embedded-start.json", "passed"),
    ("embedded_start_call", "embedded-start.json", "single_firmware_start_call"),
)

# These are deliberately unknown until a native integration proof exists.  A
# collection of passing lab reports must never turn an unimplemented camera
# requirement into a green readiness result.
UNQUALIFIED = (
    ("myset_complete", "No complete native Myset apply/restore event proof"),
    ("startup_camera_event", "Embedded start call exists, but no qualified camera event invokes it"),
    ("placement_space", "No final bundle placement and reload-lifetime proof"),
    ("recovery_verified", "No recovery/rollback procedure verified on this body"),
    ("camera_version_read", "Actual camera firmware version is unknown"),
    ("engine_qualification", "Separate MULQU model qualified for selected probes only; complete integration remains unqualified"),
)


def read_report(name):
    path = ROOT / "e120_lab" / "evidence" / name
    if not path.exists():
        return path, None
    try:
        return path, json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return path, None


def verify_sources(report):
    """Return mismatches rather than silently treating stale evidence as live."""
    if not report or not isinstance(report.get("source_sha256"), dict) or not report["source_sha256"]:
        return [{"path": None, "reason": "source_hash_map_missing"}]
    mismatches = []
    for relative, expected in report["source_sha256"].items():
        path = ROOT / relative
        if not path.is_file():
            mismatches.append({"path": relative, "reason": "missing"})
        elif sha(path.read_bytes()) != expected:
            mismatches.append({"path": relative, "reason": "sha256_mismatch"})
    return mismatches


def truth(report, key):
    return bool(report is not None and report.get(key) is True)


def run(stock=None):
    reports = {}
    source_mismatches = {}
    for name in sorted({row[1] for row in MANDATORY} | {row[1] for row in CONTROL_MATRIX.values() if row[1]}):
        path, report = read_report(name)
        reports[name] = {"path": str(path.relative_to(ROOT)), "present": report is not None,
                         "passed": truth(report, "passed")}
        source_mismatches[name] = verify_sources(report)

    gates = {}
    for gate, name, key in MANDATORY:
        report = read_report(name)[1]
        value = truth(report, key)
        gates[gate] = {"evidence": name, "field": key, "value": value,
                       "ready": value and not source_mismatches[name]}

    # Native consumer coverage is enough to permit a controlled first camera
    # test.  Pixel truth and independent grain semantics are product gates,
    # evaluated separately below; requiring them here would make the first test
    # impossible by definition.
    grain_report = read_report("preset-grain-bind.json")[1]
    seed_report = read_report("embedded-start.json")[1]
    gates["grain_path"]["field"] = "native_consumer_stages"
    gates["grain_path"]["value"] = bool(seed_report and seed_report.get("passed") and
                                          seed_report.get("processing_after_embedded_data_and_runtime_removed"))
    gates["grain_path"]["ready"] = gates["grain_path"]["value"] and not source_mismatches["embedded-start.json"]
    gates.update({name: {"evidence": None, "field": "unqualified", "value": False,
                         "ready": False, "reason": reason} for name, reason in UNQUALIFIED})

    controls = {}
    for control, (classification, name, key) in CONTROL_MATRIX.items():
        report = read_report(name)[1] if name else None
        observed = None if not name else (report.get(key) if report is not None else None)
        controls[control] = {"classification": classification, "evidence": name or None,
                             "observed": observed,
                             "source_current": not source_mismatches.get(name, []) if name else False}

    stock_info = None
    if stock is not None:
        data = Path(stock).read_bytes()
        entry, blocks = select_e120(data)
        stock_info = {"sha256": sha(data), "bytes": len(data), "components": len(blocks),
                      "catalog_model": entry["model"]}
    pixel_product_ready = (gates["grain_path"]["value"] and
                            truth(read_report("preset-grain-bind.json")[1], "sensor_or_isp_pixels_executed") and
                            truth(read_report("grain-tone-independence.json")[1], "independent_visual_grain_strength_proved") and
                            truth(read_report("grain-tone-independence.json")[1], "independent_visual_grain_size_proved"))
    camera_ready = all(row["ready"] for row in gates.values())
    return {"schema_version": 1, "ready_for_camera_test": camera_ready,
            "camera_test_ready": camera_ready, "pixel_product_ready": pixel_product_ready,
            "first_preset_requires_grain": True, "camera_accessed": False,
            "firmware_exported": False, "stock": stock_info, "gates": gates,
            "controls": controls, "reports": reports, "source_mismatches": source_mismatches,
            "next_blockers": [gate for gate, row in gates.items() if not row["ready"]],
            "product_blockers": ["grain_pixels", "grain_strength_and_size"]
                                if not pixel_product_ready else []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new output path")
    report = run(args.stock)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"camera_test_ready": report["camera_test_ready"],
                      "pixel_product_ready": report["pixel_product_ready"],
                      "blocked_gates": report["next_blockers"]}))


if __name__ == "__main__":
    main()
