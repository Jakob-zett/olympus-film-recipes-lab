"""E120 per-channel RGB gamma curves: firmware evidence and emulator cross-check of fenykl "Tint".

SPDX-License-Identifier: MIT
Static: the RGB-curve selector 0x604B8098, its ART key table 0x60601C44 (decoded with the firmware's
own ART labels), the curve groups and which modes get three different curves. Native: the selector
and the complete colour configuration (mixer builder + dispatcher, as grain_plugin.py) on the exact
1.4 main, stock and with the plugin's two key rows pointing at the plugin's own stub source
(fenykl sdk/projects/main/main_tint_stub.S, assembled here at an emulator-only address) and curve
groups built with the plugin's integer arithmetic. No camera, no firmware file, no pixels.
"""
import argparse
import json
from itertools import product
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (BASE, MAIN_SHA, ENGINE, CALLER, SP, SAVED, Region, REQUEST, OUTPUT,
                                   CONTEXT, call, differences)
from e120_lab import pipeline_probe as p, grain_variants as g, grain_color as gc
from e120_lab.preset_bind import AS, LD, OBJCOPY, NM
from e120_lab.initialization_probe import startup_data, DATA_RAM
from e120_lab.runtime import E120State
from e120_lab.control_surface import ICM_BUILDER, art_request

SELECTOR, SELECTOR_END, DEFAULT = 0x604B8098, 0x604B8373, 0x604B8320
BUILDER_CALL, BUILDER_RETURN = 0x604B85C9, 0x604B85CE
PICK, SPACE, TONE2 = 0x604B8049, 0x604BDD42, 0x604BDD81
TABLE, ROWS = 0x60601C44, 16
KEY_BIAS = 0x01010065
GROUPS_DEFAULT = (0x60600920, 0x60600940)
GROUP_FIRST, GROUP_LAST = 0x60600920, 0x60600BA0
ART_LABELS, ART_LABEL_JUMPS = 0x60517CBD, 0x6062250C    # diagnostic switch on ART number 100..122
PLUGIN_ROWS = ((0x60601C8C, 0x01010068), (0x60601C94, 0x01020068))
BASES = (0x605D8344, 0x605D8544, 0x605DD744, 0x605D8744, 0x605D8944, 0x605DD944)
GROUP_STOCK = ((0, 1, 0, 2, 0, 1, 0, 2), (3, 4, 3, 5, 3, 4, 3, 5))
STUB, DATA = 0x1B000000, 0x1B100000      # emulator-only addresses for the stub and plugin data
CFG_RGB = 0x20C + 4644                    # three curve pointers in the colour block
CFG_LUTS = (0x20C + 1060, 0x20C + 2084)   # the two packed RGB LUTs (256 words each)
# main_tint.c's Test curve (R, G, B deltas at the knots k * 1023 / 8)
TEST = ((0, -60, -70, -40, 0, 40, 70, 60, 0), (0,) * 9, (0, 60, 70, 40, 0, -40, -70, -60, 0))


def word(image, address):
    return struct.unpack_from('<I', image, address - BASE)[0]


def curve(image, address):
    return struct.unpack_from('<256H', image, address - BASE)


def fnv(data, h=0x811C9DC5):
    for byte in data:
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h


def art_name(image, number):
    """The firmware's own diagnostic label for an ART number (jump table + string)."""
    if not 100 <= number <= 122:
        return None
    target = word(image, ART_LABEL_JUMPS + 4 * (number - 100))
    at = target - BASE
    require(image[at:at + 2] == b'\xfc\xdc', 'Unexpected ART label case')
    s = struct.unpack_from('<I', image, at + 2)[0] - BASE
    return image[s:image.index(b'\0', s)].decode('latin1').split(':')[-1].strip()


def decode_key(image, key):
    art = (key & 0xFF)
    return dict(key=hex(key), art=art_name(image, art), variant=(key >> 16) & 0xFF)


# --- static ---------------------------------------------------------------------------------

def case_groups(image, target):
    """The group addresses a key-table target loads (mov imm32,a0 before each call to PICK)."""
    groups, at = [], target
    while at < SELECTOR_END and len(groups) < 3:
        if image[at - BASE:at - BASE + 2] == b'\xfc\xdc':
            value = struct.unpack_from('<I', image, at - BASE + 2)[0]
            if GROUP_FIRST <= value <= GROUP_LAST:
                groups.append(value)
            at += 6
        elif image[at - BASE] in (0xCA, 0xCC) or image[at - BASE:at - BASE + 2] in (b'\xdf\xf0',):
            break
        else:
            at += 1
    return groups


