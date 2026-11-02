"""Original E120 section loader, constructor and relocated recipe execution. MIT."""
import argparse
import copy
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import complete_bundle as section
from e120_lab import loader_completion, oem_linked, oem_mode_recipe as oem
from e120_lab import oem_mode_recipe_probe as recipe
from e120_lab import job_lifecycle as life, job_owned_preset as own, pipeline_probe
from e120_lab import section3_initializers as init3, preset_layout, preset_cache
from e120_lab import native_marker_consumers as consumers, capture_handles
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.mode_capture import select
from e120_lab.native_probe import BASE, CALLER, ENGINE, Region, SAVED, SP
import penf_emulator

LOCK = 0x8FF001B0
GATE = 0x8FE00006
POST_WAIT = 0x60042108
PUBLISH_READY = 0x60042115
DESCRIPTORS = (oem_linked.DESCRIPTOR_A, oem_linked.DESCRIPTOR_B)
FIELDS = (4, 12, 20)


def words(state, address):
    return struct.unpack('<3I', state.read(address, 12))


def tags(state, bases=DESCRIPTORS):
    return [[int.from_bytes(state.read(base + offset, 4), 'little') for offset in FIELDS]
            for base in bases]


def transferred_state(image, modified, built, startup_mode):
    transfer, state = loader_completion.run_case(
        modified, expanded=True, mode=startup_mode, maximum_end=oem_linked.END, return_state=True)
    require(transfer['bytes_match'] and transfer['guards_preserved'], 'Loader transfer or guard mismatch')
    require(sum(row['bytes'] for row in transfer['reads']) == oem_linked.END - section.START,
            'Incomplete callback transfer')
    # Remove later executable ROM after the read callback. Any constructor
    # dependency on such code must show up at the corresponding fetch.
    state.regions = [r for r in state.regions if not (r.name.startswith('main') and r.address >= oem_linked.END)]
    helpers, _ = pipeline_probe.load_helpers(image)
    state.regions.append(Region('native_helpers', pipeline_probe.HELPER_ADDRESS, helpers, 'rx'))
    state.ram('original_constructor_arena', init3.ARENA, bytes([0xA5]) * init3.ARENA_SIZE)
    state.ram('original_internal_descriptors', init3.INTERNAL, bytes([0xA5]) * init3.INTERNAL_SIZE, aliases=False)
    state.ram('loaded_flags_and_repeat_flag', section.LOADED_FLAGS, bytes(2))
    state.write(CALLER, b'\xdd' + struct.pack('<i', POST_WAIT - CALLER) + bytes((0xE0, 44)))
    state.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0x800, a2=3, d3=4)
    entries = struct.unpack_from('<11I', image, section.CTOR_TABLE - BASE)
    new_constructor = built['symbols'].get('preset_registry_constructor')
    last = new_constructor or PUBLISH_READY
    observed = []
    for expected in (*entries, last):
        result = state.run({*entries, last, PUBLISH_READY}, limit=500000)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == expected,
                f'Constructor order changed at {state.regs["pc"]:#x}: {result.get("fault")}')
        if expected != PUBLISH_READY:
            observed.append(hex(expected))
        if expected != last:
            step = state.run(set(), limit=1)
            require(step['status'] == 'instruction_limit', 'Cannot advance constructor entry')
    expected_tags = [[int.from_bytes(built[name][offset:offset+4],'little') for offset in FIELDS]
                     for name in ('payload_a','payload_b')]
    require(tags(state, built['bases']) == expected_tags and state.read(section.LOADED_FLAGS, 1) == bytes(1),
            'Fresh descriptor IDs or section flag were already set')
    return state, dict(transfer=transfer, constructor_order=observed,
                       ctor_entry_interrupts_enabled=bool(state.regs['psw'] & 0x800))


def verify_preconditions(checkpoint):
    failures = {}
    for name in ('missing_lock_state', 'busy_software_lock', 'busy_hardware_gate', 'missing_counters'):
        trial = copy.deepcopy(checkpoint)
        if name != 'missing_lock_state':
            trial.ram('software_lock_fixture', LOCK, bytes((0, 0, 0, int(name == 'busy_software_lock'))), aliases=False)
        trial.ram('hardware_gate_fixture', GATE, bytes((128 if name == 'busy_hardware_gate' else 0,)), aliases=False)
        if name != 'missing_counters':
            trial.ram('generation_counters_fixture', own.GENERATIONS, bytes(12))
        result = trial.run({0x6003172B, 0x604BC2B0, PUBLISH_READY}, limit=10000)
        # The hardware spin branch is also reached once when entering the gate
        # successfully. Observe its actual taken branch for the busy case only.
        if name == 'busy_hardware_gate':
            require(result['status'] == 'breakpoint' and trial.regs['pc'] == 0x604BC2B0, 'Hardware gate boundary differs')
            trial.run(set(), limit=1)
            require(trial.regs['pc'] == 0x604BC2A6, 'Busy hardware gate did not loop')
        elif name == 'missing_counters':
            if trial.regs['pc'] == 0x604BC2B0:
                result = trial.run({PUBLISH_READY}, limit=10000)
            require(result['status'] == 'memory_fault' and result['fault']['address'] == own.GENERATIONS + 4,
                    f'Unexpected first generation read: {result.get("fault")}')
        elif name == 'busy_software_lock':
            require(result['status'] == 'breakpoint' and trial.regs['pc'] == 0x6003172B, 'Busy lock did not request delay')
        else:
            require(result['status'] == 'memory_fault' and result['fault']['address'] == LOCK + 3,
                    f'Unexpected first lock access: {result.get("fault")}')
        require(trial.read(section.LOADED_FLAGS, 1) == bytes(1) and tags(trial) == [[0]*3, [0]*3],
                'Ready or descriptor data changed before initialization could proceed')
        failures[name] = dict(status=result['status'], pc=hex(trial.regs['pc']), fault=result.get('fault'))
    return failures


