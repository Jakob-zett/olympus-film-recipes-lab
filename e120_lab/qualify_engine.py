"""Run upstream native checks against exact official PEN-F reference firmware.

SPDX-License-Identifier: MIT
No camera I/O, whole-firmware execution or permanent decoded reference export.
"""
import argparse
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from e120_lab.lab import ROOT, PENF_SHA, inventory, validate_stock, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Output must be new")
    data = args.reference.read_bytes()
    entry = next(e for e in inventory() if e["sha256"] == PENF_SHA)
    blocks = validate_stock(data, entry)
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, str(ROOT / "tests"))
    import penf_emulator as engine
    names = ["test_penf_emulator", "test_penf_color_emulator", "test_penf_mac_context", "test_penf_probe"]
    with tempfile.TemporaryDirectory(prefix="e120-reference-") as directory:
        engine.IMAGE = Path(directory) / "penf-main.bin"
        engine.IMAGE.write_bytes(blocks[0].payload)
        engine.firmware.cache_clear()
        engine.firmware()  # Original upstream exact-main hash guard still executes.
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
        log = io.StringIO()
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    report = {"passed": result.wasSuccessful(), "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "reference_sha256": sha(data), "main_sha256": sha(blocks[0].payload),
              "engine_sha256": sha(engine.ENGINE.read_bytes()), "test_modules": names,
              "source_sha256": {f"tests/{name}.py": sha((ROOT / "tests" / f"{name}.py").read_bytes()) for name in names},
              "output": log.getvalue(), "camera_accessed": False,
              "scope": "Upstream bounded native arithmetic/color/memory-boundary probes; no hardware equivalence proof"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    print(log.getvalue())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
