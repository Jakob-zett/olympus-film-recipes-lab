"""Preset admission boundaries; no firmware input or emulator needed. MIT."""
import struct
import unittest
from e120_lab.preset_transport import WitnessPreset,copied_table,addresses,TABLE_BYTES


class PresetAdmission(unittest.TestCase):
    def test_wb_rejects_out_of_domain_and_boolean(self):
        for pair in ((-8,0),(0,8),(True,0),(0,)):
            with self.assertRaises(ValueError):WitnessPreset('x',wb=pair).validate()

    def test_empty_geometry_and_unreviewed_fields_rejected(self):
        for edits in (((11,'h',17),),((0,'rgb',17),),((0,'h',100),),((True,'s',17),),
                      ((0,'h',17),(0,'h',-17))):
            with self.assertRaises(ValueError):WitnessPreset('x',edits).validate()

    def test_tone_cannot_wrap_or_reverse(self):
        for values in ((0,)*255,(0,)*255+(1024,),(-1,)+(0,)*255,
                       (True,)+(0,)*255,(1,)+(0,)*255):
            with self.assertRaises(ValueError):WitnessPreset('x',tone=values).validate()

    def test_full_native_transfer_extent_required(self):
        for size in (336,3028,TABLE_BYTES-1,TABLE_BYTES+1):
            with self.assertRaises(ValueError):copied_table(bytes(size),())

    def test_signed_coefficient_overflow_is_refused(self):
        for start,delta in ((32767,17),(-32768,-17)):
            source=bytearray(TABLE_BYTES);struct.pack_into('<h',source,12,start)
            before=bytes(source)
            with self.assertRaisesRegex(ValueError,'overflow'):copied_table(source,((0,'h',delta),))
            self.assertEqual(bytes(source),before)

    def test_emulator_slots_are_not_arbitrary_camera_addresses(self):
        for index in (-1,3,True,'0'):
            with self.assertRaises(ValueError):addresses(index)


if __name__=='__main__':unittest.main()
