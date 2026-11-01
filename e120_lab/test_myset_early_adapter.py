"""Early-adapter build admission and its actual native-call ABI. MIT."""
import tempfile
import unittest
from pathlib import Path
from e120_lab.myset_early_adapter import build,probe,ENTRY,ORIGINAL

class EarlyAdapterAdmission(unittest.TestCase):
    def test_unknown_firmware_does_not_create_build_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'never-created'
            with self.assertRaisesRegex(ValueError,'catalogued'):
                probe(b'not firmware',out)
            self.assertFalse(out.exists())

    def test_linked_original_core_call_uses_c0_frame16(self):
        symbols={'preset_runtime_prepare_owned':0x60663A00,'preset_runtime_finish':0x60663B00,
                 'preset_embedded_start':0x60663DDC}
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            code,names=build(Path(tmp)/'build',symbols)
        calls=[]
        for i,op in enumerate(code):
            if op==0xdd and i+7<=len(code):
                target=ENTRY+i+struct.unpack_from('<i',code,i+1)[0]
                if target==ORIGINAL:calls.append(code[i+5:i+7])
        self.assertEqual(calls,[bytes((0xC0,16)),bytes((0xC0,16))])
        self.assertIn(bytes((0xDF,0xC0,16)),code)
        self.assertGreater(names['early_after_original'],ENTRY)
        history_calls=[]
        for i,op in enumerate(code):
            width=4 if op==0xdd else 2 if op==0xcd else 0
            if width and i+width+3<=len(code):
                target=ENTRY+i+int.from_bytes(code[i+1:i+1+width],'little',signed=True)
                if target==names['myset_return_save_previous']:
                    history_calls.append(code[i+1+width:i+3+width])
        self.assertEqual(history_calls,[bytes((0xF0,32))])

if __name__=='__main__':unittest.main()
