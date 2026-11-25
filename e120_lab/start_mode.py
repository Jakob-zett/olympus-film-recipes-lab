"""fenykl "Start mode": picture mode Grainy Film I through the public setter, and what it notifies.

SPDX-License-Identifier: MIT
Builds on mode_capture.py: the complete public setting edit 0x6029c270 (setting 111 =
picture mode) runs natively with the same narrowly checked semaphore/memory-exclusion
models. This probe adds what the plugin needs to know:
  - the decision the plugin makes (getter 0x6029c1ef, public values 12/13 = Grainy Film I/II),
  - which follow-up code the edit reaches (per-mode hook 0x602a0cd6 ->
    api_rec_Notify_Rec_Mode_Change 0x602dc2a3 -> 0x604f9b9d; change listeners 0x6029d496),
  - that a fresh capture then yields key 0x01010068 (Grainy Film I),
  - that setting the SAME value again changes no state outside the stack (so it is no refresh).
Emulator evidence only: no camera, no firmware export.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import CALLER, SP, SAVED, ENGINE, STACK
from e120_lab.edit_refresh import scalar
from e120_lab.memory_exclusion import MemoryExclusion
from e120_lab.rec_mem_lock import ENTER, LEAVE
from e120_lab.current_settings import invoke
from e120_lab import mode_capture as mc

SETTER, GETTER = 0x6029C270, 0x6029C1EF
PICTURE_MODE = 111
GRAINY_I, GRAINY_II = 12, 13            # public values (pmode_xlat: 8..0x13 -> raw 0x64..0x6d)
NATURAL = 1                             # public 1 -> raw 2 -> key 2
OBSERVE = {
    0x602A0CD6: 'per-mode hook of setting 111 (hook-table entry +0x18)',
    0x602DC2A3: 'api_rec_Notify_Rec_Mode_Change',
    0x604F9B9D: 'image-processing side of the notification',
    0x6029D496: 'setting change listeners (0x615dd334 / 0x615dd338)',
}


def writable(state):
    return {r.name: state.read(r.address, len(r.data)) for r in state.regions
            if 'w' in r.permissions and r.address not in (STACK, CALLER)}


def select(state, lock, public):
    """mode_capture.select with the follow-up entry points observed (each recorded once)."""
    memory = MemoryExclusion()
    hits, watch = [], set(OBSERVE)
    state.write(CALLER, b'\xdd' + struct.pack('<i', SETTER - CALLER) + bytes((0xE0, 16)))
    state.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0, d0=PICTURE_MODE, d1=public)
    start = state.steps
    for _ in range(200):
        result = state.run({CALLER + 7, ENTER, LEAVE} | memory.hooks | watch, limit=500000)
        if result['status'] != 'breakpoint' or state.regs['pc'] == CALLER + 7:
            break
        pc = state.regs['pc']
        if pc in watch:
            hits.append(hex(pc))
            watch.discard(pc)
        elif pc in memory.hooks:
            memory.handle(state)
        else:
            lock.handle(state)
    require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER + 7 and
            state.regs['sp'] == SP and all(state.regs[k] == v for k, v in SAVED.items()),
            f'Public mode edit stopped: {result.get("fault")}')
    require(lock.held is None and memory.phase == 0, 'Edit left a lock held')
    return dict(public_mode=public, native_instructions=state.steps - start,
                reached=[dict(address=h, what=OBSERVE[int(h, 16)]) for h in hits])


def get(state):
    value, _ = invoke(state, GETTER, 0xF0, 20, {'d0': PICTURE_MODE})
    return value


def start_mode(state, lock, image, records):
    """What main_start.c does once the GUI is up (dial P/A/S/M checked by the plugin)."""
    now = get(state)
    if now in (GRAINY_I, GRAINY_II):
        return dict(before=now, action='none: already Grainy Film')
    edit = select(state, lock, GRAINY_I)
    after = get(state)
    require(after == GRAINY_I and scalar(state, image, records, PICTURE_MODE) == 104,
            'Grainy Film I did not reach setting 111')
    return dict(before=now, action='set Grainy Film I', after=after, edit=edit)


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    state, records, lock = mc.setup(image)
    protected = {k: state.read(records[k][0], records[k][1]) for k in (0x85D4, 0x8B64)}
    cases = []

    # Power-on in Natural: the plugin sets Grainy Film I, a capture takes the Grainy key.
    select(state, lock, NATURAL)
    require(get(state) == NATURAL, 'Natural fixture')
    first = start_mode(state, lock, image, records)
    reached = {r['address'] for r in first['edit']['reached']}
    require({hex(a) for a in OBSERVE} <= reached, f'Edit did not reach all follow-ups: {reached}')
    mc.capture(state, 104)
    key = mc.processing_key(state)
    require(key['processing_key'] == '0x1010068', 'Capture after Start mode is not Grainy Film I')
    cases.append(dict(case='power-on in Natural', **first, capture=key))

    # Power-on already in Grainy Film I or II: nothing to do (no edit at all).
    again = start_mode(state, lock, image, records)
    require(again['action'].startswith('none'), 'Grainy Film I was set again')
    cases.append(dict(case='power-on in Grainy Film I', **again))
    select(state, lock, GRAINY_II)
    require(scalar(state, image, records, PICTURE_MODE) == 105, 'Grainy Film II raw value')
    two = start_mode(state, lock, image, records)
    require(two['action'].startswith('none') and get(state) == GRAINY_II, 'Grainy Film II was changed')
    cases.append(dict(case='power-on in Grainy Film II (kept)', **two))

    # The same value once more: the setter has no equality check and runs its hooks again,
    # but no state outside the stack changes, so nothing a later configuration compares moves.
    select(state, lock, GRAINY_I)
    before = writable(state)
    same = select(state, lock, GRAINY_I)
    after = writable(state)
    changed = sorted(name for name in before if before[name] != after[name])
    # 0x61862b48: 20 x 64-byte ring of temporary compose buffers for composite reads, with its
    # cursor 0x61863048 (current_settings.py); every getter call advances it. Scratch, not state.
    scratch = [n for n in changed if n.startswith('compound_scratch')]
    state_changed = [n for n in changed if n not in scratch]
    require(state_changed == [], f'Same-value edit changed state: {state_changed}')
    cases.append(dict(case='same value set again', **same, changed_regions=state_changed,
                      scratch_only=scratch,
                      note='hooks run, no data changes: not a colour-configuration refresh'))

    # Back to Natural as a control; the saved and ACTIVE banks never change.
    back = select(state, lock, NATURAL)
    mc.capture(state, 2)
    require(mc.processing_key(state)['processing_key'] == '0x2', 'Natural control key')
    cases.append(dict(case='control: back to Natural', **back))
    for k, data in protected.items():
        require(state.read(records[k][0], len(data)) == data, 'Saved/ACTIVE bank changed')
    return dict(
        probe='start-mode', main_sha256=sha(image), cases=cases,
        conclusion=[
            'Setting 111 to public 12 through 0x6029c270 runs the same follow-ups as any public edit: '
            'the per-mode hook, api_rec_Notify_Rec_Mode_Change and the change listeners. A fresh '
            'capture then carries raw mode 104 and the native key 0x01010068 (Grainy Film I).',
            'Setting the value it already has changes no data outside the stack: it cannot rebuild '
            'a cached colour configuration and is no refresh for main_refresh.',
            'Listener 0x6071bc7a queues only a fixed list of setting ids (not 111); listener '
            '0x6029a059 only logs. Neither needs the GUI task.'],
        limits=[
            'Semaphore 100 and memory-manager exclusion are the existing narrowly checked models; '
            'physical concurrency with the GUI task is not reproduced.',
            'The edit runs on the probe stack, not in a fenykl task; the RTOS, the GUI, live view '
            'and the screen redraw are not executed.',
            'The capture is the metadata-producer excerpt of mode_capture, not a full still.'],
        saved_and_active_banks_unchanged=True, camera_accessed=False, firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (
            Path(__file__), ROOT / 'e120_lab/mode_capture.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as out:
        out.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(report['cases']))))


if __name__ == '__main__':
    main()
