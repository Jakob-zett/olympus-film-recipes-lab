"""Qualify one cross-cell raw-word hit in the exact E120 1.4 ROM. MIT."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x60021020
MAIN_SHA = "309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39"
CONFIG, TARGET = 0x60041410, 0x6003E33F


def qualify(image):
    assert hashlib.sha256(image).hexdigest() == MAIN_SHA, "Wrong main image"
    def read(address, size):
        value = image[address - BASE:address - BASE + size]
        assert len(value) == size
        return value
    def u32(address):
        return struct.unpack("<I", read(address, 4))[0]
    # Original getter: validate low ID in 1..config->limits[1], then
    # table[(id & 0xfff)-1]. Do not omit its -4 displacement.
    instructions = {
        0x60031B35: "2dff0ff209a501c00f",
        0x60031B3F: "f382f8203cf8600218a1c307",
        0x60031B95: "fae2ff0ffa24cc0056f169f825fc",
    }
    for address, raw in instructions.items():
        assert read(address, len(bytes.fromhex(raw))) == bytes.fromhex(raw)
    table, limits = u32(CONFIG + 204), u32(CONFIG + 60)
    count = struct.unpack("<H", read(limits + 2, 2))[0]
    cell = TARGET & ~3
    index = (cell - table) // 4
    identifier = index + 1
    assert table == 0x6003DF74 and count == 255
    assert 1 <= identifier <= count and table + identifier * 4 - 4 == cell
    assert read(cell, 4).hex() == "b8938061"
    assert read(cell + 4, 4).hex() == "30948061"
    assert read(TARGET, 4).hex() == "61309480"
    return dict(
        probe_completed=True, passed=True, main_sha256=MAIN_SHA,
        target=hex(TARGET), target_bytes=read(TARGET, 4).hex(),
        table=hex(table), config=hex(CONFIG), limits=hex(limits), count=count,
        low_id=identifier, zero_based_index=index, cell=hex(cell),
        cell_value=hex(u32(cell)), next_cell_value=hex(u32(cell + 4)),
        formula="table + 4 * (id & 0xfff) - 4",
        classification="cross_boundary_window_of_original_pointer_cells",
        original_instruction_bytes={hex(k): v for k, v in instructions.items()},
        rejected_draft=dict(index=370, cell_value="0x61809430",
                            reason="Wrong index/cell and omitted -4 displacement"),
        physical_space_proven=False, camera_accessed=False,
        limits_of_evidence=[
            "Static original getter/configuration contract; no scheduler or physical mapping execution.",
            "Resolves this raw-word interpretation only; it does not establish ownership of the proposed extension.",
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.image.read_bytes())
    report["source_sha256"] = {"e120_lab/rom_pointer_anchor.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("passed", "low_id", "cell_value", "physical_space_proven")}))


if __name__ == "__main__":
    main()
