"""Grain size: the texture job's own resizer, reached through one kind-table word (fenykl "Grain size").

SPDX-License-Identifier: MIT
The ART grain texture (1536 x 1536 bytes, flash 0x43160800) is prepared 1:1 by a kind-3 request at
stage 0xF002. When the request's source rectangle is smaller than its destination, the stock
configuration code itself programs a resizer block (0x9E000C98..0x9E000CF0) and scales the texture up.
This probe shows that and runs the fenykl stub (sdk/projects/main/main_grain_size_stub.S), assembled
with the lab binutils at an emulator-only address, from the kind-3 entry of the request-kind table
0x605D10FC. Native chain: builder 0x6049CE75 -> context binding -> kind dispatch -> configuration ->
register writers, stopped before job registration 0x6047A678 (grain_upload.py's boundary).
No camera, no firmware file, no pixel processing; the resizer's interpolation is not emulated.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, ENGINE, Region
from e120_lab.runtime import E120State
from e120_lab.grain_source import builder_prefix, directory_state, until
from e120_lab import grain_context
from e120_lab.grain_prepare import prepare
from e120_lab.grain_upload import CAPTURES, REGISTER_JOB
from e120_lab.pipeline_probe import load_helpers
from e120_lab.initialization_probe import startup_data
from e120_lab.preset_bind import AS, LD, OBJCOPY, NM

KIND_TABLE = 0x605D10FC          # 15 handlers, index = request byte 16; read at 0x6046E9C6
KIND3_WORD, KIND3_STOCK = 0x605D1108, 0x6046ED33
DISPATCH = 0x6046E9C3            # mov (4,a2),a1; mov KIND_TABLE,a0; movbu (16,a1),d0; asl2; ... calls (a1)
DISPATCH_BYTES = bytes.fromhex('f82604fcdcfc105d60f8411054f390f1e8f0f1')
KIND3_HEAD = bytes.fromhex('cfb0f8fefc789a1cf16af006')
BUILDER_STAGE = 0x6049D012       # mov 0xF002,d0: the only stage-0xF002 writer in the main
BUILDER_STAGE_BYTES = bytes.fromhex('fccc02f00000')
STUB, DATA, CPUID = 0x1B000000, 0x1B100000, 0x8000
RESIZER = (0x9E000C98, 0x9E000CF4)
STEP_H, STEP_V = 0x9E000CA0, 0x9E000CA4
LEVELS = {'Off': None, 'x1': 4096, 'x1.5': 2731, 'x2': 2048, 'x3': 1365}  # main_grain_size.c


def assemble(stub, directory):
    require(not directory.exists(), 'Choose a new build directory')
    directory.mkdir(parents=True)
    defs = dict(_main_grain_size_q=DATA, _main_grain_size_base=DATA + 4, _main_grain_size_last=DATA + 8)
    for command in ([str(AS), '-o', 'stub.o', str(stub)],
                    [str(LD), f'-Ttext={STUB:#x}', '-e', '_main_grain_size_stub',
                     *[f'--defsym={k}={v:#x}' for k, v in defs.items()], '-o', 'stub.elf', 'stub.o'],
                    [str(OBJCOPY), '-O', 'binary', 'stub.elf', 'stub.bin']):
        subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True)
    names = subprocess.check_output([str(NM), '-n', 'stub.elf'], cwd=directory, text=True)
    symbols = {r.split()[2]: int(r.split()[0], 16) for r in names.splitlines() if len(r.split()) == 3}
    code = (directory / 'stub.bin').read_bytes()
    require(symbols['_main_grain_size_stub'] == STUB, 'Stub entry not at the start')
    return code


def word(image, address):
    return struct.unpack_from('<I', image, address - BASE)[0]


def candidate(image):
    """The plugin's one data change: the kind-3 table entry points at the stub."""
    require(sha(image) == MAIN_SHA, 'Requires exact original E120 1.4')
    require(word(image, KIND3_WORD) == KIND3_STOCK, 'Kind-3 entry differs')
    require(word(image, KIND_TABLE) == 0x6046EAAA and word(image, KIND_TABLE + 56) == 0x6046EDC8,
            'Kind table differs')
    for address, data in ((DISPATCH, DISPATCH_BYTES), (KIND3_STOCK, KIND3_HEAD),
                          (BUILDER_STAGE, BUILDER_STAGE_BYTES)):
        require(image[address - BASE:address - BASE + len(data)] == data, f'Code at {address:#x} differs')
    out = bytearray(image)
    struct.pack_into('<I', out, KIND3_WORD - BASE, STUB)
    require(sum(a != b for a, b in zip(image, out)) <= 4, 'More than the table word changed')
    return bytes(out)


