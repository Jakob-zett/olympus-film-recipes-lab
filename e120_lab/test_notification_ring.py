"""Unknown or mispaired synchronization cannot become a successful model call. MIT."""
import unittest
from types import SimpleNamespace
from e120_lab.notification_ring import NotificationLock
from e120_lab.rec_mem_lock import ENTER,LEAVE


class NotificationAdmission(unittest.TestCase):
    def state(self,pc=ENTER,return_pc=0x602C9EC3,identifier=51):
        replies=[]
        return SimpleNamespace(regs=dict(pc=pc,mdr=return_pc,d0=identifier,d1=0xffffffff),
            steps=0,skip_service=lambda *args:replies.append(args),replies=replies)

    def test_unmatched_release_never_gets_an_ack(self):
        lock=NotificationLock();s=self.state(LEAVE,0x602C9EA0)
        with self.assertRaisesRegex(ValueError,'Unmatched'):lock.handle(s)
        self.assertEqual(s.replies,[])

    def test_reentry_and_wrong_return_are_rejected(self):
        lock=NotificationLock();s=self.state();lock.handle(s)
        with self.assertRaisesRegex(ValueError,'reentrant'):lock.handle(s)
        wrong=self.state(LEAVE,0x602C9EA1)
        with self.assertRaisesRegex(ValueError,'Unmatched'):lock.handle(wrong)
        self.assertEqual(wrong.replies,[]);self.assertTrue(lock.notification_held)

    def test_unknown_semaphore_is_a_preserved_boundary(self):
        lock=NotificationLock();s=self.state(identifier=99)
        s.run=lambda hooks,limit:dict(status='breakpoint')
        before=dict(s.regs);result=lock.run_until(s,set())
        self.assertIn('unmodeled_semaphore',result)
        self.assertEqual(s.regs,before);self.assertEqual(s.replies,[])
        self.assertFalse(lock.notification_held)


if __name__=='__main__':unittest.main()
