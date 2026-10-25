"""Checks for new evidence boundaries. SPDX-License-Identifier: MIT."""
from pathlib import Path
import struct
import tempfile
import unittest

from e120_lab import lab, native_probe, toolchain, pipeline_probe


class ResearchTests(unittest.TestCase):
    def test_pipeline_rejects_penf_sized_request(self):
        with self.assertRaisesRegex(ValueError, "1116"):
            pipeline_probe.configure(b"", bytes(1132), 0, b"")

    def test_pipeline_rejects_wrong_configuration_extent(self):
        with self.assertRaisesRegex(ValueError, "Configuration fixture size"):
            pipeline_probe.configure(b"", bytes(1116), 0, b"", previous=bytes(8191))

    def test_job_fixture_limits_are_explicit(self):
        for mode, variant, fmt in ((0, 0, 0x200), (6, 0, 0x200), (True, 0, 0x200),
                                   (3, 2, 0x200), (3, True, 0x200), (3, 0, 0x300)):
            with self.subTest(mode=mode, variant=variant, fmt=fmt), self.assertRaises(ValueError):
                pipeline_probe.job_fixture(mode, variant, fmt)

    def test_job_fixture_has_no_registered_callback_or_pixel_memory(self):
        job = pipeline_probe.job_fixture(3, 1, 0x200)
        self.assertEqual(job[4:8], bytes(4))
        self.assertEqual(struct.unpack_from("<I", job, 36)[0], 0x40000000)
        self.assertEqual(job[14044:14044 + 16 * 52], bytes(16 * 52))

    def test_bsd_sed_fix_is_specific_and_idempotent(self):
        recipe = r"sed '/^sim_install_/{s/^\(sim_install_[a-z_0-9A-Z]*\).*/\1/;p}' other ';p;}'"
        updated = toolchain.portable_module_recipe(recipe)
        self.assertEqual(updated, recipe.replace(r"\1/;p}", r"\1/;p;}"))
        self.assertEqual(toolchain.portable_module_recipe(updated), updated)

    def test_bsd_sed_fix_rejects_unknown_or_duplicate_recipe(self):
        recipe = r"/^sim_install_/{s/^\(sim_install_[a-z_0-9A-Z]*\).*/\1/;p}"
        for text in ("unrelated", recipe + recipe):
            with self.assertRaisesRegex(ValueError, "module-generator"):
                toolchain.portable_module_recipe(text)

    def test_git_object_known_empty_vectors(self):
        self.assertEqual(toolchain.git_object(b"blob", b"").hex(), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        self.assertEqual(toolchain.git_tree({}).hex(), "4b825dc642cb6eb9a060e54bf8d69288fbee4904")

    def test_git_tree_mode_is_part_of_identity(self):
        blob = toolchain.git_object(b"blob", b"example")
        plain = toolchain.git_tree({"file": (b"100644", blob)})
        executable = toolchain.git_tree({"file": (b"100755", blob)})
        symlink = toolchain.git_tree({"file": (b"120000", blob)})
        self.assertEqual(len({plain, executable, symlink}), 3)

    def test_wrong_archive_fails_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong.tar.gz"
            path.write_bytes(b"not a qualified archive")
            with self.assertRaisesRegex(ValueError, "archive hash"):
                toolchain.verify_archive(path)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_native_patch_refuses_synthetic_and_unpinned_images(self):
        for data in (b"", lab.synthetic_payload(), bytes(1024)):
            with self.assertRaisesRegex(ValueError, "exact stock E120"):
                native_probe.candidate(data)

    def test_request_fields_and_sentinel_do_not_overlap(self):
        request = native_probe.request_for(3, 1, 1408, True)
        self.assertEqual(len(request), 1116)
        self.assertEqual(struct.unpack_from("<H", request, 10)[0], 3)
        self.assertEqual(struct.unpack_from("<H", request, 12)[0], 0xF00D)
        self.assertEqual(struct.unpack_from("<H", request, 1038)[0], 1408)
        self.assertEqual(request[1063], 1)
        self.assertEqual(request[960:964], bytes(4))

    def test_diff_rejects_length_change(self):
        with self.assertRaisesRegex(ValueError, "Buffer size"):
            native_probe.differences(b"123", b"1234")
        self.assertEqual(native_probe.differences(b"abc", b"axc"), [1])


if __name__ == "__main__":
    unittest.main()
