"""Where the E-M10 II's EXIF Artist/Copyright come from, and a non-persistent way to set them.

SPDX-License-Identifier: MIT
Static facts (exact E120 1.4 main) and native runs of the original per-shot EXIF fill excerpt
0x60510fc1..0x60510ff2 (inside 0x6051000e, called per take through 0x6050e787) against the
original property registry, built by the original record parser 0x600760d6 from the full Mode
store declaration 0x600fb170 (store type 0x2c, header 0x600fb168). Cases: the user's settings
(gate on / off), the registry words of the Artist (and, with the gate off, gate and Copyright)
properties repointed at plugin buffers the way fenykl's "Name in EXIF" does, and a settings write
while repointed (why the plugin steps back in the menus). The store's working buffer is compared
byte for byte: what the save routine 0x60074ead transfers. Emulator evidence only: no camera, no
firmware export, the save's flash transfer is never executed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, SP, SAVED, ENGINE
from e120_lab import current_settings as cs

MAIN_SHA = '309682c05a96'
GATE, ARTIST, COPYRIGHT = 0x5EF1, 0x5F01, 0x5F11   # u8 x1, u8 x63, u8 x63 (id & 3 = 1)
SETTING_CACHE = 0xA1C187D4  # settings layer: object pointer per setting id
GATE_SETTING = 361          # settings id of the Copyright on/off switch (map 0x603aa9e0)
BLOCK_ARTIST, BLOCK_COPYRIGHT, BLOCK_DESCRIPTION = 0x568, 0x824, 0x5A8
FILL, FILL_END = 0x60510FC1, 0x60510FF2
BLOCK = 0x1A000000          # stand-in for the per-shot metadata block (18 KiB+)
BLOCK_BYTES = 0x4900
PLUGIN = 0x1A100000         # stand-in for fenykl's FENYKL_SHARED buffers
EXIF_TABLE = 0x606190F8     # 12-byte records {u16 tag, u16 type, u32 bytes, u32 block offset}

# Code and data facts, each an exact byte window of the 1.4 main image.
STATIC = [
    (0x606191E8, '3b0102004000000068050000',
     'EXIF record Artist 0x013b: ASCII, 64 bytes, from metadata block +0x568'),
    (0x60619224, '988202004000000024080000',
     'EXIF record Copyright 0x8298: ASCII, 64 bytes, from block +0x824'),
    (0x60619140, '0e01020020000000a8050000',
     'EXIF record ImageDescription 0x010e: ASCII, 32 bytes, from block +0x5a8'),
    (0x60619314, '869207007d0000008c080000',
     'EXIF record UserComment 0x9286: UNDEFINED, 125 bytes, from block +0x88c'),
    (0x60510FC1, '2cf15e900004ddbd5bb6ffc00ca000c822',
     'per-shot fill: gate = property 0x5ef1 (getter 0x60076b84); 0 skips Artist and Copyright'),
    (0x60510FD2, '5c088040fad068052d015fcd640ef014',
     '... Artist: 0x60511e41(block + 0x568, 64 bytes, property 0x5f01)'),
    (0x60510FE2, '5c088040fad024082d115fcd540ef014',
     '... Copyright: 0x60511e41(block + 0x824, 64 bytes, property 0x5f11)'),
    (0x60511E41, '87829300a2c70b8520dbf05441',
     'string copy 0x60511e41: fills the field with spaces first'),
    (0x60511E51, '1f8cdd074db6ff0004',
     '... object pointer from the registry lookup (0x60076b5a), every call'),
    (0x6050F87C, '24a805f16c8020fcdd06c16160',
     'ImageDescription: copied from the constant 0x6061c106 (no setting)'),
    (0x6050E787, 'cd8718f010',
     '0x6050e787 calls the EXIF block fill 0x6051000e (callers 0x602389d5, 0x60238b7d: take code)'),
    (0x60076078, 'fcaef081bea1',
     'registry lookup 0x60076078: override table first while u16 0xa1be81f0 != 0'),
    (0x600762F8, 'fcdd68b10f60',
     'Mode store template 0x600fb168 (type 0x2c)'),
    (0x60076309, 'fcddc0cab361',
     'Mode store working buffer 0x61b3cac0 (+8 = the packed objects)'),
    (0x60075F90, '98fcddc8cab361',
     'registry init: Mode store records parsed with objects packed from 0x61b3cac8'),
    (0x60074ED4, '5c042208200899850cf104dd58eefaffc008',
     'save 0x60074ead: memcmp of the working buffer (store +16) with the backing'),
    (0x60074F0A, '5c04048c99cd81ecf014',
     '... and transfers the working buffer itself (0x60073b90): no registry read'),
]


def static_checks(image):
    out = []
    for at, want, what in STATIC:
        have = image[at - BASE:at - BASE + len(want) // 2].hex()
        require(have == want, f'Bytes at {at:#x} differ: {what}')
        out.append(dict(address=hex(at), bytes=want, fact=what))
    return out


def records(image):
    """The Mode store's declarations of the three properties (template stream)."""
    out = {}
    a = 0x600FB170
    while True:
        key, count = struct.unpack_from('<HH', image, a - BASE)
        if key == 0:
            break
        width = (key & 3) or 4
        if key in (GATE, ARTIST, COPYRIGHT):
            out[key] = dict(template=hex(a), elements=count, width=width,
                            default=image[a + 4 - BASE:a + 4 - BASE + count * width].rstrip(b'\0').decode())
        a = (a + 4 + count * width + 3) & ~3
    return out


