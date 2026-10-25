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
