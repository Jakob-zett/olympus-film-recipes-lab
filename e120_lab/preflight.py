"""Qualify exact main-only candidate and restore packages in memory.

SPDX-License-Identifier: MIT
Native update acceptance runs with every storage backend invocation trapped.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require, container
from e120_lab.native_probe import BASE, differences, ENGINE
from e120_lab import release_candidate as patch
from e120_lab.update_probe import probe, synthetic_block


def packages(stock):
    _, blocks = select_e120(stock)
    main = blocks[0]
    require(main.kind == 0x100 and main.address == 0x40300000 and len(main.payload) == 21364672,
            "Unexpected E120 main layout")
    edited = container.replace_payload(main, patch.make(main.payload))
    restore, candidate = container.reconstruct([main]), container.reconstruct([edited])
    # Independent encoded-file witness, without invoking the encoder again.
    offset = patch.FIELD - BASE
    require(offset % 16 == 8 and offset % 4 == 0, "Reviewed edit position changed")
    encoded_offset = 32 + offset // 16 * 16 + 11
    require(restore[encoded_offset] == 0x3F, "Unexpected encoded original byte")
    exact = bytearray(restore)
    exact[encoded_offset] = 0x26
    checksum = struct.unpack_from("<I", restore, len(restore) - 4)[0]
    struct.pack_into("<I", exact, len(exact) - 4, (checksum - 25) & 0xFFFFFFFF)
    require(bytes(exact) == candidate, "Independent encoded reconstruction differs")
    parsed = container.parse(candidate)
    require(len(parsed) == 1 and parsed[0].payload == edited.payload, "Candidate parse differs")
    require(parsed[0].header == main.header and parsed[0].trailer[:28] == main.trailer[:28], "Metadata changed")
    require(container.reconstruct([container.replace_payload(parsed[0], main.payload)]) == restore,
            "Exact stock reconstruction failed")
    info = {"stock_full_sha256": sha(stock), "candidate_sha256": sha(candidate), "restore_sha256": sha(restore),
            "candidate_main_sha256": sha(edited.payload), "bytes": len(candidate), "patch": patch.specification(),
            "encoded_changes": [{"offset": hex(i), "before": restore[i], "after": candidate[i]}
                                for i in differences(restore, candidate)],
            "model_bytes": main.header[2:4].hex(), "header_build": "1400", "kind": "0100",
            "container_address": hex(main.address), "metadata_unchanged": True,
            "independent_encoded_reconstruction": True, "stock_roundtrip_exact": True,
            "scope": "Main component only; requires camera already on stock 1.4, since other components are not included"}
    return main, edited, restore, candidate, info


def run(stock, out):
    main, edited, restore, candidate, info = packages(stock)
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    inputs = [
        ("stock-main-acceptance", restore, 0, 0, main),
        ("candidate-main-acceptance", candidate, 0, 0, edited),
        ("candidate-validation-only", candidate, 2, 0, edited),
    ]
    stale = bytearray(candidate)
    stale[-4:] = restore[-4:]
    inputs.append(("candidate-stale-checksum", bytes(stale), 0, 0x3211, None))
    for name, data, mode, expected, block in inputs:
        print(f"Checking {name} ({len(data):,} bytes)", flush=True)
        result, _ = probe(main.payload, data, mode)
        (out / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
        require(result["returned"] and result["result"] == expected, f"Native acceptance failed: {name}")
        expected_writes = 0 if mode == 2 or expected else 1
        require(len(result["writes"]) == expected_writes, f"Unexpected write requests: {name}")
        if expected_writes:
            write = result["writes"][0]
            require(write["destination"] == "0x80300000" and write["bytes"] == len(data) and write["backend_mode"] == 1,
                    "Unexpected backend destination/extent")
            require(write["decoded_input_sha256"] == sha(block.header + block.payload + block.trailer), "Wrong bytes forwarded")
        rows.append({"name": name, "input_sha256": sha(data), "returned": result["returned"],
                     "result": result["result"], "write_requests": expected_writes, "instructions": result["instructions"]})
        print(f"  passed, result={result['result']:#x}, trapped writes={expected_writes}", flush=True)
    controls = []
    for name, data, backend_result in [
        ("wrong-model", synthetic_block(kind=0x100, model=0x1220, address=0x40300000), 0),
        ("backend-failure", synthetic_block(kind=0x100, model=0x1200, address=0x40300000), 0x3101)]:
        report, _ = probe(main.payload, data, 0, backend_result)
        require(report["returned"] and report["result"] != 0, f"Negative control accepted: {name}")
        require(len(report["writes"]) == (1 if backend_result else 0), "Wrong negative-control write count")
        controls.append({"name": name, **report})
    summary = {"passed": True, "package": info, "native_cases": rows, "negative_controls": controls,
               "camera_accessed": False, "storage_backend_executed": False, "package_saved": False,
               "limits": "Native updater entry only; physical SD activation, flash reliability and recovery are not proven.",
               "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                                 (Path(__file__), ROOT / "e120_lab/update_probe.py", ROOT / "e120_lab/runtime.py",
                                  ROOT / "e120_lab/release_candidate.py", ROOT / "tools/oly_container.py", ENGINE)}}
    (out / "report.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes(), args.out)
    print(json.dumps({"passed": True, "package": report["package"]}, indent=2))


if __name__ == "__main__":
    main()