def slot(key):
    return cs.DIRECTORY + 8 * (key >> 4) + 4


def word(s, at):
    return struct.unpack('<I', s.read(at, 4))[0]


class Probe:
    def __init__(self, image):
        self.s, self.objects = cs.setup(image, full_mode=True)
        s = self.s
        for key in (GATE, ARTIST, COPYRIGHT):
            require(key in self.objects, f'property {key:#x} not registered')
            require(word(s, slot(key)) == self.objects[key][0], 'registry word differs')
        s.ram('metadata_block', BLOCK, bytes(BLOCK_BYTES), aliases=False)
        s.ram('plugin_buffers', PLUGIN, bytes(0x200), aliases=False)
        self.stock = {k: word(s, slot(k)) for k in (GATE, ARTIST, COPYRIGHT)}

    def user(self, gate, artist, copyright):
        """The user's Copyright Settings, written into the store objects (as the menu would)."""
        s = self.s
        s.write(self.objects[GATE][0], bytes((gate,)))
        s.write(self.objects[ARTIST][0], artist.encode().ljust(63, b'\0'))
        s.write(self.objects[COPYRIGHT][0], copyright.encode().ljust(63, b'\0'))

    def store(self):
        return self.s.read(cs.PAYLOAD, 0x20000)

    def fill(self):
        """The original excerpt on a zeroed block; (8,sp) = block, as in 0x6051000e."""
        s = self.s
        s.write(BLOCK, bytes(BLOCK_BYTES))
        s.write(SP + 8, struct.pack('<I', BLOCK))
        s.regs = dict(SAVED, pc=FILL, sp=SP, psw=0x800)
        r = s.run({FILL_END}, limit=200000)
        require(r['status'] == 'breakpoint' and s.regs['pc'] == FILL_END,
                f"fill excerpt stopped: {r['status']} {r.get('fault')}")
        blk = s.read(BLOCK, BLOCK_BYTES)
        return dict(artist=blk[BLOCK_ARTIST:BLOCK_ARTIST + 64], copyright=blk[BLOCK_COPYRIGHT:BLOCK_COPYRIGHT + 64],
                    other_bytes_zero=not any(blk[:BLOCK_ARTIST]) and not any(blk[BLOCK_ARTIST + 64:BLOCK_COPYRIGHT])
                    and not any(blk[BLOCK_COPYRIGHT + 64:]))

    def repoint(self, key, data):
        """fenykl: a plugin buffer, the registry word stored once (aligned u32)."""
        at = PLUGIN + {GATE: 0, ARTIST: 0x40, COPYRIGHT: 0x80}[key]
        self.s.write(at, data)
        self.s.write(slot(key), struct.pack('<I', at))
        return at

    def restore(self):
        for k, v in self.stock.items():
            self.s.write(slot(k), struct.pack('<I', v))


