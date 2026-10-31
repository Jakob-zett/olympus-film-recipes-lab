"""Guard the owned-copy experiment before native patching. MIT."""
import unittest
from e120_lab.job_owned_preset import candidate,expected_copy,SNAPSHOT_BYTES


class OwnedPresetAdmission(unittest.TestCase):
    def test_unknown_image_rejected_before_symbol_or_patch_access(self):
        for image in (b'',bytes(4096),b'not the official image'):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(image,{})

    def test_partial_recipe_copy_is_not_accepted(self):
        for size in (29,3088,SNAPSHOT_BYTES-1,SNAPSHOT_BYTES+1):
            with self.assertRaisesRegex(ValueError,'snapshot size'):expected_copy(bytes(size))


if __name__=='__main__':unittest.main()
