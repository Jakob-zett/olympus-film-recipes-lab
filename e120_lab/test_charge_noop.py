"""Unreviewed charge operations cannot use the no-send semaphore model. MIT."""
import unittest
from types import SimpleNamespace
from e120_lab.charge_noop import ChargeNoopLock
from e120_lab.rec_mem_lock import ENTER,LEAVE


class ChargeAdmission(unittest.TestCase):
    def fixture(self,**changes):
        replies=[];regs=dict(pc=ENTER,mdr=0x602B5AC7,d0=70,d1=0xffffffff,a3=0x100,a2=0,d2=0)
        regs.update(changes)
        return SimpleNamespace(regs=regs,replies=replies,skip_service=lambda *args:replies.append(args))

    def test_other_command_or_callback_is_rejected(self):
        for changes in ({'a3':0x101},{'a2':0x43000000},{'d2':1},{'d1':0}):
            with self.subTest(changes=changes):
                s=self.fixture(**changes);lock=ChargeNoopLock()
                with self.assertRaisesRegex(ValueError,'Unreviewed'):lock.handle(s)
                self.assertEqual(s.replies,[]);self.assertFalse(lock.charge_held)

    def test_active_transport_release_is_not_fabricated(self):
        lock=ChargeNoopLock();s=self.fixture();lock.handle(s)
        active=self.fixture(pc=LEAVE,mdr=0x602B5B81)
        with self.assertRaisesRegex(ValueError,'no-send'):lock.handle(active)
        self.assertTrue(lock.charge_held);self.assertEqual(active.replies,[])

    def test_release_without_ownership_is_rejected(self):
        s=self.fixture(pc=LEAVE,mdr=0x602B5BCE)
        with self.assertRaisesRegex(ValueError,'no-send'):ChargeNoopLock().handle(s)
        self.assertEqual(s.replies,[])


if __name__=='__main__':unittest.main()
