"""Fail-closed host boundary tests; no native/camera concurrency claim. MIT."""
import struct
import unittest

from e120_lab.capture_handles import CaptureLock, PAIRS, ENTER, LEAVE


class Frame:
    def __init__(self, pc, ret):
        self.regs = dict(pc=pc, mdr=ret, sp=0x1000, d0=25, d1=0xFFFFFFFF)
        self.words = {0x1000 + (20 if pc == ENTER else 16): ret}
        self.calls = []

    def read(self, address, size):
        if size != 4 or address not in self.words:
            raise ValueError('Unmapped capture frame')
        return struct.pack('<I', self.words[address])

    def skip_service(self, name, result):
        self.calls.append((name, result))


class CaptureBoundaryTests(unittest.TestCase):
    def test_reviewed_pairs_balance(self):
        for wait, release in PAIRS.items():
            lock = CaptureLock()
            lock.handle(Frame(ENTER, wait))
            lock.handle(Frame(LEAVE, release))
            self.assertIsNone(lock.held)
            self.assertEqual([e['operation'] for e in lock.events], ['wait', 'release'])

    def test_unreviewed_wait_rejected_before_success(self):
        for kind in ('pc', 'id', 'caller', 'frame', 'timeout'):
            with self.subTest(kind=kind):
                lock, state = CaptureLock(), Frame(ENTER, 0x6022DFAF)
                if kind == 'pc': state.regs['pc'] = 0
                if kind == 'id': state.regs['d0'] = 100
                if kind == 'caller':
                    state.regs['mdr'] = state.words[0x1014] = 0
                if kind == 'frame': state.words[0x1014] = 0
                if kind == 'timeout': state.regs['d1'] = 0
                with self.assertRaises(ValueError): lock.handle(state)
                self.assertEqual(state.calls, [])
                self.assertEqual(lock.events, [])
                self.assertIsNone(lock.held)

    def test_reentrant_wait_rejected(self):
        lock = CaptureLock()
        lock.handle(Frame(ENTER, 0x6022DFAF))
        state = Frame(ENTER, 0x6022DFAF)
        with self.assertRaises(ValueError): lock.handle(state)
        self.assertEqual(state.calls, [])
        self.assertEqual(lock.held, 0x6022DFAF)

    def test_cross_pair_release_rejected(self):
        lock = CaptureLock()
        lock.handle(Frame(ENTER, 0x6022DFAF))
        state = Frame(LEAVE, 0x6022E23A)
        with self.assertRaises(ValueError): lock.handle(state)
        self.assertEqual(state.calls, [])
        self.assertEqual(lock.held, 0x6022DFAF)

    def test_release_without_wait_rejected(self):
        state = Frame(LEAVE, 0x6022DFC4)
        lock = CaptureLock()
        with self.assertRaises(ValueError): lock.handle(state)
        self.assertEqual(state.calls, [])
        self.assertEqual(lock.events, [])


if __name__ == '__main__':
    unittest.main()
