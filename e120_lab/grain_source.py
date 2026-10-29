"""Trace the E120 ART grain asset to the first native pixel-work boundary.

SPDX-License-Identifier: MIT
Read-only stock analysis. Allocation, storage and locks are explicit models;
image processing is stopped, never replaced by a successful fake pixel result.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (BASE, CALLER, SP, SAVED, ENGINE, Region,
                                   call, memory)
from e120_lab.pipeline_probe import load_helpers
from e120_lab.runtime import E120State

GLOBALS = 0xA1C18350
STORAGE = 0x602983DF
SIZE_QUERY = 0x60298330
GEOMETRY = 0x6049CA81
BUILDER = 0x6049CE75
PIXEL_WORK = 0x60486C9B
CALLBACK = 0x6048C091
SLOT, JOB, REQUEST = 0x19020000, 0x19030000, 0x19000000
ASSET_SHA = '93c4e55881cde2ae217377d37b720e9dff64a2b90246ddfca636f60021e20614'


def package_read(blocks, address, size):
    require(type(address) is int and type(size) is int and size > 0,
            'Storage extent must be positive integers')
    for block in blocks:
        if block.kind != 0x106:
            continue
        data = block.header + block.payload + block.trailer
        offset = address - block.address
        if 0 <= offset < offset + size <= len(data):
            return data[offset:offset + size]
    raise ValueError('Storage extent is absent from the verified 0x106 component')


def until(state, hooks):
    result = state.run(set(hooks), limit=50000)
    require(result['status'] == 'breakpoint',
            f"Native execution stopped unexpectedly: {result['status']} {result.get('fault')}")
    return state.regs['pc']


def returned(state):
    require(state.regs['pc'] == CALLER + 7 and state.regs['sp'] == SP,
            'Native call did not restore its stack')
    require(all(state.regs[k] == v for k, v in SAVED.items()),
            'Native call changed a saved register')


def storage_model(state, blocks):
    require(state.regs['pc'] == STORAGE and state.regs['d1'] == 0x101,
            'Unexpected storage service or mode')
    source, destination, size = (state.regs[k] for k in ('a0', 'a1', 'd0'))
    data = package_read(blocks, source, size)
    state.ram(f'resource_read_{source:x}', destination, data)
    detail = dict(source=hex(source), destination=hex(destination), bytes=size,
                  sha256=sha(data))
    state.skip_service('Exact package-byte storage transfer; physical storage omitted')
    state.regs['a0'] = destination
    return detail


def directory_state(image, blocks):
    # A bounded excerpt of the initializer, not a fabricated whole boot.
    state = E120State(image, 0x60297835, 0xF0, 24)
    state.ram('resource_globals', GLOBALS, b'\xa5' * 0x180)
    reads = []
    for _ in range(9):
        pc = until(state, {STORAGE, 0x602978C7})
        if pc == 0x602978C7:
            break
        reads.append(storage_model(state, blocks))
    require(pc == 0x602978C7 and len(reads) == 8,
            'Expected the root and seven nested resource directories')
    require(reads[0]['source'] == '0x43160000', 'Wrong root directory')
    table = struct.unpack('<I', state.read(0xA1C18388, 4))[0]
    address, size, x, y = struct.unpack('<4I', state.read(table, 16))
    require((address, size, x, y) == (0x43160800, 1536 * 1536, 0, 0),
            'Unexpected grain asset directory entry')
    regions = [r for r in state.regions if r.name.startswith('resource_')]
    result = call(image, SIZE_QUERY, 0xE0, 16, {'d0': 0x8001, 'd1': 0}, regions)
    require(result['registers']['d0'] == size, 'Native resource-size lookup disagrees')
    return regions, dict(excerpt=['0x60297835', '0x602978c7'], reads=reads,
                         instructions=state.steps, asset_table=hex(table),
                         asset_address=hex(address), asset_bytes=size,
                         native_size_query_instructions=result['completed'])


def geometry(image, format_code, field2=0, field3=0, field5=0):
    require(all(type(v) is int and 0 <= v <= maximum for v, maximum in
                ((format_code, 65535), (field2, 255), (field3, 255), (field5, 255))),
            'Geometry inputs must fit their native fields')
    state = E120State(image, GEOMETRY, 0xF0, 44,
                     {'a0': SLOT, 'd0': format_code, 'd1': field2, 'a1': field3},
                     [Region('geometry', SLOT, b'\xa5' * 6, 'rw', True)])
    state.write(SP + 4, struct.pack('<I', field5))
    until(state, {CALLER + 7})
    returned(state)
    return dict(format_code=hex(format_code), fields=[field2, field3, field5],
                accepted=bool(state.regs['d0'] & 255),
                dimensions=list(struct.unpack('<3H', state.read(SLOT, 6))),
                instructions=state.steps)


def descriptor(data):
    require(len(data) == 64, 'Expected the native 64-byte descriptor')
    return dict(pointer=hex(struct.unpack_from('<I', data)[0]),
                format=hex(struct.unpack_from('<H', data, 8)[0]),
                geometry_halfwords=list(struct.unpack_from('<9H', data, 10)))


def builder_prefix(image, blocks, regions, helpers, format_code, *, observer=None):
    slot = bytearray(100)
    struct.pack_into('<H', slot, 0, format_code)
    state = E120State(image, BUILDER, 0xF0, 16, {'a0': SLOT, 'a1': JOB},
                     [*regions, Region('slot', SLOT, slot, 'rw', True),
                      Region('helpers', 0x47001000, helpers, 'rx')])
    # This excerpt does not initialize these whole-boot flags. Make the
    # unlocked, ordinary-resource-length scenario explicit and bounded.
    state.write(0xA1C184BC, bytes(4))
    state.write(0xA1C184C0, bytes(1))
    allocations, transfers, locks = [], [], []
    hooks = {0x60482B37, 0x6049C554, 0x6049C570, STORAGE, PIXEL_WORK, CALLER + 7}
    for _ in range(12):
        pc = until(state, hooks)
        if pc == PIXEL_WORK:
            request = state.read(state.regs['a0'], 624)
            require(request[16] == 3 and struct.unpack_from('<H', request, 12)[0] == 0xF002,
                    'Unexpected image-preparation request kind/stage')
            require(len(allocations) == 2 and len(transfers) == 1 and len(locks) == 2,
                    'Incomplete native resource preparation')
            require(transfers[0]['source'] == '0x43160800' and
                    transfers[0]['sha256'] == ASSET_SHA, 'Builder did not load the stock grain asset')
            report = dict(format_code=hex(format_code), instructions=state.steps,
                        allocations=allocations, storage=transfers, lock_models=locks,
                        stopped_before=hex(PIXEL_WORK), request_kind=3, stage='0xf002',
                        source=descriptor(request[20:84]), destination=descriptor(request[276:340]),
                        native_slot_descriptor=descriptor(state.read(SLOT + 8, 64)),
                        pixel_work_executed=False)
            return observer(state, report) if observer is not None else report
        require(pc != CALLER + 7, 'Builder returned before first image job')
        if pc == 0x60482B37:
            require(state.regs['a0'] == JOB and len(allocations) < 2, 'Unexpected allocator owner/count')
            pointer = 0x20000000 + len(allocations) * 0x01000000
            desc = state.regs['a1']
            size, tag = struct.unpack('<2I', state.read(desc + 72, 8))
            require(0 < size <= 8 * 1024 * 1024, 'Unreviewed allocation size')
            allocations.append(dict(bytes=size, tag=hex(tag), pointer=hex(pointer)))
            state.write(desc + 64, struct.pack('<I', pointer))
            # Target pixels are intentionally not mapped or fabricated. The
            # source allocation becomes readable only after exact storage data.
            state.skip_service('Synthetic successful allocation; no target pixels initialized')
        elif pc == STORAGE:
            transfers.append(storage_model(state, blocks))
        else:
            locks.append(hex(pc))
            state.skip_service('Single-thread resource lock/unlock model')
    raise ValueError('Builder exceeded reviewed service boundary count')


def callback_cases(image):
    rows = []
    for kind in (0, 3, 4):
        for offset in (0, 64, 0x12345, 0xFFFFFFFF):
            # Synthetic post-builder fixture. It tests byte routing only, and
            # is not claimed to be an executed texture preparation result.
            slot = bytearray(100)
            slot[8:72] = bytes(range(64))
            struct.pack_into('<I', slot, 8, 0x21000000)
            struct.pack_into('<I', slot, 92, 0x1FFC0)
            job = bytearray(13704)
            struct.pack_into('<2I', job, 13696, offset, SLOT)
            original = bytearray(b'\xa5' * (624 if kind == 3 else 1116))
            original[16] = kind
            result = call(image, CALLBACK, 0, 0, {'a0': JOB, 'a1': REQUEST},
                          [Region('slot', SLOT, slot), Region('job', JOB, job),
                           Region('request', REQUEST, original, 'rw', True)])
            expected = bytearray(original)
            if kind in (0, 3):
                start = 340 if kind == 0 else 84
                expected[start:start + 64] = slot[8:72]
                struct.pack_into('<I', expected, start, 0x21000000 + (offset & 0x1FFC0))
                struct.pack_into('<H', expected, 12, 0x100)
            require(memory(result, 'request') == expected, 'Grain callback modified unexpected bytes')
            rows.append(dict(kind=kind, offset=hex(offset), passed=True,
                             instructions=result['completed'], ignored=(kind == 4)))
    return rows


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    regions, directory = directory_state(image, blocks)
    asset = package_read(blocks, int(directory['asset_address'], 16), directory['asset_bytes'])
    require(sha(asset) == ASSET_SHA, 'Grain asset identity differs')
    counts = Counter(asset)
    require(min(counts) == 0 and max(counts) == 63, 'Stock asset range differs')
    geometry_cases = [geometry(image, fmt) for fmt in (0x2, 0x3, 0x4, 0x11, 0x22, 0x40)]
    require([row['dimensions'] for row in geometry_cases[:3]] ==
            [[640, 896, 480], [1280, 1536, 720], [1920, 2176, 1080]], 'Stock geometries differ')
    require(not any(row['accepted'] for row in geometry_cases[3:]), 'Rejected formats were accepted')
    helpers, helper_proof = load_helpers(image)
    prefixes = [builder_prefix(image, blocks, regions, helpers, fmt) for fmt in (2, 3, 4)]
    callbacks = callback_cases(image)
    return dict(passed=True, main_sha256=sha(image), stock_sha256=sha(stock),
                resource_component_sha256=sha(blocks[2].payload), directory=directory,
                asset=dict(resource_id='0x8001', index=0, address=directory['asset_address'],
                           bytes=len(asset), sha256=sha(asset), dimensions=[1536, 1536],
                           byte_range=[min(counts), max(counts)], distinct_byte_values=len(counts),
                           histogram=[counts[i] for i in range(64)],
                           interpretation='One byte per source grid element; output luminance/ISP format semantics unqualified'),
                geometry_cases=geometry_cases, builder_prefixes=prefixes,
                callback_cases=callbacks, helpers=helper_proof,
                limits=['Native directory initialization is a scoped excerpt, not whole boot.',
                        'Allocation, resource storage, unlocked flags and locks are explicit host models.',
                        'All builders stop before the first image-processing call; no texture output pixels exist.',
                        'Callback tests use synthetic prepared descriptors, not builder-produced pixels.',
                        'Geometry inputs are internal format scenarios, not grain-size UI values.',
                        'No independent grain strength/size, profile isolation, persistence or JPEG effect proven.'],
                camera_accessed=False, firmware_exported=False, recipes_created=False,
                source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                    (Path(__file__), ROOT/'e120_lab/runtime.py', ROOT/'e120_lab/native_probe.py',
                     ROOT/'e120_lab/pipeline_probe.py', ROOT/'tools/penf_boot_emulator.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, asset_sha256=report['asset']['sha256'],
                         geometry_cases=len(report['geometry_cases']),
                         builder_prefixes=len(report['builder_prefixes']),
                         callback_cases=len(report['callback_cases']), pixel_work_executed=False)))


if __name__ == '__main__':
    main()
