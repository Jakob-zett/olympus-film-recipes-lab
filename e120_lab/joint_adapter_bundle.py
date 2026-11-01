"""Joint in-RAM E120 link of the reviewed bundle and Myset adapters.

This module creates a candidate from the exact E120 1.4 main payload.  It
links the complete bundle, embedded startup, and the early/late/return
adapters into one section-3 image, while keeping the adapters uninstalled at
all camera/UI call sites.  It never writes an update file or camera storage.
"""
import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA
from e120_lab import complete_bundle as bundle
from e120_lab import baseline_seed, recipe_bank, expanded_bundle
import penf_emulator
from e120_lab import job_lifecycle as life
from e120_lab import preset_bind as build_tools
from e120_lab import myset_early_adapter as early
from e120_lab import myset_late_adapter as late
from e120_lab import myset_return_adapter as returning

END = 0x60666000
NEXT = 0x60673000
REGISTRY_BYTES = bundle.REGISTRY_BYTES
RUNTIME_BYTES = 32
REGISTRY = END - REGISTRY_BYTES - RUNTIME_BYTES
RUNTIME = END - RUNTIME_BYTES

# Descending storage layout.  The two 16-byte records are 16-byte aligned;
# the 4-byte lock is 4-byte aligned.  A small alignment gap before REGISTRY is
# intentional and remains declared storage, not code.
EARLY_HANDOFF = 0x606657C0
RETURN_HISTORY = 0x606657D0
RETURN_BUSY = 0x606657E0
BANK_BYTES = 1984
BANK = 0x60665000
SEED_BYTES = 1116
SEED = BANK - SEED_BYTES

STARTUP = ROOT / 'e120_lab/asm/preset_embedded_start.s'
ADAPTERS = (early.ASM, late.ASM, returning.ASM,
            ROOT/'e120_lab/asm/myset_bank_guard.s', ROOT/'e120_lab/asm/myset_restore_adapter.s',
            ROOT/'e120_lab/asm/myset_bank_save_adapter.s',ROOT/'e120_lab/asm/myset_normal_apply.s')
SOURCES = (*bundle.SOURCES, STARTUP, *ADAPTERS)


def defs(image, symbols):
    """Link definitions; adapter targets are real native or linked symbols."""
    d = dict(
        native_malloc=life.MALLOC, native_free=life.FREE,
        native_acquire=0x604831A1, native_release=0x604831AB,
        native_packer_resume=0x60486F69, native_rgb_generation=0x6047B80C,
        native_tone_generation=0x6047B83A, native_hsl_generation=0x6047B7DE,
        native_main_start=BASE, native_last_curve=BASE + len(image) - 512,
        native_config_resume=0x604B5015, native_mixer_resume=0x604ACC3E,
        original_prepare=life.PREPARE, capture_registry=REGISTRY,
        native_metadata_new_resume=0x6022E181,
        native_metadata_free_resume=0x6022E759,
        native_public_set=0x6029C270, native_public_get=0x6029C1EF,
        native_metadata_get=0x6022E4A7, native_record_get=0x60076B84,
        native_setter_resume=0x6029C275, native_producer_resume=0x60237CE7,
        native_select=0x604831B5, native_publish=0x60483209,
        native_open=0x60564829, native_close=0x60564832,
        native_read=0x605649BB, native_seek=0x60564AB4,
        native_tell=0x60564A4A, native_main_end=BASE + len(image),
        native_rgb_select=0x604B8098, native_hsl_select=0x604B8F1A,
        native_extra_select=0x604B4B24, native_control_select=0x604B8B8E,
        native_tone_select=0x604B9E61, runtime_storage=RUNTIME,
        native_owner_create=0x60482F13, native_owner_destroy=0x60483148,
        native_write_inhibit=0x61874628,
        # Actual native adapter targets (not 0x1D laboratory addresses).
        original_early_core=0x602991F1,
        original_late_dispatch=0x6077CD34, original_shortcut_core=0x60299225,
        native_shortcut_flag=0x615E3C70,native_restore_vtable=0x60B9483C,
        original_bank_save=0x602CB9E9,original_normal_core=0x602992E7,
        native_current_get=0x602CB5F2,native_mcon_vtable=0x60B9483C,
        native_saved_bank_pointer=0x61871804, native_current_bank_pointer=0x61871808,
        adapter_busy=EARLY_HANDOFF,
        return_history=RETURN_HISTORY, return_busy=RETURN_BUSY,
        return_registry=REGISTRY, return_runtime=RUNTIME,
    )
    return d


