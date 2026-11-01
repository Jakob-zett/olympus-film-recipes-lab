"""Unreviewed recording contexts and source pointers cannot define RAM. MIT."""
import unittest
from e120_lab.lab import ROOT,select_e120
from e120_lab.native_probe import SP,SAVED
from e120_lab.runtime import E120State
from e120_lab.filename_memory import FilenameMemory,ENTRY,RETURN,CUSTOM,CUSTOM_RETURN


class RecordingOutputAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,blocks=select_e120((ROOT/'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN').read_bytes())
        cls.image=blocks[0].payload

    def test_unreadable_custom_input_does_not_map_destination(self):
        s=E120State(self.image,CUSTOM,0,4);model=FilenameMemory(s,self.image)
        for pointer in (0,0x43000000):
            s.regs=dict(SAVED,pc=CUSTOM,sp=SP,psw=0x800,d0=0,a0=pointer,mdr=CUSTOM_RETURN)
            before=(list(s.regions),dict(s.regs),s.steps)
            self.assertFalse(model.handle())
            self.assertEqual((s.regions,s.regs,s.steps),before)

    def test_unknown_context_and_boolean_are_rejected_before_mapping(self):
        s=E120State(self.image,ENTRY,0,0);model=FilenameMemory(s,self.image)
        for index,value in ((2,0),(0x8010,0),(0,2)):
            s.regs=dict(SAVED,pc=ENTRY,sp=SP,psw=0x800,d0=index,d1=value,mdr=RETURN)
            before=(list(s.regions),dict(s.regs),s.steps)
            self.assertFalse(model.handle());self.assertEqual((s.regions,s.regs,s.steps),before)


if __name__=='__main__':unittest.main()
