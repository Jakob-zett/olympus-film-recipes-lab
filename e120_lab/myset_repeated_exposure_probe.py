"""Bounded repeated original exposure-entry continuation.

The first exposure breakpoint is returned untouched so the existing live probe
injects its one real sender packet. Later original exposure entries are only
recorded, single-stepped, and admitted back to the native lock loop; no packet
is injected a second time and no return value is fabricated.
"""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import penf_emulator

from e120_lab import myset_diagnostic_join as diagnostic_join
from e120_lab import myset_native_slot_join as slot_join
from e120_lab.lab import ROOT, require, sha
from e120_lab.myset_recall import EXPOSURE


CORRECTED_ENGINE = ROOT / "generated/mulqu-engine/penf-mn103-corrected"
MANIFEST = ROOT / "generated/mulqu-engine/manifest.json"
MAX_SUBSEQUENT = 4


def run(stock):
    corrected_sha = sha(CORRECTED_ENGINE.read_bytes())
    default_sha = sha(slot_join.ENGINE.read_bytes())
    manifest = json.loads(MANIFEST.read_text())
    require(corrected_sha == manifest["output_sha256"], "Corrected engine hash differs from manifest")
    require(default_sha == manifest["stock_engine_sha256"], "Default engine changed")
    require(CORRECTED_ENGINE.resolve() != slot_join.ENGINE.resolve(), "Experimental engine must be separate")

    visits = []
    stepped = []
    original_lock = slot_join.live.ExposureLock

    class RepeatedExposureLock(original_lock):
        def run_until(self, state, stops, limit):
            start = state.steps
            while True:
                remaining = limit - (state.steps - start)
                require(remaining > 0, "Repeated exposure driver exhausted its instruction budget")
                result = super().run_until(state, stops, remaining)
                if result.get("status") != "breakpoint" or state.regs["pc"] not in EXPOSURE:
                    return result
                visit = {
                    "entry": hex(state.regs["pc"]),
                    "mdr": hex(state.regs["mdr"]),
                    "sp": hex(state.regs["sp"]),
                    "d0": hex(state.regs["d0"]),
                    "a0": hex(state.regs["a0"]),
                    "a1": hex(state.regs["a1"]),
                }
                visits.append(visit)
                # Preserve the first breakpoint exactly for the existing
                # live probe's sole message injection.
                if len(visits) == 1:
                    return result
                if len(visits) > MAX_SUBSEQUENT + 1:
                    return result
                if state.steps - start >= limit:
                    return result
                one = state.run(set(), limit=1)
                require(one["status"] == "instruction_limit",
                        "Cannot single-step original repeated exposure entry")
                stepped.append({
                    "entry": visit["entry"],
                    "next_pc": hex(state.regs["pc"]),
                    "instructions": 1,
                })

    with patch.object(slot_join.live, "ExposureLock", RepeatedExposureLock):
        with patch.object(penf_emulator, "ENGINE", CORRECTED_ENGINE):
            report = diagnostic_join.run(stock)

    final = dict(report)
    final.update({
        "continuation": "myset-repeated-exposure-v1",
        "probe_completed": True,
        "passed": final.get("full_myset_returned") is True,
        "repeated_exposure": {
            "entry_addresses": [hex(entry) for entry in EXPOSURE],
            "visits": visits,
            "subsequent_visits_admitted": len(stepped),
            "max_subsequent_visits": MAX_SUBSEQUENT,
            "single_steps": stepped,
            "first_breakpoint_preserved": bool(visits),
            "packet_injections": 1 if visits else 0,
        },
        "actual_core_entry": final.get("core_entry"),
        "current_raw": final.get("current_raw"),
        "active_raw": final.get("active_raw"),
        "record_lock_held": final.get("record_lock_held"),
        "exposure_semaphore_held": final.get("exposure_semaphore_held"),
        "fault_address_hex": (
            None if not final.get("fault") or "address" not in final["fault"]
            else hex(final["fault"]["address"])
        ),
        "driver_limits": [
            "First exposure breakpoint is returned unchanged for exactly one live packet injection.",
            "At most four subsequent EXPOSURE entries are single-stepped and re-admitted.",
            "No second packet injection, callback substitution, or synthetic return is supplied.",
            "Unknown faults and the repeated-entry cap remain native driver boundaries.",
        ],
    })
    source_hashes = dict(final.get("source_sha256", {}))
    source_hashes[str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    source_hashes["e120_lab/myset_diagnostic_join.py"] = sha(
        (ROOT / "e120_lab/myset_diagnostic_join.py").read_bytes()
    )
    final["source_sha256"] = source_hashes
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
        "repeated_exposure",
    )}))


if __name__ == "__main__":
    main()