def plugin_regions(code, q, cpu=True):
    data = bytearray(0x80)
    struct.pack_into('<3I', data, 0, q or 4096, DATA + 0x40, 0)
    regions = [Region('plugin_stub', STUB, code, 'rx'), Region('plugin_data', DATA, bytes(data), 'rw', True)]
    # The chain's context binding maps its own CPU0 scenario at 0x8050 (grain_context.py).
    return regions + ([Region('per_core_registers', CPUID, bytes(0x100), 'r')] if cpu else [])


@contextmanager
def request_may_change():
    """grain_context.bind requires an unchanged request; here the stub changes it on purpose.
    The probe checks the exact changed bytes itself (expected_request)."""
    original = grain_context.require

    def scoped(condition, message):
        if message != 'Binding changed image request data':
            original(condition, message)
    grain_context.require = scoped
    try:
        yield
    finally:
        grain_context.require = original


def capture(state, report):
    for name, address, size in CAPTURES:
        state.regions.append(Region(name, address, b'\xa5' * size, 'w', True))
    state.ram('engine_reference_count_scenario', 0x8FF00198, b'\x01' + bytes(11), aliases=False)
    for _ in range(16):
        result = state.run({0x604BC2C1, 0x604BC34B, 0x604BC37D, 0x604BC31D, REGISTER_JOB}, limit=50000)
        pc = state.regs['pc']
        if result['status'] != 'breakpoint' or pc == REGISTER_JOB:
            break
        state.skip_service('Single-thread resource lock scenario', 1 if pc == 0x604BC2C1 else 0)
    require(result['status'] == 'breakpoint' and pc == REGISTER_JOB,
            f"Register upload failed: {result['status']} {result.get('fault')}")
    words = {}
    for name, address, size in CAPTURES:
        data = state.read(address, size)
        for i in range(0, size, 4):
            if data[i:i + 4] != b'\xa5' * 4:
                words[address + i] = struct.unpack_from('<I', data, i)[0]
    report['registers'] = words
    report['plugin_data'] = state.read(DATA, 0x80) if any(r.name == 'plugin_data' for r in state.regions) else None
    return report


def chain(image, blocks, regions, helpers, runtime, fmt, *, extra=(), edit=None):
    """Builder to job registration. edit(request_bytes) -> {offset: bytes}: a host edit at the
    first pixel-job call (the reference for what the stub should do)."""
    def observe(state, report):
        request = state.regs['a0']
        report['request_before'] = state.read(request, 624)
        for offset, data in (edit(report['request_before']) if edit else {}).items():
            state.write(request + offset, data)
        report['request_address'] = request
        return grain_context.bind(state, report, False, native_ids=True, pool_fill=0,
            observer=lambda s, r: prepare(s, r, runtime, observer=lambda s2, r2: after(s2, r2)))

    def after(state, report):
        report['request_after'] = state.read(report['request_address'], 624)
        return capture(state, report)
    with request_may_change():
        return builder_prefix(image, blocks, [*regions, *extra], helpers, fmt, observer=observe)


def expected_request(before, q):
    """The stub's change: source +12/+14/+16/+18 = destination * q / 4096, +24/+26 their halves."""
    out = bytearray(before)
    w, h = struct.unpack_from('<2H', before, 288)
    if q is None or q >= 4096:
        return bytes(out)
    sw, sh = w * q >> 12, h * q >> 12
    struct.pack_into('<4H', out, 32, sw, sh, sw, sh)
    struct.pack_into('<2H', out, 44, sw >> 1, sh >> 1)
    return bytes(out)


def resizer(words):
    return {hex(a): hex(v) for a, v in sorted(words.items()) if RESIZER[0] <= a < RESIZER[1]}


