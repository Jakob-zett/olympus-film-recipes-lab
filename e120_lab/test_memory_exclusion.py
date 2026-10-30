"""Fail-closed protocol checks for the memory-manager exclusion model.

SPDX-License-Identifier: MIT
Tests host model admission/order, not native hardware locks.
"""
import unittest
from e120_lab.memory_exclusion import MemoryExclusion,ENTER,ACQUIRE,RELEASE,RESTORE,GATE,WITNESS


class State:
    def __init__(self,pc,ret,arg,wait=0):
        self.regs=dict(pc=pc,mdr=ret,d0=arg,d1=wait)
        self.results=[]

    def skip_service(self,name,result):self.results.append(result)


def enter(model):model.handle(State(ENTER,0x6050C134,0))
def acquire(model):model.handle(State(ACQUIRE,0x6050C143,GATE))


class MemoryExclusionTests(unittest.TestCase):
    def test_complete_cycles_preserve_witness_contract(self):
        model=MemoryExclusion()
        for _ in range(2):
            states=(State(ENTER,0x6050C134,0),State(ACQUIRE,0x6050C143,GATE),
                    State(RELEASE,0x6050C171,GATE),State(RESTORE,0x6050C179,WITNESS))
            for state in states:model.handle(state)
            self.assertEqual([s.results[0] for s in states],[WITNESS,30,0,0])
            self.assertEqual(model.phase,0)
        self.assertEqual(len(model.events),8)

    def test_denied_gate_requires_restore_without_release(self):
        model=MemoryExclusion(False);enter(model);acquire(model)
        self.assertEqual(model.phase,4)
        wrong=State(RELEASE,0x6050C171,GATE)
        with self.assertRaises(ValueError):model.handle(wrong)
        self.assertEqual(wrong.results,[])
        state=State(RESTORE,0x6050C14F,WITNESS);model.handle(state)
        self.assertEqual(model.phase,0);self.assertEqual(len(model.events),3)

    def test_wrong_entry_caller_or_argument_has_no_result(self):
        for state in (State(0,0x6050C134,0),State(ENTER,0,0),State(ENTER,0x6050C134,1)):
            model=MemoryExclusion()
            with self.assertRaises(ValueError):model.handle(state)
            self.assertEqual(state.results,[]);self.assertEqual(model.events,[]);self.assertEqual(model.phase,0)

    def test_other_gate_or_wait_policy_rejected(self):
        for state in (State(ACQUIRE,0x6050C143,GATE+1),State(ACQUIRE,0x6050C143,GATE,255)):
            model=MemoryExclusion();enter(model)
            with self.assertRaises(ValueError):model.handle(state)
            self.assertEqual(state.results,[]);self.assertEqual(model.phase,1)
            self.assertEqual(len(model.events),1)

    def test_restore_cannot_precede_gate_release(self):
        model=MemoryExclusion();enter(model);acquire(model)
        state=State(RESTORE,0x6050C179,WITNESS)
        with self.assertRaises(ValueError):model.handle(state)
        self.assertEqual(state.results,[]);self.assertEqual(model.phase,2)

    def test_wrong_saved_witness_rejected(self):
        model=MemoryExclusion();enter(model);acquire(model);model.handle(State(RELEASE,0x6050C171,GATE))
        state=State(RESTORE,0x6050C179,WITNESS+1)
        with self.assertRaises(ValueError):model.handle(state)
        self.assertEqual(state.results,[]);self.assertEqual(model.phase,3)
        self.assertEqual(len(model.events),3)


if __name__=='__main__':unittest.main()