def static(image):
    rows = []
    for i in range(ROWS):
        stored, target = struct.unpack_from('<2I', image, TABLE - BASE + 8 * i)
        row = dict(row=i, address=hex(TABLE + 8 * i), stored=hex(stored), target=hex(target))
        if stored:
            key = stored + KEY_BIAS
            groups = case_groups(image, target)
            pointers = [word(image, gr) for gr in groups] * (3 if len(groups) == 1 else 1)
            row.update(decode_key(image, key), home=(stored & 15), groups=[hex(x) for x in groups],
                       curves_sRGB=[hex(x) for x in pointers],
                       three_different_curves=len(set(pointers)) == 3)
        rows.append(row)
    # every empty row's target is the default; a key's probe from its home row crosses only taken rows
    require(all(r['target'] == hex(DEFAULT) for r in rows if r['stored'] == '0x0'), 'Empty-row target differs')
    curves = {}
    for r in rows:
        if r.get('three_different_curves'):
            cs = [curve(image, int(x, 16)) for x in r['curves_sRGB']]
            curves[f"{r['art']} {r['variant']}"] = {
                f'at_{i}': [c[i] for c in cs] for i in (16, 64, 128, 192, 255)}
    defaults = {hex(gr): [hex(word(image, gr + 4 * j)) for j in range(8)] for gr in GROUPS_DEFAULT}
    require([[BASES.index(int(x, 16)) for x in v] for v in defaults.values()] == [list(s) for s in GROUP_STOCK],
            'Default groups differ')
    refs = [hex(BASE + i) for i in range(len(image) - 4) if image[i:i + 4] == struct.pack('<I', TABLE)]
    # 0x604B8145: the selector's table base; 0x604B7B7D: the end bound of the 128-row table 0x60601844
    # in the six-axis builder (cmp 0x60601C44,a0 before wrapping), which never reads this table.
    require(refs == ['0x604b7b7d', '0x604b8145'], 'Key table has other references')
    require(image[0x604B7B64 - BASE:0x604B7B6A - BASE] == b'\xfc\xdd' + struct.pack('<I', 0x60601844) and
            image[0x604B7B7B - BASE:0x604B7B7D - BASE] == b'\xfc\xd8', 'Six-axis bound differs')
    return dict(key_table=rows, three_curve_cases=curves, default_groups=defaults, key_table_references=refs,
                plugin_fnv=dict(table=hex(fnv(image[TABLE - BASE:TABLE - BASE + 128])),
                                code=hex(fnv(image[PICK - BASE:SELECTOR_END - BASE] + image[SPACE - BASE:0x604BDD91 - BASE])),
                                gamma=hex(fnv(b''.join(image[b - BASE:b - BASE + 512] for b in BASES)))))


# --- the plugin's data ----------------------------------------------------------------------

def tint_point(x, d):
    """main_tint.c tint_point, same integer arithmetic (C division truncates toward zero)."""
    pos = x * 8
    k, f = pos // 1023, pos % 1023
    if k >= 8:
        delta = d[8]
    else:
        num = d[k] * (1023 - f) + d[k + 1] * f
        delta = int(num / 1023)
    return max(0, min(1023, x + delta))


def tables(image, knots):
    out = []
    for b in BASES:
        stock = curve(image, b)
        per = []
        for ch in range(3):
            last, c = 0, []
            for v in stock:
                last = max(last, tint_point(v & 1023, knots[ch]))
                c.append(last)
            per.append(c)
        out.append(per)
    return out


def data_region(image, knots):
    """Plugin data at DATA: +0 main_tint_groups, +4 count base, +0x40 counts, +0x100 groups,
    +0x1000 the 6 x 3 curves."""
    curves = tables(image, knots)
    data = bytearray(0x1000 + 6 * 3 * 512)
    addr = lambda u, ch: DATA + 0x1000 + (u * 3 + ch) * 512
    for u, ch in product(range(6), range(3)):
        struct.pack_into('<256H', data, 0x1000 + (u * 3 + ch) * 512, *curves[u][ch])
    for s, ch, j in product(range(2), range(3), range(8)):
        struct.pack_into('<I', data, 0x100 + 96 * s + 32 * ch + 4 * j, addr(GROUP_STOCK[s][j], ch))
    struct.pack_into('<2I', data, 0, DATA + 0x100, DATA + 0x40)
    return bytes(data), curves, addr


