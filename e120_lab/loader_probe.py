"""Execute E120 section selection up to the storage-service boundary only.

SPDX-License-Identifier: MIT
No storage backend executes. This validates native load-request arguments,
not a completed flash read, boot, recovery path or camera update.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import select_e120, sha, require
from e120_lab.native_probe import BASE, MAIN_SHA, FIELD, CALLER, STACK, SP, SAVED, Region, execute, ENGINE

ENTRY = 0x6004212D
STORAGE_SERVICE = 0x60073B90
SELECTED_SECTION = 0xA1C1803C


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, "Requires E120 1400")
    caller = b"\xdd" + struct.pack("<i", ENTRY - CALLER) + b"\0\0"
    regions = [Region("main", BASE, image, "rx"), Region("caller", CALLER, caller, "rx"),
               Region("stack", STACK, bytes(0x10000), "rw")]
    initial = dict(SAVED, pc=CALLER, sp=SP)
    result = execute([*regions, Region("selected_section", SELECTED_SECTION, struct.pack("<I", 3))],
                     initial, STORAGE_SERVICE, limit=1000, trace_limit=16, trace_tail=True)
    require(result["status"] == "returned", f"Loader did not reach service boundary: {result.get('fault')}")
    regs = result["registers"]
    target, source, count = regs["a0"], regs["a1"], regs["d0"]
    require((target, source, count, regs["d1"]) == (0xA03F0000, 0x806CF000, 0x272000, 0x101),
            "Unexpected native section-3 load request")
    runtime, flash = target - 0x40000000, source - 0x40000000
    payload_offset = flash - (blocks[0].address + 32)
    require(payload_offset == runtime - BASE, "Flat image mapping differs from native request")
    require(runtime <= FIELD < runtime + count, "Modified field lies outside requested section")
    missing = execute(regions, initial, STORAGE_SERVICE, limit=1000)
    require(missing["status"] == "memory_fault" and missing["fault"]["address"] == SELECTED_SECTION,
            "Absent selected-section state must fail, not be synthesized")
    return {"passed": True, "main_sha256": sha(image), "entry": hex(ENTRY),
            "stop_before_storage_service": hex(STORAGE_SERVICE), "instructions": result["completed"],
            "section_id_fixture": 3, "native_request": {"destination_alias": hex(target),
              "source_alias": hex(source), "bytes": count, "flags": hex(regs["d1"])},
            "runtime_start": hex(runtime), "runtime_end_exclusive": hex(runtime + count),
            "logical_flash_source": hex(flash), "decoded_source_offset": hex(payload_offset),
            "section_source_sha256": sha(image[payload_offset:payload_offset + count]),
            "candidate_field_in_section": True, "candidate_logical_flash_address": hex(flash + FIELD - runtime),
            "missing_global_negative_control": "memory_fault at selected-section address",
            "storage_backend_executed": False, "section_bytes_actually_loaded": False,
            "camera_accessed": False, "installable_output_saved": False,
            "source_sha256": {"e120_lab/loader_probe.py": sha(Path(__file__).read_bytes()),
                              "native_engine": sha(ENGINE.read_bytes())},
            "limits": "Native callback and address conversion only. Stops before storage-service execution; no boot, NAND, update or recovery claim."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
