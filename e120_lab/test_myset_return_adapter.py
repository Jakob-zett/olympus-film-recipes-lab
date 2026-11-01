"""Return adapter refuses unknown inputs and preserves runtime call ABIs. MIT."""
import struct,tempfile,unittest
from pathlib import Path
from e120_lab.myset_return_adapter import build,probe,ENTRY

class ReturnAdapterAdmission(unittest.TestCase):
    def test_unknown_firmware_is_rejected_before_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'never-created'
            with self.assertRaisesRegex(ValueError,'catalogued'):probe(b'unknown',out)
            self.assertFalse(out.exists())

    def test_runtime_calls_use_f0_frame64(self):
        targets={'preset_runtime_prepare_owned':0x60663A00,'preset_runtime_finish':0x60663B00}
        with tempfile.TemporaryDirectory() as temp:
            code,symbols=build(Path(temp)/'build',targets)
        seen={value:[] for value in targets.values()}
        for i,op in enumerate(code):
            if op==0xDD and i+7<=len(code):
                target=ENTRY+i+struct.unpack_from('<i',code,i+1)[0]
                if target in seen:seen[target].append(code[i+5:i+7])
        self.assertEqual(list(seen.values()),[[bytes((0xF0,64))],[bytes((0xF0,64))]])
        self.assertEqual(len({symbols[name] for name in ('myset_return_save_previous','myset_return_prepare_return','myset_return_finish_return')}),3)

if __name__=='__main__':unittest.main()
