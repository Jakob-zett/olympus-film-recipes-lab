"""E120 private layout v2: preserve the native descriptor's extra table.

SPDX-License-Identifier: MIT
Only the reviewed ordinary request formats are admitted. The native selector
supplies the extra 99 bytes; zeroes or private metadata must not replace them.
"""
import struct

from e120_lab.lab import require, sha
from e120_lab.native_probe import BASE, MAIN_SHA, REQUEST, REQUEST_SIZE, Region, call
from e120_lab import preset_transport as pt, preset_publication as pub

SIZE = 4184
EXTRA_OFFSET, EXTRA_SIZE = 29, 99
HEADER_OFFSET, GRAIN_OFFSET = 128, 140
TABLE_OFFSET, TONE_OFFSET = 256, 3360
VERSION = 2
SELECTOR = 0x604B4B24


def native_extra(image, request):
    require(sha(image) == MAIN_SHA, 'Requires exact original E120 main')
    require(len(request) == REQUEST_SIZE, 'Exact E120 request required')
    require(request[16] == 0 and struct.unpack_from('<H', request, 28)[0] in (0x100, 0x200),
            'Only reviewed ordinary source formats')
    original = bytearray(request)
    struct.pack_into('<I', original, 960, 0)
    result = call(image, SELECTOR, 0xF0, 24, {'a0': REQUEST},
                  [Region('extra_table_stock_request', REQUEST, original)])
    pointer = result['registers']['a0']
    require(BASE <= pointer <= BASE + len(image) - EXTRA_SIZE,
            'Native extra table is not in the pinned image')
    data = image[pointer-BASE:pointer-BASE+EXTRA_SIZE]
    return data, dict(native_selector=hex(SELECTOR), source=hex(pointer),
                     bytes=EXTRA_SIZE, sha256=sha(data))


def header(wb):
    pt.WitnessPreset('layout', wb=wb).validate()
    return struct.pack('<4sHHbbH', b'E2PR', VERSION, 12, *wb, 0)


def grain_header(gain):
    require(type(gain) is int and 0 <= gain <= 1024, 'Grain gain must be 0..1024')
    return struct.pack('<4s4H', b'E2GR', VERSION, 12, gain, 0)


def compile_payload(slot, descriptor, extra, color, tone, wb, grain=0):
    require(type(slot) is int and slot in pub.SLOTS, 'Not a selected native owner slot')
    require(len(descriptor) == 29 and len(extra) == EXTRA_SIZE and
            len(color) == pt.TABLE_BYTES and len(tone) == 512, 'Complete preset components required')
    pt.WitnessPreset('layout', wb=wb, tone=struct.unpack('<256H', tone)).validate()
    out = bytearray(SIZE)
    out[:29] = descriptor
    out[EXTRA_OFFSET:HEADER_OFFSET] = extra
    out[HEADER_OFFSET:HEADER_OFFSET+12] = header(wb)
    out[GRAIN_OFFSET:GRAIN_OFFSET+12] = grain_header(grain)
    out[TABLE_OFFSET:TABLE_OFFSET+len(color)] = color
    out[TONE_OFFSET:TONE_OFFSET+len(tone)] = tone
    struct.pack_into('<I', out, 8, slot+TONE_OFFSET)
    struct.pack_into('<I', out, 16, slot+TABLE_OFFSET)
    require(out[29:128] == extra and len(out) == SIZE, 'Layout overlap or extent mismatch')
    return bytes(out)


def audit(h, context, snapshot):
    """Additional native consumer after real binding/configuration; no pixels.

    Mutations below are bounded negative controls in emulator memory. Restore
    the source, request and companion before returning, including on failure.
    """
    s = h.s
    request = struct.unpack('<I', s.read(context+4, 4))[0]
    companion = struct.unpack('<I', s.read(context+12, 4))[0]
    nr = struct.unpack('<I', s.read(context+16, 4))[0]
    source = s.read(snapshot, SIZE)
    packet = s.read(request, 1116)
    previous = s.read(companion, 5624)
    original_context = s.read(context, 192)
    extra, provenance = native_extra(h.image, packet)
    require(source[29:128] == extra, 'Private snapshot did not preserve native extra table')
    results = {}
    try:
        for name in ('stock', 'v2', 'changed_wb', 'changed_grain', 'old_header_overlap'):
            s.write(companion, previous)
            s.write(snapshot, source)
            s.write(request, packet)
            # The cache probe has already configured this same companion. We
            # ask the additional builder to refresh it for each comparison.
            s.write(context+56, struct.pack('<I', 0xFFFFFFFF))
            if name == 'stock':
                s.write(request+960, bytes(4))
            elif name == 'changed_wb':
                s.write(snapshot+HEADER_OFFSET, header((7, -7)))
            elif name == 'changed_grain':
                s.write(snapshot+GRAIN_OFFSET, grain_header(1024))
            elif name == 'old_header_overlap':
                # Reproduce the old layout's metadata in native table bytes.
                s.write(snapshot+32, struct.pack('<4sHHbbH', b'E1PR', 1, 12, -2, 3, 0))
            h.invoke(0x604B4D25, 0xF0, 32, {'a0': context})
            results[name] = s.read(nr, 320)
        require(results['stock'] == results['v2'] == results['changed_wb'] == results['changed_grain'],
                'Private metadata changes unrelated native configuration')
        changes = [i for i,(a,b) in enumerate(zip(results['v2'], results['old_header_overlap'])) if a != b]
        require(changes, 'Old-header overlap counterexample did not trigger')
        return dict(passed=True, native_consumer='0x604b4d25', extra_table=provenance,
                    stock_matches_v2=True, wb_and_grain_metadata_do_not_change_extra_configuration=True,
                    old_header_overlap_changes_offsets=changes,
                    output_sha256={k:sha(v) for k,v in results.items()},
                    scope='Additional builder with explicit full comparison flags; no scheduler or pixel execution')
    finally:
        s.write(snapshot, source)
        s.write(request, packet)
        s.write(companion, previous)
        s.write(context, original_context)