def _assemble_link(image, work, baseline_symbols):
    objects = []
    for i, source in enumerate(SOURCES):
        obj = f'part{i}.o'
        subprocess.run([str(build_tools.AS), '-o', obj, str(source)], cwd=work,
                       check=True, capture_output=True, text=True)
        objects.append(obj)

    bank_raw = _fixture_bank()
    bank_source = work / 'embedded_data.s'
    lines = ['.section .bank,"a"', '.global embedded_recipe_bank',
             'embedded_recipe_bank:']
    for i in range(0, len(bank_raw), 16):
        lines.append('  .byte ' + ','.join(f'0x{x:02x}' for x in bank_raw[i:i+16]))
    seed = baseline_seed.selector_seed()
    lines += ['.section .seed,"a"', '.global embedded_selector_seed',
              'embedded_selector_seed:']
    for i in range(0, len(seed), 16):
        lines.append('  .byte ' + ','.join(f'0x{x:02x}' for x in seed[i:i+16]))
    bank_source.write_text('\n'.join(lines) + '\n')
    subprocess.run([str(build_tools.AS), '-o', 'embedded_data.o', str(bank_source)],
                   cwd=work, check=True, capture_output=True, text=True)
    objects.append('embedded_data.o')

    common = [f'-Ttext={bundle.EXTENSION:#x}',
              f'--section-start=.bank={BANK:#x}',
              f'--section-start=.seed={SEED:#x}', '--entry=preset_registry_constructor']
    # These are real symbols supplied by the linked runtime/startup objects;
    # do not replace them with laboratory entrypoints via --defsym.
    link_defs = defs(image, {})
    for linked_name in ('preset_runtime_prepare_owned', 'preset_runtime_finish',
                        'preset_embedded_start'):
        link_defs.pop(linked_name, None)
    command = [str(build_tools.LD), *common,
               *[f'--defsym={k}={v:#x}' for k, v in link_defs.items()],
               '--defsym=owned_snapshot_get=snapshot_get',
               '--defsym=prior_auto_prepare=auto_prepare', '-o', 'joint.elf',
               *objects]
    subprocess.run(command, cwd=work, check=True, capture_output=True, text=True)
    symbols = bundle.listing(work / 'joint.elf')
    # Every pre-existing section-3 function entry remains fixed.  Linker end
    # markers and relocated storage are deliberately excluded from this audit.
    for name, address in baseline_symbols.items():
        if (name.isidentifier() and bundle.EXTENSION <= address < 0x60664000 and name not in (
                'capture_registry', 'runtime_storage', '___ctors', '___ctors_end',
                '___dtors', '___dtors_end', '__bss_start', '_edata', '_end',
                'runtime_end')):
            require(symbols.get(name) == address,
                    f'Original function entry moved: {name} '
                    f'{address:#x}->{symbols.get(name)!r}')

    subprocess.run([str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.text',
                    'joint.elf', 'joint.bin'], cwd=work, check=True,
                   capture_output=True, text=True)
    subprocess.run([str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.bank',
                    'joint.elf', 'bank.bin'], cwd=work, check=True,
                   capture_output=True, text=True)
    subprocess.run([str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.seed',
                    'joint.elf', 'seed.bin'], cwd=work, check=True,
                   capture_output=True, text=True)
    code = (work / 'joint.bin').read_bytes()
    require((work / 'bank.bin').read_bytes() == bank_raw, 'Bank extraction mismatch')
    require((work / 'seed.bin').read_bytes() == seed, 'Seed extraction mismatch')
    symbols = bundle.listing(work / 'joint.elf')
    require(bundle.EXTENSION + len(code) <= SEED, 'Joint code overlaps selector seed')
    require(symbols['embedded_recipe_bank'] == BANK and
            symbols['embedded_selector_seed'] == SEED, 'Data placement mismatch')
    return code, bank_raw, seed, symbols


def _fixture_bank():
    # Keep the already qualified startup witness; avoid silently neutralizing
    # WB and HSL when combining the adapters.
    return expanded_bundle.fixture_bank(startup=True)


def _link_gates(image, work, symbols):
    gate_defs = dict(native_section_ready=0x60041F97, runtime_storage=RUNTIME,
                     image_registry_entry=symbols['image_registry_entry'],
                     native_setter_resume=0x6029C275,
                     native_producer_resume=0x60237CE7,
                     native_metadata_new_resume=0x6022E181,
                     native_metadata_free_resume=0x6022E759,
                     selected_setter=symbols['selection_setter_hook'],
                     selected_producer=symbols['selection_producer_hook'],
                     selected_metadata_new=symbols['image_metadata_new_hook'],
                     selected_metadata_free=symbols['image_metadata_free_hook'])
    subprocess.run([str(build_tools.AS), '-o', 'gates.o', str(bundle.GATE_ASM)],
                   cwd=work, check=True, capture_output=True, text=True)
    subprocess.run([str(build_tools.LD), f'-Ttext={bundle.GATE_START:#x}',
                    '--entry=gate_setter',
                    *[f'--defsym={k}={v:#x}' for k, v in gate_defs.items()],
                    '-o', 'gates.elf', 'gates.o'], cwd=work, check=True,
                   capture_output=True, text=True)
    subprocess.run([str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.text',
                    'gates.elf', 'gates.bin'], cwd=work, check=True,
                   capture_output=True, text=True)
    gates = (work / 'gates.bin').read_bytes()
    gate_symbols = bundle.listing(work / 'gates.elf')
    require(bundle.GATE_START + len(gates) <= bundle.GATE_LIMIT,
            'Readiness gates exceed section-2 space')
    return gates, gate_symbols


