"""Fail-closed checks for the explicitly modeled semaphore boundary.

SPDX-License-Identifier: MIT
These test the host guard, not native firmware or real locking.
"""
import struct
import unittest

from e120_lab.rec_mem_lock import RecMemLock,ENTER,LEAVE,PAIRS


class Frame:
    def __init__(self,pc,caller):
        frame=20 if pc==ENTER else 16
        ret=0x604FB872 if pc==ENTER else 0x604FB87C
        self.regs=dict(pc=pc,sp=0x1000,mdr=ret,d0=100,d1=0xFFFFFFFF)
        self.words={0x1000+frame:ret,0x1000+frame+4:caller}
        self.calls=[]
        self.steps=0

    def read(self,address,size):
        if size!=4 or address not in self.words:raise ValueError('Unmapped fixture frame')
        return struct.pack('<I',self.words[address])

    def skip_service(self,name,result):
        self.calls.append((name,result))


class RecMemGuardTests(unittest.TestCase):
    def test_only_reviewed_pairs_balance(self):
        for entry,leave in PAIRS.items():
            with self.subTest(entry=entry):
                lock=RecMemLock();wait=Frame(ENTER,entry);release=Frame(LEAVE,leave)
                lock.handle(wait);self.assertEqual(lock.held,entry)
                lock.handle(release);self.assertIsNone(lock.held)
                self.assertEqual([e['operation'] for e in lock.events],['wait','release'])
                self.assertEqual(len(wait.calls)+len(release.calls),2)

    def test_unreviewed_calls_fail_before_any_success(self):
        for change in ('pc','semaphore','wrapper','caller','timeout','frame','unmapped'):
            with self.subTest(change=change):
                lock=RecMemLock();state=Frame(ENTER,0x604FA161)
                if change=='pc':state.regs['pc']=0
                if change=='semaphore':state.regs['d0']=99
                if change=='wrapper':state.regs['mdr']=0
                if change=='caller':state.words[0x1018]=0
                if change=='timeout':state.regs['d1']=0
                if change=='frame':state.words[0x1014]=0
                if change=='unmapped':state.words.clear()
                with self.assertRaises(ValueError):lock.handle(state)
                self.assertEqual(state.calls,[]);self.assertEqual(lock.events,[])
                self.assertIsNone(lock.held)

    def test_reentrant_wait_is_not_silently_accepted(self):
        lock=RecMemLock();lock.handle(Frame(ENTER,0x604FA161))
        state=Frame(ENTER,0x604FA161)
        with self.assertRaises(ValueError):lock.handle(state)
        self.assertEqual(state.calls,[]);self.assertEqual(lock.held,0x604FA161)
        self.assertEqual(len(lock.events),1)

    def test_release_without_acquisition_is_rejected(self):
        lock=RecMemLock();state=Frame(LEAVE,0x604FA201)
        with self.assertRaises(ValueError):lock.handle(state)
        self.assertEqual(state.calls,[]);self.assertEqual(lock.events,[])

    def test_cross_pair_release_is_rejected(self):
        lock=RecMemLock();lock.handle(Frame(ENTER,0x604F9C10))
        state=Frame(LEAVE,0x604FA201)
        with self.assertRaises(ValueError):lock.handle(state)
        self.assertEqual(state.calls,[]);self.assertEqual(lock.held,0x604F9C10)
        self.assertEqual(len(lock.events),1)

    def test_empty_execution_budget_cannot_bypass_guard(self):
        lock=RecMemLock();state=Frame(ENTER,0x604FA161)
        with self.assertRaises(ValueError):lock.run_until(state,set(),limit=0)
        self.assertEqual(state.calls,[]);self.assertEqual(lock.events,[])


if __name__=='__main__':unittest.main()
