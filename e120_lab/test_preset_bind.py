"""Fail before code generation or binary patching on unqualified input. MIT."""
import unittest
from e120_lab.preset_bind import candidate,header


class PresetBindAdmission(unittest.TestCase):
    def test_unknown_firmware_is_never_patched(self):
        for image in (b'',bytes(4096),b'not the E120 1.4 image'):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(image)

    def test_wb_header_rejects_unreviewed_values(self):
        for shifts in ((8,0),(0,-8),(True,0),(0,False),(0.5,1),(0,),(0,0,0)):
            with self.assertRaisesRegex(ValueError,'two integers'):header(shifts)


if __name__=='__main__':unittest.main()
