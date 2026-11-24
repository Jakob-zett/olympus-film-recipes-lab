"""When does a changed Muted table reach the colour configuration? (fenykl "Auto update")

SPDX-License-Identifier: MIT
Runs the exact E120 1.4 job constructor 0x60485cf0, Prepare, the native packer, the context
binder 0x60477961 (with its request/companion comparison 0x60476e14), the full colour
configuration 0x604b500e and the cache save 0x60477dd9 on retained memory, the way
fenykl's "Muted look" changes the firmware: one descriptor word (0x60600cf8) repointed at a
recipe copy. Cases: a retained job (stale), the HSL generation counter bumped (no effect), a
picture-mode change Natural -> Muted (rebuild), the companion's cached key invalidated
(rebuild), a freshly constructed job (recipe at once). Static byte checks pin the code facts
the conclusion rests on. Emulator evidence only: no camera, no firmware export.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, TABLE, MAIN_SHA, CALLER, SP, SAVED, ENGINE
from e120_lab import job_lifecycle as life, pipeline_probe as p, preset_transport as pt
from e120_lab.initialization_probe import startup_data
from e120_lab.preset_cache import CTX, POOL, BIND, RELEASE, IDS, TASK

DESCRIPTOR_WORD = 0x60600CF8      # Muted (key 3, sRGB) -> table 0x605eeff0
COPY = 0x1E100000                 # stand-in for fenykl's uncached copy
TABLE_BYTES = 3088
REQUEST = life.JOB + 12212
HSL_COUNTER = 0xA1C21644          # 0x6047b7de: inc, skip 0 (with the RGB/tone counters at +4/+8)
COMPANION_KEY = 5542              # companion bytes compared with request +8..+11 (the job key)
HSL_SELECTOR_MASK = 0x0064202E    # btst at 0x604b97af (request +960 == 0 branch)
KEY_BIT = 0x2                     # left set by 0x60476e14 when the key differs
GENERATION_BITS = 0x1C000000      # RGB/tone/HSL generations, only with request +960 != 0
MUTED, NATURAL = 3, 2             # processing keys (EXIF PictureMode: 3 Muted, 2 Natural)

# Code facts, each an exact byte window of the 1.4 main image.
STATIC = [
    (0x6047B7DE, '2c0103dd1a0b0400c00cfca64416c2a148fc894416c2a1c909',
     'HSL generation 0x6047b7de: counter 0xa1c21644 += 1 (skips 0)'),
    (0x60480034, 'cdaab78008f81214',
     'producer 0x6047fd3d stores the new HSL generation at parameter block +20'),
    (0x604B974D, '92f82e0425c003f17d71a000c82d',
     'HSL selector: parameter block = request +960; 0 -> branch without generations'),
    (0x604B97AC, 'f80238fcec2e206400c836',
     'that branch rebuilds H/S/L only for flags & 0x64202e'),
    (0x604B97B7, '9ccd62f7b00c',
     '... and reads the table pointer from the descriptor (0x604b8f1a) at that moment'),
    (0x60486F8E, 'fa201034',
     'packer: request +924 = job +13328 (companion)'),
    (0x60486F99, 'fa201434',
     'packer: request +960 = job +13332 (parameter block)'),
    (0x6049A20A, '266c14f17e72a000c80ddd8d8ffeff0004fa331434',
     'job +13332 is only set from a source owner at job +5228'),
    (0x604F2A8B, 'fa402b48a007c910',
     'converter: a source owner exists only when metadata +18475 == 7'),
    (0x60485E42, 'dd750effff2008b000f1edf011',
     'job constructor 0x60485cf0 allocates a new companion (0x60476cb7) into job +13328'),
    (0x60476CDD, '9225a615f1712cff00f051f85101fccc',
     'new companion: cached key +5542 = 0xff 0xff 0xffff (never equal to a real key)'),
    (0x60476E14, '96f1d325a615f16df0459008',
     'comparison 0x60476e14 reads companion +5542 against request +8'),
]


def static_checks(image):
    out = []
    for at, want, what in STATIC:
        have = image[at - BASE:at - BASE + len(want) // 2].hex()
        require(have == want, f'Code at {at:#x} differs: {what}')
        out.append(dict(address=hex(at), bytes=want, fact=what))
    return out


def word(s, at):
    return struct.unpack('<I', s.read(at, 4))[0]


class Run:
    """One emulator state; the job (and companion) is retained across cycles unless renewed."""

    def __init__(self, image, helpers, runtime):
        self.image = image
        self.s, self.heap, r = life.construct(image, helpers, runtime, b'\x00' * 64, extended=False)
        life.completed(self.s, r)
        s = self.s
        s.ram('cache_context', CTX, bytes(192), aliases=False)
        pool = bytearray(2 * 8408)
        pool[8408 + 8404] = 1      # occupied second slot, never selected (as preset_cache)
        s.ram('cache_pool', POOL, pool, aliases=False)
        s.ram('bank_owner_cache', 0xA1C2162C, bytes(8))
        s.ram('generation_counters', HSL_COUNTER, struct.pack('<3I', 0x100, 0x200, 0x300))
        s.ram('recipe_copy', COPY, bytes(TABLE_BYTES), aliases=False)
        self.ids = 0
        self.jobs = 1
        self.fill()

    def invoke(self, entry, mask, frame, registers):
        s, heap = self.s, self.heap
        before = set(heap.stops)
        heap.stops.update((IDS, TASK))
        try:
            result = life.invoke(s, heap, entry, mask, frame, registers)
            for _ in range(8):
                pc = s.regs['pc']
                if result['status'] != 'breakpoint' or pc == CALLER + 7:
                    break
                if pc == IDS:
                    self.ids += 1
                    s.skip_service('Explicit unique context ID fixture', 0x8000 + self.ids)
                elif pc == TASK:
                    s.write(s.regs['a0'], struct.pack('<H', 7))
                    s.skip_service('Explicit task ID 7; no RTOS execution')
                else:
                    raise ValueError(f'Unreviewed service {pc:#x}')
                result = heap.run(s)
            life.completed(s, result)
            return s.regs['d0']
        finally:
            heap.stops = before

    def excerpt(self, start, stop, registers):
        s = self.s
        s.regs = dict(SAVED, pc=start, sp=SP, psw=0x800, **registers)
        result = s.run({stop}, limit=50000)
        require(result['status'] == 'breakpoint' and s.regs['pc'] == stop, 'Native excerpt failed')

    def fill(self):
        """Job parameters as in job_owned_preset.Harness (explicit fixtures), Prepare, pack."""
        s = self.s
        s.write(life.JOB + 36, p.job_fixture(MUTED, 0, 0x200)[36:100])
        s.write(life.JOB + 36 + 4942, struct.pack('<4H', *pt.BASE_GAINS))
        s.write(life.JOB + 36 + 4950, struct.pack('<4H', *pt.THUMB_GAINS))
        s.write(life.JOB + 36 + 4974, struct.pack('<9h', 256, 0, 0, 0, 256, 0, 0, 0, 256))
        require(self.invoke(life.PREPARE, 0xF0, 100, {'d0': life.JOB}) == 0, 'Prepare failed')
        self.pack()

    def pack(self):
        self.invoke(p.PACKER, 0xF0, 28, {'a0': life.JOB, 'a1': REQUEST, 'd0': 0})
        self.excerpt(0x6048EB0B, 0x6048EB1C, {'d3': life.JOB, 'a3': REQUEST})
        self.invoke(0x60486E0B, 0xA0, 8, {'a0': life.JOB})
        record = self.s.regs['a0']
        self.excerpt(0x60486E63, 0x60486E7D, {'a0': record, 'a3': REQUEST, 'd3': record})
        require(word(self.s, REQUEST + 924) == life.COMPANION, 'Request lost its companion')
        require(word(self.s, REQUEST + 960) == 0, 'Unexpected parameter block in a stock job')

    def key(self, key):
        """A picture-mode change as the job sees it: the key the packer copies (job +12)."""
        self.s.write(life.JOB + 12, bytes((0, 0, key, 0)))
        self.pack()

    def renew(self):
        """Destroy the job and construct a new one, as every still capture does."""
        require(self.invoke(life.DESTROY, 0xA0, 12, {'d0': life.JOB}) == 0, 'Destructor failed')
        self.heap = life.Heap(life.JOB_BYTES, 0x5A)
        require(self.invoke(life.CREATE, 0xF0, 40, {'a0': life.HEADER, 'a1': life.ERROR, 'd0': 0})
                == life.JOB, 'Constructor failed')
        self.jobs += 1
        self.fill()

    def table(self, rows):
        """Points the descriptor word at a copy with these H/S/L rows (None: stock word)."""
        s = self.s
        if rows is None:
            s.write(DESCRIPTOR_WORD, struct.pack('<I', TABLE))
            return
        t = bytearray(self.image[TABLE - BASE:TABLE - BASE + TABLE_BYTES])
        for r in range(12):
            struct.pack_into('<3h', t, r * 28 + 12, *rows[r])
        s.write(COPY, bytes(t))
        s.write(DESCRIPTOR_WORD, struct.pack('<I', COPY))

    def hsl(self):
        c = self.s.read(life.COMPANION, 5212)
        return [list(struct.unpack_from('<3h', c, 676 + r * 24 + 18)) for r in range(12)]

    def cycle(self):
        s = self.s
        packet = s.read(REQUEST, p.REQUEST_SIZE)
        # Explicit destination descriptor with an UNMAPPED pixel pointer (as preset_cache).
        s.write(REQUEST + 532, struct.pack('<I', 0x41000000) + packet[24:76])
        s.write(CTX, bytes(192))
        require(self.invoke(BIND, 0xF0, 36, {'a0': CTX, 'a1': REQUEST}) == 0, 'Binding failed')
        require(word(s, CTX + 12) == life.COMPANION, 'Binder did not use the job companion')
        dirty = word(s, CTX + 56)
        self.invoke(p.CONFIGURE, 0x20, 8, {'a0': CTX})
        self.invoke(RELEASE, 0x20, 8, {'a0': CTX})
        return dirty, self.hsl()


def rows(h, s, l):
    return [(h, s, l)] * 12


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Requires exact E120 1.4 main')
    static = static_checks(image)
    helpers, _ = p.load_helpers(image)
    runtime, _ = startup_data(image)
    stock_rows = [list(struct.unpack_from('<3h', image, TABLE - BASE + r * 28 + 12)) for r in range(12)]
    a, b, c = rows(11, 222, -33), rows(-5, 99, 7), rows(40, -150, 12)
    x = Run(image, helpers, runtime)
    cases = []

    def case(name, want, note, *, rebuilt):
        dirty, got = x.cycle()
        require(got == [list(r) for r in want], f'{name}: H/S/L {got[0]} != {list(want[0])}')
        require(bool(dirty & HSL_SELECTOR_MASK) == rebuilt, f'{name}: flags {dirty:#x}')
        require(dirty & GENERATION_BITS == 0, f'{name}: generation bits in a stock job')
        cases.append(dict(case=name, job=x.jobs, flags=hex(dirty), hsl_rebuilt=rebuilt,
                          hsl_row0=got[0], note=note))

    case('fresh job, stock table', stock_rows, 'new companion: every flag set', rebuilt=True)
    case('same job, unchanged', stock_rows, 'cache hit: no H/S/L rebuild', rebuilt=False)
    x.table(a)
    case('same job, recipe A stored', stock_rows,
         'descriptor repointed, but the retained companion keeps the stock H/S/L', rebuilt=False)
    x.s.write(HSL_COUNTER, struct.pack('<3I', 0x101, 0x201, 0x301))
    case('same job, HSL/RGB/tone generation counters bumped', stock_rows,
         'counters are read only by the parameter-block producers; a stock job has none', rebuilt=False)
    x.key(NATURAL)
    dirty, natural = x.cycle()
    require(dirty & KEY_BIT and natural != stock_rows, 'Natural did not rebuild')
    cases.append(dict(case='same job, picture mode Natural', job=x.jobs, flags=hex(dirty),
                      hsl_rebuilt=True, hsl_row0=natural[0], note='key differs: bit 0x2'))
    x.key(MUTED)
    case('same job, picture mode back to Muted', a,
         'key differs again: rebuild from the current descriptor = recipe A (the manual workaround)',
         rebuilt=True)
    x.table(b)
    case('same job, recipe B stored', a, 'stale again', rebuilt=False)
    x.s.write(life.COMPANION + COMPANION_KEY, b'\xff\xff\xff\xff')
    case('same job, companion key invalidated', b,
         'data-only equivalent of the mode change: the constructor\'s own invalid key', rebuilt=True)
    x.table(c)
    x.renew()
    case('new job, recipe C stored before it', c,
         'a still capture constructs a new job: recipe C without any trigger', rebuilt=True)
    x.table(None)
    x.renew()
    case('new job, stock word back', stock_rows, 'Stock restores the stock H/S/L', rebuilt=True)
    return dict(
        probe='auto-update', static_code_facts=static, cases=cases,
        conclusion=[
            'A still capture constructs a new job (constructor before each of the seven converter '
            'calls, PRESET-CYCLE) and with it a new companion whose cached key never matches: its '
            'first configuration rebuilds H/S/L from the descriptor word as it is at that moment.',
            'Only a retained job/companion keeps old H/S/L; a picture-mode change rebuilds it because '
            'the request key differs from the cached key (flag 0x2), not because of a generation.',
            'The HSL generation counter 0xa1c21644 only matters with a parameter block '
            '(request +960, source owner at job +5228, metadata +18475 == 7); bumping it changes nothing '
            'for these jobs.'],
        limits=[
            'Composed native boundaries: constructor, Prepare, packer, binder, configuration, cache save. '
            'No capture sequence, ISP, interrupts, RTOS or pixel output.',
            'Job parameters, destination descriptor, pool, context IDs and task ID are explicit fixtures.',
            'That every still really gets a new job is a static inventory (7 constructor/converter '
            'pairs), not an executed capture; live view (CPU2) is not covered.'],
        camera_accessed=False, firmware_exported=False,
        source_sha256={str(path.relative_to(ROOT)): sha(path.read_bytes())
                       for path in (Path(__file__), ROOT / 'e120_lab/job_lifecycle.py',
                                    ROOT / 'e120_lab/preset_cache.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as out:
        out.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(report['cases']),
                          static=len(report['static_code_facts']))))


if __name__ == '__main__':
    main()
