"""Reproduce scoped E120 code windows from exact local stock. SPDX-License-Identifier: MIT."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from e120_lab.lab import select_e120, sha, require
from e120_lab.native_probe import BASE, MAIN_SHA

WINDOWS = {
    "descriptor-selector": (0x604B8F1A, 0x604B922D),
    "generic-hsl-builder": (0x604B93D8, 0x604B9738),
    "hsl-selector": (0x604B974D, 0x604B97F8),
    "coefficient-writer": (0x604790A2, 0x6047927A),
    "e120-request-packer": (0x60486F63, 0x604871EA),
    "operation-record-selector": (0x60486E0B, 0x60486E2F),
    "request-owner-link-excerpt": (0x60486E5F, 0x60486E7D),
    "source-descriptor-copy-excerpt": (0x6048EB0B, 0x6048EB1C),
    "configuration-dispatch": (0x604B500E, 0x604B5079),
    "configuration-sequence": (0x604BA774, 0x604BA83F),
    "bank-dispatch-prefix": (0x604789CF, 0x60478A9A),
    "helper-relocation-excerpt": (0x60021285, 0x6002129D),
    "diagnostic-label-excerpt": (0x606C4F7F, 0x606C504C),
    "uninitialized-table-consumer": (0x604B8DAC, 0x604B8DE7),
    "startup-source-end": (0x6002119B, 0x600211BF),
    "startup-data-load-request": (0x600211EB, 0x60021210),
    "complete-lut-writer": (0x60479960, 0x60479B92),
    "e120-shared-updater": (0x60EB8E8B, 0x60EB9A24),
    "e120-update-backend-boundary": (0x60EB9A7D, 0x60EB9ADC),
    "e120-sd-client": (0x60EB8522, 0x60EB8774),
    "e120-icm-selector": (0x604BD9E9, 0x604BDC3B),
    "e120-icm-builder": (0x604ACC37, 0x604AD2E6),
    "e120-icm-register-writer": (0x604796E0, 0x604796FE),
    "e120-yc-sharpening-builder": (0x604B61AB, 0x604B6473),
    "e120-six-axis-builder": (0x604B7AFF, 0x604B7FE4),
    "e120-compact-kind3-packer": (0x604873CA, 0x60487477),
    "e120-grain-intermediate-job": (0x6048C10A, 0x6048C236),
    "e120-grain-final-job": (0x6048C483, 0x6048C4F4),
    "e120-art-diagnostic-labels": (0x60517CA0, 0x60517D5F),
    "e120-named-profile-parameter-fields": (0x604F5337, 0x604F53CF),
    "e120-grain-resource-directories": (0x60297835, 0x602978C7),
    "e120-resource-accessor": (0x60297CBC, 0x602982D9),
    "e120-resource-size-query": (0x60298330, 0x602983DF),
    "e120-grain-acquisition-callsite": (0x6048A3BF, 0x6048A485),
    "e120-grain-source-callback": (0x6048C091, 0x6048C10A),
    "e120-grain-resource-wrapper": (0x6049C5A6, 0x6049C5CB),
    "e120-grain-source-geometry": (0x6049CA81, 0x6049CBB6),
    "e120-grain-source-builder": (0x6049CE75, 0x6049D185),
    "e120-thread-state-query": (0x60039214, 0x60039230),
    "e120-operation-wrapper": (0x60486C5E, 0x60486CC4),
    "e120-operation-dispatch": (0x604877E3, 0x60487DB0),
    "e120-processing-kind-dispatch": (0x6046AA49, 0x6046AAB6),
    "e120-processing-context-path": (0x6046AC41, 0x6046ACD9),
    "e120-context-binding-prefix": (0x60477961, 0x60477B20),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--objdump", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    _, blocks = select_e120(args.stock.read_bytes())
    data = blocks[0].payload
    require(sha(data) == MAIN_SHA, "Windows require E120 build 1400")
    require(not args.out.exists(), "Output directory must be new")
    tool = args.objdump.resolve()
    version = subprocess.check_output([str(tool), "--version"], text=True).splitlines()[0]
    outputs, windows = {}, []
    with tempfile.TemporaryDirectory(prefix="e120-disassembly-") as directory:
        image = Path(directory) / "e120-main.bin"
        image.write_bytes(data)
        for name, (start, stop) in WINDOWS.items():
            command = [str(tool), "-b", "binary", "-m", "mn10300", "-D", "-z", "--insn-width=16",
                       f"--adjust-vma={BASE:#x}", f"--start-address={start:#x}",
                       f"--stop-address={stop:#x}", str(image)]
            # Normalize the temporary path so reports reproduce across runs.
            output = subprocess.check_output(command, text=True).replace(str(image), "e120-main.bin")
            outputs[name] = output
            windows.append({"name": name, "start": hex(start), "stop_exclusive": hex(stop),
                            "code_sha256": sha(data[start - BASE:stop - BASE]),
                            "listing_sha256": sha(output.encode())})
    sections = []
    for index in range(8):
        at = 0x60026CD0 + index * 12
        destination, source, repeated = struct.unpack_from("<3I", data, at - BASE)
        sections.append({"descriptor_address": hex(at), "words": [hex(destination), hex(source), hex(repeated)],
                         "source_offset_equals_flat_destination_offset": source - 0x40300020 == destination - BASE})
    report = {"main_sha256": sha(data), "objdump_version": version, "objdump_sha256": sha(tool.read_bytes()),
              "flat_base": hex(BASE), "windows": windows, "section_descriptor_rows": sections,
              "limitations": ["Static descriptor relationship supports this flat analysis mapping; native loader not replayed.",
                              "GNU objdump labels some multiply instructions udf00; the pinned simulator names these mulq.",
                              "Generated listings contain vendor code and remain local, excluded from Git."]}
    args.out.mkdir(parents=True)
    for name, text in outputs.items():
        (args.out / f"{name}.asm").write_text(text)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"windows": len(windows), "main_sha256": report["main_sha256"]}))


if __name__ == "__main__":
    main()
