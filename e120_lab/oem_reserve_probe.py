"""Keep the original cold boot and reserve recipe IDs under native processing locks. MIT."""
import argparse
import copy
import json
import struct
from itertools import groupby
from pathlib import Path
from unittest.mock import patch

from e120_lab import complete_bundle as section, loader_completion
from e120_lab import oem_linked as link, oem_linked_boot as boot, oem_mode_recipe as oem
from e120_lab import job_owned_preset as own
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT, container, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, ENGINE, SAVED, SP
import penf_emulator

PRODUCER = 0x60480020
PRODUCER_STOP = 0x6048003C
POINTER = 0x1D100000
STOCK_DESCRIPTOR = POINTER + 32
CHANNELS = (
    ('rgb', 1, 4, 0x60480029, 'oem_rgb_reserve'),
    ('tone', 2, 12, 0x60480031, 'oem_tone_reserve'),
    ('hsl', 0, 20, 0x60480039, 'oem_hsl_reserve'),
)
MAGIC = b'E2GR'


def word(s, at):
    return int.from_bytes(s.read(at, 4), 'little')


def next_tag(value):
    return ((value + 1) & 0xFFFFFFFF) or 1


def require_ready_state(s, built, enabled):
    # Use the actual selector validation on independent copies of this
    # checkpoint, including after each partially initialized producer stage.
    for base, marker in zip(built['bases'], (oem.MARKER_A, oem.MARKER_B), strict=True):
        require(s.read(base+140, 4) == (MAGIC if enabled else bytes(4)), 'Premature or missing recipe header')
        witness = copy.deepcopy(s)
        result, _ = invoke(witness, built['symbols']['oem_definition_marker'], 0, 4, {'d0':marker})
        require(result == (marker if enabled else oem.NEUTRAL), 'Incomplete recipe was admitted')


def stock_boot(image, modified, built, mode):
    state, report = boot.transferred_state(image, modified, built, mode)
    require(len(report['constructor_order']) == 11 and state.regs['pc'] == boot.PUBLISH_READY,
            'Stock constructor table or endpoint changed')
    for at in (boot.LOCK, boot.GATE, own.GENERATIONS):
        require(not any(r.address <= at < r.address+len(r.data) for r in state.regions),
                'Cold loader fixture exposed a processing resource')
    result = state.run({CALLER+7}, limit=1000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7
            and state.regs['sp'] == SP and state.read(section.LOADED_FLAGS, 2) == bytes((4, 0))
            and state.read(section.SELECTED, 4) == bytes(4), 'Cold load did not publish section readiness')
    require(state.read(section.START, link.END-section.START) == modified[section.START-BASE:link.END-BASE],
            'Cold constructors changed section bytes')
    require_ready_state(state, built, False)
    invoke(state, 0x60041FAF, 0x80, 8, {'d0':3})
    invoke(state, 0x6004206F, 0xE0, 44)
    require(state.read(section.LOADED_FLAGS, 2) == bytes((4, 1)), 'Repeated section request did not skip initialization')
    report.update(stock_constructors_only=True, cold_processing_regions_unmapped=True,
                  section_ready=True, recipes_inactive_before_processing=True)
    return state, report


def runtime_fixture(state, seed):
    state.ram('original_software_lock', boot.LOCK, bytes([0xA5])*4, aliases=False)
    state.ram('uncontended_hardware_gate', boot.GATE, bytes(1), aliases=False)
    state.ram('native_generation_counters', own.GENERATIONS, struct.pack('<3I', *seed))
    # The actual direct initializer CALL from the stock processing setup.
    state.regs = dict(SAVED, pc=0x60477EFA, sp=SP, psw=0x800)
    result = state.run({0x60477F01}, limit=1000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == 0x60477F01
            and state.read(boot.LOCK, 4) == bytes(4), 'Stock lock initializer did not clear the four lock bytes')
    state.ram('descriptor_pointer', POINTER, struct.pack('<I', STOCK_DESCRIPTOR), aliases=False)
    state.ram('native_output_descriptor', STOCK_DESCRIPTOR, bytes([0xA5])*32, aliases=False)


