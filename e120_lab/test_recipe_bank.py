"""Bank corruption/version/semantic admission tests. No camera storage claims. MIT."""
from dataclasses import replace
import struct
import unittest

from e120_lab import recipe_bank as bank


def examples():
    tone = tuple(i*1023//255 for i in range(256))
    return tuple(bank.Recipe(i,f'Test {i}',(-i,i),(0,256,768)[i-1],(0,)*33,tone) for i in (1,2,3))


class BankTests(unittest.TestCase):
    def test_three_profiles_roundtrip_without_addresses(self):
        recipes = examples()
        data = bank.encode(recipes,7)
        self.assertEqual(len(data),1984)
        self.assertEqual(bank.decode(data),(recipes,7))
        self.assertEqual(bank.encode(*bank.decode(data)),data)

    def test_truncation_append_and_crc_corruption_are_rejected(self):
        good = bank.encode(examples())
        for data in (good[:-1],good+b'\x00',good[:700]+bytes((good[700]^1,))+good[701:]):
            with self.assertRaises(ValueError):bank.decode(data)

    def test_repaired_crc_cannot_admit_wrong_layout_or_semantics(self):
        good = bank.encode(examples())
        mutations = [(0,b'XXXX'),(4,b'\x02\x00'),(6,b'\x02\x00'),(8,struct.pack('<I',641)),
            (16,bytes(4)),(20,b'\x01'),(24,b'\x00'),(60,b'\x01'),
            (64+640,struct.pack('<I',1)),(64+4,b'\x00'),(64+4,b'\xff'),
            (64+4,b'X'*32),(64+36,b'\x08'),(64+38,struct.pack('<H',1025)),
            (64+40,struct.pack('<h',18)),(64+106,b'\x01'),(64+624,b'\x01'),
            (64+112,struct.pack('<H',1024)),(64+112,struct.pack('<HH',100,0))]
        for offset,value in mutations:
            with self.subTest(offset=offset,value=value):
                data = bytearray(good);data[offset:offset+len(value)] = value
                struct.pack_into('<I',data,bank.CRC_OFFSET,bank.checksum(data))
                with self.assertRaises(ValueError):bank.decode(data)

    def test_duplicate_names_and_nonzero_name_padding_rejected(self):
        good = bank.encode(examples())
        for operation in ('duplicate','padding'):
            data = bytearray(good)
            if operation == 'duplicate':data[64+640+4:64+640+36] = data[68:100]
            else:data[64+4+20] = 65
            struct.pack_into('<I',data,bank.CRC_OFFSET,bank.checksum(data))
            with self.assertRaises(ValueError):bank.decode(data)

    def test_encoder_rejects_unqualified_controls(self):
        base = examples()
        for bad in (replace(base[0],identifier=True),replace(base[0],name=' Bad'),
                    replace(base[0],wb=(True,0)),replace(base[0],grain=-1),
                    replace(base[0],hsl=(18,)*33),replace(base[0],tone=(1,0)+(0,)*254)):
            with self.assertRaises(ValueError):bank.encode((bad,*base[1:]))
        for revision in (0,-1,True,0x100000000):
            with self.assertRaises(ValueError):bank.encode(base,revision)


if __name__ == '__main__':unittest.main()
