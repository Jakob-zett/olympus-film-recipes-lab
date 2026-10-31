"""E120 native packer, color configuration and bank-selection boundaries.

SPDX-License-Identifier: MIT
This composes isolated native routines with an explicit synthetic job/context.
It does not execute a complete capture/preview scheduler or an ISP.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import (BASE, MAIN_SHA, CALLER, STACK, SP, SAVED, REQUEST,
    OUTPUT, CONTEXT, OUTPUT_FIELD, BANK_FIELD, REQUEST_SIZE, Region, execute, ENGINE,
    call, memory, candidate, differences)

JOB = 0x19030000
PACKER, CONFIGURE, BANK_DISPATCH = 0x60486F63, 0x604B500E, 0x604789CF
HELPER_SOURCE_OFFSET, HELPER_ADDRESS, HELPER_SIZE = 0x111D7E0, 0x47001000, 0x1000
CONFIG_FIELD = 0x20C + OUTPUT_FIELD
BANKS = (0x9E001800, 0x9E005800)
BANK_STOPS = (0x60478A6C, 0x60478A8E)  # Before LUT call, after coefficient writer.


def load_helpers(image):
    require(sha(image) == MAIN_SHA, "Requires exact E120 main before helper relocation")
    source = image[HELPER_SOURCE_OFFSET:HELPER_SOURCE_OFFSET + HELPER_SIZE]
    # This original loop has no calls or data reads from the rest of Main.
    # Map its exact 24 bytes instead of transferring 21 MiB to every process.
    # Any unexpected instruction/data dependency now faults rather than hiding
    # inside an unnecessarily broad executable mapping.
    copy_start, copy_end = 0x60021285, 0x6002129D
    result = execute([Region("native_helper_copy", copy_start, image[copy_start-BASE:copy_end-BASE], "rx"),
                      Region("supplied_flash_read_result", 0xA113E800, source),
                      Region("helper_destination", HELPER_ADDRESS, b"\xa5" * HELPER_SIZE, "rw", True)],
                     {"pc": 0x60021285}, 0x6002129D, limit=10000)
    require(result["status"] == "returned", "Native helper copy failed")
    helpers = memory(result, "helper_destination")
    require(helpers == source, "Native helper copy differs from source bytes")
    return helpers, {"native_copy_start": "0x60021285", "stop": "0x6002129d",
                     "source_alias": "0xa113e800", "destination": hex(HELPER_ADDRESS),
                     "bytes": HELPER_SIZE, "sha256": sha(helpers), "instructions": result["completed"],
                     "mapped_code_bytes": copy_end-copy_start,
                     "scope": "Native word-copy loop; source bytes supplied from verified file, flash service not executed"}


def job_fixture(mode, variant, source_format):
    require(type(mode) is int and 1 <= mode <= 5, "Mode fixture must be 1..5")
    require(type(variant) is int and variant in (0, 1), "Variant fixture must be 0 or 1")
    require(source_format in (0x100, 0x200), "Only reviewed source-format classes")
    job = bytearray(0x3A40)
    struct.pack_into("<H", job, 14, mode)
    # Synthetic source descriptor: buffer pointer is deliberately unmapped.
    struct.pack_into("<I", job, 36, 0x40000000)
    struct.pack_into("<6H", job, 44, source_format, 256, 256, 256, 256, 256)
    job[36 + 5675] = variant
    return bytes(job)


def pack(image, helpers, job, *, destination_size=REQUEST_SIZE):
    result = call(image, PACKER, 0xF0, 28, {"a0": JOB, "a1": REQUEST, "d0": 0},
                  [Region("job", JOB, job),
                   Region("request", REQUEST, b"\xa5" * destination_size, "rw", True),
                   Region("helpers", HELPER_ADDRESS, helpers, "rx")])
    request = memory(result, "request")
    # This exact source-descriptor loop appears after request creation in the
    # reviewed job code. Execute the excerpt, but do not claim its preceding
    # operation/allocator checks or entire caller have been reproduced.
    copied = execute([Region("main", BASE, image, "rx"), Region("job", JOB, job),
                      Region("request", REQUEST, request, "rw", True)],
                     {"pc": 0x6048EB0B, "d3": JOB, "a3": REQUEST}, 0x6048EB1C, limit=200)
    require(copied["status"] == "returned", "Native descriptor copy failed")
    request = memory(copied, "request")
    require(request[20:84] == job[36:100], "Source descriptor changed")
    require(request[10:12] == job[14:16], "Packer did not propagate mode")
    require(request[1063] == job[36 + 5675], "Packer did not propagate variant")
    # Obtain an actual operation record through E120's selector, then execute
    # its request/record linking excerpt before the queue/service boundary.
    owner = call(image, 0x60486E0B, 0xA0, 8, {"a0": JOB}, [Region("job", JOB, job, "rw", True)])
    record = owner["registers"]["a0"]
    require(record == JOB + 14044, "Unexpected first free E120 operation record")
    owned_job = memory(owner, "job")
    linked = execute([Region("main", BASE, image, "rx"), Region("job", JOB, owned_job, "rw", True),
                      Region("request", REQUEST, request, "rw", True)],
                     {"pc": 0x60486E63, "a0": record, "a3": REQUEST, "d3": record}, 0x60486E7D, limit=100)
    require(linked["status"] == "returned", "Native request ownership link failed")
    request, owned_job = memory(linked, "request"), memory(linked, "job")
    require(struct.unpack_from("<I", request, 4)[0] == record, "Request owner not linked")
    require(struct.unpack_from("<I", owned_job, 14044 + 8)[0] == REQUEST, "Owner request not linked")
    return request, owned_job


def configure(image, request, flags, job, *, previous=None, initialized_runtime=None, extra_regions=()):
    require(len(request) == REQUEST_SIZE, "E120 request must be exactly 1116 bytes")
    require(previous is None or len(previous) == 8192, "Configuration fixture size mismatch")
    require(initialized_runtime is None or len(initialized_runtime) == 0x1F4CC, "Startup data extent mismatch")
    context = bytearray(192)
    struct.pack_into("<3I", context, 4, REQUEST, OUTPUT, OUTPUT + 0x20C)
    struct.pack_into("<I", context, 20, REQUEST + 20)
    struct.pack_into("<I", context, 48, struct.unpack_from("<H", request, 10)[0])
    struct.pack_into("<I", context, 56, flags)
    code = b"\xdd" + struct.pack("<i", CONFIGURE - CALLER) + bytes((0x20, 8))
    initialized = [] if initialized_runtime is None else [Region("startup_data", 0x615DC540, initialized_runtime)]
    return execute([Region("main", BASE, image, "rx"), Region("caller", CALLER, code, "rx"),
                    *initialized, *extra_regions,
                    Region("stack", STACK, bytes(0x10000), "rw"), Region("request", REQUEST, request),
                    Region("job", JOB, job, "rw", True),
                    Region("configuration", OUTPUT, previous if previous is not None else bytes(8192), "rw", True),
                    Region("context", CONTEXT, context, "rw", True)],
                   dict(SAVED, pc=CALLER, sp=SP, psw=0, a0=CONTEXT), CALLER + 7,
                   limit=50000, trace_limit=8, trace_tail=True)


def returned(result):
    require(result["status"] == "returned", f"Configuration stopped: {result.get('fault')}")
    require(result["registers"]["sp"] == SP, "Stack not restored")
    require(all(result["registers"][k] == v for k, v in SAVED.items()), "Callee registers changed")


def register_prefix(image, request, configuration, context, bank):
    require(bank in (0, 1), "Unknown bank")
    config = bytearray(configuration)
    struct.pack_into("<I", config, 0, (8, 0x10000)[bank])
    code = b"\xdd" + struct.pack("<i", BANK_DISPATCH - CALLER) + bytes((0xF0, 24))
    result = execute([Region("main", BASE, image, "rx"), Region("caller", CALLER, code, "rx"),
                      Region("stack", STACK, bytes(0x10000), "rw"), Region("request", REQUEST, request),
                      Region("configuration", OUTPUT, config), Region("context", CONTEXT, context, "rw", True),
                      *[Region(f"bank{i}", at, b"\xa5" * 0x500, "w", True) for i, at in enumerate(BANKS)]],
                     dict(SAVED, pc=CALLER, sp=SP, psw=0, a0=CONTEXT), BANK_STOPS[bank], limit=20000)
    require(result["status"] == "returned", "Did not reach pre-LUT bank boundary")
    require(memory(result, f"bank{1-bank}") == b"\xa5" * 0x500, "Unselected bank written")
    return memory(result, f"bank{bank}")


def diagnostic_labels(image):
    labels = []
    for value in range(1, 6):
        result = execute([Region("main", BASE, image, "rx")], {"pc": 0x606C4F7F, "d2": value},
                         0x606C504C, limit=100)
        require(result["status"] == "returned", "Diagnostic label switch did not reach output boundary")
        at = result["registers"]["a0"] - BASE
        require(0 <= at < len(image), "Label outside main")
        label = image[at:at + 80].split(b"\0", 1)[0].decode("ascii")
        labels.append({"diagnostic_enum_value": value, "label": label})
    require(labels[2]["label"] == "COLORTONE_FLAT", "Diagnostic enum-3 label changed")
    return {"values": labels,
            "limit": "Native diagnostic enum switch only. Its identity with the request enum and the GUI label is not yet proved."}


def negative_controls(image, helpers, job, request, owned_job):
    results = []
    code = b"\xdd" + struct.pack("<i", PACKER - CALLER) + bytes((0xF0, 28))
    for name, size, include_helpers in (("short_request_destination", 1115, True),
                                         ("missing_relocated_helpers", 1116, False)):
        regions = [Region("main", BASE, image, "rx"), Region("caller", CALLER, code, "rx"),
                   Region("stack", STACK, bytes(0x10000), "rw"), Region("job", JOB, job),
                   Region("request", REQUEST, bytes(size), "rw")]
        if include_helpers:
            regions.append(Region("helpers", HELPER_ADDRESS, helpers, "rx"))
        result = execute(regions, dict(SAVED, pc=CALLER, sp=SP, a0=JOB, a1=REQUEST, d0=0),
                         CALLER + 7, limit=10000)
        require(result["status"] == "memory_fault", f"Missing input did not stop: {name}")
        fault = result["fault"]
        if include_helpers:
            require(REQUEST <= fault["address"] < REQUEST + REQUEST_SIZE and fault["access"] == "write",
                    "Short request failed somewhere other than its write boundary")
        else:
            require(fault["address"] == 0x47001D97 and fault["access"] == "execute",
                    "Missing helpers failed somewhere other than native entry")
        results.append({"case": name, "status": result["status"], "fault": fault})
    broken = bytearray(request)
    struct.pack_into("<I", broken, 4, 0)
    result = configure(image, bytes(broken), 0x20, owned_job)
    require(result["status"] == "memory_fault" and result["fault"]["address"] == 0,
            "Unlinked callback did not stop")
    results.append({"case": "unlinked_request_owner", "status": result["status"], "fault": result["fault"]})
    return results


def run(stock):
    _, blocks = select_e120(stock)
    original = blocks[0].payload
    changed = candidate(original)
    helpers, helper_report = load_helpers(original)
    rows, bank_rows = [], []
    for mode, variant, fmt in product(range(1, 6), (0, 1), (0x100, 0x200)):
        job = job_fixture(mode, variant, fmt)
        request, owned_job = pack(original, helpers, job)
        require(pack(changed, helpers, job) == (request, owned_job), "Table edit affected request packing")
        for flags in (0, 0x20):
            a, b = configure(original, request, flags, owned_job), configure(changed, request, flags, owned_job)
            returned(a); returned(b)
            old, new = memory(a, "configuration"), memory(b, "configuration")
            expected = [CONFIG_FIELD] if mode == 3 and variant == 0 and flags else []
            require(differences(old, new) == expected, "Unexpected full-configuration differential")
            require(memory(a, "context") == memory(b, "context"), "Context changed")
            require(memory(a, "job") == memory(b, "job"), "Owner state differential")
            require(a["registers"] == b["registers"] and a["completed"] == b["completed"], "Return/path changed")
            rows.append({"raw_mode": mode, "variant": variant, "source_format": hex(fmt), "dirty_flags": hex(flags),
                         "changed_configuration_offsets": expected, "instructions": b["completed"]})
            if expected:
                require(struct.unpack_from("<h", new, CONFIG_FIELD)[0] == 57, "Coefficient not propagated")
                for bank in (0, 1):
                    wa = register_prefix(original, request, old, memory(a, "context"), bank)
                    wb = register_prefix(changed, request, new, memory(b, "context"), bank)
                    require(differences(wa, wb) == [BANK_FIELD], "Bank differential escaped field")
                    require(struct.unpack_from("<h", wb, BANK_FIELD)[0] == 57, "Wrong bank coefficient")
                    bank_rows.append({"source_format": hex(fmt), "bank": bank, "address": hex(BANKS[bank]),
                                      "changed_offset": BANK_FIELD, "other_bank_untouched": True,
                                      "stop_before_lut_call": hex(BANK_STOPS[bank])})
    previous_a = previous_b = bytes(8192)
    for mode in (3, 2, 3, 4, 3, 1):
        request, owned_job = pack(original, helpers, job_fixture(mode, 0, 0x200))
        a = configure(original, request, 0x20, owned_job, previous=previous_a)
        b = configure(changed, request, 0x20, owned_job, previous=previous_b)
        returned(a); returned(b)
        previous_a, previous_b = memory(a, "configuration"), memory(b, "configuration")
        require(differences(previous_a, previous_b) == ([CONFIG_FIELD] if mode == 3 else []), "Stale field after mode switch")
    request, owned_job = pack(original, helpers, job_fixture(3, 0, 0x200))
    blocked = [configure(image, request, 0xFFFFFFFF, owned_job) for image in (original, changed)]
    require(all(r["status"] == "memory_fault" and r["fault"]["address"] == 0x615DFF8C for r in blocked),
            "Full-dirty initialization boundary changed")
    return {"passed": True, "stock_sha256": sha(stock), "main_sha256": sha(original),
            "request_bytes": REQUEST_SIZE, "helper_copy": helper_report, "configuration_cases": rows,
            "ownership": {"native_record_selector": "0x60486e0b", "record_offset": 14044,
                          "record_stride": 52, "native_link_excerpt": "0x60486e63→0x60486e7d",
                          "upstream_job_callback_fixture": "null; native optional-callback branch returns 1"},
            "bank_cases": bank_rows, "reused_configuration_modes": [3, 2, 3, 4, 3, 1],
            "diagnostic_labels": diagnostic_labels(original),
            "negative_controls": negative_controls(original, helpers, job_fixture(3, 0, 0x200), request, owned_job),
            "known_boundary": {"dirty_flags": "0xffffffff", "status": "memory_fault", "address": "0x615dff8c",
                               "instruction": "0x604b8dd3", "table_base": "0x615dff78",
                               "same_for_stock_and_candidate": True, "missing_data_not_synthesized": True},
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "e120_lab/native_probe.py", ROOT / "tools/penf_emulator.py", ENGINE)},
            "limits": ["Synthetic job and partial-update dirty flags; producer/capture/preview lifecycle not executed.",
                       "Native descriptor-copy excerpt is joined explicitly; its original caller's allocation/stage checks are excluded.",
                       "Operation record allocated/linked natively; upstream job callback intentionally absent, task submission not executed.",
                       "Bank bits are fixture choices. Real E120 addresses are selected by native code, but mapped to test RAM only.",
                       "Stops before LUT upload; no IRQ completion, physical ISP pixels, UI operation, persistence or recovery test.",
                       "Diagnostic COLORTONE enum and request mode have not been connected to a verified GUI menu label."],
            "camera_accessed": False, "firmware_saved_or_flashed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "configuration_cases": len(report["configuration_cases"]),
                      "bank_cases": len(report["bank_cases"]), "request_bytes": REQUEST_SIZE}))


if __name__ == "__main__":
    main()
