"""Reject altered native tail contracts before continuation probes. MIT."""
import unittest
from e120_lab import myset_hook_contract as hook
from e120_lab.lab import ROOT,select_e120
from e120_lab.native_probe import BASE

class MysetHookContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,blocks=select_e120((ROOT/'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN').read_bytes())
        cls.image=blocks[0].payload

    def test_every_tail_change_is_rejected(self):
        for address in (0x60299218,0x6029921B,0x60299260,0x6029936C):
            with self.subTest(address=hex(address)):
                changed=bytearray(self.image);changed[address-BASE]^=1
                with self.assertRaisesRegex(ValueError,'stock tail changed'):
                    hook.tail_contract(bytes(changed))

    def test_truncated_tail_cannot_validate(self):
        with self.assertRaisesRegex(ValueError,'stock tail changed'):
            hook.tail_contract(self.image[:0x60299373-BASE])

if __name__=='__main__':unittest.main()
