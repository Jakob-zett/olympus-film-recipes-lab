"""Pin the SDK debug-support label and raw controller encoding from E120 ROM. MIT."""
import argparse
import hashlib
import json
from pathlib import Path

BASE = 0x60021020
MAIN_SHA = '309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39'


def inspect(image):
    assert hashlib.sha256(image).hexdigest() == MAIN_SHA
    def expect(address, raw):
        value = bytes.fromhex(raw)
        assert image[address-BASE:address-BASE+len(value)] == value
        return dict(address=hex(address), bytes=value.hex(), sha256=hashlib.sha256(value).hexdigest())
    windows = {
        'initial_controller_read': expect(0x60080B75, 'fca400007099'),
        'pair_selector8_writes': expect(0x60080C3D, 'f8040cfc8558007099f80408fc855c007099'),
        'diagnostic_label_load': expect(0x60080EAA, 'fcdcc4441160'),
        'normal_control_restore': expect(0x60080F17, 'fca500007099f8e503fc8500007099'),
        'reset_fixed_address': expect(0x60081056, 'fcdc00007099'),
    }
    label = b'[DbgSup-function::per_dbg_sup_setting]'
    assert image[0x601144C4-BASE:0x601144C4-BASE+len(label)] == label
    assert image[0x601144C4-BASE+len(label)] == 0
    return dict(research_completed=True, main_sha256=MAIN_SHA, windows=windows,
        sdk_label=dict(address='0x601144c4', text=label.decode(), reference='0x60080eaa'),
        first_required_controller_state='0x99700000',
        loader_pair=dict(selector=8, bank=0, first_register='0x99700058',
            first_word_source_offset=12, first_word='0x60673000',
            second_register='0x9970005c', second_word_source_offset=8, second_word='0x61104000'),
        observed_bitmap_expression='pair_selector << bank_selector', loader_bitmap_mask='0x8',
        observed_mode1_effect='clear low five bits, then set bit0 in the inspected control words',
        encoding_interpretation='Firmware names this routine debug-support setting; raw register flow is identified.',
        complete_controller_execution_proven=False, cache_maintenance_proven=False,
        executable_permission_proven=False, physical_hardware_semantics_proven=False,
        camera_accessed=False, firmware_exported=False,
        limits=['A firmware SDK label is not an external silicon specification.',
                'Debug-support naming does not prove MPU, DMA, cache coherence or physical region ownership.',
                'No controller value or readiness state is supplied; strict native entry remains blocked at its first read.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.image.read_bytes())
    result['source_sha256'] = {'e120_lab/range_controller_source.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(label=result['sdk_label']['text'], first_read=result['first_required_controller_state'],
                         cache_maintenance_proven=False)))


if __name__ == '__main__':
    main()
