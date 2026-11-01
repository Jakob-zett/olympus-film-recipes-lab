"""Native peer lifetime and fail-closed transport admission checks. MIT."""
import struct
import unittest
from e120_lab.lab import ROOT,select_e120
from e120_lab.native_probe import SP,SAVED,Region
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers
from e120_lab.display_peer import DisplayPeer,RPC,RETURN,POLL


class DisplayPeerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,blocks=select_e120((ROOT/'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN').read_bytes())
        cls.image=blocks[0].payload;cls.helpers,_=load_helpers(cls.image)

    def fixture(self,mode=2):
        s=E120State(self.image,RPC,0xF0,28,regions=[Region('original_helpers',0x47001000,self.helpers,'rx')])
        peer=DisplayPeer(s,self.image)
        s.write(SP+8,struct.pack('<I',mode))
        s.regs=dict(SAVED,pc=0x602C4F15,sp=SP,psw=0x800,d0=0x92,d1=0x1B,a0=SP+8)
        r=s.run({RPC},limit=2);self.assertEqual(r['status'],'breakpoint')
        return s,peer

    def test_native_receiver_and_reply_resume_actual_sender_call(self):
        for mode in (1,2):
            with self.subTest(mode=mode):
                s,peer=self.fixture(mode)
                self.assertTrue(peer.handle())
                result=s.run({RETURN},limit=20)
                self.assertEqual(result['status'],'breakpoint');self.assertEqual(s.regs['pc'],RETURN)
                self.assertEqual(s.regs['sp'],SP);self.assertEqual(s.regs['d0'],0)
                self.assertTrue(all(s.regs[k]==v for k,v in SAVED.items()))
                self.assertEqual(s.read(SP+8,4),struct.pack('<I',mode))
                self.assertTrue(peer.events[0]['native_dispatch_handler_and_reply'])

    def test_unreviewed_destination_command_caller_or_pointer_has_no_side_effect(self):
        for name,value in (('d0',0x93),('d1',0x1C),('mdr',RETURN+1),('a0',SP+12)):
            with self.subTest(register=name):
                s,peer=self.fixture();s.regs[name]=value
                registers=dict(s.regs);regions=list(s.regions);steps=s.steps
                self.assertFalse(peer.handle())
                self.assertEqual(s.regs,registers);self.assertEqual(s.regions,regions)
                self.assertEqual(s.steps,steps);self.assertEqual(peer.events,[])

    def test_unknown_color_mode_cannot_receive_an_ok(self):
        s,peer=self.fixture(3);before=dict(s.regs)
        self.assertFalse(peer.handle());self.assertEqual(s.regs,before);self.assertEqual(peer.events,[])

    def test_native_receiver_fault_never_resumes_sender_with_ok(self):
        s,peer=self.fixture();before=dict(s.regs)
        s.regions=[r for r in s.regions if r.name!='modeled_display_color']
        with self.assertRaisesRegex(ValueError,'Native display handler/reply failed'):
            peer.handle()
        self.assertEqual(s.regs,before);self.assertEqual(peer.events,[]);self.assertFalse(peer.active)

    def test_reentrant_transport_is_not_admitted(self):
        s,peer=self.fixture();peer.active=True
        self.assertFalse(peer.handle());self.assertEqual(peer.events,[])

    def poll_fixture(self,quiet=True):
        s=E120State(self.image,0x602C91A2,0xF0,72,{'psw':0x800})
        peer=DisplayPeer(s,self.image,quiet_input=quiet)
        result=s.run({POLL},limit=50)
        self.assertEqual(result['status'],'breakpoint');self.assertEqual(s.regs['pc'],POLL)
        return s,peer

    def test_explicit_empty_poll_returns_through_native_caller(self):
        from e120_lab.native_probe import CALLER
        s,peer=self.poll_fixture()
        self.assertTrue(peer.handle())
        result=s.run({CALLER+7,0x602C91D0},limit=50)
        self.assertEqual(result['status'],'breakpoint');self.assertEqual(s.regs['pc'],CALLER+7)
        self.assertEqual(s.regs['sp'],SP);self.assertEqual(s.regs['d0'],0)
        self.assertTrue(all(s.regs[k]==v for k,v in SAVED.items()))
        self.assertEqual(peer.poll_events[0]['bytes_received'],0)

    def test_empty_poll_requires_explicit_scenario_and_exact_request(self):
        s,peer=self.poll_fixture(False);registers=dict(s.regs);steps=s.steps
        self.assertFalse(peer.handle());self.assertEqual(s.regs,registers);self.assertEqual(s.steps,steps)
        for offset,value in ((0,7),(4,0xffffffff),(8,16),(12,4)):
            with self.subTest(offset=offset):
                s,peer=self.poll_fixture();s.write(s.regs['a0']+offset,struct.pack('<I',value))
                registers=dict(s.regs);steps=s.steps
                self.assertFalse(peer.handle());self.assertEqual(s.regs,registers);self.assertEqual(s.steps,steps)


if __name__=='__main__':unittest.main()
