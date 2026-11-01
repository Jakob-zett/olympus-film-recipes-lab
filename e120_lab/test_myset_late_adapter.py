"""Late adapter admission/build ABI checks. MIT."""
import struct,tempfile,unittest
from pathlib import Path
from e120_lab.myset_late_adapter import build,probe,ENTRY,ORIGINAL

class LateAdapterAdmission(unittest.TestCase):
    def test_unknown_firmware_cannot_create_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'never-created'
            with self.assertRaisesRegex(ValueError,'catalogued'):probe(b'bad firmware',out)
            self.assertFalse(out.exists())

    def test_original_dispatch_call_preserves_its_00_frame8_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            code,symbols=build(Path(temp)/'build',{'preset_runtime_finish':0x60663B00})
        calls=[]
        for i,op in enumerate(code):
            if op==0xDD and i+7<=len(code) and ENTRY+i+struct.unpack_from('<i',code,i+1)[0]==ORIGINAL:
                calls.append(code[i+5:i+7])
        self.assertEqual(calls,[bytes((0,8)),bytes((0,8))])
        self.assertGreater(symbols['late_original_return'],ENTRY)
        self.assertIn(bytes((0xDF,0xF0,64)),code)

if __name__=='__main__':unittest.main()
