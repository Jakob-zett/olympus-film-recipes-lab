"""Qualify E120 startup data provenance and complete color dirty-mask processing.

SPDX-License-Identifier: MIT
No camera access; native storage request stops before the storage backend.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, sha, require, select_e120
from e120_lab.native_probe import (BASE, MAIN_SHA, Region, execute, ENGINE, STACK, SP,
                                  memory, candidate, differences, TABLE, FIELD)
from e120_lab import pipeline_probe as pipeline

DATA_SOURCE, DATA_END, DATA_RAM = 0x601D0000, 0x601EF4CC, 0x615DC540
POINTER_TABLE = 0x615DFF78


def startup_data(image):
    require(sha(image) == MAIN_SHA, "Startup mapping requires E120 1400")
    constants_start,constants_end = 0x6002119B,0x600211BF
    request_start,request_end = 0x600211EB,0x60021210
    constants = execute([Region("native_end_constants", constants_start,
                                image[constants_start-BASE:constants_end-BASE], "rx"),
                         Region("boot_globals", 0x617FE384, b"\xa5" * 16, "rw", True)],
                        {"pc": 0x6002119B}, 0x600211BF, limit=100)
    require(constants["status"] == "returned", "Native source-end initialization failed")
    globals_data = memory(constants, "boot_globals")
    require(struct.unpack_from("<I", globals_data)[0] == DATA_END, "Wrong native source end")
    request = execute([Region("native_data_request", request_start,
                              image[request_start-BASE:request_end-BASE], "rx"),
                       Region("boot_globals", 0x617FE384, globals_data),
                       Region("stack", STACK, bytes(0x10000), "rw")],
                      {"pc": 0x600211EB, "sp": SP}, 0x600224FB, limit=100)
    require(request["status"] == "returned", "Native initialized-data request did not reach boundary")
    regs = request["registers"]
    require((regs["a0"], regs["a1"], regs["d1"]) == (0x404AF000, 0xA15DC540, DATA_END - DATA_SOURCE),
            "Unexpected native initialized-data mapping")
    require(regs["a0"] - 0x40300020 == DATA_SOURCE - BASE, "Flash/file offset mismatch")
    runtime = image[DATA_SOURCE - BASE:DATA_END - BASE]
    pointers = struct.unpack_from("<11I", runtime, POINTER_TABLE - DATA_RAM)
    require(pointers == tuple(0x605ED1FE + 4 * i for i in range(11)), "Unexpected chroma pointer table")
    pairs = [list(struct.unpack_from("<2H", image, ptr - BASE)) for ptr in pointers]
    return runtime, {"passed": True, "native_end_initializer": "0x6002119b..0x600211bf",
        "native_read_request": "0x600211eb→0x600224fb", "source_flash": hex(regs["a0"]),
        "destination_alias": hex(regs["a1"]), "runtime_start": hex(DATA_RAM),
        "source_flat_start": hex(DATA_SOURCE), "source_flat_end": hex(DATA_END), "bytes": len(runtime),
        "runtime_sha256": sha(runtime), "pointer_table_runtime": hex(POINTER_TABLE),
        "mapped_code_bytes": [constants_end-constants_start,request_end-request_start],
        "pointer_table_flat_source": hex(DATA_SOURCE + POINTER_TABLE - DATA_RAM),
        "pointers": [hex(p) for p in pointers], "coefficient_pairs": pairs,
        "storage_service_executed": False,
        "scope": "Native request proves source/destination/extent; flash read represented by exact verified source bytes."}


def lut_ranges(configuration):
    # E120 native writer 60479a79..60479b8d: four 128-word and six
    # 128-halfword streams. These exceed the 96-entry source subdivisions.
    result = []
    output = configuration[0x20C:]
    for index in range(10):
        pointer = struct.unpack_from("<I", output, 0x1434 + index * 4)[0]
        width = (4, 4, 4, 2, 4, 2, 2, 2, 2, 2)[index]
        result.append({"index": index, "source": pointer, "bytes": 128 * width, "width": width})
    return result


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    altered = candidate(image)
    runtime, init = startup_data(image)
    helpers, _ = pipeline.load_helpers(image)
    rows, tail_consumers = [], []
    for mode, variant, fmt in product(range(1, 6), (0, 1), (0x100, 0x200)):
        request, owned = pipeline.pack(image, helpers, pipeline.job_fixture(mode, variant, fmt))
        a = pipeline.configure(image, request, 0xFFFFFFFF, owned, initialized_runtime=runtime)
        b = pipeline.configure(altered, request, 0xFFFFFFFF, owned, initialized_runtime=runtime)
        pipeline.returned(a); pipeline.returned(b)
        old, new = memory(a, "configuration"), memory(b, "configuration")
        expected = [pipeline.CONFIG_FIELD] if mode == 3 and variant == 0 else []
        require(differences(old, new) == expected, "Unexpected full-dirty coefficient difference")
        require(memory(a, "context") == memory(b, "context") and memory(a, "job") == memory(b, "job"), "State differential")
        rows.append({"raw_mode": mode, "variant": variant, "source_format": hex(fmt),
                     "instructions": b["completed"], "changed_configuration_offsets": expected})
        for stream in lut_ranges(old):
            if stream["source"] <= FIELD < stream["source"] + stream["bytes"]:
                tail_consumers.append({"raw_mode": mode, "variant": variant, "source_format": hex(fmt),
                                       "lut_index": stream["index"], "source": hex(stream["source"]),
                                       "bytes": stream["bytes"], "field_in_read_extent": hex(FIELD)})
    return {"passed": True, "main_sha256": sha(image), "startup_data": init,
            "full_dirty_cases": rows, "old_record0_field_lut_read_overlap": tail_consumers,
            "interpretation": "Configuration passes; record-0 candidate overlaps adjacent-table LUT reads and requires revision before packaging.",
            "camera_accessed": False, "package_created": False,
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                              (Path(__file__), ROOT / "e120_lab/pipeline_probe.py", ROOT / "e120_lab/native_probe.py", ENGINE)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"full_dirty_cases": len(report["full_dirty_cases"]),
                      "lut_overlap_cases": len(report["old_record0_field_lut_read_overlap"])}))


if __name__ == "__main__":
    main()
