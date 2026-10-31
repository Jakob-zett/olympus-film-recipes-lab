"""Native E120 image-handle allocation, metadata lifetime and address reuse.

SPDX-License-Identifier: MIT
No camera access. RTOS contention, pixels and capture completion are not modeled.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import CALLER, SP, SAVED, ENGINE
from e120_lab.mode_capture import setup as mode_setup, select, PRODUCER, PRODUCER_END
from e120_lab.current_settings import invoke
from e120_lab.memory_exclusion import MemoryExclusion
from e120_lab.rec_mem_lock import ENTER, LEAVE

SLOTS, COUNT, STRIDE = 0x618471A8, 29, 20
POOL, POOL_BASE, BLOCK_BYTES = 0xA1C29020, 0xBDB753C0, 0xA400
ALLOCATE, RELEASE, GET = 0x6022DF9D, 0x6022E1AF, 0x6022E4A7
MATERIALIZE, INVALID = 0x6022E17A, 0x6022E4C2
PAIRS = {0x6022DFAF: 0x6022DFC4, 0x6022E214: 0x6022E23A,
         0x6022E2A6: 0x6022E2E7}
HANDLE_ARGUMENT = 0x19F20000


class CaptureLock:
    """Only semaphore-25 calls at the three inspected lifecycle pairs."""
    def __init__(self):
        self.held = None
        self.events = []

    def handle(self, state):
        reg = state.regs
        pc, ret = reg['pc'], reg['mdr']
        require(pc in (ENTER, LEAVE) and reg['d0'] == 25,
                'Unreviewed capture semaphore operation')
        frame = 20 if pc == ENTER else 16
        require(struct.unpack('<I', state.read(reg['sp'] + frame, 4))[0] == ret,
                'Capture semaphore frame return differs')
        if pc == ENTER:
            require(ret in PAIRS and reg['d1'] == 0xFFFFFFFF and self.held is None,
                    'Unexpected/reentrant capture wait')
            self.held = ret
        else:
            require(self.held is not None and ret == PAIRS[self.held],
                    'Unmatched capture release')
            self.held = None
        self.events.append(dict(operation='wait' if pc == ENTER else 'release',
                                caller_return=hex(ret), semaphore=25, modeled_result=0))
        state.skip_service('Explicit uncontended capture semaphore-25 model', 0)


class Harness:
    def __init__(self, image):
        self.state, self.records, self.rec = mode_setup(image)
        self.memory, self.lock = MemoryExclusion(), CaptureLock()
        self.blocks = set()
        s = self.state
        s.ram('native_capture_slots', SLOTS, b'\xa5' * (COUNT * STRIDE))
        s.ram('native_capture_queue', 0x618473EC, b'\xa5' * 30)
        s.ram('native_capture_counts', 0x6184740A, b'\xa5' * 6)
        invoke(s, 0x6022DF5D, 0x80, 12)
        require(all(s.read(SLOTS + i * STRIDE, 2) == bytes(2) for i in range(COUNT)),
                'Original capture initializer did not clear validity')
        # Explicit diagnostic-disabled scenario, not an inferred boot default.
        s.ram('allocation_trace_disabled_scenario', 0xA1C286EC, bytes(4))
        s.ram('capture_activity_scenario', 0x61844B12, b'\xa5' * 2)
        invoke(s, 0x60222DCD, 0, 0, {'d0': 0xFFFF, 'd1': 0})
        require(s.read(0x61844B12, 2) == bytes(2), 'Idle activity setter differs')
        self.initial_pool = s.read(POOL, 84)
        require(struct.unpack_from('<II', self.initial_pool, 8) == (POOL_BASE, BLOCK_BYTES),
                'Native metadata pool base/stride differs')
        require(struct.unpack_from('<H', self.initial_pool, 20)[0] == COUNT - 1,
                'Native metadata pool capacity differs')
        s.ram('capture_handle_argument', HANDLE_ARGUMENT, bytes(4), aliases=False)

    def row(self, handle):
        require(1 <= handle < COUNT, 'Not a capture handle')
        raw = self.state.read(SLOTS + handle * STRIDE, STRIDE)
        return dict(handle=handle, flags=int.from_bytes(raw[:2], 'little'),
                    pointer=struct.unpack_from('<I', raw, 12)[0],
                    resource=struct.unpack_from('<H', raw, 16)[0])

    def call(self, entry, mask, frame, registers, stops=()):
        s = self.state
        s.write(CALLER, b'\xdd' + struct.pack('<i', entry - CALLER) + bytes((mask, frame)))
        s.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0, **registers)
        start = s.steps
        for _ in range(128):
            remaining = 1000000 - (s.steps - start)
            require(remaining > 0, 'Capture lifecycle instruction budget exhausted')
            result = s.run({CALLER + 7, MATERIALIZE, ENTER, LEAVE} |
                           self.memory.hooks | set(stops), limit=remaining)
            require(result['status'] == 'breakpoint',
                    f'Capture lifecycle stopped: {result.get("fault", result["status"])}')
            pc = s.regs['pc']
            if pc in stops:
                require(self.lock.held is None and self.memory.phase == 0 and self.rec.held is None,
                        'Stopped with an outstanding lock')
                return pc
            if pc == CALLER + 7:
                require(s.regs['sp'] == SP and all(s.regs[k] == v for k, v in SAVED.items()),
                        'Capture lifecycle ABI differs')
                require(self.lock.held is None and self.memory.phase == 0 and self.rec.held is None,
                        'Capture lifecycle leaked a lock')
                return pc
            if pc == MATERIALIZE:
                require(entry == ALLOCATE and self.lock.held == 0x6022DFAF,
                        'Unreviewed metadata materialization')
                pointer = s.regs['d0']
                require(POOL_BASE <= pointer < POOL_BASE + (COUNT - 1) * BLOCK_BYTES and
                        (pointer - POOL_BASE) % BLOCK_BYTES == 0,
                        'Native allocation escaped the initialized metadata pool')
                # Native code chooses and books the resource first. The host
                # supplies backing bytes only, never an allocation return value.
                if pointer not in self.blocks:
                    s.ram(f'native_metadata_{pointer:x}', pointer, b'\xa5' * BLOCK_BYTES)
                    self.blocks.add(pointer)
                # Advance one instruction so the breakpoint does not repeat.
                step = s.run(set(), limit=1)
                require(step['status'] == 'instruction_limit' and s.regs['pc'] == MATERIALIZE + 2,
                        'Materialization instruction differs')
            elif pc in self.memory.hooks:
                self.memory.handle(s)
            elif s.regs['d0'] == 25:
                self.lock.handle(s)
            else:
                self.rec.handle(s)
        raise ValueError('Capture lifecycle model-call budget exhausted')

    def allocate(self):
        self.call(ALLOCATE, 0x80, 8, {'d0': 0})
        row = self.row(self.state.regs['d0'])
        require(row['flags'] & 4 and row['pointer'] in self.blocks,
                'Native allocation did not publish live metadata')
        require(self.state.read(row['pointer'] + 19764, 2) == bytes(2),
                'Native allocation did not reset the nested-resource handle')
        self.call(GET, 0, 20, {'d0': row['handle']})
        require(self.state.regs['a0'] == row['pointer'], 'Native getter differs from live slot')
        return row

    def release(self, row):
        self.call(RELEASE, 0x80, 24, {'d0': row['handle']})
        after = self.row(row['handle'])
        require(after['flags'] == 0, 'Native release retained validity')
        require(after['pointer'] == row['pointer'] and after['resource'] == row['resource'],
                'Expected stale pointer/resource storage differs')
        require(self.call(GET, 0, 20, {'d0': row['handle']}, {INVALID}) == INVALID,
                'Released handle was accepted by native getter')
        return after

    def capture_mode(self, row, public, raw):
        s = self.state
        edit = select(s, self.rec, public)
        s.write(HANDLE_ARGUMENT, struct.pack('<I', row['handle']))
        before = s.read(row['pointer'], BLOCK_BYTES)
        # Execute the real handle lookup + stack store at the metadata producer
        # entrance. Source arguments are zero only because the bounded excerpt
        # stores them but never dereferences them. The middle producer is NOT run.
        s.regs = dict(SAVED, pc=0x60237CE2, sp=SP, psw=0,
                      d0=0, a0=0, a1=HANDLE_ARGUMENT)
        result = s.run({0x60237CF1}, limit=10000)
        require(result['status'] == 'breakpoint' and s.regs['pc'] == 0x60237CF1 and
                s.regs['sp'] == SP and struct.unpack('<I', s.read(SP + 16, 4))[0] == row['pointer'],
                'Native producer entrance did not resolve the capture handle')
        s.regs['pc'] = PRODUCER
        result = s.run({PRODUCER_END}, limit=50000)
        expected = bytearray(before)
        expected[18475] = raw
        require(result['status'] == 'breakpoint' and s.regs['pc'] == PRODUCER_END and
                s.regs['sp'] == SP and s.read(row['pointer'], BLOCK_BYTES) == expected,
                'Mode capture did not change exactly its own image metadata byte')
        return dict(handle=row['handle'], metadata_pointer=hex(row['pointer']),
                    captured_raw_mode=raw, edit=edit,
                    excerpts=[['0x60237ce2', '0x60237cf1'], [hex(PRODUCER), hex(PRODUCER_END)]],
                    middle_producer_executed=False, only_mode_byte_changed=True)

    def release_image_resources(self, row):
        before = self.state.read(row['pointer'], BLOCK_BYTES)
        pool = self.state.read(POOL, 84)
        self.call(0x6022E23D, 0xB0, 32, {'d0': row['handle']})
        after = self.row(row['handle'])
        require(after['flags'] == 4 and after['pointer'] == row['pointer'] and
                after['resource'] == row['resource'], 'Partial cleanup changed metadata ownership')
        require(self.state.read(row['pointer'], BLOCK_BYTES) == before and
                self.state.read(POOL, 84) == pool, 'Partial cleanup changed metadata bytes/pool')
        self.call(GET, 0, 20, {'d0': row['handle']})
        require(self.state.regs['a0'] == row['pointer'], 'Retained metadata became inaccessible')
        return dict(entry='0x6022e23d', before=row, after=after,
                    complete_metadata_bytes_and_pool_unchanged=True, native_getter_still_valid=True)


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    h = Harness(image)
    s = h.state
    first, second = h.allocate(), h.allocate()
    require(first['handle'] != second['handle'] and first['pointer'] != second['pointer'],
            'Two live images share a capture handle or metadata block')
    captured = [h.capture_mode(first, 1, 2), h.capture_mode(second, 12, 104)]
    require(s.read(first['pointer'] + 18475, 1) == b'\x02' and
            s.read(second['pointer'] + 18475, 1) == b'\x68',
            'Current selection contaminated the earlier image metadata')
    retained = h.release_image_resources(second)
    # Distinct host sentinels represent occupied data, not a recipe or native
    # field assignment. They expose reuse without claiming bytes are available.
    marker = 64
    s.write(first['pointer'] + marker, b'OLD-A')
    s.write(second['pointer'] + marker, b'LIVEB')
    released = h.release(first)
    require(s.read(second['pointer'] + marker, 5) == b'LIVEB', 'Release damaged another image')
    reused = h.allocate()
    require((reused['handle'], reused['pointer'], reused['resource']) ==
            (first['handle'], first['pointer'], first['resource']),
            'Expected native handle/address/resource reuse was not observed')
    require(s.read(reused['pointer'] + marker, 5) == b'OLD-A',
            'Expected retained metadata payload was not observed')
    require(s.read(second['pointer'] + marker, 5) == b'LIVEB', 'Reuse damaged another image')
    h.release(reused)
    h.release(second)
    require(s.read(POOL, 84) == h.initial_pool, 'Metadata pool did not return to initial state')
    require(all(s.read(SLOTS + i * STRIDE, 2) == bytes(2) for i in range(COUNT)),
            'Capture slot validity leaked')
    return dict(passed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        allocated=[first, second], released=released, reused=reused,
        captured_modes=captured, partial_cleanup=retained,
        same_handle_pointer_and_resource_reused=True, old_payload_survives_reallocation=True,
        released_getter_reaches_invalid_branch=True, other_live_image_preserved=True,
        final_pool_byte_identical=True, all_slot_validity_cleared=True,
        native_instructions=s.steps, capture_lock_models=h.lock.events,
        memory_exclusion_models=h.memory.events,
        camera_accessed=False, firmware_exported=False, preset_association_implemented=False,
        limits=[
            'Native section-3 and slot initializers execute in bounded host memory; this is not full boot or capture.',
            'Only allocation argument 0 with stock default records and idle activity is exercised.',
            'Allocation trace is explicitly disabled. RTOS semaphore-25/100 and memory exclusion use checked uncontended models.',
            'Metadata backing is mapped after native allocation selects it; no pixels or processing success are supplied.',
            'Invalid getter stops before its diagnostic path, which is not executed or suppressed.',
            'Mode capture executes two separated original excerpts: handle lookup and mode-record write. The intervening producer, actual trigger and GUI are not executed.',
            'Slot +18 retains initialization poison in this scenario; active/queued images and other release paths remain unqualified.',
            'Partial cleanup is tested with nested metadata resource +19764 equal to zero; nested-resource release is not exercised.',
            'Sentinel bytes expose retained payload only. No metadata padding is declared free for presets.',
            'Capture IDs 1..28 are transient image handles, not preset IDs. New association storage, selection and persistence remain open.'],
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (
            Path(__file__), ROOT/'e120_lab/mode_capture.py', ROOT/'e120_lab/rec_mem_lock.py',
            ROOT/'e120_lab/memory_exclusion.py', ROOT/'e120_lab/runtime.py', ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('passed', 'native_instructions',
        'same_handle_pointer_and_resource_reused', 'old_payload_survives_reallocation')}))


if __name__ == '__main__':
    main()