def build_candidate(stock, out, *, return_artifacts=False):
    engine = Path(penf_emulator.ENGINE)
    engine_sha = sha(engine.read_bytes())
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 main required')
    require(struct.unpack_from('<I',image,0x60B9483C+52-BASE)[0]==0x608F8BA2 and
            image[0x608F8BA5-BASE:0x608F8BAD-BASE] ==
            b'\0\xdd'+struct.pack('<i',0x60299225-0x608F8BA6)+bytes((0xC0,16)),
            'Original restore virtual-slot/core contract differs')
    require(struct.unpack_from('<I',image,0x60B9483C+48-BASE)[0]==0x608F8B84 and
            image[0x608F8B88-BASE:0x608F8B8F-BASE] ==
            b'\xdd'+struct.pack('<i',0x602992E7-0x608F8B88)+bytes((0xC0,20)),
            'Original normal virtual-slot/core contract differs')
    with tempfile.TemporaryDirectory(prefix='e120-joint-') as t:
        work = Path(t) / 'link'; work.mkdir()
        baseline_dir = Path(t) / 'baseline'
        baseline = bundle.build(image, baseline_dir)
        code, bank_raw, seed, symbols = _assemble_link(image, work, baseline[1])
        gates, gate_symbols = _link_gates(image, work, symbols)
        require(all(gate_symbols[n] == baseline[3][n] for _, n, _, _ in bundle.GATE_SITES),
                'Readiness gate entry offset changed')
        require(REGISTRY + REGISTRY_BYTES == RUNTIME and RUNTIME + RUNTIME_BYTES == END,
                'Registry/runtime contract changed')
        regions = [(bundle.EXTENSION, len(code)), (SEED, len(seed)),
                   (BANK, len(bank_raw)), (EARLY_HANDOFF, 16),
                   (RETURN_HISTORY, 16), (RETURN_BUSY, 4),
                   (REGISTRY, REGISTRY_BYTES), (RUNTIME, RUNTIME_BYTES)]
        require(all(a + width <= b for (a, width), (b, _) in zip(regions, regions[1:])),
                'Joint regions overlap')
        require(image[bundle.EXTENSION-BASE:END-BASE] == b'\xff' * (END-bundle.EXTENSION),
                'Original joint extent is not fill; physical ownership remains unproved')
        base_candidate = bundle.candidate(image, baseline)
        candidate = bytearray(base_candidate)
        candidate[bundle.EXTENSION-BASE:END-BASE] = b'\xff' * (END - bundle.EXTENSION)
        candidate[bundle.EXTENSION-BASE:bundle.EXTENSION-BASE+len(code)] = code
        candidate[bundle.GATE_START-BASE:bundle.GATE_START-BASE+len(gates)] = gates
        candidate[SEED-BASE:BANK-BASE] = seed
        candidate[BANK-BASE: BANK-BASE+len(bank_raw)] = bank_raw
        candidate[BANK-BASE+len(bank_raw):REGISTRY-BASE] = b'\0' * (REGISTRY-BANK-len(bank_raw))
        candidate[REGISTRY-BASE:REGISTRY-BASE+REGISTRY_BYTES] = b'\0' * REGISTRY_BYTES
        candidate[RUNTIME-BASE:RUNTIME-BASE+RUNTIME_BYTES] = b'\0' * RUNTIME_BYTES
        struct.pack_into('<I', candidate, 0x60042041-BASE, END)
        struct.pack_into('<I', candidate, bundle.CTOR_APPEND-BASE,
                         symbols['preset_registry_constructor'])
        require(len(candidate) == len(image) and END <= NEXT, 'Candidate size/end invalid')
        require(candidate[SEED-BASE:BANK-BASE] == seed and
                candidate[BANK-BASE:BANK-BASE+len(bank_raw)] == bank_raw,
                'Embedded data changed')
        require(candidate[REGISTRY-BASE:REGISTRY-BASE+REGISTRY_BYTES] == b'\0' * REGISTRY_BYTES and
                candidate[RUNTIME-BASE:RUNTIME-BASE+RUNTIME_BYTES] == b'\0' * RUNTIME_BYTES,
                'Relocated storage not cleared')
        # Static protected-range audit: candidate edits are limited to the
        # reviewed extension, four gate sites, loader endpoint and ctor append.
        allowed = set(range(bundle.EXTENSION-BASE, END-BASE))
        allowed.update(range(bundle.GATE_START-BASE, bundle.GATE_START-BASE+len(gates)))
        allowed.update(range(0x60042041-BASE, 0x60042045-BASE))
        allowed.update(range(bundle.CTOR_COUNT-BASE, bundle.CTOR_COUNT-BASE+4))
        allowed.update(range(bundle.CTOR_APPEND-BASE, bundle.CTOR_APPEND-BASE+4))
        # Baseline hook patches are retained exactly; only check original
        # bytes outside those reviewed ranges against the baseline candidate.
        outside = [i for i, (a, b) in enumerate(zip(base_candidate, candidate))
                   if a != b and i not in allowed]
        require(not outside, 'Unexpected candidate change outside reviewed ranges')
        constructor = expanded_bundle.constructor_probe(
            image, bytes(candidate), symbols, end=END, registry=REGISTRY, runtime=RUNTIME)
        gate = expanded_bundle.gate_probe(image, bytes(candidate), gate_symbols, runtime=RUNTIME)
        require(sha(engine.read_bytes()) == engine_sha, 'Engine changed during probes')
        report = {
            'constructor_probe': constructor, 'gate_probe': gate,
            'adapter_controls_zero_at_ready': True,
            'control_initialization': 'Complete modeled section transfer supplies zero bytes; constructor initializes registry only.',
            'constructor_only_reload_supported': False,
            'live_reload_supported': False,
            'executing_engine_sha256': engine_sha,
            'passed': True, 'stock_sha256': sha(stock), 'main_sha256': sha(image),
            'end': hex(END), 'next': hex(NEXT), 'registry': hex(REGISTRY),
            'registry_bytes': REGISTRY_BYTES, 'runtime': hex(RUNTIME),
            'runtime_bytes': RUNTIME_BYTES, 'early_handoff': hex(EARLY_HANDOFF),
            'return_history': hex(RETURN_HISTORY), 'return_busy': hex(RETURN_BUSY),
            'bank': hex(BANK), 'bank_bytes': len(bank_raw), 'seed': hex(SEED),
            'seed_bytes': len(seed), 'code_bytes': len(code),
            'gates_bytes': len(gates), 'code_sha256': sha(code),
            'gates_sha256': sha(gates), 'bank_sha256': sha(bank_raw),
            'seed_sha256': sha(seed), 'candidate_main_sha256': sha(candidate),
            'code_to_seed_slack': SEED - (bundle.EXTENSION + len(code)),
            'adapter_symbols': {n: hex(symbols[n]) for n in (
                'preset_embedded_start', 'preset_registry_constructor',
                'myset_early_adapter', 'myset_late_adapter',
                'myset_return_save_previous', 'myset_return_prepare_return',
                'myset_return_finish_return', 'myset_restore_adapter',
                'myset_return_seal_history', 'myset_return_settings_match',
                'myset_bank_save_adapter','myset_normal_apply','myset_target_bank_matches')},
            'native_targets': {'early_original': hex(0x602991F1),
                               'late_original': hex(0x6077CD34),
                               'native_public_get': hex(0x6029C1EF),
                               'native_write_inhibit': hex(0x61874628)},
            'physical_space_proven': False, 'camera_accessed': False,
            'firmware_exported': False,
            'limits': ['In-RAM candidate, link checks and bounded native loader/constructor/gate probes only.',
                       'Section transfer is modeled; no boot, UI hook, camera, flash, recovery, reload or physical-space claim.'],
            'source_sha256': {str(p.relative_to(ROOT)): sha(p.read_bytes())
                              for p in (Path(__file__), *SOURCES, bundle.GATE_ASM,
                                        ROOT/'e120_lab/complete_bundle.py',
                                        ROOT/'e120_lab/baseline_seed.py',
                                        ROOT/'e120_lab/recipe_bank.py',
                                        ROOT/'e120_lab/expanded_bundle.py',
                                        ROOT/'e120_lab/runtime.py',
                                        ROOT/'tools/penf_boot_emulator.py', engine)},
        }
        out.mkdir(parents=True, exist_ok=False)
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        if return_artifacts:
            return report, bytes(candidate), {'symbols': symbols, 'gates': gates,
                                              'gate_symbols': gate_symbols,
                                              'code': code, 'bank': bank_raw, 'seed': seed}
        return report, bytes(candidate)


def main():
    p = argparse.ArgumentParser(); p.add_argument('--stock', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); a = p.parse_args()
    require(not a.out.exists(), 'Choose a new output directory')
    print(json.dumps(build_candidate(a.stock.read_bytes(), a.out)[0], indent=2))


if __name__ == '__main__':
    main()
