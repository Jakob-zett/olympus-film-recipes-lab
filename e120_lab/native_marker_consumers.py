"""Build fixed marker consumers: native tags, WB, request binding and grain.

This library emits lab-only code and a patched in-memory image. The connected
native_marker_recipe_probe supplies initialization and native execution proof.
No SourceOwner or per-image recipe heap allocation is introduced.
SPDX-License-Identifier: MIT
"""
import argparse
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA
from e120_lab import preset_layout as layout, preset_publication as pub
from e120_lab import preset_transport as pt
from e120_lab import preset_bind as tools
from e120_lab import job_owned_grain as grain

CODE = 0x1B800000
DESCRIPTOR_A, DESCRIPTOR_B = pub.SLOTS[:2]
MARKER_A = 0xE120FE01
MARKER_B = 0xE120FD02
ASM = ROOT / 'e120_lab/asm/native_marker_consumers.s'
SITES = (*grain.SITES,
    (0x604860E4,'marker_prepare_hook',bytes.fromhex('422cf1e0cdb3c9a00c')),
    (0x60486F63,'marker_packer_hook',bytes.fromhex('96f1d3949f24')))


def build(image, out):
    """Build linked consumers without emitting an installable firmware file."""
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 required')
    out.mkdir(parents=True, exist_ok=False)
    for command in (
        [str(tools.AS), '-o', 'consumers.o', str(ASM)],
        [str(tools.AS), '-o', 'grain.o', str(ROOT/'e120_lab/asm/job_owned_grain.s')],
        [str(tools.LD), f'-Ttext={CODE:#x}', '--entry=marker_descriptor_get',
         'consumers.o', 'grain.o',
         f'--defsym=marker_a={MARKER_A:#x}', f'--defsym=marker_b={MARKER_B:#x}',
         f'--defsym=descriptor_a_addr={DESCRIPTOR_A:#x}',
         f'--defsym=descriptor_b_addr={DESCRIPTOR_B:#x}',
         '--defsym=owned_snapshot_get=marker_descriptor_get',
         '--defsym=native_config_resume=0x604B5015',
         '--defsym=native_mixer_resume=0x604ACC3E',
         '--defsym=native_prepare_reset=0x60482A9B',
         '--defsym=native_prepare_resume=0x604860ED',
         '--defsym=native_packer_resume=0x60486F69',
         '--defsym=native_rgb_generation=0x6047B80C',
         '--defsym=native_tone_generation=0x6047B83A',
         '--defsym=native_hsl_generation=0x6047B7DE',
         '-o', 'consumers.elf'],
        [str(tools.OBJCOPY), '-O', 'binary', '--only-section=.text',
         'consumers.elf', 'consumers.bin'],
    ):
        subprocess.run(command, cwd=out, check=True, capture_output=True, text=True)
    listing = subprocess.check_output([str(tools.NM), '-n', 'consumers.elf'], cwd=out, text=True)
    symbols = {row.split()[2]: int(row.split()[0], 16)
               for row in listing.splitlines() if len(row.split()) == 3}
    code = (out / 'consumers.bin').read_bytes()
    require(symbols['marker_consumers_end'] - CODE < len(code) and
            symbols.get('grain_code_end', CODE) - CODE == len(code),
            'Linked consumer/grain extent differs')
    return code, symbols


def candidate(image, prior_image, symbols):
    require(sha(image) == MAIN_SHA,'Exact E120 1.4 required')
    out = bytearray(prior_image)
    for at,name,expected in SITES:
        require(image[at-BASE:at-BASE+len(expected)] == expected,'Consumer hook bytes differ')
        out[at-BASE:at-BASE+len(expected)] = b'\xdc'+struct.pack('<i',symbols[name]-at)+b'\xcb'*(len(expected)-5)
    return bytes(out)


def immutable_descriptor(address, descriptor, extra, color, tone, wb, grain):
    """Compile one fixed descriptor and relocate only its internal LUT pointers.

    Selector-derived components start with empty generation fields. The native
    initializer supplies the three IDs; only then may the payload be made
    read-only. Returned bytes are explicit lab fixtures, not camera placement.
    """
    require(address in (DESCRIPTOR_A, DESCRIPTOR_B), 'Only fixed A/B fixtures')
    require(len(descriptor) == 29 and len(extra) == layout.EXTRA_SIZE and
            len(color) == pt.TABLE_BYTES and len(tone) == 512,
            'Descriptor components incomplete')
    require(all(descriptor[n:n+4] == bytes(4) for n in (4,12,20)),
            'Generation fields must start empty for native initialization')
    payload = bytearray(layout.compile_payload(pub.SLOTS[0], descriptor, extra,
                                                color, tone, wb, grain))
    struct.pack_into('<I', payload, 8, address + layout.TONE_OFFSET)
    struct.pack_into('<I', payload, 16, address + layout.TABLE_OFFSET)
    return bytes(payload)


def fixed_descriptors(payload_a, payload_b):
    """Return immutable marker map; reject accidental aliasing or mutation."""
    require(len(payload_a) == layout.SIZE and len(payload_b) == layout.SIZE,
            'Fixed descriptors must be 4184 bytes')
    require(payload_a != payload_b, 'A/B fixtures must differ')
    return {MARKER_A: bytes(payload_a), MARKER_B: bytes(payload_b)}


def marker_descriptor(marker):
    return {MARKER_A: DESCRIPTOR_A, MARKER_B: DESCRIPTOR_B}.get(marker, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    image = select_e120(args.stock.read_bytes())[1][0].payload
    code, symbols = build(image, args.out / 'build')
    report = dict(build_completed=True, native_execution_tested=False,
                  code_bytes=len(code), code_sha256=sha(code),
                  markers={hex(MARKER_A): hex(DESCRIPTOR_A), hex(MARKER_B): hex(DESCRIPTOR_B)},
                  camera_accessed=False, firmware_exported=False,
                  old_source_owner_used=False, old_history_used=False,
                  native_probe='e120_lab.native_marker_recipe_probe',
                  symbols={key: hex(value) for key, value in symbols.items()})
    (args.out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({"build_completed": True, "native_execution_tested": False, "code_bytes": len(code)}))


if __name__ == '__main__':
    main()
