import tempfile
import unittest
from pathlib import Path
from e120_lab import myset_ui_gates as ui

class MysetUIGates(unittest.TestCase):
    def test_actual_fallback_and_linked_adapter_abis(self):
        stock=ui.ROOT/'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN'
        with tempfile.TemporaryDirectory() as t:
            report=ui.probe(stock.read_bytes(),Path(t)/'out')
        self.assertTrue(report['passed'])
        self.assertEqual(len(report['rows']),11)
        self.assertLess(report['native_instructions'],100000)
        self.assertFalse(report['successful_original_myset'])
        self.assertFalse(report['firmware_exported'])