def text(field):
    return field.split(b'\0')[0].decode()


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image).startswith(MAIN_SHA), 'Requires exact E120 1.4 main')
    static = static_checks(image)
    decl = records(image)
    p = Probe(image)
    name = 'fenykl: Portra 400 (ClassicChrome)'
    cases = []

    def case(label, expect_artist, expect_copyright, store_before=None):
        f = p.fill()
        a, c = text(f['artist']), text(f['copyright'])
        require(a == expect_artist and c == expect_copyright,
                f'{label}: artist {a!r} copyright {c!r}')
        require(f['other_bytes_zero'], f'{label}: fill wrote outside the two fields')
        row = dict(case=label, exif_artist=a, exif_copyright=c,
                   artist_field_hex=f['artist'].hex(), copyright_field_hex=f['copyright'].hex())
        if store_before is not None:
            row['store_unchanged'] = p.store() == store_before
            require(row['store_unchanged'], f'{label}: store working buffer changed')
        cases.append(row)

    # 1/2: the user's own settings.
    p.user(1, 'Lab Artist', 'Lab Copyright')
    case('user gate on', 'Lab Artist'.ljust(63), 'Lab Copyright'.ljust(63))
    p.user(0, 'Lab Artist', 'Lab Copyright')
    case('user gate off (stock: both fields stay zero)', '', '')

    # 3: gate on, only Artist repointed: Copyright is still the user's.
    p.user(1, 'Lab Artist', 'Lab Copyright')
    before = p.store()
    p.repoint(ARTIST, name.encode().ljust(64, b'\0'))
    case('gate on, Artist repointed', name.ljust(63), 'Lab Copyright'.ljust(63), before)
    p.restore()
    case('restored', 'Lab Artist'.ljust(63), 'Lab Copyright'.ljust(63), before)

    # 4: gate off: gate, Artist and Copyright repointed (an empty Copyright: the user's stays out).
    p.user(0, 'Lab Artist', 'Lab Copyright')
    before = p.store()
    p.repoint(GATE, b'\x01')
    p.repoint(ARTIST, name.encode().ljust(64, b'\0'))
    p.repoint(COPYRIGHT, bytes(64))
    case('gate off, gate/Artist/Copyright repointed', name.ljust(63), ''.ljust(63), before)
    p.restore()
    case('restored (gate off)', '', '', before)

    # 5: 63 characters is the limit (registry element count 63, field 64 with NUL).
    long = 'fenykl: ' + 'x' * 70
    p.user(1, 'Lab Artist', 'Lab Copyright')
    p.repoint(ARTIST, long.encode()[:63] + b'\0')
    case('63-character limit', long[:63], 'Lab Copyright'.ljust(63))
    p.restore()

    # 6: the settings layer (setting 361 = property 0x5ef1) caches the object pointer per id at
    # its first access (0xa1c187d4 + 4 * id, while byte 0xa1c19ee0 != 0; cleared once at boot by
    # 0x602cb509). The plugin repoints the gate only while that cache already holds the store
    # object; then a menu write reaches the store even though the EXIF fill reads the plugin byte.
    s = p.s
    record, element = struct.unpack_from('<HH', image, 0x603AA9E0 - BASE + 4 * GATE_SETTING)
    require((record, element) == (GATE, 0), 'setting 361 is not property 0x5ef1')
    cache = SETTING_CACHE + 4 * GATE_SETTING
    gate_obj = p.objects[GATE][0]
    menu = dict(setting=GATE_SETTING, setter=hex(cs.SET), getter=hex(cs.GET), cache_word=hex(cache))

    p.user(0, 'Lab Artist', 'Lab Copyright')
    require(word(s, cache) == 0, 'cache not empty at start')
    cs.invoke(s, cs.GET, 0, 4, {'d0': GATE_SETTING})            # first access fills the cache
    menu['cache_after_first_get'] = hex(word(s, cache))
    require(word(s, cache) == gate_obj, 'first access did not cache the store object')
    gate_at = p.repoint(GATE, b'\x01')
    p.repoint(ARTIST, name.encode().ljust(64, b'\0'))
    p.repoint(COPYRIGHT, bytes(64))
    _, steps = cs.invoke(s, cs.SET, 0xC0, 12, {'d0': GATE_SETTING, 'd1': 1})   # user: On
    primed = dict(store_byte=s.read(gate_obj, 1).hex(), plugin_byte=s.read(gate_at, 1).hex(),
                  getter=cs.invoke(s, cs.GET, 0, 4, {'d0': GATE_SETTING})[0], native_instructions=steps)
    require(primed['store_byte'] == '01' and primed['plugin_byte'] == '01', 'primed write missed the store')
    cs.invoke(s, cs.SET, 0xC0, 12, {'d0': GATE_SETTING, 'd1': 0})              # user: Off again
    require(s.read(gate_obj, 1) == b'\0' and s.read(gate_at, 1) == b'\x01', 'primed Off missed the store')
    f = p.fill()
    primed['exif_artist_while_user_off'] = text(f['artist'])
    require(primed['exif_artist_while_user_off'] == name.ljust(63), 'fill did not read the plugin gate')
    menu['cache_primed'] = primed
    p.restore()

    # the hazard: cache empty while repointed -> the plugin byte is cached and stays after restore
    s.write(cache, bytes(4))
    p.repoint(GATE, b'\x01')
    cs.invoke(s, cs.SET, 0xC0, 12, {'d0': GATE_SETTING, 'd1': 0})
    hazard = dict(cache=hex(word(s, cache)), plugin_byte=s.read(gate_at, 1).hex(),
                  store_byte=s.read(gate_obj, 1).hex())
    p.restore()
    hazard['getter_after_registry_restore'] = cs.invoke(s, cs.GET, 0, 4, {'d0': GATE_SETTING})[0]
    s.write(gate_at, b'\x01')
    hazard['getter_reads_plugin_byte'] = cs.invoke(s, cs.GET, 0, 4, {'d0': GATE_SETTING})[0] == 1
    require(word(s, cache) == gate_at and hazard['getter_reads_plugin_byte'],
            'empty-cache hazard not reproduced')
    s.write(cache, struct.pack('<I', gate_obj))       # the plugin's repair: cache word -> store object
    hazard['getter_after_cache_repair'] = cs.invoke(s, cs.GET, 0, 4, {'d0': GATE_SETTING})[0]
    require(hazard['getter_after_cache_repair'] == 0, 'cache repair did not reach the store')
    menu['cache_empty_hazard'] = hazard
    menu['note'] = ('The plugin fills an empty cache word with the store object itself (the value '
                    'the first access stores) before it repoints the gate, and puts a cache word '
                    'that holds its own address back to the store object.')

    return dict(passed=True, main_sha256=sha(image), static=static, declarations=decl,
                registry=dict(directory=hex(cs.DIRECTORY),
                              slots={hex(k): hex(slot(k)) for k in (GATE, ARTIST, COPYRIGHT)},
                              note='slot = 0xa1be81f4 + 8 * (id >> 4) + 4 (data.prop_table, '
                                   'fbody_prop_slot in fenykl); the override table 0xa1bf01f4 '
                                   'is taken first while u16 0xa1be81f0 != 0 and its entry is set'),
                cases=cases, menu_write=menu,
                limits=['Registry built by the original parser into a synthetic directory and '
                        'payload (current_settings.setup full_mode), stock defaults copied; the '
                        'whole boot, the override table and saved camera data are not reproduced.',
                        'The fill is the original excerpt on a zeroed block; the rest of '
                        '0x6051000e, the IFD writer and the JPEG/ORF file writer are not run.',
                        'Case 6 models the setter\'s store as a direct write through the '
                        'registry word.',
                        'Which core runs the fill on the camera is not proven; the plugin stores '
                        'the uncached alias, as the wb_base registry words do.'],
                camera_accessed=False, firmware_exported=False,
                source_sha256={str(q.relative_to(ROOT)): sha(q.read_bytes()) for q in
                               (Path(__file__), ROOT / 'e120_lab/current_settings.py',
                                ROOT / 'e120_lab/native_probe.py', ENGINE)})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stock', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(report['cases']))))


if __name__ == '__main__':
    main()
