"""Relocatable in-RAM OEM recipe/consumer link; no firmware export."""
import argparse
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA
from e120_lab import preset_bind as tools
from e120_lab import preset_layout as layout
from e120_lab import preset_publication as pub
from e120_lab import preset_transport as transport
from e120_lab import pipeline_probe, initialization_probe
from e120_lab import oem_mode_recipe as oem
from e120_lab import native_marker_consumers as consumers
from e120_lab import job_owned_grain as grain
from e120_lab import job_lifecycle as life

START = 0x60662000
END = 0x60665000
NEXT = 0x60673000
DESCRIPTOR_A = 0x60662800
DESCRIPTOR_B = DESCRIPTOR_A + layout.SIZE
CODE_LIMIT = DESCRIPTOR_A
CTOR_APPEND = 0x60661FCC
CTOR_COUNT = 0x6006DA5C
LOADER_END = 0x60042041

SOURCES = (oem.ASM, consumers.ASM, grain.ASM, life.ASM,
           ROOT / 'e120_lab/asm/oem_generation_constructor.s')
RESERVE_ASM = ROOT / 'e120_lab/asm/oem_generation_reserve.s'
CACHE_ASM = ROOT / 'e120_lab/asm/oem_cache_force.s'
CACHE_HOOK = (0x60477961,'oem_bind_hook',bytes.fromhex('96f1d3504310'))
RESERVE_BASES = (0x60662A00, 0x60662A00 + layout.SIZE)
RESERVE_HOOKS = (
    (0x6047B7FE, 'oem_hsl_reserve', bytes.fromhex('2c0103dd1c0b0400a00c')),
    (0x6047B82C, 'oem_rgb_reserve', bytes.fromhex('2c0103ddee0a0400a00c')),
    (0x6047B85A, 'oem_tone_reserve', bytes.fromhex('2c0103ddc00a0400a00c')),
)
HOOKS = (
    (0x60485CF8, 'allocation_hook', bytes.fromhex('dde7d6b9ff0004')),
    (oem.KEY_CONVERTER, 'oem_key_hook', bytes.fromhex('4304fa00bc00')),
    (oem.PREPARE_SITE, 'oem_prepare_hook', bytes.fromhex('dd2f33f9fff064')),
    *consumers.SITES,
)


def _listing(path):
    rows = subprocess.check_output([str(tools.NM), '-n', str(path)], text=True)
    return {r.split()[2]: int(r.split()[0], 16)
            for r in rows.splitlines() if len(r.split()) == 3}


def _fixed_payloads(image, bases, reserve, cache_force):
    """Derive the exact A/B payloads used by oem_mode_recipe_probe."""
    helpers, _ = pipeline_probe.load_helpers(image)
    runtime, _ = initialization_probe.startup_data(image)
    presets = (
        (((2, 's', 17), (4, 'l', -17)), (-2, 3), 256),
        (((2, 's', -17), (4, 'l', 17)), (1, -1), 768),
    )
    payloads = []
    for index, (edits, wb, gain) in enumerate(presets):
        witness = transport.WitnessPreset(f'OEM-{index}', edits, wb)
        binding = transport.prepare(image, helpers, runtime, witness, 0, 0x200, index)
        tone = tuple(v + min(v, 1023-v) // (32 if index == 0 else 16)
                     for v in struct.unpack('<256H', binding['tone']))
        extra, _ = layout.native_extra(image, binding['base_request'])
        descriptor = binding['extras'][0].data
        color = binding['extras'][1].data
        slot = bases[index]
        raw = layout.compile_payload(pub.SLOTS[0], descriptor, extra, color,
                                     struct.pack('<256H', *tone), wb, gain)
        data = bytearray(raw)
        struct.pack_into('<I', data, 8, slot + layout.TONE_OFFSET)
        struct.pack_into('<I', data, 16, slot + layout.TABLE_OFFSET)
        for off in (4, 12, 20):
            data[off:off+4] = bytes(4)
        if reserve:
            # The OEM selector checks this magic before choosing the grain
            # route and before binding a recipe to the processing job.
            data[140:144] = bytes(4)
        payloads.append(bytes(data))
    require(len(payloads) == 2 and all(len(p) == layout.SIZE for p in payloads),
            'Fixed payload extent differs')
    require(payloads[0] != payloads[1], 'A/B payloads unexpectedly equal')
    return tuple(payloads)


