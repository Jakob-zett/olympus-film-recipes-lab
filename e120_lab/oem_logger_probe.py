"""Observe known diagnostics while executing the original muted logger and converter. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_task_probe as task
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, ENGINE, SAVED, SP
from e120_lab.runtime import E120State
import penf_emulator

LOGGER, CONTROL = 0x600241D7, 0xA1C1804C
RESET, RESET_END = 0x6002419E, 0x600241BD
MUTE, MUTE_END = 0x60211377, 0x6021137F
FORMAT = 0x600230C9
PREPARE_SITE = 0x604F2DB5


def initialize(state, image):
    require(image[MUTE-BASE:MUTE_END-BASE] == bytes.fromhex('8001fc824c80c1a1'),
            'Original diagnostic suppression store differs')
    state.ram('declared_diagnostic_control', CONTROL, bytes([0xA5])*6)
    state.regs = dict(SAVED, pc=RESET, sp=SP, psw=0x800)
    result = state.run({RESET_END}, limit=20)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == RESET_END
            and state.read(CONTROL, 6) == bytes(6), 'Original control reset prefix failed')
    state.regs = dict(SAVED, pc=MUTE, sp=SP, psw=0x800)
    result = state.run({MUTE_END}, limit=8)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == MUTE_END
            and state.read(CONTROL, 6) == b'\x01'+bytes(5), 'Original mute fragment failed')
    return dict(reset_fragment=[hex(RESET),hex(RESET_END)],
                suppression_fragment=[hex(MUTE),hex(MUTE_END)], control='010000000000',
                scope='Only original stores execute. Suppression is a declared runtime scenario, not the normal startup default or the enclosing error-handling workflow.')


def qualify(image):
    state = E120State(image, LOGGER, 0xF0, 44)
    setup = initialize(state, image)
    rows = []
    for code in (0x08010004, 0, 0xFFFFFFFF):
        result, steps = invoke(state, LOGGER, 0xF0, 44, {'d0':code})
        require(result == 1 and state.read(CONTROL,6) == b'\x01'+bytes(5),
                'Original muted logger return/control differs')
        rows.append(dict(code=hex(code), result=result, native_instructions=steps,
                         abi_returned=True, control_unchanged=True))
    state.write(CONTROL, bytes(6))
    state.write(CALLER,b'\xdd'+struct.pack('<i',LOGGER-CALLER)+bytes((0xF0,44)))
    state.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0x800, d0=0x08010004)
    result = state.run({FORMAT, CALLER+7}, limit=1000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == FORMAT,
            'Unmuted logger did not reach the real formatter boundary')
    return dict(passed=True, main_sha256=sha(image), initialization=setup, muted_cases=rows,
                unmuted_control=dict(pc=hex(FORMAT), formatter_executed=False, returned=False),
                camera_accessed=False, firmware_exported=False)


def continuation(stock, output):
    front = task.scratch.reset.front
    original = front.fixture.Harness
    original_scratch_continuation = task.scratch.continuation
    setups, prepare_entries = [], []

    class LoggerHarness(original):
        def __init__(self, image, directory):
            super().__init__(image, directory)
            setups.append(initialize(self.s, image))

    def native_drive(h, entry, mask, frame, registers, stops=()):
        state = h.s
        state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        state.regs = dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**registers)
        start = state.steps
        queries, diagnostics = [], []
        for _ in range(64):
            result = state.run({CALLER+7,task.TASK,LOGGER,front.life.MALLOC,front.life.FREE,*stops},
                               limit=200000)
            pc = state.regs['pc']
            if result['status'] != 'breakpoint':
                break
            if pc == PREPARE_SITE:
                prepare_entries.append(dict(pc=hex(pc),source_wb_shift=state.read(front.life.JOB+5704,2).hex()))
                step = state.run(set(),limit=1)
                require(step['status'] == 'instruction_limit', 'Could not execute original Prepare call')
                continue
            if pc == task.TASK:
                return_pc, pointer = state.regs['mdr'], state.regs['a0']
                if return_pc not in (0x604F0526,0x60509B6C):
                    result = dict(result,status='unmodeled_service')
                    break
                before = state.steps
                result = state.run({return_pc},limit=1000)
                if result['status'] != 'breakpoint' or state.regs['pc'] != return_pc:
                    break
                require(state.regs['d0'] == 0 and state.read(pointer,2) == struct.pack('<H',7),
                        'Native declared-task query failed')
                queries.append(dict(entry=hex(task.TASK),return_pc=hex(return_pc),
                                    instructions=state.steps-before,result=0,identifier=7))
                continue
            if pc == LOGGER:
                code, return_pc = state.regs['d0'], state.regs['mdr']
                if (code,return_pc) != (0x08010004,0x6050AF83):
                    result = dict(result,status='unreviewed_diagnostic')
                    break
                before_regs = {name:state.regs[name] for name in SAVED}
                before = state.steps
                result = state.run({return_pc},limit=1000)
                if result['status'] != 'breakpoint' or state.regs['pc'] != return_pc:
                    break
                require(all(state.regs[name] == value for name,value in before_regs.items())
                        and state.read(CONTROL,6) == b'\x01'+bytes(5),
                        'Native logger changed original saved/error registers or control')
                diagnostics.append(dict(code=hex(code),return_pc=hex(return_pc),
                                        instructions=state.steps-before,saved_registers_preserved=True,
                                        original_status_d2=before_regs['d2']))
                continue
            break
        else:
            raise ValueError('Diagnostic observation bound exhausted')
        returned = result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7
        if returned:
            require(state.regs['sp'] == SP and all(state.regs[k] == v for k,v in SAVED.items()),
                    'Full native return lost caller ABI')
        return dict(entry=hex(entry),status=result['status'],pc=hex(state.regs['pc']),fault=result.get('fault'),
                    steps=state.steps-start,returned=returned,return_d0=state.regs['d0'],task_models=[],
                    native_task_queries=queries,native_diagnostics=diagnostics,
                    boundary_registers={name:hex(state.regs[name]) for name in ('d0','d1','a0','a1','sp','mdr')})

    def with_logger_driver(source, directory):
        # task.continuation installs its driver before calling scratch. Insert
        # this observer at that boundary so the logger driver is not replaced.
        with patch.object(front,'drive',native_drive):
            return original_scratch_continuation(source,directory)

    with patch.object(front.fixture,'Harness',LoggerHarness), \
            patch.object(task.scratch,'continuation',with_logger_driver):
        report = task.continuation(stock,output)
    require(len(setups) == 1,'Unexpected number of logger controls')
    report['diagnostic_control'] = setups[0]
    report['prepare_entries_observed'] = prepare_entries
    report['reached_prepare'] = bool(prepare_entries)
    require('native_diagnostics' in report['converter_entry'],
            'Converter did not use the logger observer')
    report['limits'].append('Only diagnostic0x08010004 from0x6050af83 is allowed to return through original muted logger code. Its original saved/error registers remain unchanged. Any other diagnostic stops.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--continue-converter',action='store_true')
    args=parser.parse_args();require(not args.out.exists(),'Choose a fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256']
            and original==proof['stock_engine_sha256'],'Engine identity differs')
    stock=args.stock.read_bytes();_,blocks=select_e120(stock)
    with patch.object(penf_emulator,'ENGINE',engine):
        report=qualify(blocks[0].payload);report['stock_sha256']=sha(stock)
        report['source_sha256']={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),engine)}
        args.out.mkdir(parents=True);(args.out/'logger.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'muted_native_cases':len(report['muted_cases']),'passed':True}),flush=True)
        if args.continue_converter:
            continued=continuation(stock,args.out/'converter')
            print(json.dumps({key:continued[key] for key in ('probe_completed','reached_prepare','full_converter_returned')}))
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')


if __name__=='__main__':main()
