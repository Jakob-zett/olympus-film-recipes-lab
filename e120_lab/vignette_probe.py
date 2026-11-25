"""Emulator check of the E120 vignette (shading) mask generators against their curve data.

SPDX-License-Identifier: MIT
Runs the original mask code of the exact E-M10 II 1.4 main in the MN103 emulator: the generic
wrapper 0x6046E599 (curve pointer in a1), the curve selector 0x6046E5F4 (d0 = 0..3) and the ART
radial mask 0x6046E622 (curve chosen by ID). Each curve table is replaced in host memory by
scaled copies (what a plugin would write): no vignette, stock, stronger. Also lists the static
facts: the eight curves, the ART key hash table 0x605F925C and the curve choice per ID.
No camera, no firmware file, no pixel pipeline beyond the mask itself.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, STACK, SAVED, Region, execute

CURVES = [0x605D6464 + 128 * i for i in range(8)]
BITS = 0x605D6864
WRAPPER, SELECTOR, RADIAL, GENERATOR = 0x6046E599, 0x6046E5F4, 0x6046E622, 0x6046E42C
ART_TABLE, ART_TABLE_END, ART_BASE = 0x605F925C, 0x605F945C, 0x01010063
STRUCT, BUFFER, SCRATCH = 0x1C000000, 0x1C100000, 0x1C200000
BUF_BYTES = 0x10000
# Fixture model of the pool allocator: the generator takes 8320 bytes of scratch (0x600233DF) and
# gives them back (0x6002341E). Both entries return a fixed scratch block / nothing; the mask
# arithmetic itself stays original code.
ALLOC, FREE = 0x600233DF, 0x6002341E
ALLOC_STUB = b'\xfc\xdc' + struct.pack('<I', SCRATCH) + b'\xdf\x00\x04'   # mov SCRATCH,a0; ret [],4
FREE_STUB = b'\xdf\x00\x04'                                              # ret [],4


def curve(image, address):
    return list(struct.unpack_from('<64H', image, address - BASE))


def scaled(values, k):
    """What the plugin writes: the darkening (1024 - v) times k, clamped (k 0 = no vignette)."""
    return [max(0, min(1024, round(1024 - k * (1024 - v)))) for v in values]


def run(image, address, mask, frame, registers, struct_bytes):
    code = b'\xdd' + struct.pack('<i', address - CALLER) + bytes((mask, frame))
    initial = dict(SAVED, pc=CALLER, sp=SP, psw=0)
    initial.update(registers)
    image = bytearray(image)
    image[ALLOC - BASE:ALLOC - BASE + len(ALLOC_STUB)] = ALLOC_STUB
    image[FREE - BASE:FREE - BASE + len(FREE_STUB)] = FREE_STUB
    result = execute([Region('main', BASE, bytes(image), 'rx'),
                      Region('scratch', SCRATCH, bytes(0x4000), 'rw'), Region('caller', CALLER, code, 'rx'),
                      Region('stack', STACK, bytes(0x10000), 'rw'),
                      Region('struct', STRUCT, struct_bytes, 'rw'),
                      Region('buffer', BUFFER, bytes([0xA5]) * BUF_BYTES, 'rw', capture=True)],
                     initial, CALLER + 7, limit=20_000_000)
    require(result['status'] == 'returned', f"Mask call stopped: {result['status']}, {result.get('fault')}")
    require(result['registers']['sp'] == SP, 'Stack not restored')
    buf = bytes.fromhex(next(r['hex'] for r in result['memory'] if r['name'] == 'buffer'))
    return buf, result['registers']['d0']


def mask_stats(buf, w, h):
    used = max(i for i in range(len(buf)) if buf[i] != 0xA5) + 1
    n = w * h
    require(used <= 2 * n, 'Mask wrote outside w x h u16')
    m = struct.unpack_from(f'<{n}H', buf)
    rows = [m[y * w:(y + 1) * w] for y in range(h)]
    return dict(bytes_written=used, centre=rows[h // 2][w // 2], corner=rows[0][0],
                edge_mid=rows[h // 2][0], minimum=min(m), maximum=max(m),
                diagonal=[rows[i][i] for i in range(0, min(w, h) // 2 + 1, max(1, min(w, h) // 16))],
                sha=sha(bytes(buf[:2 * n]))[:16])


def wrapper_case(image, curve_addr, w, h):
    s = bytearray(16)
    struct.pack_into('<I5H', s, 0, BUFFER, w, h, w, h, 0)
    buf, d0 = run(image, WRAPPER, 0xF0, 28, {'a0': STRUCT, 'a1': curve_addr}, bytes(s))
    return dict(result=d0, **mask_stats(buf, w, h))


def radial_case(image, ident, geometry):
    s = bytearray(16)
    struct.pack_into('<I5H', s, 0, BUFFER, *geometry, ident)
    buf, d0 = run(image, RADIAL, 0xF0, 36, {'a0': STRUCT}, bytes(s))
    return dict(result=d0, **mask_stats(buf, 128, 128))


def art_ids(image):
    """ART key (b0<<24|b1<<16|u16) -> ID from the hash table rows and their 'mov imm,d0' stubs."""
    rows = []
    for at in range(ART_TABLE, ART_TABLE_END, 8):
        key, target = struct.unpack_from('<2I', image, at - BASE)
        if not key:
            continue
        op = image[target - BASE:target - BASE + 3]
        if op[0] == 0x2C:                       # mov imm16,d0 (2c lo hi)
            ident = op[1] | op[2] << 8
        elif op[0] == 0x80:                     # mov imm8,d0 (80 ii)
            ident = op[1]
        else:
            ident = None
        bits = struct.unpack_from('<4I', image, BITS - BASE)
        alt = ident is not None and 0 < ident <= 128 and bits[(ident - 1) // 32] >> ((ident - 1) % 32) & 1
        rows.append(dict(row=hex(at), key=hex(key + ART_BASE), stub=hex(target), id=ident,
                         curve=hex(CURVES[7] if alt else CURVES[6])))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--stock', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    _, blocks = select_e120(a.stock.read_bytes())
    stock = bytes(blocks[0].payload)
    require(sha(stock) == MAIN_SHA, 'Needs E120 build 1400')
    report = dict(main_sha256=sha(stock), curves=[], selector=[], wrapper=[], radial=[], art_ids=art_ids(stock))
    for c in CURVES:
        v = curve(stock, c)
        report['curves'].append(dict(address=hex(c), first=v[:8], samples=v[::8], zero_from=next(
            (i for i, x in enumerate(v) if x == 0), None)))
    # Selector: d0 0..3 picks a curve, the 96 x 96 bank of 0x6046E0AB.
    for sel in range(4):
        s = bytearray(16)
        struct.pack_into('<I5H', s, 0, BUFFER, 96, 96, 96, 96, 0)
        buf, d0 = run(stock, SELECTOR, 0x00, 4, {'a0': STRUCT, 'd0': sel}, bytes(s))
        report['selector'].append(dict(d0=sel, result=d0, **mask_stats(buf, 96, 96)))
    # Wrapper and radial mask with the curve data replaced: k 0 (none), 1 (stock), 2 (stronger).
    for c in (0x605D66E4, 0x605D64E4):
        for k in (0.0, 0.5, 1.0, 2.0):
            image = bytearray(stock)
            struct.pack_into('<64H', image, c - BASE, *scaled(curve(stock, c), k))
            changed = [i for i in range(len(stock)) if stock[i] != image[i]]
            require(all(c - BASE <= i < c - BASE + 128 for i in changed), 'Only the curve may change')
            report['wrapper'].append(dict(curve=hex(c), k=k, changed_bytes=len(changed),
                                          **wrapper_case(bytes(image), c, 96, 96)))
    for ident, c in ((6, 0x605D6764), (19, 0x605D6764), (3, 0x605D67E4)):
        for geometry in ((128, 128, 128, 128), (4, 4, 3, 3)):
            for k in (0.0, 1.0, 2.0):
                image = bytearray(stock)
                struct.pack_into('<64H', image, c - BASE, *scaled(curve(stock, c), k))
                report['radial'].append(dict(id=ident, curve=hex(c), geometry=geometry, k=k,
                                             **radial_case(bytes(image), ident, geometry)))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    for r in report['selector'] + report['wrapper'] + report['radial']:
        print({k: r[k] for k in r if k in ('d0', 'curve', 'id', 'geometry', 'k', 'centre', 'edge_mid',
                                             'corner', 'minimum', 'bytes_written')})


if __name__ == '__main__':
    main()
