"""Execute the original task-ID query on declared CPU0 inputs, then bound the converter. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import kernel_exclusion as kernel, oem_scratch_probe as scratch
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, ENGINE, SAVED, SP
from e120_lab.runtime import E120State
import penf_emulator

TASK = 0x60031BE2
OUTPUT = 0x1BC30000
TASK_ID = 7


def initialize(state, image, context=(0, 0)):
    word = lambda offset:struct.unpack_from('<I', image, kernel.CONFIG-BASE+offset)[0]
    table = word(204)
    task = struct.unpack_from('<I', image, table-BASE+6*4)[0]
    require(table == 0x6003DF74 and task == 0x61802590
            and word(28) == 0x6181581C and word(96) == 0x6181580C,
            'Original CPU configuration/task slots differ')
    try:
        cpu = state.read(0x8050, 4)
    except ValueError:
        state.ram('declared_task_cpu0', 0x8050, bytes(4), aliases=False)
    else:
        require(cpu == bytes(4), 'Only declared CPU0 supported')
    state.ram('native_task_cpu_slot', kernel.TABLE, bytes([0xA5])*4, aliases=False)
    state.regs = dict(SAVED, pc=0x60032A3F, sp=SP, psw=0x800)
    result = state.run({0x60032A53}, limit=20)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == 0x60032A53
            and state.read(kernel.TABLE, 4) == struct.pack('<I', kernel.CONFIG),
            'Native CPU0 configuration binding failed')
    state.ram('declared_task_context_flags', word(28), bytes(context))
    state.ram('declared_task_pointer', word(96), struct.pack('<I', task))
    state.ram('declared_task_identifier', task+16, struct.pack('<H', TASK_ID))
    return dict(cpu=0, configuration=hex(kernel.CONFIG), native_binding='0x60032a3f..0x60032a53',
                task_pointer_table=hex(table), declared_task_slot=6,
                task=hex(task), declared_identifier=TASK_ID, declared_context_flags=list(context),
                scheduler_startup_proven=False)


def qualify(image):
    cases = []
    for context, expected in (((0,0),0), ((1,0),0xFFFFFFE7), ((0,1),0xFFFFFFE7)):
        state = E120State(image, TASK, 0x20, 4)
        setup = initialize(state, image, context)
        state.ram('task_query_output', OUTPUT, bytes.fromhex('efbe'), aliases=False)
        result, steps = invoke(state, TASK, 0x20, 4, {'a0':OUTPUT})
        observed = state.read(OUTPUT, 2)
        require(result == expected and observed == (struct.pack('<H', TASK_ID) if expected == 0
                                                    else bytes.fromhex('efbe')),
                'Original task query success/error or output mutation differs')
        cases.append(dict(input=setup, result=hex(result), output=observed.hex(),
                          output_untouched_on_error=expected != 0, instructions=steps))
    return dict(passed=True, main_sha256=sha(image), cases=cases,
                scope='Native query plus CPU configuration binding on declared pointer/ID/context fields; no RTOS result substitution or complete scheduler startup.')


def continuation(stock, output):
    front = scratch.reset.front
    original = front.fixture.Harness
    setups = []

    class NativeTaskHarness(original):
        def __init__(self, image, directory):
            super().__init__(image, directory)
            setups.append(initialize(self.s, image))

    def native_drive(h, entry, mask, frame, registers, stops=()):
        state = h.s
        state.write(CALLER, b'\xdd'+struct.pack('<i', entry-CALLER)+bytes((mask,frame)))
        state.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0x800, **registers)
        start = state.steps
        queries = []
        for _ in range(40):
            result = state.run({CALLER+7, TASK, front.ASSERT,
                                front.life.MALLOC, front.life.FREE, *stops}, limit=200000)
            if result['status'] != 'breakpoint' or state.regs['pc'] != TASK:
                break
            return_pc, pointer = state.regs['mdr'], state.regs['a0']
            if return_pc not in (0x604F0526, 0x60509B6C):
                result = dict(result, status='unmodeled_service')
                break
            before = state.steps
            result = state.run({return_pc}, limit=1000)
            if result['status'] != 'breakpoint' or state.regs['pc'] != return_pc:
                break
            require(state.regs['d0'] == 0 and state.read(pointer,2) == struct.pack('<H', TASK_ID),
                    'Native declared-task query failed inside converter')
            queries.append(dict(entry=hex(TASK), return_pc=hex(return_pc),
                                instructions=state.steps-before, result=0, identifier=TASK_ID))
        else:
            raise ValueError('Native task query observation bound exhausted')
        report = dict(entry=hex(entry), status=result['status'], pc=hex(state.regs['pc']),
                      fault=result.get('fault'), steps=state.steps-start,
                      returned=state.regs['pc']==CALLER+7, return_d0=state.regs['d0'],
                      task_models=[], native_task_queries=queries,
                      boundary_registers={name:hex(state.regs[name]) for name in
                                          ('d0','d1','a0','a1','sp','mdr')})
        if state.regs['pc'] == front.ASSERT:
            report['assertion_stack'] = state.read(state.regs['sp'], 64).hex()
        return report

    with patch.object(front.fixture, 'Harness', NativeTaskHarness), \
            patch.object(front, 'drive', native_drive):
        report = scratch.continuation(stock, output)
    require(len(setups) == 1, 'Unexpected number of native task contexts')
    report['declared_native_task'] = setups[0]
    report['limits'].append('All task-ID queries from the two inspected callers execute natively on declared CPU0/task-ID7 inputs. Scheduler startup and the actual camera task are unproven.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    report['source_sha256']['e120_lab/kernel_exclusion.py'] = sha((ROOT/'e120_lab/kernel_exclusion.py').read_bytes())
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--continue-converter', action='store_true')
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output directory')
    engine = args.engine.resolve()
    proof = json.loads(args.manifest.read_text())
    digest, original = sha(engine.read_bytes()), sha(ENGINE.read_bytes())
    require(engine != ENGINE.resolve() and digest == proof['output_sha256']
            and original == proof['stock_engine_sha256'], 'Engine identity differs')
    stock = args.stock.read_bytes()
    _, blocks = select_e120(stock)
    with patch.object(penf_emulator, 'ENGINE', engine):
        report = qualify(blocks[0].payload)
        report['stock_sha256'] = sha(stock)
        report['source_sha256'] = {str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                                  (Path(__file__), ROOT/'e120_lab/kernel_exclusion.py', engine)}
        args.out.mkdir(parents=True)
        (args.out/'query.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'native_query_cases':len(report['cases']), 'passed':report['passed']}), flush=True)
        if args.continue_converter:
            continued = continuation(stock, args.out/'converter')
            print(json.dumps({key:continued[key] for key in
                              ('probe_completed','reached_prepare','full_converter_returned')}))
    require(sha(engine.read_bytes()) == digest and sha(ENGINE.read_bytes()) == original, 'Engine changed')


if __name__ == '__main__':
    main()
