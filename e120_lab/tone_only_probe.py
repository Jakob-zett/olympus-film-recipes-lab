"""Compare an in-place E120 1.4 tone edit in the emulator. SPDX-License-Identifier: MIT."""
import argparse
from itertools import product
import json
from pathlib import Path
import struct
from unittest.mock import patch

from e120_lab import pipeline_probe as pipeline, qualification
from e120_lab.grain_variants import CURVE_FIELD
from e120_lab.initialization_probe import startup_data
from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import BASE, MAIN_SHA, memory
import penf_emulator

ENGINE_SHA = "5568935daa5265e7248da54dbb202536ba98480b8574f992bbae0be327f214a3"
CURVE_ADDRESS = 0x605DF74E
CURVE_SHA = "cbfb61b69ed5f06b5805d812457afdda46d81891814694cd0fefa10c1f6bb61d"
TONE_FORMAT = "<256H"
TONE_BYTES = struct.calcsize(TONE_FORMAT)


def compare(image):
    require(sha(image) == MAIN_SHA, "Requires exact decoded E120 1.4 Main")
    offset = CURVE_ADDRESS - BASE
    stock_table = image[offset:offset + TONE_BYTES]
    require(sha(stock_table) == CURVE_SHA, "Unexpected original tone table")
    stock = struct.unpack(TONE_FORMAT, stock_table)
    lifted = tuple(value + min(value, 1023 - value) // 16 for value in stock)
    for values in (stock, lifted):
        require(values[0] == 0 and values[-1] == 1023
                and all(a <= b for a, b in zip(values, values[1:])),
                "Tone table must be monotonic with original endpoints")
    lifted_table = struct.pack(TONE_FORMAT, *lifted)
    modified = image[:offset] + lifted_table + image[offset + TONE_BYTES:]

    helpers, _ = pipeline.load_helpers(image)
    runtime, _ = startup_data(image)
    settings = list(product(range(1, 6), (0, 1), (0x100, 0x200), (0,)))
    settings.extend((3, 0, 0x200, tone) for tone in (-1, 1, 2))
    cases = []
    for mode, space, fmt, tone in settings:
        job = bytearray(pipeline.job_fixture(mode, space, fmt))
        struct.pack_into("<b", job, 36 + 5672, tone)
        request, owner = pipeline.pack(image, helpers, job)
        require(pipeline.pack(modified, helpers, job) == (request, owner),
                "Tone edit changed the packed request or owner")
        require(struct.unpack_from("<b", request, 1060)[0] == tone,
                "Unexpected native tone selector input")
        results = [
            pipeline.configure(main, request, 0xFFFFFFFF, owner, initialized_runtime=runtime)
            for main in (image, modified)
        ]
        control, changed = results
        for result in results:
            pipeline.returned(result)
        for name in ("configuration", "context", "job"):
            require(memory(control, name) == memory(changed, name),
                    f"Tone edit changed native {name}")
        require(all(control[key] == changed[key] for key in ("registers", "completed")),
                "Tone edit changed native configuration control flow")

        config = memory(control, "configuration")
        pointer = struct.unpack_from("<I", config, CURVE_FIELD)[0]
        selected = mode == 3 and tone == 0
        require((pointer == CURVE_ADDRESS) == selected, "Unexpected tone table selection")
        banks = []
        for bank in (0, 1):
            writes = [
                qualification.upload(main, request, config, memory(result, "context"),
                                     memory(result, "job"), bank)
                for main, result in zip((image, modified), results)
            ]
            before, after = writes
            require(all(before[key] == after[key] for key in
                        ("coeff", "context", "cache", "instructions")),
                    "Tone edit changed upload state or coefficients")
            expected = before["lut"]
            if selected:
                require(expected[:1024] == struct.pack("<256I", *stock),
                        "Stock LUT prefix differs from the original tone table")
                expected = struct.pack("<256I", *lifted) + expected[1024:]
            require(after["lut"] == expected, "Unexpected LUT write outside selected tone data")
            banks.append({"bank": bank, "tone_lut_changed": selected,
                          "native_instructions": after["instructions"]})
        cases.append({"raw_mode": mode, "space_fixture": space, "format": hex(fmt),
                      "tone_selector_input": tone, "tone_pointer": hex(pointer),
                      "banks": banks})

    return {
        "passed": True,
        "stock_main_sha256": sha(image),
        "modified_main_sha256": sha(modified),
        "engine_sha256": ENGINE_SHA,
        "stock_table_sha256": CURVE_SHA,
        "modified_table_sha256": sha(lifted_table),
        "changed_main_bytes": sum(a != b for a, b in zip(stock_table, lifted_table)),
        "changed_tone_entries": sum(a != b for a, b in zip(stock, lifted)),
        "tone_samples": {str(i): [stock[i], lifted[i]] for i in (0, 32, 64, 128, 192, 224, 255)},
        "cases": cases,
        "scope": {
            "modes_are_internal_ids": True,
            "source_descriptors_are_fixtures": True,
            "coefficient_banks_are_modeled_ram": True,
            "cache_state": "cold fixture",
            "modeled_services": list(qualification.LOCKS.values()),
            "camera_accessed": False,
            "firmware_exported": False,
            "pixels_validated": False
        },
        "source_sha256": {
            str(path.relative_to(ROOT)): sha(path.read_bytes())
            for path in (Path(__file__).resolve(), ROOT / "e120_lab/pipeline_probe.py",
                         ROOT / "e120_lab/qualification.py", ROOT / "e120_lab/native_probe.py",
                         ROOT / "e120_lab/initialization_probe.py", ROOT / "e120_lab/runtime.py",
                         ROOT / "e120_lab/grain_variants.py", ROOT / "tools/penf_emulator.py",
                         ROOT / "tools/penf_boot_emulator.py")
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main", type=Path, required=True, help="Exact decoded E120 1.4 Main")
    parser.add_argument("--engine", type=Path, required=True, help="Pinned default MN103 emulator")
    parser.add_argument("--out", type=Path, required=True, help="New JSON evidence file")
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new output path")
    require(sha(args.engine.read_bytes()) == ENGINE_SHA, "Emulator identity differs")
    with patch.object(penf_emulator, "ENGINE", args.engine.resolve()):
        report = compare(args.main.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({"passed": True, "configurations": len(report["cases"]),
                      "bank_pairs": sum(len(case["banks"]) for case in report["cases"]),
                      "changed_tone_entries": report["changed_tone_entries"]}))


if __name__ == "__main__":
    main()