def build(image, directory, *, reserve=False, cache_force=False):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 main required')
    require(not directory.exists(), 'Choose a new build directory')
    directory.mkdir(parents=True)
    objects = []
    require(not (reserve and cache_force),'Choose one initialization strategy')
    bases = RESERVE_BASES if reserve or cache_force else (DESCRIPTOR_A, DESCRIPTOR_B)
    sources = (*SOURCES[:-1], RESERVE_ASM if reserve else CACHE_ASM) if reserve or cache_force else SOURCES
    for index, source in enumerate(sources):
        obj = f'part{index}.o'
        subprocess.run([str(tools.AS), '-o', obj, str(source)], cwd=directory,
                       check=True, capture_output=True, text=True)
        objects.append(obj)
    defs = dict(
        native_slots=0x618471A8, marker_a=oem.MARKER_A, marker_b=oem.MARKER_B,
        recipe_a=bases[0], recipe_b=bases[1],
        native_key_resume=oem.KEY_TAIL, native_prepare=oem.PREPARE,
        descriptor_a_addr=bases[0], descriptor_b_addr=bases[1],
        owned_snapshot_get='marker_descriptor_get', native_malloc=life.MALLOC,
        native_config_resume=0x604B5015, native_mixer_resume=0x604ACC3E,
        native_prepare_reset=0x60482A9B, native_prepare_resume=0x604860ED,
        native_packer_resume=0x60486F69,
        native_rgb_generation=0x6047B80C, native_tone_generation=0x6047B83A,
        native_hsl_generation=0x6047B7DE,
    )
    if reserve:
        defs.update(native_unlock=0x604BC31D, hsl_resume=0x6047B808,
                    rgb_resume=0x6047B836, tone_resume=0x6047B864)
    if cache_force:
        defs['native_bind_resume'] = 0x60477967
    def fmt(value):
        return value if isinstance(value, str) else f'{value:#x}'
    command = [str(tools.LD), f'-Ttext={START:#x}',
               '--entry=oem_key_hook' if reserve or cache_force else '--entry=preset_registry_constructor',
               *[f'--defsym={k}={fmt(v)}' for k, v in defs.items()],
               '-o', 'oem-linked.elf', *objects]
    subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True)
    subprocess.run([str(tools.OBJCOPY), '-O', 'binary', '--only-section=.text',
                    'oem-linked.elf', 'oem-linked.bin'], cwd=directory,
                   check=True, capture_output=True, text=True)
    symbols = _listing(directory / 'oem-linked.elf')
    code = (directory / 'oem-linked.bin').read_bytes()
    require(START + len(code) <= bases[0] and bases[1] + layout.SIZE <= END,
            'Linked code or descriptor exceeds its assigned range')
    require(END < NEXT, 'Loader end crossed next section')
    payload_a, payload_b = _fixed_payloads(image, bases, reserve, cache_force)
    require(DESCRIPTOR_A % 16 == 0 and DESCRIPTOR_B > DESCRIPTOR_A,
            'Descriptor alignment/order invalid')
    return dict(code=code, symbols=symbols, bases=bases, reserve=reserve, cache_force=cache_force,payload_a=payload_a,
                payload_b=payload_b, code_sha256=sha(code),
                payload_a_sha256=sha(payload_a), payload_b_sha256=sha(payload_b))


def _patch_jump(out, image, address, symbol, expected):
    require(image[address-BASE:address-BASE+len(expected)] == expected,
            f'Original hook bytes differ at {address:#x}')
    require(symbol is not None, f'Missing linked symbol for {address:#x}')
    out[address-BASE:address-BASE+len(expected)] = (
        b'\xdc' + struct.pack('<i', symbol - address) +
        b'\xcb' * (len(expected) - 5))


def _patch_call(out, image, address, symbol, expected):
    require(image[address-BASE:address-BASE+len(expected)] == expected,
            f'Original call bytes differ at {address:#x}')
    frame = expected[5:]
    require(expected[0] == 0xdd and len(expected) >= 7,
            f'Expected native call ABI at {address:#x}')
    out[address-BASE:address-BASE+len(expected)] = (
        b'\xdd' + struct.pack('<i', symbol - address) + frame)


def _assert_target(data, address, symbol, mode, frame=b''):
    raw = data[address-BASE:address-BASE+5+len(frame)]
    require(raw[0] == (0xdd if mode == 'call' else 0xdc),
            f'Hook opcode mismatch at {address:#x}')
    target = address + int.from_bytes(raw[1:5], 'little', signed=True)
    require(target == symbol, f'Hook target mismatch at {address:#x}')
    if mode == 'call':
        require(raw[5:] == frame, f'Hook ABI/frame mismatch at {address:#x}')


