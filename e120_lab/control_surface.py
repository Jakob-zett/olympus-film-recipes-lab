"""Native E120 control inventory; no recipes, firmware exports or camera access.

SPDX-License-Identifier: MIT
Separates an observed ART combiner route from a qualified user grain control.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require, exact_matches, inventory, validate_stock, PENF_SHA
from e120_lab.native_probe import (BASE, REQUEST_SIZE, REQUEST, OUTPUT, CONTEXT, Region, call,
                                  memory, differences, ENGINE)
from e120_lab import pipeline_probe as pipeline
from e120_lab.initialization_probe import startup_data

ICM_OFFSET = 0x17A8
ICM_SELECTOR, ICM_BUILDER, ICM_WRITER = 0x604BD9E9, 0x604ACC37, 0x604796E0
ICM_BANKS = (0x9E000800, 0x9E004800)
CONTROLS = {"sharpness": (5670, 1058), "contrast": (5671, 1059), "saturation": (5673, 1061)}


def art_request(key, stage, kind=0):
    require(type(key) is int and 0 <= key <= 0xFFFFFFFF, "Invalid compound key")
    require(type(stage) is int and 0 <= stage <= 0xFFFF, "Invalid stage")
    require(kind in (0, 3), "Unreviewed request kind")
    request = bytearray(REQUEST_SIZE if kind == 0 else 624)
    request[8], request[9] = key >> 24, (key >> 16) & 255
    struct.pack_into("<HH", request, 10, key & 0xFFFF, stage)
    struct.pack_into("<H", request, 28, 0x200)
    request[16] = kind
    return bytes(request)


def grain_configuration(image, key, stage, kind=0):
    request = art_request(key, stage, kind)
    context = bytearray(192)
    struct.pack_into("<3I", context, 4, REQUEST, OUTPUT, OUTPUT + 0x20C)
    struct.pack_into("<I", context, 48, key)
    struct.pack_into("<I", context, 56, 0xFFFFFFFF)
    regions = [Region("request", REQUEST, request), Region("context", CONTEXT, context, "rw", True),
               Region("configuration", OUTPUT, bytes(8192), "rw", True)]
    selector = call(image, ICM_SELECTOR, 0x20, 8, {"a0": CONTEXT}, regions)
    result = call(image, ICM_BUILDER, 0xF0, 20, {"a0": CONTEXT}, regions)
    configuration = memory(result, "configuration")
    block = configuration[ICM_OFFSET:ICM_OFFSET + 164]
    return request, memory(result, "context"), configuration, {
        "compound_key": hex(key), "stage": hex(stage), "kind": kind, "request_bytes": len(request),
        "selected_combiner": selector["registers"]["d0"],
        "block_words_u32": list(struct.unpack("<41I", block)), "block_sha256": sha(block),
        "instructions": result["completed"], "request_read_only": True,
        "semantics": "Raw combiner configuration; individual words are not declared grain-strength/size units"}


def grain_upload(image, request, context, configuration, bank):
    require(bank in (0, 1), "Invalid bank")
    source = bytearray(configuration)
    struct.pack_into("<I", source, 0, (0x200, 0x400000)[bank])
    result = call(image, pipeline.BANK_DISPATCH, 0xF0, 24, {"a0": CONTEXT},
                  [Region("request", REQUEST, request), Region("context", CONTEXT, context),
                   Region("configuration", OUTPUT, source),
                   *[Region(f"icm{i}", at, b"\xa5" * 0x100, "w", True) for i, at in enumerate(ICM_BANKS)]])
    actual = memory(result, f"icm{bank}")
    block = configuration[ICM_OFFSET:ICM_OFFSET + 164]
    expected = bytearray(b"\xa5" * 0x100)
    expected[12:16], expected[56:216] = block[:4], block[4:164]
    require(actual == expected, "Native combiner-register copy differs")
    require(memory(result, f"icm{1-bank}") == b"\xa5" * 0x100, "Unselected combiner bank changed")
    return {"bank": bank, "address": hex(ICM_BANKS[bank]), "instructions": result["completed"],
            "exact_register_copy": True, "other_bank_untouched": True, "register_sha256": sha(actual)}


def parameter_job(mode, control, value, sensitivity):
    require(control in CONTROLS, "Unknown control")
    require(type(value) is int and -2 <= value <= 2, "Stock slider fixture must be -2..2")
    require(sensitivity in (1280, 2560), "Unreviewed sensitivity fixture")
    job = bytearray(pipeline.job_fixture(mode, 0, 0x200))
    struct.pack_into("<b", job, 36 + CONTROLS[control][0], value)
    struct.pack_into("<H", job, 36 + 268, sensitivity)
    return bytes(job)


def run(stock, reference):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    entry = next(e for e in inventory() if e["sha256"] == PENF_SHA)
    penf = validate_stock(reference, entry)[0].payload
    runtime, _ = startup_data(image)
    helpers, _ = pipeline.load_helpers(image)
    reference_checks = {
        "penf_creative_mono_mask_matches": [hex(BASE + p) for p in exact_matches(image, penf[0x60610742-BASE:0x60610942-BASE])],
        "penf_grain_gain_110_300_600_matches": [hex(BASE + p) for p in exact_matches(image, struct.pack("<3H", 110, 300, 600))],
        "penf_alternate_gain_50_75_100_matches": [hex(BASE + p) for p in exact_matches(image, struct.pack("<3H", 50, 75, 100))],
        "meaning": "Exact-match comparison only; absence does not prove absence of every alternative algorithm"}
    # The native diagnostic table maps ART value 104 to ROUGH_MONOCHROME.
    diagnostic_target = struct.unpack_from("<I", image, 0x6062250C-BASE + 4 * (104-100))[0]
    require(diagnostic_target == 0x60517CE1, "Diagnostic switch changed")
    require(image[diagnostic_target-BASE:diagnostic_target-BASE+2] == b"\xfc\xdc", "Unexpected label instruction")
    label_pointer = struct.unpack_from("<I", image, diagnostic_target-BASE+2)[0]
    label = image[label_pointer-BASE:label_pointer-BASE+80].split(b"\0",1)[0].decode("ascii")
    require("ROUGH_MONOCHROME" in label, "ART-104 label mismatch")
    grain_rows, uploaded = [], []
    for key, stage, kind in product((5, 0x01010068, 0x01020068), (0, 0x100, 0x901), (0, 3)):
        request, context, configuration, row = grain_configuration(image, key, stage, kind)
        expected = 1 if key in (0x01010068, 0x01020068) and stage == 0x100 else 0
        require(row["selected_combiner"] == expected, "Unexpected scoped grain route")
        grain_rows.append(row)
        if expected:
            uploaded.append({"key": hex(key), "kind": kind,
                             "banks": [grain_upload(image, request, context, configuration, bank) for bank in (0, 1)]})
    ordinary = []
    for mode, control, sensitivity in product(range(1, 6), CONTROLS, (1280, 2560)):
        baseline = None
        rows = []
        # Zero first; all comparisons use the same mode/sensitivity and owner contract.
        for value in (0, -2, -1, 1, 2):
            request, job = pipeline.pack(image, helpers, parameter_job(mode, control, value, sensitivity))
            require(struct.unpack_from("<b", request, CONTROLS[control][1])[0] == value, "Native slider transport changed")
            result = pipeline.configure(image, request, 0xFFFFFFFF, job, initialized_runtime=runtime)
            pipeline.returned(result)
            output = memory(result, "configuration")
            if baseline is None:
                baseline = output
            rows.append({"input": value, "changed_offsets_vs_zero": differences(baseline, output),
                         "output_sha256": sha(output), "instructions": result["completed"],
                         "sharpness_bytes": list(output[0x20C+12:0x20C+20]),
                         "tone_pointer": hex(struct.unpack_from("<I",output,0x20C+0x1230)[0])})
        ordinary.append({"mode": mode, "control": control, "sensitivity_raw": sensitivity, "cases": rows})
    return {"passed": True, "main_sha256": sha(image), "reference_main_sha256": sha(penf),
            "comparison_to_penf": reference_checks, "art104_diagnostic_label": label,
            "grain_routing_cases": grain_rows, "grain_upload_cases": uploaded,
            "ordinary_controls": ordinary, "recipe_profiles_created": False, "firmware_exported": False,
            "all_requested_controls_available": False, "camera_accessed": False,
            "limits": ["Native configuration and writes into modeled register RAM; no rendered pixels or physical grain validation.",
                       "ART combiner routing is not yet an independent per-profile grain strength/size control.",
                       "Stock slider transport/configuration does not qualify new menu entries or persistence.",
                       "Normal Monotone can show sensor/noise texture; these selected combiner tests do not classify a user's photographs."],
            "source_sha256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                (Path(__file__), ROOT/'e120_lab/pipeline_probe.py', ROOT/'e120_lab/native_probe.py',
                 ROOT/'e120_lab/initialization_probe.py', ENGINE)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.stock.read_bytes(), args.reference.read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({"passed": True, "grain_routes": len(report['grain_routing_cases']),
                      "grain_bank_cases": 2*len(report['grain_upload_cases']),
                      "slider_configurations": 5*len(report['ordinary_controls']), "recipes_created": False}))


if __name__ == '__main__':
    main()