def assemble(stub, directory):
    require(not directory.exists(), 'Choose a new build directory')
    directory.mkdir(parents=True)
    (directory / 'abs.s').write_text(''.join(f'\t.global {n}\n\t.set {n}, {v:#x}\n' for n, v in
                                             (('_main_tint_fw_tone2', TONE2), ('_main_tint_fw_space', SPACE),
                                              ('_main_tint_fw_pick', PICK))))
    for command in ([str(AS), '-o', 'stub.o', str(stub)], [str(AS), '-o', 'abs.o', 'abs.s'],
                    [str(LD), f'-Ttext={STUB:#x}', '-e', '_main_tint_rgb_stub',
                     f'--defsym=_main_tint_groups={DATA:#x}', f'--defsym=_main_tint_count_base={DATA + 4:#x}',
                     '-o', 'stub.elf', 'stub.o', 'abs.o'],
                    [str(OBJCOPY), '-O', 'binary', 'stub.elf', 'stub.bin']):
        subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True)
    names = subprocess.check_output([str(NM), '-n', 'stub.elf'], cwd=directory, text=True)
    symbols = {r.split()[2]: int(r.split()[0], 16) for r in names.splitlines() if len(r.split()) == 3}
    require(symbols['_main_tint_rgb_stub'] == STUB, 'Stub entry not at the start')
    return (directory / 'stub.bin').read_bytes()


def candidate(image):
    require(sha(image) == MAIN_SHA, 'Requires exact original E120 1.4')
    out = bytearray(image)
    for row, key in PLUGIN_ROWS:
        require(struct.unpack_from('<2I', out, row - BASE) == (0, DEFAULT), 'Plugin row not empty')
        struct.pack_into('<2I', out, row - BASE, key - KEY_BIAS, STUB)
    return bytes(out)


def regions(code, data, enabled=True):
    d = bytearray(data)
    if not enabled:
        struct.pack_into('<I', d, 0, 0)
    return [Region('plugin_stub', STUB, code, 'rx'), Region('plugin_data', DATA, bytes(d), 'rw', True),
            Region('per_core_registers', 0x8000, bytes(0x100), 'r')]


# --- native ---------------------------------------------------------------------------------

def direct_request(key, space, tone, other, mode=0x200):
    request = bytearray(art_request(key, 0x100))
    struct.pack_into('<H', request, 28, 0x200 if space else 0x100)
    request[48] = 4 if space else 0            # 0x604BDD42 reads +48 >> 2 for format 0x1xx, +48 for 0x2xx
    request[48] |= space
    struct.pack_into('<H', request, 14, mode)
    request[1060], request[1071] = tone, other
    return bytes(request)


def direct(image, extra, request):
    scratch = 0x1B400000
    r = call(image, SELECTOR, 0xF0, 28, {'a0': REQUEST, 'a1': scratch, 'd0': scratch + 4, 'd1': scratch + 8},
             [Region('request', REQUEST, request), Region('outputs', scratch, b'\xa5' * 12, 'rw', True), *extra])
    mem = {m['name']: bytes.fromhex(m['hex']) for m in r['memory']}
    return list(struct.unpack('<3I', mem['outputs'])), r['registers'], mem.get('plugin_data')


def configuration(image, runtime, q, j, key, extra=()):
    rs = [Region('runtime', DATA_RAM, runtime), Region('request', REQUEST, q), Region('job', p.JOB, j, 'rw', True),
          Region('context', CONTEXT, g.context(q, key), 'rw', True),
          Region('config', OUTPUT, b'\xa5' * 8192, 'rw', True), *extra]
    s = E120State(image, ICM_BUILDER, 0xF0, 20, {'a0': CONTEXT}, rs)
    r = s.run({CALLER + 7}, limit=30000)
    require(r['status'] == 'breakpoint' and s.regs['pc'] == CALLER + 7, 'Mixer builder did not return')
    s.write(CALLER, b'\xdd' + struct.pack('<i', p.CONFIGURE - CALLER) + bytes((0x20, 8)))
    s.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0, a0=CONTEXT)
    calls = 0
    while True:
        r = s.run({CALLER + 7, BUILDER_CALL}, limit=200000)
        require(r['status'] == 'breakpoint', f"Configuration stopped: {r['status']}")
        if s.regs['pc'] == CALLER + 7:
            break
        calls += 1
        s.run(set(), limit=1)
    require(s.regs['sp'] == SP and all(s.regs[k] == v for k, v in SAVED.items()), 'Configuration ABI')
    counts = list(struct.unpack('<4I', s.read(DATA + 0x40, 16))) if extra else None
    return s.read(OUTPUT, 8192), calls, counts


