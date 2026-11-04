"""Inspect hash-pinned E120 update literals and descriptor words, offline. MIT."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x60021020
MAIN_SHA = '309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39'


def inspect(image):
    assert hashlib.sha256(image).hexdigest() == MAIN_SHA, 'Wrong E120 main'
    literals = []
    for offset, value in ((0x388cb1, b'DCOLYMP    '),
                          (0xf4d848, b'DCOLYMP    '),
                          (0xf4d878, b'E120????BIN')):
        assert image[offset:offset+len(value)] == value
        literals.append(dict(offset=hex(offset), flat_address=hex(BASE+offset),
                             value=value.decode('ascii')))
    pointer = struct.unpack_from('<I', image, 0x601ecf5c-BASE)[0]
    assert pointer == BASE+0xf4d878
    records = []
    for index in range(11):
        address = 0x60f6e958 + index*28
        words = struct.unpack_from('<7I', image, address-BASE)
        records.append(dict(flat_address=hex(address), words=[hex(w) for w in words],
                            pattern_array=hex(words[4]), count=words[5], identifier=words[6]))
    assert records[0]['pattern_array'] == '0x615f9498'
    assert records[-1]['count'] == 4
    assert all(not BASE <= int(r['pattern_array'], 16) < BASE+len(image) for r in records)
    return dict(probe_completed=True, main_sha256=MAIN_SHA, literals=literals,
                e120_string_pointer_word=dict(address='0x601ecf5c', value=hex(pointer)),
                descriptors=records, descriptor_stride=28,
                interpretation='Original literal/descriptor inventory only',
                runtime_pattern_array_mapping_proven=False,
                complete_model_pattern_consumer_link_proven=False,
                camera_accessed=False, firmware_exported=False,
                physical_delivery_proven=False, physical_recovery_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.image.read_bytes())
    result['source_sha256'] = {'e120_lab/sd_model_inventory.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(literals=len(result['literals']), records=len(result['descriptors']),
                         complete_model_pattern_consumer_link_proven=False)))


if __name__ == '__main__':
    main()
