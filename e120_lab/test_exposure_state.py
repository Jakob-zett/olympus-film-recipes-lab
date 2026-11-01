"""Reject unreviewed waits instead of silently completing exposure work. MIT."""
import struct
import unittest

from e120_lab.exposure_state import ExposureLock,PAIRS
from e120_lab.rec_mem_lock import ENTER,LEAVE
from e120_lab.test_rec_mem_lock import Frame as RecordFrame


class Frame:
    def __init__(self,pc,ret):
        self.regs=dict(pc=pc,mdr=ret,sp=0x1000,d0=26,d1=0xFFFFFFFF)
        self.address=0x1000+(20 if pc==ENTER else 16)
        self.value=ret
        self.calls=[]

    def read(self,address,size):
        if address!=self.address or size!=4:raise ValueError('Unmapped frame')
        return struct.pack('<I',self.value)

    def skip_service(self,name,result):
        self.calls.append((name,result))


class ExposureSemaphoreGuard(unittest.TestCase):
    def test_exact_pairs_balance(self):
        for wait,release in PAIRS.items():
            with self.subTest(wait=wait):
                lock=ExposureLock();a=Frame(ENTER,wait);b=Frame(LEAVE,release)
                lock.handle(a);self.assertEqual(lock.exposure_held,wait)
                lock.handle(b);self.assertIsNone(lock.exposure_held)
                self.assertEqual(len(a.calls)+len(b.calls),2)
                self.assertEqual([e['operation'] for e in lock.exposure_events],['wait','release'])

    def test_unreviewed_waits_do_not_succeed(self):
        for defect in ('caller','timeout','frame','address','operation'):
            with self.subTest(defect=defect):
                lock=ExposureLock();s=Frame(ENTER,0x605B32BA)
                if defect=='caller':s.regs['mdr']=s.value=0x605B32BB
                if defect=='timeout':s.regs['d1']=0
                if defect=='frame':s.value=0
                if defect=='address':s.address+=4
                if defect=='operation':s.regs['pc']=0
                with self.assertRaises(ValueError):lock.handle(s)
                self.assertFalse(s.calls);self.assertFalse(lock.exposure_events)
                self.assertIsNone(lock.exposure_held)

    def test_reentrant_wait_keeps_original_owner(self):
        lock=ExposureLock();lock.handle(Frame(ENTER,0x605B32BA))
        s=Frame(ENTER,0x605B3306)
        with self.assertRaises(ValueError):lock.handle(s)
        self.assertFalse(s.calls);self.assertEqual(lock.exposure_held,0x605B32BA)

    def test_cross_pair_release_is_rejected(self):
        lock=ExposureLock();lock.handle(Frame(ENTER,0x605B32BA))
        s=Frame(LEAVE,0x605B331A)
        with self.assertRaises(ValueError):lock.handle(s)
        self.assertFalse(s.calls);self.assertEqual(lock.exposure_held,0x605B32BA)

    def test_release_requires_owner(self):
        lock=ExposureLock();s=Frame(LEAVE,0x605B32CE)
        with self.assertRaises(ValueError):lock.handle(s)
        self.assertFalse(s.calls);self.assertFalse(lock.exposure_events)

    def test_existing_record_lock_is_independent(self):
        lock=ExposureLock();lock.handle(Frame(ENTER,0x605B32BA))
        lock.handle(RecordFrame(ENTER,0x604FA161))
        lock.handle(RecordFrame(LEAVE,0x604FA201))
        self.assertIsNone(lock.held);self.assertEqual(lock.exposure_held,0x605B32BA)
        lock.handle(Frame(LEAVE,0x605B32CE))
        self.assertIsNone(lock.exposure_held)


if __name__=='__main__':unittest.main()