def initialize(state, modified, seed):
    state.ram('software_lock_fixture', LOCK, bytes(4), aliases=False)
    state.ram('hardware_gate_fixture', GATE, bytes(1), aliases=False)
    state.ram('generation_counters_fixture', own.GENERATIONS, struct.pack('<3I', *seed))
    result = state.run({PUBLISH_READY, 0x6003172B}, limit=500000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == PUBLISH_READY,
            f'New constructor failed at {state.regs["pc"]:#x}: {result.get("fault")}')
    expected = bytearray(modified[section.START - BASE:oem_linked.END - BASE])
    counters = list(seed)
    for descriptor in DESCRIPTORS:
        for field, index in zip(FIELDS, (1, 2, 0), strict=True):
            counters[index] = ((counters[index] + 1) & 0xFFFFFFFF) or 1
            struct.pack_into('<I', expected, descriptor - section.START + field, counters[index])
    require(state.read(section.START, len(expected)) == expected, 'Constructor writes escaped the six tag words')
    require(list(words(state, own.GENERATIONS)) == counters and state.read(LOCK, 4) == bytes(4)
            and state.read(GATE, 1) == bytes(1), 'Native tag counters or locks differ')
    require(state.read(section.LOADED_FLAGS, 1) == bytes(1), 'Ready was published early')
    result = state.run({CALLER+7}, limit=1000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7 and state.regs['sp'] == SP
            and state.regs['a2'] == 3 and state.regs['d3'] == 4 and state.regs['d2'] == SAVED['d2']
            and state.regs['a3'] == SAVED['a3'] and state.read(section.LOADED_FLAGS, 2) == bytes((4, 0))
            and state.read(section.SELECTED, 4) == bytes(4), 'Original ready publication/return differs')
    # Re-request section three through its native already-loaded branch.
    invoke(state, 0x60041FAF, 0x80, 8, {'d0':3})
    invoke(state, 0x6004206F, 0xE0, 44)
    require(state.read(section.LOADED_FLAGS, 2) == bytes((4, 1)) and list(words(state, own.GENERATIONS)) == counters
            and state.read(section.START, len(expected)) == expected, 'Already-ready request regenerated recipe IDs')
    return dict(counter_seed=seed, counters_after=counters, tags_after=tags(state),
                initialized_section_sha256=sha(expected), only_six_tag_words_changed=True,
                released_locks=True, native_ready_bit=4, repeated_request_skipped_initializers=True)


