"""Owned E120 preset changes through the native companion cache.

SPDX-License-Identifier: MIT
Runs native context binding, comparison, configuration, table writes and cache
save on retained memory. This explicitly composes those boundaries; it neither
submits a pixel job nor models successful image completion.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab import job_owned_preset as own, job_lifecycle as life
from e120_lab import preset_transport as pt, pipeline_probe as p
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import CALLER, ENGINE, Region
from e120_lab.initialization_probe import startup_data
from e120_lab import preset_layout as layout

CTX, POOL = 0x1D040000, 0x6187DDA8
REQUEST = life.JOB + 12212
BIND, RELEASE = 0x60477961, 0x60477DD9
LUT_WRITER, COEFFICIENT_WRITER = 0x60479960, 0x604790A2
IDS, TASK = 0x60481024, 0x60031BE2
GENERATION_BITS = 0x1C000000
LUT_BANKS = (0x9E00A400, 0x9E00CC00)


def word(s, at):
    return struct.unpack('<I', s.read(at, 4))[0]


def generation_tuple(s, at):
    return [word(s, at + offset) for offset in (4, 12, 20)]


class CacheRun:
    def __init__(self, harness):
        self.h = harness
        self.ids = 0
        self.models = []
        s = harness.s
        s.ram('cache_context', CTX, bytes(192), aliases=False)
        pool = bytearray(2 * 8408)
        pool[8408 + 8404] = 1  # Occupied second slot, never selected.
        s.ram('cache_pool', POOL, pool, aliases=False)
        self.other_pool = s.read(POOL + 8408, 8408)
        s.ram('bank_owner_cache', 0xA1C2162C, bytes(8))
        for index, at in enumerate(LUT_BANKS):
            s.regions.append(Region(f'cache_lut_{index}', at, b'\xa5' * 0x2800, 'w', True))
            s.regions.append(Region(f'cache_coeff_{index}', p.BANKS[index], b'\xa5' * 0x500, 'w', True))

    def invoke(self, entry, mask, frame, registers):
        h = self.h
        before = set(h.heap.stops)
        h.heap.stops.update((IDS, TASK))
        try:
            result = life.invoke(h.s, h.heap, entry, mask, frame, registers)
            for _ in range(8):
                pc = h.s.regs['pc']
                if result['status'] != 'breakpoint' or pc == CALLER + 7:
                    break
                if pc == IDS:
                    self.ids += 1
                    h.s.skip_service('Explicit unique context ID fixture; allocator not qualified here', 0x8000 + self.ids)
                    self.models.append(dict(entry=hex(IDS), result=0x8000 + self.ids))
                elif pc == TASK:
                    h.s.write(h.s.regs['a0'], struct.pack('<H', 7))
                    h.s.skip_service('Explicit task ID 7; no RTOS execution')
                    self.models.append(dict(entry=hex(TASK), result=7))
                else:
                    raise ValueError('Unreviewed cache-probe service')
                result = h.heap.run(h.s)
            life.completed(h.s, result)
            return h.s.regs['d0']
        finally:
            h.heap.stops = before

    def cycle(self, label, bank=0):
        h, s = self.h, self.h.s
        require(bank in (0, 1), 'Only the two reviewed hardware bank fixtures')
        # The packer alone does not fill a destination. Supply one declared
        # descriptor with an UNMAPPED pixel pointer; no allocation/completion.
        packet = s.read(REQUEST, p.REQUEST_SIZE)
        destination = struct.pack('<I', 0x41000000) + packet[24:76]
        s.write(REQUEST + 532, destination)
        s.write(CTX, bytes(192))
        before_companion = s.read(life.COMPANION, life.COMPANION_BYTES)
        before_source = s.read(own.SNAPSHOT, own.SNAPSHOT_BYTES)
        start = s.steps
        require(self.invoke(BIND, 0xF0, 36, {'a0': CTX, 'a1': REQUEST}) == 0,
                'Native context binding failed')
        require(word(s, CTX + 12) == life.COMPANION and
                word(s, CTX + 16) == life.COMPANION + 5212 and
                word(s, CTX + 52) == life.COMPANION,
                'Native binder did not use the job-owned companion/cache')
        require(s.read(life.COMPANION, life.COMPANION_BYTES) == before_companion,
                'Binding changed retained companion before configuration')
        dirty = word(s, CTX + 56)
        self.invoke(p.CONFIGURE, 0x20, 8, {'a0': CTX})
        configured = s.read(life.COMPANION, 5212)
        # Select destination bank as an explicit fixture. Table dirty flags and
        # generation comparisons are untouched; they came from native binding.
        s.write(CTX + 189, bytes((bank,)))
        other_coeff = s.read(p.BANKS[1-bank], 0x500)
        other_lut = s.read(LUT_BANKS[1-bank], 0x2800)
        self.invoke(COEFFICIENT_WRITER, 0xF0, 24,
                    {'a0': p.BANKS[bank], 'a1': life.COMPANION})
        self.invoke(LUT_WRITER, 0xF0, 36, {'a0': LUT_BANKS[bank], 'a1': CTX})
        tone = struct.pack('<256I', *struct.unpack('<256H', s.read(own.SNAPSHOT + 3360, 512)))
        require(s.read(LUT_BANKS[bank], 1024) == tone,
                'Selected bank did not receive current owned tone samples')
        require(s.read(p.BANKS[1-bank], 0x500) == other_coeff and
                s.read(LUT_BANKS[1-bank], 0x2800) == other_lut,
                'Unselected bank changed')
        self.invoke(RELEASE, 0x20, 8, {'a0': CTX})
        ids = generation_tuple(s, own.SNAPSHOT)
        require(list(struct.unpack('<3I', s.read(life.COMPANION + 5584, 12))) == ids,
                'Native cache save lost RGB/tone/HSL generations')
        require(s.read(POOL + 8404, 1) == b'\x02' and
                s.read(POOL + 8408, 8408) == self.other_pool,
                'Native cached-pool release or occupied slot preservation failed')
        require(s.read(own.SNAPSHOT, own.SNAPSHOT_BYTES) == before_source,
                'Processing cache mutated the owned recipe')
        print(json.dumps(dict(cache_case=label, generation_mask=hex(dirty & GENERATION_BITS))), flush=True)
        return dict(label=label, bank=bank, comparison_mask=hex(dirty),
                    generation_mask=hex(dirty & GENERATION_BITS), generations=ids,
                    companion_sha256=sha(configured), native_instructions=s.steps-start,
                    table_update_mask=hex(word(s, CTX + 100)),
                    lut_sha256=sha(s.read(LUT_BANKS[bank], 0x2800)),
                    coefficients_sha256=sha(s.read(p.BANKS[bank], 0x500)),
                    tone_samples_match=True, other_bank_unchanged=True,
                    native_cache_save=True, occupied_pool_unchanged=True), configured


def exercise(h, binding, preset):
    """h already holds A and a packed request. Do not reconstruct its state."""
    test = CacheRun(h)
    first, a = test.cycle('A_cold')
    require(int(first['generation_mask'], 16) == GENERATION_BITS,
            'First owned preset did not invalidate all three generations')
    warm, warm_a = test.cycle('A_unchanged')
    require(int(warm['generation_mask'], 16) == 0 and warm_a == a,
            'Unchanged preset did not reuse native cached configuration')
    old_ids = generation_tuple(h.s, own.SNAPSHOT)
    # Build B from the same valid source descriptor but distinct color and tone.
    second = pt.WitnessPreset('cache-B', ((0, 's', -17),), preset.wb)
    b = dict(binding)
    b['tone'] = struct.pack('<256H', *(v + min(v, 1023-v)//16
                                     for v in struct.unpack('<256H', binding['tone'])))
    extras = list(binding['extras'])
    extras[1] = Region(extras[1].name, extras[1].address,
                       pt.copied_table(binding['raw'], second.edits))
    b['extras'] = extras
    h.stage(b, second); h.publish(); h.drop()
    require(h.take() == (0, own.SNAPSHOT), 'B did not reuse the former snapshot allocation')
    new_ids = generation_tuple(h.s, own.SNAPSHOT)
    require(all(x != y for x, y in zip(old_ids, new_ids)), 'B retained A generations')
    # The packed pointer is still the same snapshot address. Deliberately reuse
    # A identifiers: a counterexample to a pointer-only/zero-ID implementation.
    for offset, value in zip((4, 12, 20), old_ids):
        h.s.write(own.SNAPSHOT + offset, struct.pack('<I', value))
    stale, stale_b = test.cycle('B_deliberately_stale_identifiers')
    require(int(stale['generation_mask'], 16) == 0, 'Stale-ID control did not suppress generations')
    pt.check_color(bytes(524) + stale_b, binding['raw'], preset.edits)
    require(stale_b[676:964] == a[676:964], 'Counterexample failed to retain A color coefficients')
    for offset, value in zip((4, 12, 20), new_ids):
        h.s.write(own.SNAPSHOT + offset, struct.pack('<I', value))
    changed, new_b = test.cycle('B_fresh_identifiers_same_address')
    require(int(changed['generation_mask'], 16) == GENERATION_BITS, 'Fresh B IDs not detected')
    pt.check_color(bytes(524) + new_b, binding['raw'], second.edits)
    require(new_b[676:964] != a[676:964], 'B color coefficients remained stale')
    bank1, same_b = test.cycle('B_other_bank', 1)
    require(int(bank1['generation_mask'], 16) == 0 and same_b == new_b,
            'Bank choice changed retained color configuration')
    require(h.s.read(p.BANKS[0], 0x500) == h.s.read(p.BANKS[1], 0x500) and
            h.s.read(LUT_BANKS[0], 0x2800) == h.s.read(LUT_BANKS[1], 0x2800),
            'Two banks did not receive identical B configuration')
    return dict(cases=[first, warm, stale, changed, bank1],
                same_snapshot_address=True, stale_identifier_counterexample=True,
                native_context_binding=True, native_generation_comparison=True,
                native_color_configuration=True, native_cache_save=True,
                table_dirty_flags_forced=False, modeled_services=test.models)


def run(stock, directory):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    allocation, code, symbols = own.build(image, directory)
    helpers, _ = p.load_helpers(image); runtime, _ = startup_data(image)
    preset = pt.WitnessPreset('cache-A', ((0, 's', 17),), (-2, 3))
    binding = pt.prepare(image, helpers, runtime, preset, 0, 0x200, 0)
    h = own.Harness(image, helpers, runtime, allocation, code, symbols)
    h.stage(binding, preset); h.publish()
    require(h.take() == (0, own.SNAPSHOT), 'Initial snapshot failed')
    require(h.apply() == 0 and h.prepare() == 0, 'Initial native preparation failed')
    h.pack()
    report = exercise(h, binding, preset)
    report['extended_layout_audit'] = layout.audit(h, CTX, own.SNAPSHOT)
    # No full capture completion is inferred from the separate cache save.
    h.destroy()
    report.update(passed=True, main_sha256=sha(image), stock_sha256=sha(stock),
        owned_code_sha256=sha(code), camera_accessed=False, firmware_exported=False,
        pixels_executed=False, scope='Explicitly composed native ordinary-kind-0 processing boundaries',
        limits=[
            'Source/destination descriptors and WB bases remain declared fixtures, with unmapped pixel pointers.',
            'Heap, context IDs and current task are modeled. Native resource locks run with the inherited uncontended CPU0 gate fixture.',
            'Native cache-save/release is explicitly invoked, not reached after actual ISP completion.',
            'No ART/grain stage, full capture scheduler, menu, persistent storage or camera code placement is qualified here.',
            'Bank selection is explicit; writes are captured in write-only memory, without peripheral status or execution.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in (
            Path(__file__), ROOT/'e120_lab/job_owned_preset.py', own.ASM, ROOT/'e120_lab/preset_layout.py',
            ROOT/'e120_lab/job_lifecycle.py', ROOT/'e120_lab/preset_transport.py',
            ROOT/'e120_lab/preset_publication.py', ROOT/'e120_lab/runtime.py', ENGINE)})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes(), args.build_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(report['cases']), pixels_executed=False)))


if __name__ == '__main__':
    main()
