"""Original E120 staged commit plus a minimal lab-only recipe publication.

SPDX-License-Identifier: MIT
No storage ownership, nonvolatile persistence, complete Myset flow or camera
placement is inferred from a passing native routine/return comparison.
"""
import argparse
import copy
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE
from e120_lab.edit_refresh import prepare
from e120_lab.record_domains import attach
from e120_lab.current_settings import invoke, GET
from e120_lab.staged_settings import STAGED, EXTENT, native_copy
from e120_lab import preset_bind as toolchain

ENTRY, TAIL = 0x602CBEEF, 0x602CBFC1
HOOK, PUBLISHED, IDS = 0x1BB00000, 0x1BB01010, 0x1BB02010
GUARD = bytes([0xC3])*16
ASM = ROOT/'e120_lab/asm/native_marker_commit.s'
NEUTRAL = 0xE120FF00


def build(image, directory):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 required')
    directory.mkdir(parents=True, exist_ok=False)
    commands = ([str(toolchain.AS), '-o', 'marker.o', str(ASM)],
        [str(toolchain.LD), f'-Ttext={HOOK:#x}', '--entry=marker_commit',
         '--defsym=native_active_get=0x602cba56', f'--defsym=committed_marker={PUBLISHED:#x}',
         '-o', 'marker.elf', 'marker.o'],
        [str(toolchain.OBJCOPY), '-O', 'binary', '--only-section=.text', 'marker.elf', 'marker.bin'])
    for command in commands:
        subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True)
    return (directory/'marker.bin').read_bytes()


def candidate(image):
    require(sha(image) == MAIN_SHA, 'Exact E120 1.4 required')
    off = TAIL-BASE
    require(image[off:off+6] == bytes.fromhex('f1d81cdff024'), 'Original commit tail differs')
    out = bytearray(image)
    out[off:off+6] = b'\xdc'+struct.pack('<i', HOOK-TAIL)+b'\xcb'
    require(out[:off] == image[:off] and out[off+6:] == image[off+6:], 'Patch escaped tail')
    return bytes(out)


def call(state, stops):
    state.write(CALLER, b'\xdd'+struct.pack('<i', ENTRY-CALLER)+bytes((0xF0,36)))
    state.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0x800, a0=IDS)
    result = state.run(stops, limit=1500000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] in stops,
            f'Original commit boundary: {result}')


def resume(state):
    result = state.run({CALLER+7}, limit=10000)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7,
            f'Commit return boundary: {result}')
    require(state.regs['sp'] == SP and all(state.regs[k] == v for k,v in SAVED.items()),
            'Commit return ABI differs')


