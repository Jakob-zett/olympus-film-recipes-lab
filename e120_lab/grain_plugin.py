"""Emulator cross-check of the fenykl "Grain" option: colour grain on Grainy Film by data words only.

SPDX-License-Identifier: MIT
Assembles the plugin's own stub source (fenykl sdk/projects/main/main_grain_stub.S) at an
emulator-only address and applies exactly the plugin's data changes to the exact E120 1.4 main in
host memory: three jump-table words, two new rows in the descriptor key table and the contents of
the two Grainy Film final tone tables. No code byte of the main changes. No camera, no firmware
file, no pixel processing of a whole capture.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
from itertools import product

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (BASE, MAIN_SHA, ENGINE, CALLER, SP, SAVED, Region, REQUEST, OUTPUT,
                                   CONTEXT, REQUEST_SIZE, DESCRIPTOR_SELECTOR, call, differences)
from e120_lab import pipeline_probe as p, grain_variants as g
from e120_lab import grain_color as gc
from e120_lab.preset_bind import AS, LD, OBJCOPY, NM
from e120_lab.initialization_probe import startup_data, DATA_RAM
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
from e120_lab.control_surface import ICM_BUILDER, ICM_OFFSET, ICM_SELECTOR, art_request
from e120_lab.grain_constant import SCENARIOS

STUB = 0x1B000000            # emulator-only code address for the plugin stub
DATA = 0x1B100000            # emulator-only plugin data: gain, two count bases, mode1, coef, counts
CPUID = 0x8000               # per-core register page; 0x8050 = core id (0 = CPU0)
KEYS = (0x01010068, 0x01020068)
CHROMA_WORDS = (0x60602554, 0x6060255C)
CHROMA_STOCK, CHROMA_NULL = 0x604BA53D, 0x604BA604
MIXER_WORD, MIXER_STOCK, MIXER_HELPER = 0x605F9D28, 0x604ACC95, 0x604AC945
KEY_TABLE, KEY_TABLE_END = 0x60601EC4, 0x606020C4
KEY_ROWS = ((0x60602014, 0x01010068), (0x6060204C, 0x01020068))
MUTED_KEY, MUTED_CODE = 3, 0x604B915A
KEY_EMPTY = 0x604B9186     # target word of an empty row (never read: the probe stops at key 0)
TONES = (0x605E1F4E, 0x605E2F4E)
NEUTRAL = 0x605D8144          # the curve the earlier Grainy stages get (linear 0..1023)
MUTED_TONE = 0x605DF74E       # Muted Y tone curve at contrast 0: what the plugin copies (stock here)
TONE_FNV = {0x605E1F4E: 0x7817E221, 0x605E2F4E: 0xE7C7F123}   # main_grain.c GRAIN_FNV_I/II
STOCK_LEVEL = (0x002A0000, 1024, 1024)     # mixer words +108, +112, +152 as the stock builder writes them
# main_grain.c grain_levels: Weak, Strong and the one-word camera test levels T1..T6
LEVELS = ((0x002A0000, 256, 1024), (0x002A0000, 512, 1024), (0x002A0000, 0, 1024),
          (0x002A0000, 2048, 1024), (0x002A0000, 1024, 512), (0x002A0000, 1024, 0),
          (0x002A0000, 1024, 2048), (0, 256, 1024), STOCK_LEVEL)


def assemble(stub, directory):
    """Assembles the plugin stub with the lab binutils; returns the code and its symbols."""
    require(not directory.exists(), 'Choose a new build directory')
    directory.mkdir(parents=True)
    (directory / 'abs.s').write_text('\t.global _main_grain_fw_mixer_init\n'
                                     f'\t.set _main_grain_fw_mixer_init, {MIXER_HELPER:#x}\n')
    defs = dict(_main_grain_gain=DATA, _main_grain_chroma_base=DATA + 4, _main_grain_mixer_base=DATA + 8,
                _main_grain_mode1=DATA + 12, _main_grain_coef=DATA + 16)
    for command in ([str(AS), '-o', 'stub.o', str(stub)], [str(AS), '-o', 'abs.o', 'abs.s'],
                    [str(LD), f'-Ttext={STUB:#x}', '-e', '_main_grain_mixer_stub',
                     *[f'--defsym={k}={v:#x}' for k, v in defs.items()], '-o', 'stub.elf', 'stub.o', 'abs.o'],
                    [str(OBJCOPY), '-O', 'binary', 'stub.elf', 'stub.bin']):
        subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True)
    names = subprocess.check_output([str(NM), '-n', 'stub.elf'], cwd=directory, text=True)
    symbols = {r.split()[2]: int(r.split()[0], 16) for r in names.splitlines() if len(r.split()) == 3}
    code = (directory / 'stub.bin').read_bytes()
    for name in ('_main_grain_chroma_stub', '_main_grain_mixer_stub'):
        require(STUB <= symbols[name] < STUB + len(code), f'{name} outside the stub')
    return code, symbols


def data_region(level):
    mode1, gain, coef = level
    data = bytearray(0x80)
    struct.pack_into('<5I', data, 0, gain, DATA + 0x40, DATA + 0x60, mode1, coef)
    return Region('plugin_data', DATA, bytes(data), 'rw', True)


def extra_regions(code, level):
    return [Region('plugin_stub', STUB, code, 'rx'), data_region(level),
            Region('per_core_registers', CPUID, bytes(0x100), 'r')]


def counts(data):
    return list(struct.unpack_from('<4I', data, 0x40)), list(struct.unpack_from('<4I', data, 0x60))


def word(image, address):
    return struct.unpack_from('<I', image, address - BASE)[0]


def candidate(image, symbols):
    """The plugin's changes with the option on, applied to a host copy of the exact main."""
    require(sha(image) == MAIN_SHA, 'Requires exact original E120 1.4')
    for address in CHROMA_WORDS:
        require(word(image, address) == CHROMA_STOCK, 'Chroma selector entry differs')
    require(image[CHROMA_NULL - BASE:CHROMA_NULL - BASE + 5] == bytes.fromhex('9000dee010'),
            'Null-selector return differs')
    require(word(image, MIXER_WORD) == MIXER_STOCK and word(image, MIXER_WORD - 4) == 1, 'Mixer row differs')
    for row, key in KEY_ROWS:
        require(struct.unpack_from('<2I', image, row - BASE) == (0, KEY_EMPTY), 'Descriptor key row not empty')
    require(word(image, 0x60601FA4) == MUTED_KEY and word(image, 0x60601FA8) == MUTED_CODE,
            'Muted descriptor row differs')
    neutral = struct.unpack_from('<256H', image, NEUTRAL - BASE)
    require(all(abs(v - i * 1023 / 255) <= 1 for i, v in enumerate(neutral)), 'Neutral tone table differs')
    muted = image[MUTED_TONE - BASE:MUTED_TONE - BASE + 512]
    values = struct.unpack('<256H', muted)
    require(values[0] == 0 and values[-1] == 1023 and all(a <= b for a, b in zip(values, values[1:])),
            'Muted tone curve differs')
    for table, value in TONE_FNV.items():
        require(fnv(image[table - BASE:table - BASE + 512]) == value, 'Grainy Film tone table checksum differs')
    out = bytearray(image)
    for address in CHROMA_WORDS:
        struct.pack_into('<I', out, address - BASE, symbols['_main_grain_chroma_stub'])
    struct.pack_into('<I', out, MIXER_WORD - BASE, symbols['_main_grain_mixer_stub'])
    out = bytearray(with_key_rows(bytes(out)))
    for table in TONES:
        out[table - BASE:table - BASE + 512] = muted
    return bytes(out)


