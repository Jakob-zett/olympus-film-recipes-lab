"""Reject unrelated or incomplete stopped frames as display-RPC evidence. MIT."""
import copy
import json
import unittest
from e120_lab.lab import ROOT
from e120_lab.myset_display_rpc import analyze


class DisplayRpcBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock=(ROOT/'firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN').read_bytes()
        cls.frontier=json.loads((ROOT/'e120_lab/evidence/myset-saved-current-rpc.json').read_text())

    def test_wrong_destination_cannot_be_accepted(self):
        altered=copy.deepcopy(self.frontier);altered['boundary_registers']['d3']='0x93'
        with self.assertRaisesRegex(ValueError,'destination'):
            analyze(self.stock,altered)

    def test_incomplete_exposure_release_is_rejected(self):
        altered=copy.deepcopy(self.frontier);altered['exposure_semaphore_events'].pop()
        with self.assertRaisesRegex(ValueError,'critical section'):
            analyze(self.stock,altered)

    def test_truncated_stack_cannot_supply_guessed_request(self):
        altered=copy.deepcopy(self.frontier);altered['boundary_stack']['hex']='00'*12
        with self.assertRaisesRegex(ValueError,'outside captured stack'):
            analyze(self.stock,altered)


if __name__=='__main__':unittest.main()