def candidate(image, built):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 main required')
    code, symbols = built['code'], built['symbols']
    base_a, base_b = built['bases']
    out = bytearray(image)
    require(image[START-BASE:END-BASE] == bytes([0xff]) * (END-START),
            'Original section range is not fill')
    require(image[LOADER_END-BASE:LOADER_END-BASE+4] == struct.pack('<I', START),
            'Original loader endpoint differs')
    struct.pack_into('<I', out, LOADER_END-BASE, END)
    require(image[CTOR_APPEND-BASE:CTOR_APPEND-BASE+4] == b'\xff' * 4,
            'Constructor append is not empty')
    require(image[CTOR_COUNT-BASE-2:CTOR_COUNT-BASE+4] == b'\xfc\xce' + struct.pack('<I', 44),
            'Original constructor count differs')
    if not (built['reserve'] or built['cache_force']):
        struct.pack_into('<I', out, CTOR_APPEND-BASE, symbols['preset_registry_constructor'])
        struct.pack_into('<I', out, CTOR_COUNT-BASE, 48)
    # Exact 10-byte allocation guard: preserve the original call ABI while
    # changing only its requested job size and target.
    allocation_guard = bytes.fromhex('2c283adde7d6b9ff0004')
    require(image[0x60485CF5-BASE:0x60485CF5-BASE+10] == allocation_guard,
            'Original allocation guard differs')
    struct.pack_into('<h', out, 0x60485CF6-BASE, life.JOB_BYTES + 32)
    _patch_call(out, image, 0x60485CF8, symbols['allocation_hook'],
                allocation_guard[3:])
    _patch_jump(out, image, oem.KEY_CONVERTER, symbols['oem_key_hook'],
                bytes.fromhex('4304fa00bc00'))
    _patch_call(out, image, oem.PREPARE_SITE, symbols['oem_prepare_hook'],
                bytes.fromhex('dd2f33f9fff064'))
    jumps = (*consumers.SITES, *RESERVE_HOOKS) if built['reserve'] else (
        (*consumers.SITES,CACHE_HOOK) if built['cache_force'] else consumers.SITES)
    for address, name, expected in jumps:
        _patch_jump(out, image, address, symbols[name], expected)
    out[START-BASE:END-BASE] = bytes([0xff]) * (END-START)
    out[START-BASE:START-BASE+len(code)] = code
    out[base_a-BASE:base_a-BASE+layout.SIZE] = built['payload_a']
    out[base_b-BASE:base_b-BASE+layout.SIZE] = built['payload_b']
    allowed = set(range(START-BASE, END-BASE))
    # The prior lifecycle candidate reserves the 32-byte job tail; retain
    # those two size-operand bytes while replacing its standalone call target.
    allowed.update(range(LOADER_END-BASE, LOADER_END-BASE+4))
    if not (built['reserve'] or built['cache_force']):
        allowed.update(range(CTOR_APPEND-BASE, CTOR_APPEND-BASE+4))
        allowed.update(range(CTOR_COUNT-BASE, CTOR_COUNT-BASE+4))
    for address, _, expected in (*HOOKS, *(RESERVE_HOOKS if built['reserve'] else ()),
                                 *((CACHE_HOOK,) if built['cache_force'] else ())):
        allowed.update(range(address-BASE, address-BASE+len(expected)))
    allowed.update(range(0x60485CF5-BASE, 0x60485CF5-BASE+10))
    # Read back every final target and ABI before returning the candidate.
    _assert_target(out, 0x60485CF8, symbols['allocation_hook'], 'call', allocation_guard[8:])
    _assert_target(out, oem.KEY_CONVERTER, symbols['oem_key_hook'], 'jump')
    _assert_target(out, oem.PREPARE_SITE, symbols['oem_prepare_hook'], 'call', bytes((0xF0, 100)))
    for address, name, expected in jumps:
        _assert_target(out, address, symbols[name], 'jump')
    changed = [i for i, (a, b) in enumerate(zip(image, out)) if a != b]
    require(set(changed) <= allowed, 'Candidate escaped strict allowlist')
    return bytes(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    image = select_e120(args.stock.read_bytes())[1][0].payload
    built = build(image, args.out / 'build')
    patched = candidate(image, built)
    report = dict(build_completed=True, native_boot_run=False,
                  start=hex(START), end=hex(END), code_bytes=len(built['code']),
                  descriptor_a=hex(DESCRIPTOR_A), descriptor_b=hex(DESCRIPTOR_B),
                  candidate_main_sha256=sha(patched), **
                  {k: v for k, v in built.items() if k.endswith('sha256')})
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