def fnv(data):
    h = 0x811C9DC5
    for byte in data:
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h


def with_key_rows(image):
    """Only the two new descriptor key rows (Grainy Film I/II -> Muted's descriptor code)."""
    out = bytearray(image)
    for row, key in KEY_ROWS:
        require(struct.unpack_from('<2I', out, row - BASE) == (0, KEY_EMPTY), 'Descriptor key row not empty')
        struct.pack_into('<2I', out, row - BASE, key, MUTED_CODE)
    return bytes(out)


def allowed_offsets():
    allowed = set()
    for address in (*CHROMA_WORDS, MIXER_WORD):
        allowed.update(range(address - BASE, address - BASE + 4))
    for row, _ in KEY_ROWS:
        allowed.update(range(row - BASE, row - BASE + 8))
    for table in TONES:
        allowed.update(range(table - BASE, table - BASE + 512))
    return allowed


def static_checks(image, changed):
    """The changed data is referenced only where the plugin expects it."""
    def refs(value):
        found, pattern, i = [], struct.pack('<I', value), image.find(struct.pack('<I', value))
        while i >= 0:
            found.append(BASE + i)
            i = image.find(pattern, i + 1)
        return found
    tones = {hex(t): [hex(r) for r in refs(t)] for t in TONES}
    require(tones == {'0x605e1f4e': ['0x604b9d7b'], '0x605e2f4e': ['0x604b9d8f']},
            'Grainy Film final tone tables have other references')
    rows = {}
    for row, key in KEY_ROWS:
        # with both rows in place, the probe chain from the key's home slot to its row crosses only
        # occupied rows (Grainy Film II's chain crosses Grainy Film I's new row)
        slot = KEY_TABLE + 8 * (key & 63)
        chain = []
        while slot != row:
            require(word(changed, slot) not in (0, key), 'Probe chain reaches an empty row or the key early')
            chain.append(hex(slot))
            slot = slot + 8 if slot + 8 < KEY_TABLE_END else KEY_TABLE
        rows[hex(row)] = dict(key=hex(key), home=hex(KEY_TABLE + 8 * (key & 63)), crosses=chain)
    return dict(tone_table_references=tones, key_rows=rows)