def producer(state, built, first):
    bases = built['bases']
    initial = boot.tags(state, bases)
    counters = list(boot.words(state, own.GENERATIONS))
    state.write(SP+12, struct.pack('<I', POINTER))
    state.regs = dict(SAVED, pc=PRODUCER, sp=SP, psw=0x800)
    control = copy.deepcopy(state)
    for address, _, original in link.RESERVE_HOOKS:
        control.write(address, original)
    result = control.run({PRODUCER_STOP}, limit=50000)
    require(result['status'] == 'breakpoint' and control.regs['pc'] == PRODUCER_STOP,
            'Original producer comparison failed')
    original_ids = {}
    for index, (name, counter, offset, returned, symbol) in enumerate(CHANNELS):
        hook = built['symbols'][symbol]
        result = state.run({hook, 0x6003172B}, limit=10000)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == hook and
                state.read(boot.LOCK,4) == bytes((0,0,0,1)), 'Reservation ran outside the native lock')
        stock_id = next_tag(counters[counter])
        require(state.regs['d2'] == stock_id and word(state, own.GENERATIONS+counter*4) == stock_id,
                'Original generator did not own the expected ID')
        result = state.run({returned, 0x6003172B}, limit=10000)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == returned and
                state.regs['d0'] == stock_id and state.read(boot.LOCK,4) == bytes(4) and
                state.read(boot.GATE,1) == bytes(1), 'Original generator return or unlock changed')
        original_ids[name] = stock_id
        if first:
            a = next_tag(stock_id)
            b = next_tag(a)
            require([word(state, base+offset) for base in bases] == [a,b], 'Recipe IDs differ or alias')
            counters[counter] = b
        else:
            counters[counter] = stock_id
            require(boot.tags(state, bases) == initial, 'A later native call changed a published recipe')
        require(list(boot.words(state, own.GENERATIONS)) == counters, 'Counter escaped the tested channel')
        require_ready_state(state, built, not first or index == len(CHANNELS)-1)
    result = state.run({PRODUCER_STOP}, limit=20)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == PRODUCER_STOP and
            [word(state, STOCK_DESCRIPTOR+n) for n in (4,12,20)] == list(original_ids.values()),
            'Stock producer did not receive and store its three original IDs')
    require(state.regs == control.regs and state.read(STOCK_DESCRIPTOR,32) == control.read(STOCK_DESCRIPTOR,32),
            'Reservation changed original producer return registers or output')
    return dict(original_ids=original_ids, counters=counters, tags=boot.tags(state, bases),
                complete_registers_and_original_descriptor_equal_stock=True)


def verify_full_container(stock, blocks, image, modified):
    require(container.reconstruct(blocks) == stock, 'Original package did not round trip')
    updated = container.reconstruct((container.replace_payload(blocks[0], modified), *blocks[1:]))
    parsed = container.parse(updated)
    require(len(parsed) == len(blocks) == 3 and parsed[0].payload == modified and
            updated[blocks[1].offset:] == stock[blocks[1].offset:] and
            all(a.header == b.header for a,b in zip(parsed,blocks,strict=True)),
            'Complete package differs beyond intended main replacement')
    restored = container.reconstruct((container.replace_payload(parsed[0],image), *parsed[1:]))
    require(restored == stock, 'The reverse transformation did not reproduce the full original package')
    changed = [i for i,(before,after) in enumerate(zip(image, modified, strict=True)) if before != after]
    spans = []
    for _, group in groupby(enumerate(changed), lambda pair:pair[1]-pair[0]):
        positions = [offset for _,offset in group]
        start, end = positions[0], positions[-1]+1
        spans.append(dict(start=hex(BASE+start), bytes=end-start, original=sha(image[start:end]),
                          replacement=sha(modified[start:end])))
    return dict(candidate_full_container_sha256=sha(updated), restored_full_container_sha256=sha(restored),
                container_bytes=len(updated), component_types=[hex(b.kind) for b in parsed],
                component_payload_sha256=[sha(b.payload) for b in parsed],
                changed_main_bytes=len(changed), changed_spans=spans, container_saved=False)