def unpack(config, at):
    words = struct.unpack_from('<256I', config, at)
    return [[(w >> (10 * ch)) & 1023 for w in words] for ch in range(3)]


def run(stock, stub, build, extra_knots=None):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Requires exact original E120 1.4')
    st = static(image)
    code = assemble(stub, build)
    changed = candidate(image)
    delta = differences(image, changed)
    allowed = {o for row, _ in PLUGIN_ROWS for o in range(row - BASE, row - BASE + 8)}
    require(set(delta) <= allowed, 'Candidate changed more than the two key rows')
    curves_sets = {'test': TEST, **({'look': extra_knots} if extra_knots else {})}

    # 1. The selector alone: every table key, Grainy Film, absent ART keys, picture modes.
    table_keys = [int(r['key'], 16) for r in st['key_table'] if 'key' in r]
    grainy = [k for _, k in PLUGIN_ROWS]
    absent = [0x0101006C, 0x0101006D, 0x01010077, 0x01010078, 0x0101007A, 0x01020066]
    pictures = [2, 3, 5]
    data, cv, addr = data_region(image, TEST)
    direct_cases = []
    for key, space, tone, other, mode in product(table_keys + grainy + absent + pictures, (0, 1), (0, 2), (0, 2),
                                                 (0x200, 0x231)):
        q = direct_request(key, space, tone, other, mode)
        s_out, s_regs, _ = direct(image, [], q)
        c_out, c_regs, c_data = direct(changed, regions(code, data), q)
        n = list(struct.unpack_from('<4I', c_data, 0x40))
        if key in grainy and other != 2:
            # as the stock default, but per channel from the plugin's groups
            sel = 1 if tone == 2 else 0
            want = []
            for ch in range(3):
                # the stock default's pointer and its index in the stock group give the plugin entry
                stock_ptr = s_out[ch]
                group = GROUPS_DEFAULT[sel]
                idx = [word(image, group + 4 * j) for j in range(8)].index(stock_ptr)
                want.append(addr(GROUP_STOCK[sel][idx], ch))
            require(len(set(s_out)) == 1, 'Stock Grainy Film has three curves')
            require(c_out == want and c_regs['d0'] == 1, f'Stub outputs differ for {key:#x}')
            require(n == [1, 0, 0, 0], 'Stub count differs')
            outcome = 'plugin curves'
        else:
            require(c_out == s_out and c_regs['d0'] == s_regs['d0'], f'Key {key:#x} changed')
            require(n == ([1, 0, 0, 0] if key in grainy else [0] * 4), 'Stub ran for another key')
            outcome = 'stock (stub fell through)' if key in grainy else 'stock'
        direct_cases.append(dict(key=hex(key), space=space, tone_byte=tone, byte1071=other, mode=hex(mode),
                                 stock=[hex(x) for x in s_out], candidate=[hex(x) for x in c_out],
                                 returned=[s_regs['d0'], c_regs['d0']], outcome=outcome))
    # With main_tint_groups = 0 the stub falls through to the stock default.
    for key in grainy:
        q = direct_request(key, 0, 0, 0)
        s_out, s_regs, _ = direct(image, [], q)
        c_out, c_regs, _ = direct(changed, regions(code, data, enabled=False), q)
        require(c_out == s_out and c_regs['d0'] == s_regs['d0'], 'Disabled stub differs from stock')

    # 2. The complete colour configuration: the packed RGB LUT holds the plugin's three curves.
    runtime, _ = startup_data(image)
    helpers, _ = p.load_helpers(image)
    specs = ((0, 0x100, 0x100), (0, 0x200, 0x100), (0, 0x100, 0x0), (3, 0x302, 0x100), (3, 0x302, 0x101),
             (3, 0x304, 0x101), (3, 0x3A4, 0xF002), (3, 0x400, 0x101))
    combined = []
    for name, knots in curves_sets.items():
        data, cv, addr = data_region(image, knots)
        for key, (kind, fmt, stage), space in product(grainy, specs, (0, 1)):
            q, j = gc.inputs(image, helpers, key, kind, fmt, stage, space)
            a, a_calls, _ = configuration(image, runtime, q, j, key)
            b, b_calls, n = configuration(changed, runtime, q, j, key, regions(code, data))
            require(a_calls == b_calls, 'Selector call count differs')
            changed_at = differences(a, b)
            entry = dict(curves=name, key=hex(key), kind=kind, format=hex(fmt), stage=hex(stage), space=space,
                         selector_calls=b_calls, stub_calls=n)
            if a_calls == 0:
                require(not changed_at and n == [0] * 4, 'A stage without the RGB stage changed')
                entry['outcome'] = 'no RGB curve stage, unchanged'
            else:
                stock_ptrs = struct.unpack_from('<3I', a, CFG_RGB)
                ptrs = struct.unpack_from('<3I', b, CFG_RGB)
                lut = [at for at in CFG_LUTS if a[at:at + 1024] != b'\xa5' * 1024]
                require(len(lut) == 1, 'Expected exactly one packed LUT')
                got = unpack(b, lut[0])
                u = BASES.index(stock_ptrs[0])
                require(got == cv[u], 'Packed LUT differs from the plugin curves')
                require(list(ptrs) == [addr(u, ch) for ch in range(3)] and n == [1, 0, 0, 0], 'Pointers/count')
                allowed_cfg = set(range(lut[0], lut[0] + 1024)) | set(range(CFG_RGB, CFG_RGB + 12))
                require(set(changed_at) <= allowed_cfg, 'Configuration changed outside the RGB LUT')
                spread = [max(abs(got[0][i] - got[2][i]) for i in range(256))]
                entry.update(outcome='plugin curves packed', lut_offset=lut[0], stock_curve=hex(stock_ptrs[0]),
                             changed_bytes=len(changed_at), max_r_minus_b=spread[0],
                             samples={i: [got[ch][i] for ch in range(3)] for i in (16, 64, 128, 192, 255)})
            combined.append(entry)
    # Other modes: the whole configuration is unchanged and the stub never runs.
    controls = []
    data, _, _ = data_region(image, TEST)
    for key, kind, fmt, stage in ((3, 0, 0x100, 0x100), (2, 0, 0x200, 0x100), (0x0101006B, 0, 0x100, 0x100),
                                  (0x01010079, 0, 0x200, 0x100), (0x0101006C, 0, 0x100, 0x100),
                                  (0x01010066, 0, 0x100, 0x100), (5, 3, 0x302, 0xF001)):
        q, j = gc.inputs(image, helpers, key, kind, fmt, stage, 0)
        a, _, _ = configuration(image, runtime, q, j, key)
        b, _, n = configuration(changed, runtime, q, j, key, regions(code, data))
        require(a == b and n == [0] * 4, f'Control {key:#x} changed')
        controls.append(dict(key=hex(key), kind=kind, format=hex(fmt), stage=hex(stage), unchanged=True))

    return dict(passed=True, main_sha256=sha(image), static=st,
                stub_source='fenykl sdk/projects/main/main_tint_stub.S', stub_source_sha256=sha(stub.read_bytes()),
                stub_bytes=len(code), stub_sha256=sha(code), changed_main_offsets=len(delta),
                plugin_rows=[dict(row=hex(r), key=hex(k), stored=hex(k - KEY_BIAS)) for r, k in PLUGIN_ROWS],
                direct_selector_cases=direct_cases, combined_cases=combined, unchanged_controls=controls,
                limits=['Stub and data at emulator-only addresses; on the camera the plugin links the same source.',
                        'Synthetic request/job fixtures; no capture, no pixels, no JPEG. Contrast 0 in the fixtures.',
                        'Channel order c0/c1/c2 = R/G/B is inferred from the ART curves, not shown here.',
                        'Core id modelled as 0 (CPU0).'],
                camera_accessed=False, firmware_exported=False,
                source_sha256={str(path.relative_to(ROOT)): sha(path.read_bytes())
                               for path in (Path(__file__), ROOT / 'e120_lab/native_probe.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--stub', type=Path, required=True, help='fenykl sdk/projects/main/main_tint_stub.S')
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--look', type=Path, help='a tone_tint_model.py result; its rgb_addon knots are tested too')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    knots = json.loads(args.look.read_text())['variants']['rgb_addon']['knots_q10'] if args.look else None
    report = run(args.stock.read_bytes(), args.stub.resolve(), args.build_dir, knots)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as out:
        out.write(json.dumps(report, indent=1) + '\n')
    print(json.dumps(dict(passed=True, direct=len(report['direct_selector_cases']),
                          combined=len(report['combined_cases']), controls=len(report['unchanged_controls']))))


if __name__ == '__main__':
    main()
