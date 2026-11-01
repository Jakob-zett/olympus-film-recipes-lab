import struct
import tempfile
import unittest
from pathlib import Path
from e120_lab import myset_late_adapter as late
from e120_lab.native_probe import CALLER,SP,SAVED,Region
from e120_lab.runtime import E120State
from e120_lab.myset_normal_probe import probe

class NormalApplyTests(unittest.TestCase):
    def test_unknown_firmware_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'never-created'
            with self.assertRaisesRegex(ValueError,'catalogued'):
                probe(b'not firmware',out)
            self.assertFalse(out.exists())

    def test_target_bank_is_complete_and_bounded(self):
        with tempfile.TemporaryDirectory() as t:
            code,names=late.build(Path(t)/'build',{'preset_runtime_finish':0x60663B00})
        current,stored,size=0x1DA00000,0x1DB00000,8224
        banks=[bytes((17*i+j*29)%256 for j in range(size)) for i in range(9)]
        state=E120State(b'',names['myset_target_bank_matches'],0xF0,32,
                        regions=[Region('own_code',late.ENTRY,code,'rx')])
        state.regions=[r for r in state.regions if r.name!='main']
        state.ram('current',current,bytes(size),aliases=False)
        state.ram('stored',stored,b''.join(banks),aliases=False)
        state.ram('pointers',0x61871804,struct.pack('<2I',stored,current))
        def call(bank):
            state.write(CALLER,b'\xdd'+struct.pack('<i',names['myset_target_bank_matches']-CALLER)+bytes((0xF0,32)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=bank)
            result=state.run({CALLER+7},limit=100000)
            self.assertEqual(result['status'],'breakpoint')
            self.assertEqual(state.regs['pc'],CALLER+7)
            self.assertEqual(state.regs['sp'],SP)
            for reg,value in SAVED.items():self.assertEqual(state.regs[reg],value)
            return state.regs['d0']
        for bank in range(1,9):
            state.write(current,banks[bank]);self.assertEqual(call(bank),0)
            state.write(current+size-1,bytes((banks[bank][-1]^1,)))
            self.assertEqual(call(bank),0x9EC2)
        for bank in (0,9,0xFFFFFFFF):self.assertEqual(call(bank),0x9EC2)
        for source,target in ((0,stored),(current,0),(current+1,stored),(current,0xFFFFF000),
                              (current, current-8224)):
            state.write(0x61871804,struct.pack('<2I',target,source))
            self.assertEqual(call(1),0x9EC2)
        self.assertEqual(state.read(stored,size*9),b''.join(banks))
