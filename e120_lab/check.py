"""Save auditable offline check results. SPDX-License-Identifier: MIT."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import sys

from e120_lab.lab import ROOT, UPSTREAM_COMMIT, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New JSON report file")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Report already exists; choose a new path")
    commands = [
        [sys.executable, "tools/run_checks.py"],
        [sys.executable, "-m", "unittest", "e120_lab.test_lab", "e120_lab.test_research", "e120_lab.test_release", "e120_lab.test_control_surface", "e120_lab.test_grain_source", "e120_lab.test_instructions", "e120_lab.test_wb_shift", "e120_lab.test_rec_mem_lock", "e120_lab.test_memory_exclusion", "e120_lab.test_workspace_match", "e120_lab.test_fuji_reference_audit", "e120_lab.test_grain_color", "e120_lab.test_preset_transport", "e120_lab.test_preset_publication", "e120_lab.test_preset_bind", "e120_lab.test_preset_grain_bind", "e120_lab.test_preset_capture_order", "e120_lab.test_job_lifecycle", "e120_lab.test_job_owned_preset", "e120_lab.test_preset_layout", "e120_lab.test_preset_cycle", "e120_lab.test_firmware_bundle", "-v"],
    ]
    commands[1].insert(-1, "e120_lab.test_capture_handles")
    commands[1].insert(-1, "e120_lab.test_capture_recipe")
    commands[1].insert(-1, "e120_lab.test_image_job_bridge")
    commands[1].insert(-1, "e120_lab.test_preset_selection")
    commands[1].insert(-1, "e120_lab.test_recipe_bank")
    commands[1].insert(-1, "e120_lab.test_bank_import")
    commands[1].insert(-1, "e120_lab.test_complete_bundle")
    commands[1].insert(-1, "e120_lab.test_exposure_state")
    commands[1].insert(-1, "e120_lab.test_runtime_timeout")
    runs = []
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        output = result.stdout + result.stderr
        counts = [int(n) for n in re.findall(r"Ran (\d+) tests? in", output)]
        runs.append({"command": command, "returncode": result.returncode,
                     "test_counts": counts, "output": output})
        print(f"{'PASS' if result.returncode == 0 else 'FAIL'}: {' '.join(command[1:])}")
    paths = [ROOT / "tools/oly_container.py", ROOT / "tools/run_checks.py",
             ROOT / "tools/penf_boot_emulator.py", ROOT / "tools/penf_emulator.py",
             ROOT / "provenance/firmware-inventory.json", ROOT / "provenance/historical-patches.json",
             ROOT / "provenance/disassembly-windows.json", ROOT / "patches/hsl/pen-f/patch.json",
             ROOT / "docs/color/pen-f/HSL_TABLES.md", ROOT / "tools/penf_emulator.py",
             ROOT / "tools/compare_color_generations.py", ROOT / "START-HERE.md"]
    paths.extend(p for p in (ROOT / "e120_lab").iterdir() if p.is_file())
    paths.extend((ROOT / "e120_lab/asm").glob("*.s"))
    report = {
        "schema_version": 1, "python": sys.version, "platform": platform.platform(),
        "upstream_commit": UPSTREAM_COMMIT, "runs": runs,
        "tests_passed": sum(sum(r["test_counts"]) for r in runs if r["returncode"] == 0),
        "all_passed": all(r["returncode"] == 0 for r in runs),
        "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted(paths)},
        "scope": "Offline synthetic/unit checks; no native firmware, ISP or physical camera validation",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
