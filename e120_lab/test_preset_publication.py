"""Admission checks for payloads placed in native-selected lab slots. MIT."""
import struct
import unittest
from e120_lab.preset_publication import checked_payload,SLOTS
from e120_lab.preset_transport import TABLE_BYTES


class PublicationAdmission(unittest.TestCase):
    def test_arbitrary_or_misaligned_slots_rejected(self):
        for slot in (0,SLOTS[0]-1,SLOTS[0]+1,SLOTS[-1]+4184,True):
            with self.assertRaisesRegex(ValueError,'native owner slot'):
                checked_payload(slot,bytes(29),bytes(TABLE_BYTES),bytes(512))

    def test_short_native_read_extents_rejected(self):
        for sizes in ((20,TABLE_BYTES,512),(29,3028,512),(29,TABLE_BYTES,510),(30,TABLE_BYTES,512)):
            with self.assertRaisesRegex(ValueError,'extent'):
                checked_payload(SLOTS[0],*(bytes(n) for n in sizes))

    def test_nonmonotonic_and_out_of_domain_curves_rejected(self):
        for curve in ((0,)*255+(1024,),(1,)+(0,)*255):
            with self.assertRaises(ValueError):
                checked_payload(SLOTS[0],bytes(29),bytes(TABLE_BYTES),struct.pack('<256H',*curve))

    def test_external_descriptor_cannot_redirect_private_sources(self):
        descriptor=bytearray(b'\xa5'*29);original=bytes(descriptor)
        chunks=checked_payload(SLOTS[1],descriptor,bytes(TABLE_BYTES),bytes(512))
        rewritten=chunks[0][1]
        # Incoming arbitrary pointers must not escape the selected allocation.
        for offset,size in ((8,512),(16,TABLE_BYTES)):
            pointer=struct.unpack_from('<I',rewritten,offset)[0]
            self.assertTrue(SLOTS[1]<=pointer<pointer+size<=SLOTS[1]+4184)
        self.assertEqual(bytes(descriptor),original)


if __name__=='__main__':unittest.main()