def mixer(image, code, level, key, stage, kind):
    request = bytearray(art_request(key, stage, kind))
    context = bytearray(192)
    struct.pack_into('<3I', context, 4, REQUEST, OUTPUT, OUTPUT + 0x20C)
    struct.pack_into('<I', context, 48, key)
    struct.pack_into('<I', context, 56, 0xFFFFFFFF)
    regions = [Region('request', REQUEST, bytes(request)), Region('context', CONTEXT, bytes(context), 'rw', True),
               Region('configuration', OUTPUT, bytes(8192), 'rw', True), *extra_regions(code, level)]
    selected = call(image, ICM_SELECTOR, 0x20, 8, {'a0': CONTEXT}, regions)['registers']['d0']
    result = call(image, ICM_BUILDER, 0xF0, 20, {'a0': CONTEXT}, regions)
    mem = {r['name']: bytes.fromhex(r['hex']) for r in result['memory']}
    return selected, mem['configuration'], mem['context'], result['registers'], mem.get('plugin_data')


def expected_mixer(stock, level):
    mode1, gain, coef = level
    out = bytearray(stock)
    struct.pack_into('<II', out, ICM_OFFSET + 68, 0x04000400, 1024)
    struct.pack_into('<II', out, ICM_OFFSET + 108, mode1, gain)
    struct.pack_into('<I', out, ICM_OFFSET + 152, coef)
    return bytes(out)


def sequence(image, runtime, request, job, key, fill, regions=()):
    """grain_color.sequence with the plugin's stub and data mapped: mixer builder, then the
    configuration dispatcher, in one native state."""
    state = E120State(image, ICM_BUILDER, 0xF0, 20, {'a0': CONTEXT}, [
        Region('runtime', DATA_RAM, runtime), Region('request', REQUEST, request),
        Region('job', p.JOB, job, 'rw', True), Region('context', CONTEXT, g.context(request, key), 'rw', True),
        Region('config', OUTPUT, bytes([fill]) * 8192, 'rw', True), *regions])
    result = state.run({CALLER + 7}, limit=30000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER + 7 and state.regs['sp'] == SP and
            all(state.regs[k] == v for k, v in SAVED.items()), 'Mixer did not restore ABI')
    mixer_regs = dict(state.regs)
    invoke(state, p.CONFIGURE, 0x20, 8, {'a0': CONTEXT})
    data = state.read(DATA, 0x80) if any(r.name == 'plugin_data' for r in regions) else None
    return state.read(OUTPUT, 8192), state.read(CONTEXT, 192), state.read(p.JOB, len(job)), mixer_regs, data


def descriptor(image, key, space):
    request = bytearray(REQUEST_SIZE)
    request[8], request[9] = key >> 24, (key >> 16) & 255
    struct.pack_into('<H', request, 10, key & 0xFFFF)
    request[1063] = space
    result = call(image, DESCRIPTOR_SELECTOR, 0xB0, 12, {'a0': REQUEST}, [Region('request', REQUEST, bytes(request))])
    return result['registers']