def run(stock, out):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    code = build(image, out/'build')
    patched_image = candidate(image)
    state, records, initialization = prepare(image, 0)
    domains = [attach(state, image, name) for name in ('store9','parameters_primary','store0e')]
    state.ram('staging_fixture', STAGED, bytes([0xA5])*(2*EXTENT))
    state.ram('marker_code_lab_only', HOOK, code, aliases=False, executable=True)
    state.ram('committed_marker_lab_only', PUBLISHED-16, GUARD+bytes(4)+GUARD, aliases=False)
    # At most 1028+19+263 changed IDs (u16), plus two guards.
    state.ram('changed_ids', IDS-16, GUARD+bytes([0xA5])*2620+GUARD, aliases=False)
    native_copy(state, 0x602CBFE0, 0xC0, 12)
    initial = invoke(state, GET, 0, 4, {'d0':111})[0]
    target = 5 if initial != 5 else 2
    state.write(STAGED+111*4, struct.pack('<I', target))
    # Native setter establishes a candidate bank field. This does NOT license
    # use of the field on physical hardware.
    invoke(state, 0x602CBA7F, 0x80, 8, {'d0':931, 'd1':1, 'a0':0xE120FE01})
    stock_state = copy.deepcopy(state)
    state.write(BASE, patched_image)
    prefix_start = state.steps
    call(state, {TAIL})
    prefix_steps = state.steps-prefix_start
    require(state.read(PUBLISHED,4) == bytes(4), 'Published before original commit tail')
    call(stock_state, {TAIL})
    require(state.regs == stock_state.regs, 'Patched full commit prefix registers differ')
    # Full original body has run on both images. Compare every non-ROM byte,
    # including all staged/default record domains and the original stack.
    for left,right in zip(state.regions, stock_state.regions, strict=True):
        require(left.name == right.name and left.address == right.address, 'Region layout differs')
        if left.name != 'main':
            require(state.read(left.address,len(left.data)) == stock_state.read(right.address,len(right.data)),
                    f'Commit prefix memory differs: {left.name}')
    tail_snapshot = copy.deepcopy(state)
    resume(state)
    resume(stock_state)
    require(state.regs == stock_state.regs, 'Tail adapter changes native return registers/flags')
    require(state.regs['d0'] == 1 and state.read(IDS,2) == struct.pack('<H',111),
            'Expected one changed native ID')
    require(state.read(IDS+2,2618) == bytes([0xA5])*2618, 'Changed-ID buffer overrun')
    require(state.read(PUBLISHED,4) == struct.pack('<I',0xE120FE01), 'Committed marker absent')
    for left,right in zip(state.regions, stock_state.regions, strict=True):
        if left.name not in ('main','stack','committed_marker_lab_only'):
            require(state.read(left.address,len(left.data)) == stock_state.read(right.address,len(right.data)),
                    f'Adapter changed original memory: {left.name}')
    # Valid/invalid decoder controls at the REAL post-body checkpoint. These
    # test adapter decoding/ABI only, not additional full commits.
    controls = []
    for value in (NEUTRAL,0xE120FD02,0xE120FC03,0,0xE120FB04,0xE120FF01):
        trial = copy.deepcopy(tail_snapshot)
        address = records[0x8B64][0]+4*(1028+931)
        trial.write(address,struct.pack('<I',value))
        resume(trial)
        expected = value if value in (NEUTRAL,0xE120FE01,0xE120FD02,0xE120FC03) else NEUTRAL
        require(trial.read(PUBLISHED,4) == struct.pack('<I',expected) and trial.regs == stock_state.regs,
                'Marker decoder or ABI control differs')
        controls.append(dict(input=hex(value), published=hex(expected), native_tail_only=True))
    # Zero changed native settings still publishes the bank marker; count is
    # not interpreted as a success boolean. Reuse the complete committed state.
    invoke(state,0x602CBA7F,0x80,8,{'d0':931,'d1':1,'a0':0xE120FD02})
    call(state,{CALLER+7})
    require(state.regs['d0'] == 0 and state.read(PUBLISHED,4) == struct.pack('<I',0xE120FD02),
            'Zero-change full commit did not publish marker')
    require(invoke(state, GET, 0, 4, {'d0':111})[0] == target, 'Native Current value differs')
    for address,size in ((PUBLISHED,4),(IDS,2620)):
        require(state.read(address-16,16) == GUARD and state.read(address+size,16) == GUARD,
                'Guard changed')
    require(not any(event['kind'] == 'model' for event in state.events), 'Unexpected modeled service')
    sources = [Path(__file__),ASM,ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('edit_refresh','current_settings','staged_settings','record_domains','runtime','native_probe')]]
    report = dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        code_bytes=len(code),code_sha256=sha(code),hook=hex(HOOK),native_tail=hex(TAIL),
        source_cell=dict(key=931,part=1,ownership_proven=False),
        full_original_commit_bodies=3,first_body_native_instructions=prefix_steps,
        changed_id=111,changed_count=1,zero_change_full_commit_published=True,
        original_return_registers_and_flags_equal=True,original_nonstack_memory_equal=True,
        publication_absent_before_tail=True,decoder_controls=controls,
        initialization=initialization,additional_record_domains=domains,
        modeled_services=0,camera_accessed=False,firmware_exported=False,
        limits=['Native commit routine and adapter only, not its entire Myset caller or concurrency.',
                'ACTIVE 931/part1 ownership, reset/import lifecycle and nonvolatile persistence remain unqualified.',
                'Marker code/storage are emulator-only allocations, not a camera placement proposal.',
                'Raw staged property 111 is a fixture; no public Picture Mode edit/callback claim.',
                'No boot/refresh publication, image snapshot, rendering consumer or visible look yet.',
                'Changed-ID count is not an end-to-end success status; no scheduling or atomicity proof.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    require(not a.out.exists(),'Choose a new output path')
    report = run(a.stock.read_bytes(),a.out)
    print(json.dumps({k:report[k] for k in ('passed','code_bytes','full_original_commit_bodies',
        'changed_count','zero_change_full_commit_published','modeled_services')}))


if __name__ == '__main__': main()
