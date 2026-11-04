"""Verify the original SD-client task record and conditional activation gate. MIT."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x60021020
MAIN_SHA = '309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39'


def inspect(image):
    assert len(image) == 21364672 and hashlib.sha256(image).hexdigest() == MAIN_SHA
    word = lambda address: struct.unpack_from('<I', image, address-BASE)[0]
    records, pointers = word(0x60041410+124), word(0x60041410+204)
    assert records == 0x600396C4 and pointers == 0x6003DF74
    tasks = []
    for index in range(256):
        address = records+28*index
        values = struct.unpack_from('<7I', image, address-BASE)
        if values[0] & 0xFFFF == 0:
            terminator = address
            break
        tasks.append((address, values))
    else:
        raise ValueError('Task-definition terminator absent')
    assert len(tasks) == 139 and terminator == 0x6003A5F8
    matches = [(a, v) for a, v in tasks if v[3] == 0x60EB8522]
    assert len(matches) == 1
    address, values = matches[0]
    assert address == 0x6003A128 and values == (0x5F, 0, 0, 0x60EB8522, 0x2D, 0x800, 0)
    cell = pointers+4*(values[0] & 0xFFF)-4
    task = word(cell)
    assert cell == 0x6003E0EC and task == 0x61804ED0
    gate = bytes.fromhex('f84044f8ec02c80f76f006f1e4f80148cd3cfae010')
    assert image[0x60032C08-BASE:0x60032C1D-BASE] == gate
    assert image[0x60030D02-BASE:0x60030D09-BASE] == bytes.fromhex('f042f8e480f052')
    # Both ROM attrs and the inspected allocator's possible OR80 preserve
    # activation bit2 clear. Later callbacks/attribute changes are not proven.
    assert all((attributes & 2) == 0 for attributes in (values[1], values[1] | 0x80))
    return dict(research_completed=True, main_sha256=MAIN_SHA,
        cpu0_task_record_base=hex(records), task_record_stride=28,
        task_record_count=len(tasks), terminator=hex(terminator),
        record_address=hex(address), record_words=[hex(v) for v in values],
        task_id='0x5f', entry='0x60eb8522', entry_field_offset=12,
        pointer_cell=hex(cell), task_object=hex(task),
        original_record_to_task_copy=dict(source_offset=4, destination_offset=68, bytes=24,
                                         entry_destination=hex(task+76)),
        activation_gate=dict(start='0x60032c08', end_exclusive='0x60032c1d',
            bytes=gate.hex(), sha256=hashlib.sha256(gate).hexdigest(), mask='0x2',
            rom_attributes='0x0', inspected_allocator_or_mask='0x80',
            skipped_with_rom_or_allocator_flags=True, later_attribute_mutations_qualified=False),
        corrected_rejected_interpretation='0x6003a134 is entry+12; 0x6003a144 is the next task header, not serviceID60',
        physical_entry_trigger_proven=False, startup_reachability_proven=False,
        task_execution_proven=False, stage3_independence_proven=False,
        camera_accessed=False, firmware_exported=False,
        limits=['Task registration and one activation gate are identified; no general-service-ID60 claim.',
                'The inspected activation loop skips the ROM/allocator flag forms; later callers, callbacks and flag changes remain unknown.',
                'This does not prove a physical OK key, SD mount/update, recovery, or independent boot.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.image.read_bytes())
    result['source_sha256'] = {'e120_lab/sd_entry_contract.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(task_id=result['task_id'], record=result['record_address'],
                         physical_entry_trigger_proven=False)))


if __name__ == '__main__':
    main()