def run(stock, stub, build):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    code, symbols = assemble(stub, build)
    changed = candidate(image, symbols)
    delta = differences(image, changed)
    require(set(delta) <= allowed_offsets(), 'Candidate changed bytes outside the plugin data words')
    static = static_checks(image, changed)
    lab_code_patch, lab_hook = gc.candidate(image)
    lab_rows = with_key_rows(lab_code_patch)

    # 1. Mixer builder alone: every reviewed scenario and every level.
    direct = []
    for (name, key, stage, kind, expected), level in product(SCENARIOS, LEVELS):
        s_sel, s_cfg, s_ctx, s_regs, _ = mixer(image, code, level, key, stage, kind)
        c_sel, c_cfg, c_ctx, c_regs, data = mixer(changed, code, level, key, stage, kind)
        require(s_sel == c_sel == expected, 'Selector result differs')
        require(c_ctx == s_ctx, 'Context changed')
        want = expected_mixer(s_cfg, level) if expected == 1 else s_cfg
        require(c_cfg == want, 'Mixer footprint escaped source-0 Cb/Cr and words +108/+112/+152')
        regs = {k: [hex(s_regs[k]), hex(c_regs[k])] for k in s_regs if s_regs[k] != c_regs[k]}
        require(set(regs) <= ({'mdr'} if expected == 1 else set()), 'Return registers differ beyond MDR')
        chroma_n, mixer_n = counts(data)
        require(mixer_n == ([1, 0, 0, 0] if expected == 1 else [0, 0, 0, 0]) and chroma_n == [0] * 4,
                'Stub call counts differ')
        if expected == 1 and level == STOCK_LEVEL:
            # Same bytes as the lab's verified code-patch prototype (GRAIN-COLOR.md).
            _, _, l_cfg, _, _ = gc.direct_mixer(lab_code_patch, key, stage, kind, hook=lab_hook)
            require(l_cfg == c_cfg, 'Differs from the lab code-patch prototype')
        direct.append(dict(scenario=name, level=[hex(level[0]), level[1], level[2]], selector=expected,
                           changed_offsets=differences(s_cfg, c_cfg), register_differences=regs,
                           mixer_calls=mixer_n))

    # 2. Mixer builder + configuration dispatcher in one state, Grainy Film keys, real job fixtures.
    runtime, _ = startup_data(image)
    helpers, _ = p.load_helpers(image)
    specs = ((0, 0x100, 0x100), (0, 0x200, 0x100), (3, 0x302, 0x100), (3, 0x302, 0x101),
             (3, 0x304, 0x101), (3, 0x3A4, 0xF002), (3, 0x400, 0x101))
    combined = []
    for key, (kind, fmt, stage), space in product(KEYS, specs, (0, 1)):
        q, j = gc.inputs(image, helpers, key, kind, fmt, stage, space)
        a = sequence(image, runtime, q, j, key, 0xA5)
        b = sequence(changed, runtime, q, j, key, 0xA5, extra_regions(code, STOCK_LEVEL))
        # the lab's code-patch prototype with the same two key rows: the same bytes; without them
        # only the colour block differs (Grainy Film now reads the Muted descriptor)
        c = gc.sequence(lab_rows, runtime, q, j, key, 0xA5, lab_hook)
        require(b[0] == c[0] and b[1:3] == c[1:3], 'Combined configuration differs from the lab prototype')
        d = gc.sequence(lab_code_patch, runtime, q, j, key, 0xA5, lab_hook)
        require(b[1:3] == d[1:3], 'Context/job differ from the lab prototype')
        require(b[0][5180:5184] == a[0][5180:5184], 'Tone pointer changed')
        chroma_n, mixer_n = counts(b[4])
        combined.append(dict(key=hex(key), kind=kind, format=hex(fmt), stage=hex(stage), space=space,
                             changed_offsets=differences(a[0], b[0]), equals_lab_prototype_with_key_rows=True,
                             colour_offsets_from_muted_descriptor=differences(d[0], b[0]),
                             tone_pointer=hex(struct.unpack_from('<I', b[0], 5180)[0]),
                             chroma_calls=chroma_n, mixer_calls=mixer_n))
    # Other modes: nothing changes, no stub runs.
    controls = []
    for key, kind, fmt, stage in ((2, 0, 0x100, 0), (5, 0, 0x100, 0), (2, 0, 0x200, 0), (5, 0, 0x200, 0),
                                  (2, 3, 0x302, 0), (5, 3, 0x302, 0xF001), (2, 3, 0x3A4, 0xF002)):
        q, j = gc.inputs(image, helpers, key, kind, fmt, stage, 0)
        a = sequence(image, runtime, q, j, key, 0xA5)
        b = sequence(changed, runtime, q, j, key, 0xA5, extra_regions(code, STOCK_LEVEL))
        require(a[:3] == b[:3], 'Non-grain configuration changed')
        require(counts(b[4]) == ([0] * 4, [0] * 4), 'A stub ran for a non-grain mode')
        controls.append(dict(key=hex(key), kind=kind, format=hex(fmt), stage=hex(stage), unchanged=True))

    # 3. Descriptor key table: Grainy Film I/II now find Muted's code; every other key is unchanged.
    table_keys = sorted({word(image, KEY_TABLE + 8 * i) for i in range(64)} - {0})
    absent = (0x01030068, 0x0101006E, 0x01010028, 0x02000068, 0x01FF0068, 7, 0x200)
    descriptors = []
    changed_rows = with_key_rows(image)
    for key, space in product((*table_keys, *KEYS, *absent), (0, 1)):
        s = descriptor(image, key, space)
        c = descriptor(changed, key, space)
        if key in KEYS:
            m = descriptor(image, MUTED_KEY, space)
            # every return register as for Muted except d1, which holds the looked-up key
            require({k: v for k, v in c.items() if k != 'd1'} == {k: v for k, v in m.items() if k != 'd1'},
                    'Grainy Film does not get the Muted descriptor')
            require(s['a0'] == (0x60600BC0 if space == 0 else 0x60600BF4), 'Grainy Film stock descriptor differs')
        else:
            # same descriptor and registers; an absent key's probe may only stop at a later empty row
            regs = {k for k in s if s[k] != c[k]}
            require(not regs or (key not in table_keys and regs == {'a1'} and
                                 word(image, s['a1']) == 0 and word(changed_rows, c['a1']) == 0),
                    'Another key changed its descriptor')
        descriptors.append(dict(key=hex(key), space=space, stock=hex(s['a0']), candidate=hex(c['a0']),
                                probe_end=[hex(s['a1']), hex(c['a1'])] if s['a1'] != c['a1'] else None))

    # 4. Tone: the final-stage pointer still names the stock table, which now holds the Muted curve;
    # the earlier stages keep the neutral curve.
    require(all(c['tone_pointer'] == ('0x605d8144' if c['stage'] != '0x101' else
                                      ('0x605e1f4e' if c['key'] == '0x1010068' else '0x605e2f4e'))
                for c in combined), 'Tone pointer per stage differs')
    tones = {hex(t): dict(holds_muted_curve=changed[t - BASE:t - BASE + 512] == image[MUTED_TONE - BASE:MUTED_TONE - BASE + 512],
                          stock_sha256=sha(image[t - BASE:t - BASE + 512])) for t in TONES}
    return dict(passed=True, main_sha256=sha(image), stub_source='fenykl sdk/projects/main/main_grain_stub.S', stub_source_sha256=sha(stub.read_bytes()),
                stub_bytes=len(code), stub_sha256=sha(code), stub_symbols={k: hex(v) for k, v in symbols.items()
                                                                          if k.startswith('_main_grain_')},
                changed_main_offsets=len(delta), changed_regions=dict(
                    chroma_words=[hex(a) for a in CHROMA_WORDS], mixer_word=hex(MIXER_WORD),
                    key_rows=[hex(r) for r, _ in KEY_ROWS], tone_tables=[hex(t) for t in TONES]),
                static=static, direct_mixer_cases=direct, combined_cases=combined, unchanged_controls=controls,
                descriptor_cases=descriptors, tone_tables=tones,
                limits=['Stub and data live at emulator-only addresses; on the camera the plugin links the same source.',
                        'Synthetic request/job fixtures and separate ABI calls; no whole capture, no texture pixels, no JPEG.',
                        'The tone overwrite is checked as data only; its photographic effect needs the camera.',
                        'Core id is modeled as 0 (CPU0), as the camera log showed for still captures.'],
                camera_accessed=False, firmware_exported=False,
                source_sha256={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                               (Path(__file__), ROOT / 'e120_lab/grain_color.py', ROOT / 'e120_lab/native_probe.py',
                                ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--stub', type=Path, required=True, help='fenykl sdk/projects/main/main_grain_stub.S')
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes(), args.stub.resolve(), args.build_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as out:
        out.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, direct=len(report['direct_mixer_cases']),
                          combined=len(report['combined_cases']), controls=len(report['unchanged_controls']),
                          descriptors=len(report['descriptor_cases']))))


if __name__ == '__main__':
    main()
