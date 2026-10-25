"""Read-only stock inspection and synthetic H/L modification; never device I/O.

SPDX-License-Identifier: MIT
The imported upstream container module has its own rights/provenance policy.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import oly_container as container

UPSTREAM_COMMIT = "539fcf1fa9eda5fdef8ede4deeab94a4691d94c3"
TABLE_SIZE = 3028
TABLE_SHA = "a33d64bdb78ac41ba24ccbff820380f563211a095ac08a12a7c37a51b5c00531"
PENF_SHA = "77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c"
# PEN-F only. Never use this mapping to assign an E120 CPU address.
PENF_TABLE_OFFSET = 0x60622D74 - 0x60021020
LIGHTNESS = (-300, -250, -200, -150, -100, -50, -25, 0, 25, 50, 100, 150, 200, 250, 300)
SYNTHETIC_TABLE_OFFSET = 128
MARKER = b"E120-LAB: SYNTHETIC DATA ONLY; NOT CAMERA FIRMWARE\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory():
    return json.loads((ROOT / "provenance/firmware-inventory.json").read_text())


def validate_stock(data, entry):
    """Check identity plus every recorded component property, before analysis."""
    require(sha(data) == entry["sha256"], "Stock SHA-256 mismatch")
    require(len(data) == entry["bytes"], "Container size mismatch")
    blocks = container.parse(data)
    require(len(blocks) == len(entry["components"]), "Component count mismatch")
    for block, expected in zip(blocks, entry["components"]):
        actual = {
            "offset": block.offset,
            "payload_bytes": len(block.payload),
            "kind": hex(block.kind),
            "header_build": f"{struct.unpack_from('<H', block.header, 16)[0]:04x}",
            "model_bytes": block.header[2:4].hex(),
            "container_address": hex(block.address),
            "decoded_sha256": sha(block.payload),
        }
        require(all(actual[k] == expected[k] for k in actual), "Component identity mismatch")
    require(container.reconstruct(blocks) == data, "Round trip differs")
    return blocks


def select_e120(data):
    digest = sha(data)
    entries = [row for row in inventory()
               if row["model"] == "E-M10 II" and row["role"] == "stock_reference"
               and row["sha256"] == digest]
    require(len(entries) == 1, "Not a catalogued E120 stock hash; refuse guessed/modified firmware")
    entry = entries[0]
    require(all(c["model_bytes"] == "1200" for c in entry["components"]), "Not E120")
    return entry, validate_stock(data, entry)


def catalog_report():
    """Extract repository evidence; does not claim locally verified firmware."""
    rows = [r for r in inventory() if r["model"] == "E-M10 II"]
    historical = json.loads((ROOT / "provenance/historical-patches.json").read_text())
    windows = json.loads((ROOT / "provenance/disassembly-windows.json").read_text())
    return {"schema_version": 1, "upstream_commit": UPSTREAM_COMMIT,
            "evidence": "upstream catalogue statements only; no stock binaries obtained",
            "e120_hsl_support_proven": False, "firmware_identities": rows,
            "historical_edits": [r for r in historical if r["member"].lower() == "e1209999.bin"],
            "disassembly_references": [r for r in windows if "/em10ii." in r["path"]]}


def exact_matches(data, needle):
    require(bool(needle), "Empty search reference")
    result, start = [], 0
    while True:
        at = data.find(needle, start)
        if at < 0:
            return result
        result.append(at)
        start = at + 1


def reference_table(path):
    data = path.read_bytes()
    entries = [e for e in inventory() if e["sha256"] == PENF_SHA and e["role"] == "stock_reference"]
    require(len(entries) == 1, "Missing unique PEN-F reference identity")
    blocks = validate_stock(data, entries[0])
    table = blocks[0].payload[PENF_TABLE_OFFSET:PENF_TABLE_OFFSET + TABLE_SIZE]
    require(sha(table) == TABLE_SHA, "PEN-F reference table hash mismatch")
    return table


def inspect_stock(path, penf_stock=None):
    data = path.read_bytes()
    entry, blocks = select_e120(data)
    pattern = re.compile(rb"[\x20-\x7e]{6,}")
    terms = re.compile(r"hsl|hsv|hue|satura|lightness|chroma|picture.?mode|color.?profil", re.I)
    leads = []
    count = 0
    for block in blocks:
        for match in pattern.finditer(block.payload):
            value = match.group().decode("ascii")
            if terms.search(value):
                count += 1
                if len(leads) < 200:
                    leads.append({"component": block.index, "decoded_offset": hex(match.start()),
                                  "text": value[:160]})
    matches = None
    if penf_stock is not None:
        table = reference_table(penf_stock)
        matches = [{"component": b.index, "decoded_offsets": [hex(v) for v in exact_matches(b.payload, table)]}
                   for b in blocks]
    return {
        "schema_version": 1, "evidence": "local exact-hash container inspection",
        "input_sha256": sha(data), "stock_name": entry["filenames"][0],
        "components": [b.metadata() for b in blocks], "roundtrip_identical": True,
        "string_leads": leads, "string_lead_count": count, "string_leads_truncated": count > len(leads),
        "penf_exact_table_matches": matches, "e120_hsl_support_proven": False,
        "limits": ["Catalog identity is not independent vendor authentication.",
                   "Strings/table matches do not prove a reachable Picture Mode path.",
                   "No table match does not prove HSL processing is absent.",
                   "No E120 runtime address, parameter scale or caller mapping is inferred."],
        "input_modified": False, "camera_accessed": False, "installable_output_created": False,
    }


def synthetic_payload():
    """Invented LUT bytes and neutral H/S/L fields; contains no vendor image."""
    data = bytearray((i * 37 + 11) & 255 for i in range(4096))
    data[:len(MARKER)] = MARKER
    for record in range(12):
        struct.pack_into("<hhh", data, SYNTHETIC_TABLE_OFFSET + 28 * record + 12, 0, 0, 0)
    return bytes(data)


def edit_synthetic(data, expected_sha, sector, axis, slider):
    """PEN-F-shaped layout hypothesis, deliberately restricted to our fixture."""
    require(sha(data) == expected_sha, "Input SHA-256 mismatch")
    require(data == synthetic_payload(), "Only the exact synthetic fixture is accepted")
    require(type(sector) is int and 0 <= sector < 12, "Sector must be 0..11")
    require(axis in ("h", "l"), "Only hue/lightness conversion is specified; saturation needs native gains")
    require(type(slider) is int and -7 <= slider <= 7, "Slider must be -7..7")
    record = (sector % 2) * 6 + sector // 2
    field = 12 if axis == "h" else 16
    offset = SYNTHETIC_TABLE_OFFSET + record * 28 + field
    require(data[offset:offset + 2] == b"\0\0", "Expected neutral halfword")
    value = -1000 * slider if axis == "h" else LIGHTNESS[slider + 7]
    modified = bytearray(data)
    struct.pack_into("<h", modified, offset, value)
    modified = bytes(modified)
    changed = [i for i, (old, new) in enumerate(zip(data, modified)) if old != new]
    require(all(offset <= i < offset + 2 for i in changed), "Change escaped selected field")
    require(data[:offset] == modified[:offset] and data[offset + 2:] == modified[offset + 2:],
            "Unselected data changed")
    return modified, {"sector_zero_based": sector, "record": record, "axis": axis,
                      "slider": slider, "native_value_penf_convention": value,
                      "decoded_offset": offset, "before_hex": data[offset:offset + 2].hex(),
                      "after_hex": modified[offset:offset + 2].hex(), "changed_offsets": changed}


def synthetic_container(payload):
    """A test wrapper held in memory only. FFFF is an invented test model tag."""
    header = bytearray(32)
    header[:4] = b"OE\xff\xff"
    struct.pack_into("<IIHHH", header, 8, 0, len(payload), 0, 0, 0x100)
    trailer = bytearray(header)
    struct.pack_into("<I", trailer, 28, -(2 * container.sum32(header) + container.sum32(payload)) & 0xffffffff)
    return bytes(header) + container.encode(payload) + bytes(trailer)


def demo(sector=0, axis="l", slider=6):
    original = synthetic_payload()
    modified, edit = edit_synthetic(original, sha(original), sector, axis, slider)
    raw = synthetic_container(original)
    block = container.parse(raw)[0]
    require(container.reconstruct([block]) == raw, "Synthetic round trip failed")
    patched = container.replace_payload(block, modified)
    encoded = container.reconstruct([patched])
    reparsed = container.parse(encoded)[0]
    require(reparsed.payload == modified, "Reparsed change differs")
    require(patched.header == block.header and patched.trailer[:28] == block.trailer[:28],
            "Wrapper metadata changed")
    restored = container.reconstruct([container.replace_payload(reparsed, original)])
    require(restored == raw, "Synthetic rollback differs")
    report = {
        "schema_version": 1, "evidence": "synthetic data only; PEN-F layout hypothesis, NOT E120 firmware",
        "upstream_commit": UPSTREAM_COMMIT, "fixture_sha256": sha(original),
        "modified_sha256": sha(modified), "payload_bytes": len(original), "edit": edit,
        "checksum_reparse_passed": True, "metadata_preserved": True,
        "unselected_payload_bytes_preserved": True, "rollback_byte_identical": True,
        "camera_accessed": False, "native_firmware_executed": False,
        "e120_hsl_support_proven": False, "installable_output_created": False,
    }
    return original, modified, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo_parser = commands.add_parser("demo", help="Modify only generated synthetic data")
    demo_parser.add_argument("--sector", type=int, default=0)
    demo_parser.add_argument("--axis", choices=("h", "l"), default="l")
    demo_parser.add_argument("--slider", type=int, default=6)
    demo_parser.add_argument("--out", type=Path, required=True, help="New directory")
    inspect_parser = commands.add_parser("inspect", help="Read-only exact E120 stock analysis")
    inspect_parser.add_argument("stock", type=Path)
    inspect_parser.add_argument("--penf-stock", type=Path, help="Optional hash-pinned local table reference")
    inspect_parser.add_argument("--out", type=Path, required=True, help="New report directory")
    catalog_parser = commands.add_parser("catalog", help="Extract E120 upstream evidence without firmware")
    catalog_parser.add_argument("--out", type=Path, required=True, help="New report directory")
    args = parser.parse_args()
    if args.command == "demo":
        original, modified, report = demo(args.sector, args.axis, args.slider)
    elif args.command == "inspect":
        report = inspect_stock(args.stock, args.penf_stock)
    else:
        report = catalog_report()
    # Validate all input before creating output. Never overwrite an existing run.
    args.out.mkdir(parents=True, exist_ok=False)
    if args.command == "demo":
        (args.out / "original.synthetic").write_bytes(original)
        (args.out / "modified.synthetic").write_bytes(modified)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"error: {exc}")
