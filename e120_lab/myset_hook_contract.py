"""Bounded native evidence for the proposed Myset hook boundary."""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab import myset_ui_route as ui
from e120_lab.native_probe import BASE, CALLER, SP, SAVED, ENGINE
from e120_lab import native_probe
from e120_lab.runtime import E120State

MYSET_NORMAL_CORE = 0x602992E7
MYSET_SHORTCUT_CORE = 0x60299225
UI_HELPER_CORE = 0x602991F1
EXPOSURE_ENTRY = 0x605B3285
PRIOR_UNRESOLVED_READ = 0x618A8028


def tail_contract(image: bytes) -> dict:
    """Verify the exact native tail that discards callee status.

    The three short byte windows are sufficient to answer the hook question:
    the exposure/settings callees return, then the wrapper clears a register
    and returns zero.  This is a static, hash-pinned observation of stock E120
    bytes, not a simulated successful Myset call.
    """
    def window(address, length):
        return image[address - BASE:address - BASE + length]
    expected = {
        # d3 is cleared before the F0 call, which preserves it on return.
        0x60299218: bytes.fromhex("0cf1e9"),
        # 0x602991f1 calls 0x6029ec2d, then ``mov d3,d0; ext; ret``.
        0x6029921B: bytes.fromhex("cd125af0308c1cdfc010"),
        # Shortcut core calls 0x6029ed00, clears d2, then returns d2.
        0x60299260: bytes.fromhex("cda05ae0140888"),
        # Normal core's common tail calls 0x6029905d, clears d3, then returns.
        0x6029936c: bytes.fromhex("cdf1fcc0100c8c1cdfc014"),
    }
    rows = []
    for address, wanted in expected.items():
        actual = window(address, len(wanted))
        require(actual == wanted, f"stock tail changed at {address:#x}")
        rows.append({"address": hex(address), "bytes": actual.hex(),
                     "callee_status_propagated": False})
    return {"passed": True, "rows": rows,
            "conclusion": "callee status is overwritten before wrapper return"}


def return_continuations(image: bytes) -> dict:
    """Continue post-callee tails with injected registers; never execute callee."""
    tail_contract(image)
    cases = ((0x60299220, 16), (0x60299265, 16), (0x60299371, 20))
    rows = []
    for entry, frame in cases:
        for value in (0, 1, 0x9EC3, 0xFFFFFFFF):
            # Execute the CALL with the actual C0 frame so return restores its
            # saved registers. Then supply a hypothetical callee result at the
            # tail boundary. No exposure routine is replaced or called here.
            state = E120State(image, entry, 0xC0, frame)
            entered=state.run({entry},limit=2)
            require(entered['status']=='breakpoint','Cannot enter native return tail')
            state.regs['d0']=value
            if entry==0x60299220:state.regs['d3']=0
            result = state.run({CALLER + 7}, limit=30)
            require(result["status"] == "breakpoint" and state.regs["pc"] == CALLER + 7 and
                    state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
                    f"tail continuation did not return at {entry:#x}")
            rows.append({"entry": hex(entry), "injected_register": 'd0',
                         "injected": hex(value), "returned_d0": hex(state.regs["d0"]),
                         "expected_d0": '0x0',"actual_return_abi_preserved":True})
    require(all(row["returned_d0"] == row["expected_d0"] for row in rows),
            f"wrapper tail result differs from its declared register contract: {rows}")
    return {"passed": True, "cases": rows, "callee_executed": False,
            "conclusion": "All three admitted post-call tails discard hypothetical callee d0; this does not establish whether the callee defines d0 as an error status."}


def run(stock: bytes) -> dict:
    """Run short original-code rejection/dispatch probes, never fake success."""
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    tails = tail_contract(image)
    continuations = return_continuations(image)
    conflict = ui.conflict_helper(image)
    late = ui.late_dispatch(image)
    command = ui.command_edges(image)
    require(all(row["original_core_status"] == 1 and row["helper_status"] == 0
                for row in conflict), "unexpected UI rejection propagation")
    require(all(row["successful_recall"] is False for row in late),
            "late probe claimed unproven recall")
    require(command[0]["reaches_response_boundary"] and
            command[0]["response_body_executed"] is False,
            "4018 response was overclaimed")
    return {
        "passed": True, "stock_sha256": sha(stock),
        "native_probe": "conflict_helper + late_dispatch + command_edges",
        "addresses": {"ui_helper_core": hex(UI_HELPER_CORE), "normal_core": hex(MYSET_NORMAL_CORE),
                      "shortcut_core": hex(MYSET_SHORTCUT_CORE), "exposure_entry": hex(EXPOSURE_ENTRY),
                      "historical_unresolved_read": hex(PRIOR_UNRESOLVED_READ)},
        "conflict_helper": conflict, "late_dispatch": late, "command_edges": command,
        "tail_contract": tails,
        "return_continuations": continuations,
        "hook_rule": "Post-call core d0 cannot certify deeper success; the pre-stage preserves its cleared d3 and the other tails clear their return register. Prove the deeper callback state before publishing.",
        "full_myset_executed": False, "successful_recall_proven": False, "camera_accessed": False,
        "limits": ["Native evidence covers injected rejection and dispatch boundaries only.",
                   "4018 response delivery and later transition are separate boundaries.",
                   "This probe does not rerun full exposure; see myset-qualified-outputs.json for the later frontier.",
                   "No startup producer, RTOS delivery, or hardware success is claimed."],
        "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                          (Path(__file__), Path(ui.__file__), Path(native_probe.__file__), ENGINE)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--stock", type=Path, required=True); parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(); require(not args.out.exists(), "Choose a new output path")
    report = run(args.stock.read_bytes()); args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "full_myset_executed": False}))


if __name__ == "__main__": main()
