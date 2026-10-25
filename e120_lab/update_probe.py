"""E120 native update parser/acceptance with every storage write trapped.

SPDX-License-Identifier: MIT
Never connects to USB, SD, a camera or a physical storage backend.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, select_e120, require, sha
from e120_lab.native_probe import CALLER, SP, SAVED, Region, ENGINE
from e120_lab.runtime import E120State
from penf_update_probe import synthetic_block

BUFFER, RESULT = 0x20000000, 0x19000000
ENTRY, BACKEND = 0x60EB8E8B, 0x60119B7B
LOGS = {0x6002306C, 0x600232E6, 0x60023282, 0x60023340}
PROGRESS = {0x601C72C0, 0x601C73F6}


def probe(image, package, mode=0, backend_result=0):
    require(mode in (0, 1, 2), "Unsupported updater mode")
    state = E120State(image, ENTRY, 0xF0, 16,
                      {"a0": BUFFER, "a1": RESULT, "d0": len(package), "d1": mode},
                      [Region("package", BUFFER, package, "rw", True),
                       Region("result", RESULT, bytes(16), "rw", True)])
    hooks = LOGS | PROGRESS | {CALLER + 7, BACKEND}
    writes, status, fault = [], None, None
    for _ in range(300):
        result = state.run(hooks, limit=100000000)
        status, fault = result["status"], result.get("fault")
        pc = state.regs["pc"]
        if status == "instruction_limit" and state.steps < 2000000000:
            continue
        if status != "breakpoint" or pc == CALLER + 7:
            break
        if pc == BACKEND:
            writes.append({"destination": hex(state.regs["a0"]), "bytes": state.regs["d0"],
                           "backend_mode": state.regs["d1"], "returned_result": backend_result,
                           "decoded_input_sha256": sha(state.read(state.regs["a1"], state.regs["d0"]))})
            state.skip_service("storage backend not executed", backend_result)
        elif pc in LOGS:
            state.skip_service("diagnostic output suppressed")
        else:
            state.skip_service("update progress notification suppressed")
    summary = state.summary()
    if summary["returned"]:
        require(state.regs["sp"] == SP and all(state.regs[k] == v for k, v in SAVED.items()), "Updater ABI mismatch")
    return {**summary, "status": status, "fault": fault, "mode": mode, "input_bytes": len(package),
            "input_sha256": sha(package), "writes": writes, "camera_accessed": False,
            "storage_backend_executed": False}, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    _, blocks = select_e120(args.stock.read_bytes())
    control = synthetic_block(kind=0x100, model=0x1200, address=0x40300000)
    rows = []
    for mode in (0, 2):
        report, _ = probe(blocks[0].payload, control, mode)
        rows.append(report)
        print(json.dumps({k: report[k] for k in ("returned", "result", "pc", "status", "fault", "writes")}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps({"cases": rows, "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "e120_lab/runtime.py", ENGINE)}}, indent=2) + "\n")
    require(all(r["returned"] and r["result"] == 0 for r in rows), "Native updater controls did not pass")


if __name__ == "__main__":
    main()
