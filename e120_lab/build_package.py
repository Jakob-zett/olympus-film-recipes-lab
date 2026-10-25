"""Build a review bundle only after exact native evidence checks pass.

SPDX-License-Identifier: MIT
Writes local files, never an SD card, USB device, camera or install directory.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, sha, require
from e120_lab.preflight import packages
from e120_lab import release_candidate as patch
from e120_lab.native_probe import MAIN_SHA


def read_evidence(path):
    report = json.loads(path.read_text())
    require(report.get("passed") is True, f"Evidence has not passed: {path.name}")
    require(bool(report.get("source_sha256")), "Evidence has no source identity")
    for relative, expected in report["source_sha256"].items():
        source = (ROOT / relative).resolve()
        require(source.is_relative_to(ROOT), "Evidence source escapes repository")
        require(sha(source.read_bytes()) == expected, f"Evidence source changed: {relative}")
    return report


def build(stock, preflight_path, qualification_path, profiles_path, stability_path, out):
    preflight = read_evidence(preflight_path)
    qualification = read_evidence(qualification_path)
    profiles = read_evidence(profiles_path)
    stability = read_evidence(stability_path)
    _, edited, restore, candidate, spec = packages(stock)
    require(preflight["package"] == spec, "Preflight describes different package bytes")
    require(qualification["main_sha256"] == profiles["main_sha256"] == MAIN_SHA, "Wrong native input")
    require(qualification["candidate_main_sha256"] == sha(edited.payload), "Unqualified candidate payload")
    require(qualification["patch"] == patch.specification(), "Patch specification differs")
    require(len(qualification["configurations"]) == 20 and len(qualification["uploads"]) == 40,
            "Incomplete full configuration/upload matrix")
    require(profiles["selector_keys"] == 56 and profiles["cases"] == 448, "Incomplete native selector audit")
    require(len(preflight["native_cases"]) == 4 and len(preflight["negative_controls"]) == 2, "Incomplete native acceptance evidence")
    require(stability["candidate_main_sha256"] == sha(edited.payload) and len(stability["cases"]) == 22, "Incomplete stability evidence")
    require(not out.exists(), "Output directory must be new")
    manifest = {"format": "E120 experimental review bundle", "package": spec,
                "files": {"candidate-E120-1400-main.REVIEW.bin": sha(candidate),
                          "stock-E120-1400-main.REVIEW.bin": sha(restore)},
                "evidence_sha256": {"native_preflight": sha(preflight_path.read_bytes()),
                                    "full_configuration_and_uploads": sha(qualification_path.read_bytes()),
                                    "selector_audit": sha(profiles_path.read_bytes()),
                                    "reuse_and_gain_cases": sha(stability_path.read_bytes())},
                "build_source_sha256": sha(Path(__file__).read_bytes()),
                "readme_source_sha256": sha((ROOT / "e120_lab/REVIEW-PACKAGE.md").read_bytes()),
                "evidence_sources": {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                    (ROOT / "tools/penf_boot_emulator.py", ROOT / "tools/penf_emulator.py", ROOT / "tools/oly_container.py")},
                "readiness": {"offline_package_checks": "passed", "physical_camera_test": "not performed",
                              "required_installed_camera_firmware": "1.4", "actual_camera_firmware": "not yet known",
                              "camera_update_authorized_or_started": False, "independent_recovery_proven": False,
                              "status": "REVIEW BUNDLE — not yet released for loading onto this camera"},
                "camera_accessed": False, "sd_card_written": False}
    out.mkdir(parents=True)
    (out / "candidate-E120-1400-main.REVIEW.bin").write_bytes(candidate)
    (out / "stock-E120-1400-main.REVIEW.bin").write_bytes(restore)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out / "SHA256SUMS.txt").write_text("".join(f"{digest}  {name}\n" for name, digest in manifest["files"].items()))
    (out / "README.md").write_bytes((ROOT / "e120_lab/REVIEW-PACKAGE.md").read_bytes())
    for name, digest in manifest["files"].items():
        require(sha((out / name).read_bytes()) == digest, "Saved output does not match qualified bytes")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, required=True)
    parser.add_argument("--stability", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = build(args.stock.read_bytes(), args.preflight, args.qualification, args.profiles, args.stability, args.out)
    print(json.dumps({"output": str(args.out), "files": manifest["files"], "readiness": manifest["readiness"]}, indent=2))


if __name__ == "__main__":
    main()
