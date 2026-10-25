"""Synthetic positive/negative controls. SPDX-License-Identifier: MIT."""
import copy
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from e120_lab import lab


def test_input():
    data = lab.synthetic_container(lab.synthetic_payload())
    block = lab.container.parse(data)[0]
    entry = {"model": "E-M10 II", "role": "stock_reference", "sha256": lab.sha(data),
             "bytes": len(data), "filenames": ["synthetic-test-only"], "components": [{
                 "offset": 0, "payload_bytes": len(block.payload), "kind": "0x100",
                 "header_build": "0000", "model_bytes": "ffff", "container_address": "0x0",
                 "decoded_sha256": lab.sha(block.payload)}]}
    return data, entry


class IdentityTests(unittest.TestCase):
    def test_catalog_reports_evidence_without_claiming_hsl_support(self):
        report = lab.catalog_report()
        self.assertEqual(len(report["firmware_identities"]), 4)
        self.assertEqual(len(report["historical_edits"]), 2)
        self.assertEqual(len(report["disassembly_references"]), 2)
        self.assertFalse(report["e120_hsl_support_proven"])

    def test_reference_search_is_only_a_lead(self):
        data, entry = test_input()
        blocks = lab.container.parse(data)
        needle = blocks[0].payload[128:3156]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.input"
            path.write_bytes(data)
            with patch.object(lab, "select_e120", return_value=(entry, blocks)), \
                 patch.object(lab, "reference_table", return_value=needle):
                report = lab.inspect_stock(path, Path("mock-reference"))
        self.assertEqual(report["penf_exact_table_matches"], [{"component": 0, "decoded_offsets": ["0x80"]}])
        self.assertFalse(report["e120_hsl_support_proven"])

    def test_catalog_e120_pins_and_three_components(self):
        rows = [r for r in lab.inventory() if r["model"] == "E-M10 II" and r["role"] == "stock_reference"]
        self.assertEqual({r["sha256"] for r in rows}, {
            "275ac4d31393a30b7569102f9fd53e51e679643f29293229927b8f1577563a10",
            "ff9d302318ecf6e06c0b31c181fc6a185e93623e819749db31cec7977fa92052"})
        for row in rows:
            self.assertEqual(row["bytes"], 69599232)
            self.assertEqual([c["kind"] for c in row["components"]], ["0x100", "0x101", "0x106"])
            self.assertTrue(all(c["model_bytes"] == "1200" for c in row["components"]))

    def test_validate_synthetic_container_metadata(self):
        data, entry = test_input()
        self.assertEqual(lab.validate_stock(data, entry)[0].payload, lab.synthetic_payload())

    def test_reject_each_wrong_component_property(self):
        data, entry = test_input()
        for key in entry["components"][0]:
            wrong = copy.deepcopy(entry)
            wrong["components"][0][key] = "incorrect"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Component identity"):
                lab.validate_stock(data, wrong)

    def test_reject_wrong_hash_size_and_count(self):
        data, entry = test_input()
        for key, value in (("sha256", "0" * 64), ("bytes", 1), ("components", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                lab.validate_stock(data, {**entry, key: value})

    def test_reject_corruption_even_with_matching_catalog_digest(self):
        data, entry = test_input()
        corrupted = bytearray(data)
        corrupted[48] ^= 1
        entry["sha256"] = lab.sha(corrupted)
        with self.assertRaisesRegex(ValueError, "checksum"):
            lab.validate_stock(corrupted, entry)

    def test_reject_nonstock_and_wrong_model(self):
        data, entry = test_input()
        with self.assertRaisesRegex(ValueError, "catalogued E120"):
            lab.select_e120(data)
        for key, value in (("model", "PEN-F"), ("role", "historical_patch")):
            with patch.object(lab, "inventory", return_value=[{**entry, key: value}]), self.assertRaises(ValueError):
                lab.select_e120(data)
        with patch.object(lab, "inventory", return_value=[entry]), self.assertRaisesRegex(ValueError, "Not E120"):
            lab.select_e120(data)

    def test_readonly_inspection_with_synthetic_e120_tag(self):
        data, entry = test_input()
        # This is a mock catalogue entry, never accepted by the production CLI.
        block = lab.container.parse(data)[0]
        header = bytearray(block.header)
        header[2:4] = bytes.fromhex("1200")
        trailer = bytearray(header)
        struct.pack_into("<I", trailer, 28, -(2 * lab.container.sum32(header) + lab.container.sum32(block.payload)) & 0xffffffff)
        data = bytes(header) + lab.container.encode(block.payload) + bytes(trailer)
        entry["sha256"] = lab.sha(data)
        entry["components"][0]["model_bytes"] = "1200"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.input"
            path.write_bytes(data)
            with patch.object(lab, "inventory", return_value=[entry]):
                report = lab.inspect_stock(path)
            self.assertEqual(path.read_bytes(), data)
            self.assertTrue(report["roundtrip_identical"])
            self.assertFalse(report["e120_hsl_support_proven"])
            self.assertIsNone(report["penf_exact_table_matches"])

    def test_wrong_reference_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.input"
            path.write_bytes(lab.synthetic_payload())
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                lab.reference_table(path)

    def test_exact_match_multiple_overlapping_absent(self):
        self.assertEqual(lab.exact_matches(b"aaaa", b"aa"), [0, 1, 2])
        self.assertEqual(lab.exact_matches(b"abc", b"xyz"), [])
        with self.assertRaises(ValueError):
            lab.exact_matches(b"abc", b"")


class ParameterTests(unittest.TestCase):
    def test_all_360_sector_axis_slider_combinations(self):
        original = lab.synthetic_payload()
        # Explicit independent wheel-to-record oracle from the upstream table.
        records = (0, 6, 1, 7, 2, 8, 3, 9, 4, 10, 5, 11)
        lightness = {-7:-300, -6:-250, -5:-200, -4:-150, -3:-100, -2:-50, -1:-25,
                     0:0, 1:25, 2:50, 3:100, 4:150, 5:200, 6:250, 7:300}
        for sector in range(12):
            for axis in ("h", "l"):
                for slider in range(-7, 8):
                    with self.subTest(sector=sector, axis=axis, slider=slider):
                        modified, edit = lab.edit_synthetic(original, lab.sha(original), sector, axis, slider)
                        offset = 128 + records[sector] * 28 + {"h":12, "l":16}[axis]
                        expected = slider * -1000 if axis == "h" else lightness[slider]
                        self.assertEqual(struct.unpack_from("<h", modified, offset)[0], expected)
                        self.assertEqual(edit["record"], records[sector])
                        self.assertEqual(modified[:offset], original[:offset])
                        self.assertEqual(modified[offset + 2:], original[offset + 2:])

    def test_default_lightness_changes_one_byte(self):
        original, modified, report = lab.demo()
        self.assertEqual(report["edit"]["changed_offsets"], [144])
        self.assertEqual(modified[144:146], b"\xfa\0")
        self.assertEqual(len(original), len(modified))
        self.assertTrue(report["rollback_byte_identical"])

    def test_hue_negative_coefficient_signed_little_endian(self):
        _, modified, report = lab.demo(2, "h", 7)
        self.assertEqual(report["edit"]["decoded_offset"], 168)
        self.assertEqual(modified[168:170], b"\xa8\xe4")

    def test_invalid_ranges_axes_types(self):
        data = lab.synthetic_payload()
        for sector, axis, slider in ((-1,"l",1),(12,"l",1),(0,"s",1),(0,"l",8),
                                     (0,"h",-8),(True,"l",1),(0,"l",False),(0,"l",1.0)):
            with self.subTest(sector=sector, axis=axis, slider=slider), self.assertRaises(ValueError):
                lab.edit_synthetic(data, lab.sha(data), sector, axis, slider)

    def test_hash_and_fixture_guard_cannot_be_bypassed_with_new_hash(self):
        data = lab.synthetic_payload()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            lab.edit_synthetic(data, "0" * 64, 0, "l", 1)
        for other in (data[:-1], data + b"extra", data[:144] + b"\1" + data[145:]):
            with self.assertRaisesRegex(ValueError, "exact synthetic"):
                lab.edit_synthetic(other, lab.sha(other), 0, "l", 1)

    def test_zero_is_byte_identical(self):
        original, modified, report = lab.demo(11, "h", 0)
        self.assertEqual(original, modified)
        self.assertEqual(report["edit"]["changed_offsets"], [])

    def test_demo_without_network(self):
        with patch.object(socket, "socket", side_effect=AssertionError("Network forbidden")), \
             patch.object(socket, "create_connection", side_effect=AssertionError("Network forbidden")):
            _, _, report = lab.demo()
        self.assertFalse(report["camera_accessed"])
        self.assertFalse(report["native_firmware_executed"])


class CommandTests(unittest.TestCase):
    def call(self, *args):
        return subprocess.run([sys.executable, "-m", "e120_lab.lab", *map(str, args)],
                              cwd=lab.ROOT, capture_output=True, text=True, timeout=20)

    def test_demo_output_is_reproducible_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            left, right = Path(directory) / "left", Path(directory) / "right"
            for out in (left, right):
                result = self.call("demo", "--out", out)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted(p.name for p in left.iterdir()),
                             ["modified.synthetic", "original.synthetic", "report.json"])
            for path in left.iterdir():
                self.assertEqual(path.read_bytes(), (right / path.name).read_bytes())
            self.assertFalse((left / "modified.synthetic").read_bytes().startswith(b"OE"))
            self.assertNotEqual(self.call("demo", "--out", left).returncode, 0)

    def test_invalid_input_creates_no_output_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source, out = Path(directory) / "fake.BIN", Path(directory) / "report"
            data = lab.synthetic_container(lab.synthetic_payload())
            source.write_bytes(data)
            result = self.call("inspect", source, "--out", out)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Not a catalogued E120 stock hash", result.stderr)
            self.assertFalse(out.exists())
            self.assertEqual(source.read_bytes(), data)
            self.assertNotEqual(self.call("demo", "--slider", "8", "--out", out).returncode, 0)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
