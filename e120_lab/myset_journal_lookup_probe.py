"""Continue one captured native Semaphore-54 frame to its first real boundary.

The writer/join probe supplies the exact live frame and does not supply a
semaphore object, count, acknowledgement, or wait result.  This probe clones
that frame byte-for-byte and executes the original wait once, stopping at the
native return PC or the first missing lookup/context byte.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import myset_journal_writer_join as writer
from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import Region
from e120_lab.runtime import E120State
import penf_emulator


CORRECTED_ENGINE = ROOT / "generated/mulqu-engine/penf-mn103-corrected"
WAIT = 0x60069606
WAIT_RETURN = 0x602CA79A


def _region_snapshot(state):
    rows = []
    for region in state.regions:
        data = bytes(region.data)
        rows.append({
            "name": region.name,
            "address": region.address,
            "size": len(data),
            "permissions": region.permissions,
            "capture": region.capture,
            "alias_of": region.alias_of,
            "sha256": hashlib.sha256(data).hexdigest(),
            "data": data,
        })
    return rows


def _public_regions(rows):
    return [{k: (hex(v) if k == "address" else v) for k, v in row.items() if k != "data"}
            for row in rows]


def _clone(rows, registers, steps, events, cpu, timeout):
    # Construct only to obtain the state object, then replace its regions with
    # the exact captured set.  No new RAM region, zero fill, object, or count is
    # introduced by this probe.
    clone = E120State(b"", WAIT, 0, 0)
    clone.regions = [Region(row["name"], row["address"], row["data"],
                            row["permissions"], row["capture"], row["alias_of"])
                     for row in rows]
    clone.regs = dict(registers)
    clone.steps = steps
    clone.events = copy.deepcopy(events)
    clone.cpu = cpu
    clone.execution_timeout = timeout
    return clone


def run(stock):
    source = ROOT / "e120_lab/myset_journal_writer_join.py"
    captured = {}
    original_run = E120State.run
    manifest_path = ROOT/'generated/mulqu-engine/manifest.json'
    manifest = json.loads(manifest_path.read_text())
    require(sha(CORRECTED_ENGINE.read_bytes()) == manifest['output_sha256'],
            'Corrected engine differs from manifest')

    def observe(state, hooks, limit=200000):
        result = original_run(state, hooks, limit)
        if not (result.get('status') == 'breakpoint' and state.regs['pc'] == WAIT and
                state.regs['d0'] == 54 and state.regs['d1'] == 0xFFFFFFFF and
                state.regs['mdr'] == WAIT_RETURN):
            return result
        require(not captured, 'More than one Semaphore54 snapshot')
        require(Path(penf_emulator.ENGINE).resolve() == CORRECTED_ENGINE.resolve(),
                'Parent snapshot used a different engine')
        rows = _region_snapshot(state)
        regs = dict(state.regs)
        clone = _clone(rows, regs, state.steps, state.events, state.cpu, state.execution_timeout)
        before = _public_regions(rows)
        require(_public_regions(_region_snapshot(clone)) == before and clone.regs == regs,
                'Clone differs from the complete captured memory/register state')
        # Bypass the observer for this single attempt. The parent remains
        # suspended and receives its original breakpoint result unchanged.
        wait_result = original_run(clone, {WAIT_RETURN}, limit=1000)
        after = _public_regions(_region_snapshot(clone))
        preserved = _public_regions(_region_snapshot(state)) == before and state.regs == regs
        require(preserved, 'Native clone changed the original parent state')
        returned = wait_result['status'] == 'breakpoint' and clone.regs['pc'] == WAIT_RETURN
        captured.update(
            wait_result={k: wait_result.get(k) for k in
                         ('status', 'attempted', 'completed', 'signal', 'fault')},
            wait_trace_pc=[hex(row['pc']) for row in wait_result.get('trace', [])[-12:]],
            wait_registers={k: hex(v) for k, v in clone.regs.items()},
            wait_steps=clone.steps-state.steps,
            original_frame_registers={k: hex(v) for k, v in regs.items()},
            original_region_count=len(rows),
            snapshot_sha256=sha(json.dumps(before, sort_keys=True).encode()),
            clone_initial_snapshot_matches=True, original_snapshot_unchanged=preserved,
            clone_regions_unchanged=before == after,
            changed_regions=[a['name'] for a, b in zip(before, after) if a != b],
            native_wait_entry=hex(WAIT), native_wait_return=hex(WAIT_RETURN),
            native_wait_returned=returned,
            native_wait_result_code=hex(clone.regs['d0']) if returned else None,
            semaphore_id=54, timeout_u32='0xffffffff', caller_return=hex(WAIT_RETURN),
            wait_result_supplied=False, semaphore_object_supplied=False, semaphore_count_supplied=False)
        return result

    with patch.object(E120State, 'run', observe):
        parent = writer.run(stock)
    require(captured and captured["original_snapshot_unchanged"],
            "Captured writer frame changed during lookup probe")
    baseline_path = ROOT / "e120_lab/evidence/myset-rpc-frame.json"
    writer_path = ROOT / "e120_lab/evidence/journal-wait-front.json"
    sources = dict(parent['source_sha256'])
    for report_path in (baseline_path, writer_path):
        report = json.loads(report_path.read_text())
        for name, expected in report.get("source_sha256", {}).items():
            require(sha((ROOT / name).read_bytes()) == expected,
                    f"Stale parent source: {name}")
            sources[name] = expected
    sources["e120_lab/myset_journal_lookup_probe.py"] = sha(Path(__file__).read_bytes())
    sources["e120_lab/myset_journal_writer_join.py"] = sha(source.read_bytes())
    sources["tools/penf_emulator.py"] = sha((ROOT / "tools/penf_emulator.py").read_bytes())
    sources[str(CORRECTED_ENGINE.relative_to(ROOT))] = sha(CORRECTED_ENGINE.read_bytes())
    sources[str(manifest_path.relative_to(ROOT))] = sha(manifest_path.read_bytes())
    return dict(probe_completed=True, passed=False, stock_sha256=sha(stock),
                main_sha256="309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39",
                **captured, semaphore_wait_executed=True, queue_delivered=False,
                reply_delivered=False, core_returned=False, full_myset_returned=False,
                camera_accessed=False, firmware_exported=False,
                corrected_engine={"path": str(CORRECTED_ENGINE.relative_to(ROOT)),
                                  "sha256": sha(CORRECTED_ENGINE.read_bytes()),
                                  "manifest": str((ROOT / "generated/mulqu-engine/manifest.json").relative_to(ROOT)),
                                  "manifest_sha256": sha((ROOT / "generated/mulqu-engine/manifest.json").read_bytes())},
                limits=["Only the exact captured live frame is cloned; no RAM region, zero, semaphore object or count is supplied.",
                        "The original wait executes once to its return PC or first lookup/context fault; no wait result is modeled.",
                        "CPU0 fixtures in the captured state are laboratory inputs, not proof of live OS semaphore state."] ,
                source_sha256=sources)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a fresh output path")
    result = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(probe_completed=result['probe_completed'], passed=result['passed'],
        status=result['wait_result']['status'], pc=result['wait_registers']['pc'],
        fault=result['wait_result']['fault'], wait_steps=result['wait_steps'],
        original_snapshot_unchanged=result['original_snapshot_unchanged'])))


if __name__ == "__main__":
    main()
