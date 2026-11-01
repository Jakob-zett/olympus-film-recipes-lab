"""Static regression checks for the joint in-RAM adapter link."""
import tempfile
import unittest
from pathlib import Path

from e120_lab import joint_adapter_bundle as joint, recipe_bank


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


if __name__ == '__main__':
    unittest.main()
