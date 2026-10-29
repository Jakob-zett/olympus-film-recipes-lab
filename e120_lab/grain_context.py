"""Continue real grain requests through native context allocation and routing.

SPDX-License-Identifier: MIT
CPU0, identifier and pool metadata are explicit synthetic ownership scenarios.
Original pool allocator, request callbacks, context binding and routing execute.
Identifier allocation is modeled because GNU BSCH semantics are incomplete.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE, Region, call
from e120_lab.pipeline_probe import load_helpers
from e120_lab.grain_source import directory_state, builder_prefix, until
from e120_lab.grain_dispatch import continue_dispatch

POOL = 0x6187DDA8
STRIDE = 8408
LOCKS = {0x604BC34B: 1, 0x604BC37D: 1, 0x604BC2FB: 513, 0x604BC31D: 513}
TASK_QUERY = 0x60031BE2
STANDARD_PREPARE = 0x60473E32


def bind(state, report, cached):
    continue_dispatch(state, report, False)
    context, request = state.regs['a0'], state.regs['a1']
    original = state.read(request, 624)
    state.regions.append(Region('cpu0_scenario', 0x8050, bytes(4)))
    pool = bytearray(b'\xa5' * (2 * STRIDE))
    pool[8404] = 2 if cached else 0
    pool[STRIDE + 8404] = 1  # Occupied second slot must be preserved.
    struct.pack_into('<I', pool, 8396, 7)
    state.ram('context_pool_scenario', POOL, pool)
    before = state.steps
    models = []
    hooks = {0x604BC2FB, 0x604BC31D, TASK_QUERY, 0x60481024, STANDARD_PREPARE}
    for _ in range(12):
        pc = until(state, hooks)
        if pc == STANDARD_PREPARE:
            break
        if pc == 0x60481024:
            models.append(dict(entry=hex(pc), result='0x8000', reason='Explicit identifier scenario; incomplete GNU BSCH semantics'))
            state.skip_service('Synthetic identifier allocation; native allocator not qualified', 0x8000)
        elif pc in LOCKS:
            require(state.regs['d0'] == LOCKS[pc], 'Unexpected lock identity')
            models.append(hex(pc))
            state.skip_service('Single-thread allocator lock/unlock model')
        else:
            require(pc == TASK_QUERY, 'Unexpected context service')
            state.write(state.regs['a0'], struct.pack('<H', 7))
            models.append(hex(pc))
            state.skip_service('Synthetic current task ID 7')
    require(pc == STANDARD_PREPARE, 'Did not reach the native standard preparation path')
    data = state.read(context, 192)
    words = struct.unpack('<48I', data)
    require(words[0] == 0x8000 and words[1] == request, 'Native ID/request binding differs')
    require(words[2:5] == (POOL, POOL + 524, POOL + 5736), 'Native pool/config binding differs')
    require(words[5] == request + 20 and words[7] == request + 276,
            'Native source/destination descriptor links differ')
    require(data[189] == 0, 'Unexpected engine bank')
    require(state.read(POOL + 8404, 1) == b'\x01', 'Chosen pool slot not marked owned')
    require(struct.unpack('<I', state.read(POOL + 8400, 4))[0] == 0x8000,
            'Pool owner identifier differs')
    require(state.read(POOL + STRIDE, STRIDE) == pool[STRIDE:], 'Occupied slot was modified')
    require(state.read(request, 624) == original, 'Binding changed image request data')
    operation = struct.unpack_from('<I', original, 4)[0]
    require(struct.unpack('<I', state.read(operation + 12, 4))[0] == 0x8000,
            'Actual native service-1 callback did not save the ID')
    require(state.regs['d2'] == context or state.regs['d3'] == context,
            'Preparation did not retain the processing context')
    report['context_binding'] = dict(cached_slot_scenario=cached,
        native_instructions=state.steps-before, modeled_identifier='0x8000',
        native_pool=hex(POOL), occupied_second_slot_unchanged=True,
        request_unchanged=True, callback_executed_natively=True,
        context_words=[hex(v) for v in words], modeled_services=models,
        kind3_handler='0x6046ed33', selected_standard_prepare=hex(pc),
        interpretation='Destination 0x03a2 does not take the special 0x0702/0x0703 route.',
        pixel_processing_executed=False)
    return report


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(struct.unpack_from('<I', image, 0x6060261C-BASE)[0] == POOL and
            image[0x60602628-BASE] == 2, 'Native CPU0 pool layout differs')
    require(struct.unpack_from('<I', image, 0x605D10FC-BASE+12)[0] == 0x6046ED33,
            'Kind3 handler table differs')
    regions, _ = directory_state(image, blocks)
    helpers, _ = load_helpers(image)
    rows = []
    for cached in (False, True):
        for fmt in (2, 3, 4):
            rows.append(builder_prefix(image, blocks, regions, helpers, fmt,
                observer=lambda state, report: bind(state, report, cached)))
    bit_search = []
    for value in (0, 0xFFFFFFFF, 0x7FFFFFFF, 0xFFFFFFFE):
        result = call(image, 0x604BE468, 0, 0, {'d0': value}, [])
        bit_search.append(dict(input_bitmap=hex(value), observed_result=result['registers']['d0']))
    return dict(passed=True, main_sha256=sha(image), stock_sha256=sha(stock), cases=rows,
        bit_search_diagnostic=dict(native_helper='0x604be468', opcode='f6 71',
            cases=bit_search, native_identifier_allocation_qualified=False,
            reason='GNU D0 BSCH changes C but does not write the destination register. Upstream PEN-F uses a scoped correction; its referenced processor manual is absent locally. This probe does not change the engine or claim a verified correction.'),
        limits=['CPU0, identifier 0x8000, task ID and free/cached pool slots are explicit scenarios, not boot evidence.',
                'Inherited storage/allocation/guard/token models remain; no pixel operation is faked.',
                'Stops at standard preparation entry; no completed ISP configuration, image output or independent grain controls.'],
        camera_accessed=False, firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/grain_dispatch.py',ROOT/'e120_lab/grain_source.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'tools/penf_processing_dispatch_probe.py',
             ROOT/'toolchains/mn103-gnu-src/sim/mn10300/mn10300.igen',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(),'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),pixels_executed=False)))


if __name__ == '__main__':
    main()
