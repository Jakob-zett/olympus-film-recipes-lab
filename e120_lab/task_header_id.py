"""Qualify the original record-1 task-header ID store excerpt. MIT."""
import argparse
import json
import struct
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, SAVED, SP, Region
from e120_lab.runtime import E120State

sys.path.insert(0, str(ROOT / "tools"))
import penf_emulator


ENTRY = 0x60032DE7
STOP = 0x60032E03
BINDER = 0x60032A3F
PREFIX = 0x60032DCE
CPU_INDEX = 0x8050
CPU_CONFIG_POINTERS = 0x8FF00004
CONFIG = 0x60041410
TASK_RECORDS = 0x600396C4
TASK_TABLE = 0x6003DF74
FIRST_TASK = 0xA1C64850
CURRENT_TASK = 0x618022C0
CORRECTED_ENGINE = ROOT / "generated/mulqu-engine/penf-mn103-corrected"
MANIFEST = ROOT / "generated/mulqu-engine/manifest.json"


def _inputs(image):
    """Execute binder, ROM-input prefix and ADD28 as declared excerpts."""
    records = struct.unpack_from("<I", image, CONFIG-BASE+124)[0]
    table = struct.unpack_from("<I", image, CONFIG-BASE+204)[0]
    require(records == TASK_RECORDS and table == TASK_TABLE,
            "ROM CPU0 task-init pointers changed")
    record = TASK_RECORDS + 28
    record_id = struct.unpack_from("<H", image, record-BASE)[0]
    first_ptr = struct.unpack_from("<I", image, TASK_TABLE-BASE)[0]
    require(record_id == 1 and first_ptr == CURRENT_TASK,
            "ROM record-1/table-0 binding changed")
    state = E120State(image, BINDER, 0, 0, regions=(
        Region('declared_cpu0', CPU_INDEX, bytes(4), 'r'),
        Region('native_cpu0_config_output', CPU_CONFIG_POINTERS, b'\xa5'*4, 'w', True)))
    state.regs = dict(SAVED, pc=BINDER, sp=SP, psw=0xF00)
    result = state.run({0x60032A53}, limit=30)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == 0x60032A53 and
            state.read(CPU_CONFIG_POINTERS, 4) == struct.pack('<I', CONFIG),
            'Native CPU0 config binder failed')
    state.regions = [replace(r, permissions='r') if r.name == 'native_cpu0_config_output'
                     else r for r in state.regions]
    state.regs['pc'] = PREFIX
    result = state.run({ENTRY}, limit=40)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == ENTRY and
            (state.regs['a2'], state.regs['d2']) == (records, table),
            'Native task input prefix differs')
    # Composition only: derive the next record using original ADD28/BRA.
    # The first record's constructor is not executed or modeled as returning.
    state.regs['pc'] = 0x60032E23
    result = state.run({ENTRY}, limit=4)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == ENTRY and
            (state.regs['a2'], state.regs['d2']) == (record, table),
            'Original record advance did not select the second ROM record')
    return dict(cpu_index=0, binder=hex(BINDER), prefix=hex(PREFIX),
                binder_slot=hex(CPU_CONFIG_POINTERS), config=hex(CONFIG),
                task_records=hex(TASK_RECORDS), record1=hex(record), record1_id=1,
                task_table=hex(TASK_TABLE), table0_pointer=hex(first_ptr),
                derived_a2=hex(record), derived_d2=hex(table),
                native_input_instructions=state.steps, composed_prefix=True,
                skipped_constructor_in_diagnostic_composition=True)


def initialize(state, image, *, fill=0xA5):
    """Run the original per-record writer; preserve the suspended caller."""
    require(sha(image) == '309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39',
            'Exact E120 main required')
    require(Path(penf_emulator.ENGINE).resolve() == CORRECTED_ENGINE.resolve(),
            'Task header probe requires the separately identified corrected engine')
    inputs = _inputs(image)
    current_slot = struct.unpack_from('<I', image, CONFIG-BASE+96)[0]
    try:
        current = state.read(current_slot, 4)
    except ValueError:
        current = None  # The isolated qualification has no current-task slot.
    if current is not None:
        require(current == struct.pack('<I', CURRENT_TASK), 'Different declared current task')
    target = CURRENT_TASK+16
    covering = [r for r in state.regions if r.address <= target < r.address+len(r.data)]
    if not covering:
        state.regions.append(Region('task_header_id_output', target, bytes((fill,))*2, 'w', True))
        name = 'task_header_id_output'
    else:
        require(len(covering) == 1 and covering[0].address == target and
                len(covering[0].data) == 2 and covering[0].permissions == 'w',
                'Task ID overlaps previously initialized or unrelated memory')
        name = covering[0].name
    saved = dict(state.regs)
    stack = state.read(saved['sp']-64, 128)
    start = state.steps
    try:
        state.regs.update(pc=ENTRY, a2=int(inputs['derived_a2'], 16),
                          d2=int(inputs['derived_d2'], 16))
        result = state.run({STOP}, limit=40)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == STOP and
                state.read(target, 2) == b'\x01\x00', 'Original task ID writer failed')
        require(state.read(saved['sp']-64, 128) == stack, 'Task ID writer changed caller stack')
        state.regions = [replace(r, permissions='rw') if r.name == name else r for r in state.regions]
    finally:
        state.regs = saved
    return dict(**inputs, entry=hex(ENTRY), stop=hex(STOP), destination=hex(target),
                output=state.read(target, 2).hex(), writer_native_instructions=state.steps-start,
                caller_registers_preserved=state.regs == saved, stack_preserved=True,
                readable_only_after_native_write=True, full_task_startup_proven=False)


