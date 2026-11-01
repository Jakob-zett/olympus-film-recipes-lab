"""Bounded native E120 Picture Mode coefficient experiment; no update output.

SPDX-License-Identifier: MIT
Executes E120 instructions through the separately licensed GNU/upstream harness.
Requests, stack, output and register destinations are explicitly modeled RAM.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

from e120_lab.lab import ROOT, select_e120, sha, require, container

sys.path.insert(0, str(ROOT / "tools"))
from penf_emulator import Region, execute as _execute, ENGINE


def execute(*args, **kwargs):
    """E120 host deadline; explicit per-probe deadlines remain authoritative."""
    kwargs.setdefault('timeout',600)
    return _execute(*args,**kwargs)

MAIN_SHA = "309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39"
BASE = 0x60021020
SELECTOR = 0x604B974D
DESCRIPTOR_SELECTOR = 0x604B8F1A
WRITER = 0x604790A2
TABLE = 0x605EEFF0
FIELD = TABLE + 16
OUTPUT_FIELD = 676 + 22
BANK_FIELD = 728 + 22
CALLER, STACK, SP = 0x18000000, 0x18010000, 0x18018000
REQUEST, OUTPUT, CONTEXT, BANK = 0x19000000, 0x19010000, 0x19020000, 0x1A000000
SAVED = dict(d2=0x22334455, d3=0x66778899, a2=0x13579BDF, a3=0x2468ACE0)
REQUEST_SIZE = 1116  # E120 native packer 0x60486f63; PEN-F uses 1132.


def memory(result, name):
    return bytes.fromhex(next(r["hex"] for r in result["memory"] if r["name"] == name))


def differences(before, after):
    require(len(before) == len(after), "Buffer size changed")
    return [i for i, (a, b) in enumerate(zip(before, after)) if a != b]


def call(image, address, mask, frame, registers, regions):
    code = b"\xdd" + struct.pack("<i", address - CALLER) + bytes((mask, frame))
    initial = dict(SAVED, pc=CALLER, sp=SP, psw=0)
    initial.update(registers)
    result = execute([Region("main", BASE, image, "rx"), Region("caller", CALLER, code, "rx"),
                      Region("stack", STACK, bytes(0x10000), "rw"), *regions],
                     initial, CALLER + 7, limit=30000, trace_limit=16, trace_tail=True)
    require(result["status"] == "returned", f"Native call stopped: {result['status']}, {result.get('fault')}")
    require(result["registers"]["sp"] == SP, "Native stack not restored")
    for reg in SAVED:
        require(result["registers"][reg] == initial[reg], f"Callee register changed: {reg}")
    return result


def request_for(mode, variant=0, gain_input=0, sentinel=False):
    request = bytearray(REQUEST_SIZE)
    struct.pack_into("<H", request, 10, mode)
    struct.pack_into("<H", request, 1038, gain_input)
    request[1063] = variant
    if sentinel:
        struct.pack_into("<H", request, 12, 0xF00D)
    return request


def select_descriptor(image, request):
    result = call(image, DESCRIPTOR_SELECTOR, 0xB0, 12, {"a0": REQUEST}, [Region("request", REQUEST, request)])
    descriptor = result["registers"]["a0"]
    require(BASE <= descriptor <= BASE + len(image) - 52, "Descriptor outside image")
    table = struct.unpack_from("<I", image, descriptor - BASE)[0]
    return descriptor, table


def dispatch(image, request, flags=0x64602E, previous=None):
    context = bytearray(104)
    struct.pack_into("<I", context, 4, REQUEST)
    struct.pack_into("<I", context, 12, OUTPUT)
    struct.pack_into("<I", context, 56, flags)
    struct.pack_into("<I", context, 100, 0xFFFFFFFF)
    result = call(image, SELECTOR, 0xB0, 16, {"a0": CONTEXT},
                  [Region("request", REQUEST, request),
                   Region("output", OUTPUT, previous if previous is not None else bytes(5212), "rw", True),
                   Region("context", CONTEXT, context, "rw", True)])
    return memory(result, "output"), result


def upload(image, output):
    result = call(image, WRITER, 0xF0, 24, {"a0": BANK, "a1": OUTPUT},
                  [Region("output", OUTPUT, output),
                   Region("register_destination", BANK, b"\xa5" * 0x500, "w", True)])
    return memory(result, "register_destination"), result


def candidate(image):
    require(sha(image) == MAIN_SHA, "Requires exact stock E120 1400 main")
    offset = FIELD - BASE
    require(image[offset:offset + 2] == b"\x20\0", "Unexpected original coefficient")
    changed = bytearray(image)
    struct.pack_into("<h", changed, offset, 57)
    changed = bytes(changed)
    require(differences(image, changed) == [offset], "Patch escaped one expected byte")
    return changed


def run(stock):
    entry, blocks = select_e120(stock)
    original = blocks[0].payload
    changed = candidate(original)
    rows = []
    for mode in range(1, 13):
        for variant in (0, 1):
            request = request_for(mode, variant)
            descriptor, table = select_descriptor(original, request)
            for flags in (0, 0x64602E):
                a, ra = dispatch(original, request, flags)
                b, rb = dispatch(changed, request, flags)
                expected = [OUTPUT_FIELD] if table == TABLE and flags else []
                require(differences(a, b) == expected, "Unexpected mode/variant differential")
                require(memory(ra, "context") == memory(rb, "context"), "Context changed")
                require(ra["registers"] == rb["registers"], "Return registers changed")
                require(ra["completed"] == rb["completed"], "Instruction path changed")
                rows.append({"kind": "mode_matrix", "raw_mode": mode, "variant_1063": variant,
                             "flags": hex(flags), "descriptor": hex(descriptor), "table": hex(table),
                             "changed_output_offsets": expected, "instructions": rb["completed"]})
    # Interpolation positions include endpoints and values between the native knots.
    for value in (0, 1280, 1408, 1536, 2048, 3072, 4096, 5000):
        request = request_for(3, gain_input=value)
        a, _ = dispatch(original, request)
        b, _ = dispatch(changed, request)
        require(differences(a, b) == [OUTPUT_FIELD], "Gain scenario changed unexpected fields")
        require(struct.unpack_from("<h", a, OUTPUT_FIELD)[0] == 32, "Stock coefficient differs")
        require(struct.unpack_from("<h", b, OUTPUT_FIELD)[0] == 57, "Modified coefficient not consumed")
        wa, _ = upload(original, a)
        wb, _ = upload(changed, b)
        require(differences(wa, wb) == [BANK_FIELD], "Native register writer differential escaped field")
        require(wb[728:1020] == b[676:968], "Coefficient upload mapping differs")
        rows.append({"kind": "gain_and_register_copy", "request_halfword_1038": value,
                     "source_coefficient": 32, "modified_coefficient": 57,
                     "changed_output_offsets": [OUTPUT_FIELD], "changed_modeled_register_offsets": [BANK_FIELD]})
    request = request_for(3, sentinel=True)
    a, _ = dispatch(original, request)
    b, _ = dispatch(changed, request)
    require(a == b, "Sentinel bypass unexpectedly consumes edited table")
    rows.append({"kind": "sentinel_bypass", "unchanged": True})
    a = b = bytes(5212)
    for mode in (3, 2, 3, 4, 3, 1):
        request = request_for(mode)
        a, _ = dispatch(original, request, previous=a)
        b, _ = dispatch(changed, request, previous=b)
        require(differences(a, b) == ([OUTPUT_FIELD] if mode == 3 else []), "Stale coefficient after mode switch")
        rows.append({"kind": "reused_output", "raw_mode": mode, "changed_output_offsets": differences(a, b)})
    # Repack only in RAM, verify all component metadata and byte-exact rollback.
    modified_blocks = [container.replace_payload(blocks[0], changed), *blocks[1:]]
    encoded = container.reconstruct(modified_blocks)
    checked = container.parse(encoded)
    require(checked[0].payload == changed, "Repacked main mismatch")
    for old, new in zip(blocks, checked):
        require(old.header == new.header and old.trailer[:28] == new.trailer[:28], "Metadata changed")
    require(all(a.payload == b.payload for a, b in zip(blocks[1:], checked[1:])), "Other component changed")
    restored = container.reconstruct([container.replace_payload(checked[0], original), *checked[1:]])
    require(restored == stock, "Byte-exact stock rollback failed")
    offsets = differences(stock, encoded)
    return {"schema_version": 1, "all_assertions_passed": True, "cases": len(rows), "results": rows,
            "evidence": "Actual E120 1400 instructions under bounded synthetic request/RAM contracts",
            "stock_sha256": sha(stock), "main_sha256": sha(original), "changed_main_sha256": sha(changed),
            "edit": {"table": hex(TABLE), "flat_runtime_field": hex(FIELD), "decoded_offset": hex(FIELD - BASE),
                     "before_i16": 32, "after_i16": 57, "decoded_bytes_changed": 1,
                     "interpretation": "PEN-F-corresponding record-0 lightness coefficient; E120 visual hue sector and GUI mode label not qualified"},
            "entrypoints": {"descriptor_selector": hex(DESCRIPTOR_SELECTOR), "hsl_selector": hex(SELECTOR), "coefficient_writer": hex(WRITER)},
            "repack": {"performed_in_memory_only": True, "checksums_valid": True,
                       "metadata_preserved": True, "other_components_identical": True,
                       "encoded_changed_offsets": offsets, "stock_rollback_byte_identical": True},
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "tools/penf_emulator.py", ROOT / "tools/mn103_runner.c", ENGINE)},
            "limits": ["No whole boot, native loader replay, complete capture/preview/video lifecycle, UI or storage tests.",
                       "Flat main mapping supported by section descriptors; not a full runtime ownership proof.",
                       "Register writer destination is synthetic RAM, not an identified or contacted E120 peripheral bank.",
                       "No ISP pixels, visual color effect, physical alignment/timing/cache or recovery qualification.",
                       "Raw Picture Mode 3 and request byte 1063 are internal selectors; user-facing labels remain unverified.",
                       "GNU engine has known alignment/model limitations; no hardware safety conclusion."],
            "camera_accessed": False, "installable_output_saved": False, "stock_modified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"cases": report["cases"], "all_assertions_passed": True, "edit": report["edit"]}, indent=2))


if __name__ == "__main__":
    main()