def run(stock, output):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    built = link.build(image, output/'link', reserve=True)
    modified = link.candidate(image, built)
    require(modified[link.CTOR_APPEND-BASE:link.CTOR_APPEND-BASE+4] == bytes([255])*4 and
            modified[link.CTOR_COUNT-BASE:link.CTOR_COUNT-BASE+4] == struct.pack('<I',44), 'Private constructor still installed')
    manifest = verify_full_container(stock, blocks, image, modified)
    state, cold = stock_boot(image, modified, built, 0)
    inactive = boot.exercise_recipes(image,modified,built,state,output/'inactive_processing',active=False)
    runtime_fixture(state, (0xFFFFFFFF,0xFFFFFFFE,0xFFFFFFFD))
    first = producer(state,built,True)
    warm = producer(state,built,False)
    # Model a full new byte transfer after external quiescence. The ready-skip
    # path above is an actual original call; scheduling an unload remains open.
    again, reload = stock_boot(image, modified, built, 7)
    runtime_fixture(again, warm['counters'])
    regenerated = producer(again,built,True)
    before = bytearray(modified[section.START-BASE:link.END-BASE])
    for base in built['bases']:
        for offset in (4,12,20,140):
            i = base+offset-section.START
            before[i:i+4] = again.read(base+offset,4)
    require(again.read(section.START,len(before)) == before, 'Runtime writes escaped the six IDs and two headers')
    require(all(regenerated['tags'][i][j] != first['tags'][i][j] for i in (0,1) for j in (0,1,2)),
            'Fresh transfer reused an earlier recipe generation')
    recipes = boot.exercise_recipes(image,modified,built,again,output/'processing')
    sources = (Path(__file__),ROOT/'e120_lab/oem_linked.py',ROOT/'e120_lab/oem_linked_boot.py',
               ROOT/'e120_lab/loader_completion.py', ROOT/'e120_lab/oem_mode_recipe_probe.py',
               ROOT/'tools/oly_container.py', *link.SOURCES[:-1], link.RESERVE_ASM, penf_emulator.ENGINE)
    return dict(passed=True, stock_sha256=sha(stock),main_sha256=sha(image),
                candidate_main_sha256=sha(modified),linked_code_sha256=built['code_sha256'],linked_code_bytes=len(built['code']),
                payload_bases=list(map(hex,built['bases'])),payload_sha256=[built['payload_a_sha256'],built['payload_b_sha256']],
                package=manifest,cold_start=cold,inactive_recipe_cases=inactive,first_native_producer=first,
                repeat_native_producer=warm, fresh_transfer=reload, new_generation=regenerated,
                relocated_recipe_cases=recipes,camera_accessed=False, firmware_exported=False,physical_release_ready=False,
                limits=['Actual storage bytes and 11 constructors checked under modeled NAND and RTOS boundaries.',
                        'Original processing reset call and original descriptor producer tail run at explicit entries. Their full caller scheduling remains open.',
                        'Original contention, hardware cache visibility, and quiescence on physical reload remain unqualified.',
                        'Myset UI completion, physical memory ownership and recovery on this body remain open.',
                        'Source geometry and warm texture are declared fixtures. Visible JPEG effect and photographic look still need real observations.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    engine = args.engine.resolve()
    manifest = json.loads(args.manifest.read_text())
    digest, original = sha(engine.read_bytes()), sha(ENGINE.read_bytes())
    require(engine != ENGINE.resolve() and digest == manifest['output_sha256'] and original == manifest['stock_engine_sha256']
            and manifest['default_engine_unchanged'], 'Emulator identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):
        report = run(args.stock.read_bytes(), args.out)
    require(sha(engine.read_bytes()) == digest and sha(ENGINE.read_bytes()) == original, 'Engine changed')
    report['engine_override'] = dict(actual=digest, default=original, manifest_sha256=sha(args.manifest.read_bytes()))
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True, main=report['candidate_main_sha256'], code_bytes=report['linked_code_bytes'])))


if __name__ == '__main__':
    main()
