"""Guard corrected E120 packaging assumptions. SPDX-License-Identifier: MIT."""
import struct
import json
from pathlib import Path
import tempfile
import unittest

from e120_lab import release_candidate as patch, initialization_probe, profile_audit, pipeline_probe
from e120_lab.build_package import read_evidence


class ReleaseTests(unittest.TestCase):
    def test_build_refuses_failed_or_unidentified_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            for data in ({"passed": False}, {"passed": True, "source_sha256": {}}):
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    read_evidence(path)

    def test_build_refuses_changed_source_and_external_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            for sources in ({"e120_lab/build_package.py": "0" * 64}, {"../../outside": "0" * 64}):
                path.write_text(json.dumps({"passed": True, "source_sha256": sources}))
                with self.assertRaises(ValueError):
                    read_evidence(path)

    def test_revised_field_outside_previous_table_tail(self):
        table = patch.TABLE
        previous = table - 3028
        extents = profile_audit.source_extents(previous)
        self.assertTrue(any(start <= table + 16 < start + count for start, count in extents))
        self.assertFalse(any(start <= patch.FIELD < start + count for start, count in extents))
        self.assertEqual(patch.FIELD, table + 72)

    def test_native_pointer_order_has_mixed_widths(self):
        data = bytearray(8192)
        for i in range(10):
            struct.pack_into("<I", data, 0x20C + 0x1434 + i * 4, 0x60000000 + i * 0x1000)
        streams = initialization_probe.lut_ranges(data)
        self.assertEqual([row["bytes"] for row in streams], [512, 512, 512, 256, 512, 256, 256, 256, 256, 256])

    def test_source_extents_follow_interleaved_native_luts(self):
        table = 0x605EEFF0
        extents = profile_audit.source_extents(table)
        self.assertEqual(extents[1], (table + 1680, 512))
        self.assertEqual(extents[3:5], [(table + 1104,256), (table + 2064,512)])
        self.assertEqual(extents[8], (table + 1488, 256))
        self.assertTrue(any(start <= table+2100 < start+size for start,size in extents))
        # The final overread still reaches records 0 and 1 of the next table.
        self.assertEqual(extents[-1], (table + 2832, 256))

    def test_candidate_refuses_unknown_or_previous_modified_input(self):
        for data in (b"", bytes(1024), b"wrong input"):
            with self.assertRaisesRegex(ValueError, "exact E120"):
                patch.make(data)

    def test_revised_field_is_one_low_byte_step(self):
        spec = patch.specification()
        self.assertEqual(spec["before_hex"], "c0ff")
        self.assertEqual(spec["after_hex"], "d9ff")
        self.assertEqual(patch.AFTER - patch.BEFORE, 25)
        self.assertEqual(patch.OUTPUT_FIELD, 746)
        self.assertEqual(patch.BANK_FIELD, 798)

    def test_runtime_extent_cannot_be_padded_arbitrarily(self):
        with self.assertRaisesRegex(ValueError, "Startup data extent"):
            pipeline_probe.configure(b"", bytes(1116), 0, b"", initialized_runtime=bytes(0x1F4CD))


if __name__ == "__main__":
    unittest.main()