def exercise_recipes(image, modified, built, boot, directory, *, active=True, return_fixture=False):
    # Reuse the original camera-record, heap, texture and mode-snapshot
    # fixtures. Replace ALL standalone hook/recipe mappings before execution.
    h = recipe.Harness(image, directory)
    detached = {'oem_mode_bridge', 'fixed_consumers', 'job_alloc', 'fixed_recipe_0', 'fixed_recipe_1'}
    require(detached == {r.name for r in h.s.regions if r.name in detached}, 'Missing standalone fixture')
    h.s.regions = [r for r in h.s.regions if r.name not in detached]
    initialized = boot.read(section.START, oem_linked.END-section.START)
    runtime = bytearray(modified)
    runtime[section.START-BASE:oem_linked.END-BASE] = initialized
    h.s.write(BASE, bytes(runtime))
    if active and not built.get('cache_force',False):
        h.s.write(own.GENERATIONS, boot.read(own.GENERATIONS, 12))
    h.gs = h.oem_symbols = built['symbols']
    for address in (oem.CODE, consumers.CODE, life.HOOK, consumers.DESCRIPTOR_A, consumers.DESCRIPTOR_B):
        require(not any(r.address <= address < r.address+len(r.data) for r in h.s.regions), 'Old lab mapping still accessible')
    result = []
    for i, (public, raw, key, marker, wb) in enumerate((
        (1, 2, recipe.route.KEY, oem.MARKER_A, recipe.PRESETS[0].wb),
        (5, 4, recipe.route.KEY, oem.MARKER_B, recipe.PRESETS[1].wb),
        (2, 3, 3, oem.NEUTRAL, (0, 0)),
    )):
        if not active:
            key, marker, wb = raw, oem.NEUTRAL, (0, 0)
        select(h.s, h.rec, public)
        owner = h.allocate()
        h.capture_original(owner, raw)
        h.construct(owner, raw, key)
        tail = h.converter_tail(owner, marker, wb)
        stages = []
        for kind, stage in (((0,0), (3,0x100), (3,0x101)) if i < 2 and active else ((0,0),)):
            record, color, _ = h.configure(kind, stage, bank=0)
            if i < 2 and active:
                base = built['bases'][i]
                if kind == 0:
                    require(int.from_bytes(h.s.read(preset_cache.REQUEST+960,4),'little') == base,
                            'Packer did not bind relocated descriptor')
                    for sector, axis, _ in recipe.PRESETS[i].edits:
                        source, dest = recipe.pt.AXES[axis]
                        require(color[676+24*sector+dest:678+24*sector+dest] ==
                                h.s.read(base + preset_layout.TABLE_OFFSET + sector*28 + source,2), 'Relocated HSL mismatch')
                if stage == 0x100:
                    require(record['source1'][0] == (256,768)[i] and record['source0'] == [1024]*3, 'Grain mismatch')
                if stage == 0x101:
                    require(record['tone'] == hex(base + preset_layout.TONE_OFFSET), 'Wrong relocated tone source')
            else:
                require(h.s.read(preset_cache.REQUEST+960,4) == bytes(4), 'Neutral mode acquired a private descriptor')
            stages.append(record)
        result.append(dict(public_mode=public,raw_mode=raw,prepare=tail,stages=stages))
        h.destroy()
        h.release(owner)
    require(h.s.read(capture_handles.POOL,84) == h.initial_pool and
            int.from_bytes(h.s.read(recipe.CACHE+96,2),'little') == 1, 'Metadata pool or texture reference leaked')
    require(h.s.read(oem_linked.START, oem_linked.END-oem_linked.START) ==
            boot.read(oem_linked.START, oem_linked.END-oem_linked.START), 'Processing modified the linked extension')
    return (result,h) if return_fixture else result


def run(stock, output):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    built = oem_linked.build(image, output/'link')
    modified = oem_linked.candidate(image, built)
    first, first_report = transferred_state(image, modified, built, 0)
    controls = verify_preconditions(first)
    first_report.update(initialize(first, modified, (0xFFFF_FFFE, 0x345, 0x789)))
    second, second_report = transferred_state(image, modified, built, 7)
    second_report.update(initialize(second, modified, first_report['counters_after']))
    cases = exercise_recipes(image, modified, built, second, output/'processing')
    sources = (Path(__file__), ROOT/'e120_lab/oem_linked.py', ROOT/'e120_lab/loader_completion.py',
               ROOT/'e120_lab/oem_mode_recipe_probe.py', ROOT/'e120_lab/oem_mode_recipe.py',
               ROOT/'e120_lab/native_marker_consumers.py', *oem_linked.SOURCES, penf_emulator.ENGINE)
    return dict(passed=True, stock_sha256=sha(stock),main_sha256=sha(image),
                emulator_only_candidate_main_sha256=sha(modified),code_bytes=len(built['code']),
                code_sha256=built['code_sha256'],descriptor_bases=list(map(hex,DESCRIPTORS)),
                original_descriptor_sha256=[built['payload_a_sha256'],built['payload_b_sha256']],
                first_load=first_report, fresh_transfer_with_retained_counters=second_report,
                constructor_controls=controls, relocated_recipe_cases=cases,
                physical_space_proven=False, firmware_exported=False, camera_accessed=False,
                limits=['The native read callback executes using exact byte-transfer and RTOS boundary models.',
                        'Entry at the post-wait continuation is explicit. Boot chronology, lock/counter readiness and quiescence during unload remain open.',
                        'The second transfer is a reconstructed scenario with retained counters. Physical unload/reload is untested.',
                        'Processing uses a byte-identical handoff of the initialized section into a prepared capture fixture.',
                        'Mode save/recall and the earlier metadata-converter omissions retain the scope of the OEM-mode probe.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock', 'out', 'engine', 'manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new output directory')
    engine = args.engine.resolve()
    manifest = json.loads(args.manifest.read_text())
    original = sha(ENGINE.read_bytes())
    digest = sha(engine.read_bytes())
    require(engine != ENGINE.resolve() and digest == manifest['output_sha256'] and original == manifest['stock_engine_sha256']
            and manifest['default_engine_unchanged'], 'Unexpected emulator identity')
    with patch.object(penf_emulator, 'ENGINE', engine):
        report = run(args.stock.read_bytes(), args.out)
    require(sha(ENGINE.read_bytes()) == original and sha(engine.read_bytes()) == digest, 'Engine changed')
    report['emulator'] = dict(actual=digest, default=original, manifest_sha256=sha(args.manifest.read_bytes()))
    (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=True, code_bytes=report['code_bytes'],
                          relocated_recipe_cases=len(report['relocated_recipe_cases']))))


if __name__ == '__main__':
    main()
