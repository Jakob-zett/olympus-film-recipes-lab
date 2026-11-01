"""Definedness guard: native stores may define outputs, never unknown inputs. MIT."""
import struct
import unittest
from e120_lab.native_probe import BASE,Region
from e120_lab.runtime import E120State
from e120_lab.native_first_write import NativeFirstWrite

RAM=0x61829000


class FirstWriteGuard(unittest.TestCase):
    def fixture(self,opcode=0x81,address=RAM+8,extra=()):
        code=bytes((0xFC,opcode))+struct.pack('<I',address)
        s=E120State(b'',BASE,0,0,regions=[Region('test_opcode',BASE,code,'rx'),*extra])
        s.regions=[r for r in s.regions if r.name!='main'];s.regs['pc']=BASE
        for i in range(4):s.regs['d'+str(i)]=0xFEDCBA98+i;s.regs['a'+str(i)]=0x12345678+i
        guard=object.__new__(NativeFirstWrite);guard.state=s;guard.image=code
        guard.low=RAM;guard.high=RAM+64;guard.events=[];guard.limit=4
        return s,guard

    def test_original_store_defines_exact_bytes_and_alias(self):
        for opcode in range(0x80,0x90):
            with self.subTest(opcode=hex(opcode)):
                s,guard=self.fixture(opcode)
                fault=s.run(set(),limit=1);self.assertTrue(guard.admit(fault))
                event=guard.events[0];size=event['bytes']
                self.assertEqual(s.read(RAM+8,size),s.read(RAM+0x40000008,size))
                self.assertEqual(s.regs['pc'],BASE+6)
                self.assertFalse(any(r.address<=RAM+7<r.address+len(r.data) for r in s.regions))

    def test_uncached_absolute_store_uses_same_backing(self):
        s,guard=self.fixture(address=RAM+0x40000008)
        self.assertTrue(guard.admit(s.run(set(),limit=1)))
        self.assertEqual(s.read(RAM+8,4),bytes.fromhex('98badcfe'))

    def test_unknown_read_is_not_initialized(self):
        s,guard=self.fixture(0xA4)
        fault=s.run(set(),limit=1);regions=list(s.regions)
        self.assertFalse(guard.admit(fault));self.assertEqual(s.regions,regions)

    def test_mmio_outside_ram_and_misalignment_are_rejected(self):
        for address in (0x9C000288,RAM-4,RAM+64,RAM+9):
            with self.subTest(address=hex(address)):
                s,guard=self.fixture(address=address);fault=s.run(set(),limit=1)
                regions=list(s.regions);self.assertFalse(guard.admit(fault));self.assertEqual(s.regions,regions)

    def test_existing_readonly_region_is_never_relaxed(self):
        s,guard=self.fixture(extra=(Region('protected',RAM+8,bytes(4),'r'),))
        fault=s.run(set(),limit=1);regions=list(s.regions)
        self.assertFalse(guard.admit(fault));self.assertEqual(s.regions,regions)
        self.assertEqual(s.read(RAM+8,4),bytes(4))

    def test_changed_instruction_and_budget_limit_are_rejected(self):
        s,guard=self.fixture();fault=s.run(set(),limit=1)
        guard.image=bytes((0xFC,0x85))+guard.image[2:]
        self.assertFalse(guard.admit(fault))
        s,guard=self.fixture();fault=s.run(set(),limit=1);guard.limit=0
        with self.assertRaisesRegex(ValueError,'limit reached'):guard.admit(fault)


if __name__=='__main__':unittest.main()
