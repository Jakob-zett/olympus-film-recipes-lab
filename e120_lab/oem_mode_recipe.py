"""Lab-only OEM metadata marker bridge for two fixed native definitions."""
import argparse
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, sha
from e120_lab.native_probe import BASE, MAIN_SHA
from e120_lab import preset_bind as toolchain
from e120_lab import preset_publication as pub

CODE = 0x1B700000
KEY_CONVERTER = 0x604F777C
KEY_TAIL = 0x604F7782
PREPARE_SITE = 0x604F2DB5
PREPARE = 0x604860E4
ASM = ROOT / 'e120_lab/asm/oem_mode_recipe.s'
SLOTS = 0x618471A8
MARKER_A, MARKER_B, NEUTRAL = 0xE120FE01, 0xE120FD02, 0xE120FF00


def listing(path):
    rows = subprocess.check_output([str(toolchain.NM), '-n', str(path)], text=True)
    return {r.split()[2]: int(r.split()[0], 16)
            for r in rows.splitlines() if len(r.split()) == 3}


def build(image, directory):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 main required')
    require(not directory.exists(), 'Choose a new build directory')
    directory.mkdir(parents=True)
    commands = (
        [str(toolchain.AS), '-o', 'oem.o', str(ASM)],
        [str(toolchain.LD), f'-Ttext={CODE:#x}', '--entry=oem_key_hook',
         f'--defsym=native_slots={SLOTS:#x}',
         f'--defsym=recipe_a={pub.SLOTS[0]:#x}',
         f'--defsym=recipe_b={pub.SLOTS[1]:#x}',
         f'--defsym=marker_a={MARKER_A:#x}',
         f'--defsym=marker_b={MARKER_B:#x}',
         f'--defsym=native_key_resume={KEY_TAIL:#x}',
         f'--defsym=native_prepare={PREPARE:#x}',
         '-o', 'oem.elf', 'oem.o'],
        [str(toolchain.OBJCOPY), '-O', 'binary', '--only-section=.text',
         'oem.elf', 'oem.bin'],
    )
    for command in commands:
        subprocess.run(command, cwd=directory, check=True,
                       capture_output=True, text=True)
    symbols = listing(directory / 'oem.elf')
    code = (directory / 'oem.bin').read_bytes()
    require(symbols['oem_mode_recipe_end'] - CODE == len(code),
            'OEM bridge extent differs from linked text')
    require(CODE <= symbols['oem_key_hook'] < CODE + len(code) and
            CODE <= symbols['oem_prepare_hook'] < CODE + len(code),
            'OEM entrypoint outside lab code')
    return code, symbols


def candidate(image, prior_image, symbols):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 main required')
    require(len(prior_image) == len(image), 'Prior candidate length differs')
    require(CODE <= symbols['oem_key_hook'] < CODE + 0x10000 and
            CODE <= symbols['oem_prepare_hook'] < CODE + 0x10000,
            'Unreviewed OEM entrypoint')
    out = bytearray(prior_image)
    key_expected = bytes.fromhex('4304fa00bc00')
    require(prior_image[KEY_CONVERTER-BASE:KEY_CONVERTER-BASE+6] == key_expected,
            'Original key converter prefix differs')
    out[KEY_CONVERTER-BASE:KEY_CONVERTER-BASE+6] = (
        b'\xdc' + struct.pack('<i', symbols['oem_key_hook'] - KEY_CONVERTER) + b'\xcb')
    prepare_expected = bytes.fromhex('dd2f33f9fff064')
    require(prior_image[PREPARE_SITE-BASE:PREPARE_SITE-BASE+7] == prepare_expected,
            'Original converter Prepare call differs')
    out[PREPARE_SITE-BASE:PREPARE_SITE-BASE+7] = (
        b'\xdd' + struct.pack('<i', symbols['oem_prepare_hook'] - PREPARE_SITE) +
        bytes((0xF0, 100)))
    allowed = (set(range(KEY_CONVERTER-BASE, KEY_CONVERTER-BASE+6)) |
               set(range(PREPARE_SITE-BASE, PREPARE_SITE-BASE+7)))
    changed = [i for i, (a, b) in enumerate(zip(prior_image, out)) if a != b]
    require(set(changed) <= allowed, 'OEM candidate changed bytes outside two sites')
    return bytes(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--prior', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    image = args.image.read_bytes()
    code, symbols = build(image, args.out / 'build')
    patched = candidate(image, args.prior.read_bytes(), symbols)
    report = dict(build_completed=True, code_bytes=len(code), code_sha256=sha(code),
                  key_converter=hex(KEY_CONVERTER), prepare_site=hex(PREPARE_SITE),
                  slots=hex(SLOTS), marker_a=hex(MARKER_A), marker_b=hex(MARKER_B),
                  neutral=hex(NEUTRAL), candidate_main_sha256=sha(patched),
                  native_runs=False, camera_accessed=False,
                  source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes())
                                 for p in (Path(__file__), ASM)})
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
