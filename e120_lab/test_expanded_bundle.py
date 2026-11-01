import tempfile
import unittest
from pathlib import Path

from e120_lab.expanded_bundle import BANK, END, REGISTRY, RUNTIME, SEED, build_candidate, fixture_bank
from e120_lab.baseline_seed import selector_seed
from e120_lab.lab import select_e120
from e120_lab import recipe_bank


class ExpandedBundleTests(unittest.TestCase):
    def test_embedded_startup_keeps_seed_bank_and_constructor_distinct(self):
        stock_path=Path('firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN')
        with tempfile.TemporaryDirectory(prefix='e120-startup-test-') as temp:
            report,candidate,artifacts=build_candidate(stock_path.read_bytes(),Path(temp)/'out',
                                                       startup=True,return_artifacts=True)
        base=0x60021020
        self.assertEqual(candidate[SEED-base:BANK-base],selector_seed())
        self.assertEqual(candidate[BANK-base:REGISTRY-base],fixture_bank(startup=True))
        symbols=artifacts['symbols']
        self.assertNotEqual(symbols['preset_embedded_start'],symbols['preset_registry_constructor'])
        self.assertLess(symbols['preset_embedded_start'],SEED)
        self.assertGreater(report['code_to_data_slack'],0)
        self.assertTrue(report['constructor_probe']['loaded_bank_and_code_preserved'])
        self.assertEqual(report['constructor_probe']['constructor_order'][-1],hex(symbols['preset_registry_constructor']))
        self.assertFalse(report['automatic_bank_install'])

    def test_real_relink_and_embedded_bank(self):
        stock_path = Path("firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN")
        stock = stock_path.read_bytes()
        with tempfile.TemporaryDirectory(prefix="e120-expanded-test-") as tmp:
            report, candidate = build_candidate(stock, Path(tmp) / "out", keep_bytes=True)
        _, blocks = select_e120(stock)
        image = blocks[0].payload
        base = 0x60021020
        self.assertEqual(report["end"], hex(END))
        self.assertEqual(report["bank"], hex(BANK))
        self.assertEqual(report["constructor_probe"]["registry_magic"], "E2CR")
        self.assertEqual(report["gate_probe"]["runtime_address"], hex(RUNTIME))
        self.assertEqual(report["gate_probe"]["missing_runtime_fault"]["address"], RUNTIME)
        self.assertEqual(candidate[BANK-base:REGISTRY-base], fixture_bank())
        self.assertEqual(candidate[REGISTRY-base:RUNTIME-base], bytes(480))
        self.assertEqual(candidate[RUNTIME-base:END-base], bytes(32))
        self.assertEqual(candidate[0x60042041-base:0x60042045-base], END.to_bytes(4, "little"))
        recipes, revision = recipe_bank.decode(candidate[BANK-base:REGISTRY-base])
        self.assertEqual(revision, 1)
        self.assertEqual([r.name for r in recipes], ["Embedded test A", "Embedded test B", "Embedded test C"])
        self.assertEqual([r.grain for r in recipes], [256,0,768])
        self.assertTrue(report['constructor_probe']['ready_flag_published_after_constructors'])
        self.assertTrue(report['constructor_probe']['loaded_bank_and_code_preserved'])
        self.assertEqual(candidate[END-base:], image[END-base:])


if __name__ == "__main__":
    unittest.main()
