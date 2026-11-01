"""Static regression checks for the joint in-RAM adapter link."""
import tempfile
import unittest
from pathlib import Path

from e120_lab import joint_adapter_bundle as joint, recipe_bank, myset_ui_gates as ui
from e120_lab.lab import select_e120
import struct


STOCK = Path(__file__).parents[1] / 'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN'


class JointAdapterBundleTests(unittest.TestCase):
    def test_layout_symbols_and_hashes(self):
        with tempfile.TemporaryDirectory(prefix='e120-joint-test-') as tmp:
            report, candidate, artifacts = joint.build_candidate(
                STOCK.read_bytes(), Path(tmp) / 'out', return_artifacts=True)
        self.assertTrue(report['passed'])
        self.assertEqual(report['end'], hex(joint.END))
        self.assertLess(joint.END, joint.NEXT)
        self.assertEqual(report['registry'], hex(joint.REGISTRY))
        self.assertEqual(report['runtime'], hex(joint.RUNTIME))
        self.assertEqual(report['bank'], hex(joint.BANK))
        self.assertEqual(report['seed'], hex(joint.SEED))
        self.assertGreater(report['code_to_seed_slack'], 0)
        self.assertGreaterEqual(len(candidate), joint.END - joint.BASE)
        symbols = artifacts['symbols']
        for name in ('myset_early_adapter', 'myset_late_adapter',
                     'myset_return_save_previous',
                     'myset_return_prepare_return',
                     'myset_return_finish_return'):
            self.assertGreaterEqual(symbols[name], joint.bundle.EXTENSION)
            self.assertLess(symbols[name], joint.SEED)
            self.assertNotEqual(symbols[name] >> 20, 0x1D)
        self.assertEqual(report['native_targets']['early_original'], '0x602991f1')
        self.assertEqual(report['native_targets']['late_original'], '0x6077cd34')
        self.assertFalse(report['physical_space_proven'])
        self.assertFalse(report['camera_accessed'])
        self.assertEqual(report['constructor_probe']['constructor_order'][-1],
                         hex(symbols['preset_registry_constructor']))
        self.assertTrue(report['constructor_probe']['ready_flag_published_after_constructors'])
        self.assertTrue(report['constructor_probe']['loaded_bank_and_code_preserved'])
        self.assertEqual(report['gate_probe']['runtime_address'], hex(joint.RUNTIME))
        for address, size in ((joint.EARLY_HANDOFF, 16), (joint.RETURN_HISTORY, 16),
                              (joint.RETURN_BUSY, 4), (joint.REGISTRY, joint.REGISTRY_BYTES),
                              (joint.RUNTIME, joint.RUNTIME_BYTES)):
            self.assertEqual(candidate[address-joint.BASE:address-joint.BASE+size], bytes(size))
        recipes, _ = recipe_bank.decode(artifacts['bank'])
        self.assertNotEqual(recipes[0].wb, (0, 0))
        self.assertTrue(any(recipes[0].hsl))
        self.assertNotEqual(recipes[0].grain, recipes[1].grain)
        self.assertIn('e120_lab/expanded_bundle.py', report['source_sha256'])
        code=artifacts['code']
        for target,abi in ((0x60299225,bytes((0xC0,16))), (0x602CB9E9,bytes((0xC0,12))),
                           (0x602992E7,bytes((0xC0,20)))):
            calls=[]
            for i,op in enumerate(code):
                width=4 if op==0xdd else 2 if op==0xcd else 0
                if width and i+width+3<=len(code):
                    at=joint.bundle.EXTENSION+i+int.from_bytes(code[i+1:i+1+width],'little',signed=True)
                    if at==target:calls.append(code[i+1+width:i+3+width])
            self.assertEqual(calls,[abi])
        # The new save CALL keeps its native C0/12 frame, including when the
        # private section is absent. Stop at the unchanged original entry.
        image=select_e120(STOCK.read_bytes())[1][0].payload
        with tempfile.TemporaryDirectory() as t:
            gates,gate_symbols=ui.assemble(Path(t)/'gates',symbols)
        patched=ui.patch(image,candidate,gates,gate_symbols,len(artifacts['gates']))
        for ready in (0,1,2,0xFB):
            before=ui.state(image,ui.BANK_SAVE_SITE,ready,key=0)
            after=ui.state(patched,ui.BANK_SAVE_SITE,ready,key=0)
            for state in (before,after):
                result=state.run({ui.BANK_SAVE_CORE},limit=2000)
                self.assertEqual(result['status'],'breakpoint')
                self.assertEqual(state.regs['pc'],ui.BANK_SAVE_CORE)
            self.assertEqual(before.regs,after.regs)
            self.assertEqual(before.read(ui.SP-12,76),after.read(ui.SP-12,76))
        state=ui.state(patched,ui.BANK_SAVE_SITE,4,key=0)
        target=symbols['myset_bank_save_adapter']
        self.assertEqual(state.run({target},limit=2000)['status'],'breakpoint')
        self.assertEqual((state.regs['pc'],state.regs['sp'],state.regs['d0']),
                         (target,ui.SP-12,0))
        state=ui.state(patched,ui.LATE_SITE,4,action=2,runtime=2)
        state.write(joint.RETURN_HISTORY,struct.pack('<4I',1,3,0,0x12345678))
        target=symbols['myset_restore_adapter']
        self.assertEqual(state.run({target},limit=2000)['status'],'breakpoint')
        self.assertEqual((state.regs['pc'],state.regs['sp'],state.regs['d1']),
                         (target,ui.SP-64,2))


if __name__ == '__main__':
    unittest.main()