def chain_cases(stock_image, image, blocks, regions, helpers, runtime, code):
    rows = []
    for fmt in (2, 3, 4):
        stock = chain(stock_image, blocks, regions, helpers, runtime, fmt)
        require(not resizer(stock['registers']), 'Stock texture job already uses the resizer')
        for name, q in LEVELS.items():
            if q is None:
                continue
            run = chain(image, blocks, regions, helpers, runtime, fmt, extra=plugin_regions(code, q, cpu=False))
            before, after = run['request_before'], run['request_after']
            require(before == stock['request_before'], 'Builder request differs with the stub installed')
            want = expected_request(before, q)
            # Bytes 0..7 are the owner link the operation wrapper writes natively (stock too).
            require(after[8:] == want[8:], 'Stub changed other request bytes than the source rectangle')
            reference = chain(stock_image, blocks, regions, helpers, runtime, fmt,
                              edit=lambda b, q=q: {32: expected_request(b, q)[32:48]})
            require(run['registers'] == reference['registers'],
                    'Stub result differs from the same request edit made by the host')
            count = list(struct.unpack_from('<4I', run['plugin_data'], 0x40))
            last = struct.unpack_from('<I', run['plugin_data'], 8)[0]
            changed = sorted(a for a in set(stock['registers']) | set(run['registers'])
                             if stock['registers'].get(a) != run['registers'].get(a))
            regs = run['registers']
            dw, dh = struct.unpack_from('<2H', before, 288)
            sw, sh = struct.unpack_from('<2H', after, 32)
            if q >= 4096:
                require(regs == stock['registers'] and count == [0] * 4, 'x1 must be stock')
            else:
                require(count == [1, 0, 0, 0] and last == dw | dh << 16, 'Stub count/last differ')
                require(regs[STEP_H] == 4096 * (sw - 1) // (dw - 1) and
                        regs[STEP_V] == 4096 * (sh - 1) // (dh - 1), 'Resizer step formula differs')
                require(regs[0x9E009CE0] == stock['registers'][0x9E009CE0], 'Destination size changed')
                require(regs[0x9E009CB0] == stock['registers'][0x9E009CB0], 'Destination pointer changed')
            rows.append(dict(format=fmt, level=name, q=q, destination=[dw, dh], source=[sw, sh],
                             scale=round(dw / sw, 3), stub_counts=count,
                             resizer_on=bool(resizer(regs)),
                             step_h=hex(regs.get(STEP_H, 0)), step_v=hex(regs.get(STEP_V, 0)),
                             input_size=hex(regs[0x9E009C94]), output_size=hex(regs[0x9E009CE0]),
                             changed_register_words=[hex(a) for a in changed],
                             equals_host_edit=True, request_bytes_changed=[i for i in range(8, 624) if before[i] != after[i]]))
    return rows


def field_cases(stock_image, blocks, regions, helpers, runtime):
    """Which source fields switch the resizer on (host edits, format 3)."""
    rows = []
    for name, fields in (('width/height +12/+14 only', {32: (768, 368)}),
                         ('resize input +16/+18 only', {36: (768, 368)}),
                         ('both', {32: (768, 368), 36: (768, 368)}),
                         ('destination doubled (downscale)', {286: (1472,), 288: (3072, 1472)})):
        edit = {k: struct.pack(f'<{len(v)}H', *v) for k, v in fields.items()}
        run = chain(stock_image, blocks, regions, helpers, runtime, 3, edit=lambda b, e=edit: e)
        regs = run['registers']
        rows.append(dict(edit=name, resizer_on=bool(resizer(regs)), step_h=hex(regs.get(STEP_H, 0)),
                         step_v=hex(regs.get(STEP_V, 0)), input_size=hex(regs[0x9E009C94]),
                         output_size=hex(regs[0x9E009CE0])))
    return rows


def direct_cases(image, code):
    """The stub alone on synthetic requests: registers at 0x6046ED33 as at its entry."""
    CTX, REQ = 0x19000000, 0x19001000
    rows = []
    good = bytearray(624)
    struct.pack_into('<H', good, 12, 0xF002)
    good[16] = 3
    struct.pack_into('<H', good, 28, 0x0304)
    struct.pack_into('<9H', good, 30, 1536, 1536, 736, 1536, 736, 0, 0, 768, 368)
    struct.pack_into('<H', good, 284, 0x03A2)
    struct.pack_into('<3H', good, 286, 736, 1536, 736)

    def variant(**edits):
        data = bytearray(good)
        for offset, value in edits.items():
            struct.pack_into('<H', data, int(offset[1:]), value)
        return bytes(data)
    cases = [('grain texture job, x2', good, 2048, True), ('x1.5', good, 2731, True), ('x3', good, 1365, True),
             ('q 4096', good, 4096, False), ('q 1000 refused', good, 1000, False),
             ('stage 0x0100', variant(o12=0x0100), 2048, False),
             ('source format 0x0300', variant(o28=0x0300), 2048, False),
             ('destination format 0x03A4', variant(o284=0x03A4), 2048, False),
             ('already scaled width', variant(o36=768), 2048, False),
             ('already scaled height', variant(o38=368), 2048, False)]
    for name, request, q, acts in cases:
        context = struct.pack('<2I', 0, REQ)
        local = struct.pack('<2I', CTX, 0)
        state = E120State(image, STUB, 0, 0, {'a0': CTX + 0x100, 'd0': 0x0C, 'd1': 0x77, 'a1': STUB},
                          [*plugin_regions(code, q), Region('context', CTX, context + bytes(0xF8) + local, 'rw', True),
                           Region('request', REQ, request, 'rw', True)])
        require(until(state, {STUB}) == STUB, 'Did not enter the stub')
        entry = dict(state.regs)
        require(until(state, {KIND3_STOCK}) == KIND3_STOCK, 'Stub did not reach the stock entry')
        for reg in ('a0', 'd2', 'd3', 'a2', 'a3', 'sp', 'mdr'):
            if reg in entry:
                require(state.regs[reg] == entry[reg], f'Stub changed {reg}')
        after = state.read(REQ, 624)
        count = struct.unpack('<4I', state.read(DATA + 0x40, 16))
        require((after != request) == acts and (count[0] == 1) == acts, f'Stub filter wrong: {name}')
        if acts:
            require(after == expected_request(request, q), 'Stub wrote other bytes')
        rows.append(dict(case=name, q=q, changed=acts, source=list(struct.unpack_from('<4H', after, 32)),
                         halves=list(struct.unpack_from('<2H', after, 44)), instructions=state.steps,
                         preserved=[r for r in ('a0', 'd2', 'd3', 'a2', 'a3', 'sp', 'mdr') if r in entry]))
    return rows


def run(stock, stub, build):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    code = assemble(stub, build)
    patched = candidate(image)
    regions, _ = directory_state(image, blocks)
    helpers, _ = load_helpers(image)
    runtime, _ = startup_data(image)
    return dict(passed=True, main_sha256=sha(image), stock_sha256=sha(stock),
                stub_source=str(stub), stub_sha256=sha(stub.read_bytes()), stub_code_sha256=sha(code),
                data_change=dict(word=hex(KIND3_WORD), stock=hex(KIND3_STOCK), plugin='stub'),
                field_cases=field_cases(image, blocks, regions, helpers, runtime),
                chain_cases=chain_cases(image, patched, blocks, regions, helpers, runtime, code),
                direct_cases=direct_cases(patched, code),
                limits=['Inherited storage/allocation/CPU/task/lock/BSCH models of grain_upload.py remain.',
                        'Stops before job registration: no engine start, no resizer pixels, no visual result.',
                        'The resizer interpolation (nearest, bilinear, ...) and hardware limits are unknown.',
                        'Formats 2/3/4 only; the still capture\'s format code is not replayed.',
                        'Cache lifetime: a texture prepared before the option changed may be reused.'],
                camera_accessed=False, firmware_exported=False,
                source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                               (Path(__file__), ROOT / 'e120_lab/grain_upload.py', ROOT / 'e120_lab/grain_context.py',
                                ROOT / 'e120_lab/grain_source.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--stub', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes(), args.stub, args.build_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, field_cases=len(report['field_cases']),
                          chain_cases=len(report['chain_cases']), direct_cases=len(report['direct_cases']))))


if __name__ == '__main__':
    main()