def _region(state, name):
    return next(r for r in state.regions if r.name == name)


def _run_case(image, fill):
    guard = b"\xcc" * 4
    current_id = bytes([fill]) * 2
    regions = [
        Region("current_id_guard_lo", CURRENT_TASK+12, guard, "r"),
        Region("current_id", CURRENT_TASK+16, current_id, "w", True),
        Region("current_id_guard_hi", CURRENT_TASK+18, guard, "r"),
    ]
    state = E120State(image, ENTRY, 0x20, 4, regions=regions)
    start = state.steps
    with patch.object(penf_emulator, "ENGINE", CORRECTED_ENGINE):
        setup = initialize(state, image, fill=fill)
    require(_region(state, "current_id").data == struct.pack("<H", 1),
            "ROM record ID 1 did not write current task+16")
    require(_region(state, "current_id_guard_lo").data == guard and
            _region(state, "current_id_guard_hi").data == guard,
            "Current task ID guards changed")
    return dict(fill=hex(fill), entry=hex(ENTRY), stop=hex(STOP), setup=setup,
                source_record=dict(address=hex(TASK_RECORDS+28), id=1, stride=28),
                table_entry=hex(TASK_TABLE), destination=hex(CURRENT_TASK+16), bytes=2,
                instructions=state.steps-start, output=_region(state, "current_id").data.hex(),
                guards_unchanged=True, second_copy_not_executed=True,
                explicit_diagnostic_excerpt_composition=True,
                caller_state_restored=True)


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == "309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39",
            "Unexpected E120 main image")
    default_engine = ROOT / "toolchains/mn103-gnu-build/penf-mn103"
    default_before = sha(default_engine.read_bytes())
    manifest = json.loads(MANIFEST.read_text())
    require(sha(CORRECTED_ENGINE.read_bytes()) == manifest["output_sha256"],
            "Corrected engine manifest mismatch")
    cases = [_run_case(image, fill) for fill in (0xA5, 0x5A)]
    require(sha(default_engine.read_bytes()) == default_before, "Default engine changed")
    return dict(probe_completed=True, passed=True, stock_sha256=sha(stock),
                main_sha256=sha(image), cases=cases,
                original_cpu0_config=hex(CONFIG), task_records=hex(TASK_RECORDS),
                task_table=hex(TASK_TABLE), current_task=hex(CURRENT_TASK),
                second_copy_executed=False, scheduler_started=False,
                full_task_startup_proven=False,
                callback_field_48_untouched=True, camera_accessed=False,
                firmware_exported=False,
                corrected_engine={"path": str(CORRECTED_ENGINE.relative_to(ROOT)),
                                  "sha256": sha(CORRECTED_ENGINE.read_bytes()),
                                  "manifest_sha256": sha(MANIFEST.read_bytes())},
                limits=["CPU0 binder/prefix and ADD-28 composition derive A2/D2 from ROM config and records; full task startup is not replayed.",
                        "The second record stops immediately after task+16 and before its 24-byte copy; scheduler/task startup is unproven.",
                        "No host ID, callback field, semaphore object, or OS result is supplied."],
                source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                               (Path(__file__), ROOT/"e120_lab/native_probe.py", ROOT/"e120_lab/runtime.py",
                                ROOT/"tools/penf_boot_emulator.py", ROOT/"tools/penf_emulator.py",
                                CORRECTED_ENGINE, MANIFEST)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a fresh output path")
    result = run(args.stock.read_bytes())
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "cases": len(result["cases"]),
                      "second_copy_executed": result["second_copy_executed"]}))


if __name__ == "__main__":
    main()
