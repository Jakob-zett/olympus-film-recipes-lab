"""Slow-host allowance must not turn process failures into firmware results. MIT."""
import subprocess
import unittest
from unittest.mock import patch

from e120_lab.runtime import E120State
from e120_lab.native_probe import CALLER
from e120_lab import native_probe
from penf_boot_emulator import BootState


class RuntimeDeadline(unittest.TestCase):
    def test_direct_e120_probes_share_slow_host_allowance(self):
        with patch('e120_lab.native_probe._execute',return_value={'sentinel':True}) as execute:
            self.assertEqual(native_probe.execute([],{},0,limit=37),{'sentinel':True})
        self.assertEqual(execute.call_args.kwargs,dict(limit=37,timeout=600))

    def test_explicit_probe_deadline_is_preserved(self):
        with patch('e120_lab.native_probe._execute',return_value={}) as execute:
            native_probe.execute([],{},0,limit=37,timeout=9)
        self.assertEqual(execute.call_args.kwargs,dict(limit=37,timeout=9))

    def test_e120_keeps_instruction_budget_with_longer_host_deadline(self):
        state=E120State(b'\xcb',CALLER,0,0)
        result=dict(memory=[],registers=dict(state.regs),completed=0,status='breakpoint')
        with patch('penf_boot_emulator.execute',return_value=result) as execute:
            state.run({CALLER},limit=37)
        self.assertEqual(execute.call_args.kwargs['timeout'],600)
        self.assertEqual(execute.call_args.kwargs['limit'],37)
        self.assertEqual(execute.call_args.kwargs['breakpoints'],{CALLER})

    def test_other_boot_states_keep_original_deadline(self):
        state=object.__new__(BootState)
        state.regions=[];state.regs={};state.steps=0;state.events=[];state.cpu=0
        with patch('penf_boot_emulator.execute',return_value=dict(memory=[],registers={},completed=0)) as execute:
            state.run(set(),limit=19)
        self.assertEqual(execute.call_args.kwargs['timeout'],120)
        self.assertEqual(execute.call_args.kwargs['limit'],19)

    def test_terminal_timeout_does_not_publish_or_retry_a_result(self):
        state=E120State(b'\xcb',CALLER,0,0)
        before=(list(state.regions),dict(state.regs),state.steps,list(state.events))
        failure=subprocess.TimeoutExpired('local emulator',600)
        with patch('penf_boot_emulator.execute',side_effect=failure) as execute:
            with self.assertRaises(subprocess.TimeoutExpired):state.run({CALLER},limit=37)
        execute.assert_called_once()
        self.assertEqual((state.regions,state.regs,state.steps,state.events),before)


if __name__=='__main__':unittest.main()
