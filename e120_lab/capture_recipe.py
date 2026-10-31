"""Native image-owned v2 recipe copies with real metadata lifetime hooks. MIT.

Own reserved registry and heap backing are emulator fixtures. Bind is an
explicit API; menu selection, automatic recipe capture and persistence remain open.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE, Region
from e120_lab import capture_handles as handles, preset_bind as build_tools
from e120_lab import job_owned_preset as own, job_lifecycle as life
from e120_lab import preset_publication as pub, preset_transport as pt, preset_layout as layout
from e120_lab import pipeline_probe as p
from e120_lab.initialization_probe import startup_data
from e120_lab.rec_mem_lock import ENTER, LEAVE

CODE, REGISTRY, REGISTRY_BYTES = 0x1C800000, 0x1C820000, 480
PAYLOADS = (0x1E100000, 0x1E110000, 0x1E120000)
ASM = ROOT/'e120_lab/asm/capture_recipe.s'
CODE_SHA = '817061a731ea68b135467aac224a8eb8046e2a06f8d9c2d25ad4629539f2eac5'
SITES = ((0x6022E17A, 'image_metadata_new_hook', bytes.fromhex('f1e004fa74344d')),
         (0x6022E754, 'image_metadata_free_hook', bytes.fromhex('f91414f1e2')))


def build(image, directory):
    require(sha(image) == MAIN_SHA, 'Exact original E120 main required')
    previous = own.build(image, directory/'source_validator')
    target = directory/'capture'
    target.mkdir()
    defs = dict(capture_registry=REGISTRY, validate_source=previous[2]['validate_source'],
                native_malloc=life.MALLOC, native_free=life.FREE,
                native_acquire=0x604831A1, native_release=0x604831AB,
                native_metadata_new_resume=0x6022E181, native_metadata_free_resume=0x6022E759)
    for command in ([str(build_tools.AS), '-o', 'capture.o', str(ASM)],
        [str(build_tools.LD), f'-Ttext={CODE:#x}', '--entry=image_recipe_init',
         *[f'--defsym={k}={v:#x}' for k,v in defs.items()], '-o', 'capture.elf', 'capture.o'],
        [str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.text', 'capture.elf', 'capture.bin']):
        subprocess.run(command, cwd=target, check=True, capture_output=True, text=True)
    listing = subprocess.check_output([str(build_tools.NM), '-n', 'capture.elf'], cwd=target, text=True)
    symbols = {r.split()[2]: int(r.split()[0],16) for r in listing.splitlines() if len(r.split()) == 3}
    code = (target/'capture.bin').read_bytes()
    require(len(code) == symbols['image_recipe_end'] - CODE, 'Capture code extent differs')
    require(sha(code) == CODE_SHA, 'Unreviewed capture recipe code')
    return previous, code, symbols


def candidate(image, code, symbols):
    require(sha(image) == MAIN_SHA, 'Exact original E120 main required')
    require(CODE_SHA is not None and sha(code) == CODE_SHA, 'Unreviewed capture recipe code')
    out = bytearray(image)
    for at, name, expected in SITES:
        require(image[at-BASE:at-BASE+len(expected)] == expected, 'Metadata lifecycle prefix differs')
        require(CODE <= symbols[name] < CODE + len(code), 'Hook escapes owned code')
        out[at-BASE:at-BASE+len(expected)] = (b'\xdc' + struct.pack('<i', symbols[name]-at) +
                                                  b'\xcb' * (len(expected)-5))
    return bytes(out)


def relocated(source, destination):
    out = bytearray(source)
    struct.pack_into('<I', out, 8, destination+layout.TONE_OFFSET)
    struct.pack_into('<I', out, 16, destination+layout.TABLE_OFFSET)
    return bytes(out)


class Harness(handles.Harness):
    def __init__(self, image, built):
        super().__init__(image)
        self.image, self.built = image, built
        previous, code, self.symbols = built
        self.live, self.heap_events, self.fail_payload = {}, [], False
        self.stack = SP
        self.state.write(BASE, candidate(image, code, self.symbols))
        self.state.regions += [Region('shared_source_validation', own.HOOK, previous[1], 'rx'),
                               Region('image_recipe_extension', CODE, code, 'rx')]
        # The zero first word is a declared fresh-loader contract. Native init
        # must clear all remaining poison itself; no original RAM is borrowed.
        self.state.ram('owned_capture_registry', REGISTRY, bytes(4)+b'\xa5'*(REGISTRY_BYTES-4), aliases=False)
        self.invoke('image_recipe_init', 0, 4)
        require(self.state.read(REGISTRY, REGISTRY_BYTES) == b'E1CR'+bytes(REGISTRY_BYTES-4),
                'Owned registry initialization differs')
        self.state.ram('source_owner_input', pub.INPUT, struct.pack('<3I',0,0,0x100), aliases=False)
        self.call(pub.CREATE, 0xB0, 16, {'a0': pub.INPUT})
        require(self.state.regs['d0'] == pub.OWNER and pub.users(self.state) == 0,
                'Original source owner constructor failed')

    def heap(self):
        s = self.state
        pc, ret = s.regs['pc'], s.regs['mdr']
        if pc == life.MALLOC:
            size = s.regs['d0']
            if ret == 0x60482F1E:
                require(size == pub.OWNER_SIZE and pub.OWNER not in self.live, 'Unexpected source owner allocation')
                pointer, failed = pub.OWNER, False
            else:
                require(ret == self.symbols['image_recipe_malloc_return'] and size == layout.SIZE,
                        'Unreviewed capture recipe allocation')
                require(s.regs['psw'] & 0x800, 'Allocation attempted with interrupts disabled')
                pointer = next((p for p in PAYLOADS if p not in self.live), None)
                require(pointer is not None, 'Capture test heap exhausted')
                failed = self.fail_payload
            if not failed:
                s.ram(f'capture_heap_{pointer:x}', pointer, b'\xa5'*size, aliases=False)
                self.live[pointer] = size
            self.heap_events.append(dict(operation='malloc', requested=size, pointer=hex(0 if failed else pointer),
                                         caller_return=hex(ret), modeled=True))
            s.skip_service('Bounded image-recipe/source-owner heap allocation', 0)
            s.regs['a0'] = 0 if failed else pointer
        else:
            require(pc == life.FREE and ret in (self.symbols['image_recipe_drop_free_return'],
                    self.symbols['image_recipe_discard_return']), 'Unreviewed capture recipe free')
            pointer = s.regs['a0']
            require(pointer in PAYLOADS and self.live.get(pointer) == layout.SIZE, 'Unmatched capture recipe free')
            self.live.pop(pointer)
            s.skip_service('Bounded image-recipe free with immediate unmap', 0)
            s.regions = [r for r in s.regions if r.address != pointer]
            self.heap_events.append(dict(operation='free', pointer=hex(pointer), caller_return=hex(ret), modeled=True))

    def drive(self, entry, stops=()):
        s = self.state
        start = s.steps
        for _ in range(160):
            remaining = 1000000 - (s.steps-start)
            require(remaining > 0, 'Capture recipe instruction budget exhausted')
            result = s.run({CALLER+7, handles.MATERIALIZE, ENTER, LEAVE, life.MALLOC, life.FREE} |
                           self.memory.hooks | set(stops), limit=remaining)
            require(result['status'] == 'breakpoint', f'Capture recipe stopped: {result.get("fault", result["status"])}')
            pc = s.regs['pc']
            if pc in stops: return pc
            if pc == CALLER+7:
                require(s.regs['sp'] == self.stack and all(s.regs[k] == v for k,v in SAVED.items()),
                        'Capture recipe ABI differs')
                require(self.lock.held is None and self.memory.phase == 0 and self.rec.held is None,
                        'Capture recipe leaked a modeled lock')
                return pc
            if pc == handles.MATERIALIZE:
                require(entry == handles.ALLOCATE and self.lock.held == 0x6022DFAF,
                        'Unreviewed metadata materialization')
                pointer = s.regs['d0']
                require(handles.POOL_BASE <= pointer < handles.POOL_BASE+28*handles.BLOCK_BYTES and
                        (pointer-handles.POOL_BASE) % handles.BLOCK_BYTES == 0,
                        'Metadata allocation escaped initialized pool')
                if pointer not in self.blocks:
                    s.ram(f'native_metadata_{pointer:x}', pointer, b'\xa5'*handles.BLOCK_BYTES)
                    self.blocks.add(pointer)
                result = s.run(set(), limit=1)
                require(result['status'] == 'instruction_limit' and s.regs['pc'] == self.symbols['image_metadata_new_hook'],
                        'Allocator did not enter lifecycle hook')
            elif pc in (life.MALLOC, life.FREE): self.heap()
            elif pc in self.memory.hooks: self.memory.handle(s)
            elif s.regs['d0'] == 25: self.lock.handle(s)
            else: self.rec.handle(s)
        raise ValueError('Capture recipe service budget exhausted')

    def call(self, entry, mask, frame, registers, stops=(), psw=0x800):
        self.state.write(CALLER, b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        self.state.regs = dict(SAVED, pc=CALLER, sp=self.stack, psw=psw, **registers)
        return self.drive(entry, stops)

    def invoke(self, name, mask, frame, registers=None, stops=()):
        self.call(self.symbols[name], mask, frame, registers or {}, stops)
        return self.state.regs['d0'], self.state.regs['a0']

    def association(self, handle):
        return struct.unpack('<4I', self.state.read(REGISTRY+16+handle*16,16))

    def stage(self, binding, preset, gain):
        self.call(pub.SELECT, 0xF0, 24, {'a0': pub.OWNER, 'a1': pub.OWNER+pub.STAGE})
        require(self.state.regs['d0'] == 1, 'No source slot available')
        slot = pub.word(self.state, pub.OWNER+pub.STAGE)
        extra,_ = layout.native_extra(self.image, binding['base_request'])
        data = layout.compile_payload(slot, binding['extras'][0].data, extra,
            binding['extras'][1].data, binding['tone'], preset.wb, gain)
        self.state.write(slot, data)
        self.call(pub.PUBLISH, 0xB0, 20, {'a0': pub.OWNER, 'a1': pub.OWNER+pub.STAGE, 'd0': 1})
        require(pub.word(self.state, pub.OWNER+pt.SOURCE_CURRENT) == slot, 'Source publication failed')
        return slot, data

    def bind(self, handle, owner=pub.OWNER):
        return self.invoke('image_recipe_bind', 0xF0, 64, {'d0': handle, 'a1': owner})

    def copy_across_reuse(self):
        """Adversarial same-core interleave, not a claim of a real RTOS race."""
        original = self.allocate()
        generation = self.association(original['handle'])[2]
        loop = self.symbols['image_recipe_copy_loop']
        self.invoke('image_recipe_bind',0xF0,64,{'d0':original['handle'],'a1':pub.OWNER},{loop})
        s = self.state
        require(s.regs['pc'] == loop and pub.users(s) == 1, 'Copy did not retain source')
        result = s.run(set(),limit=7*40)
        require(result['status'] == 'instruction_limit' and s.regs['pc'] == loop and
                s.regs['d2'] == 1046-40 and s.regs['psw'] & 0x800,
                'Expected interruptible 160-byte partial copy')
        registers, caller, stack = dict(s.regs), s.read(CALLER,7), self.stack
        self.stack = SP-0x4000
        try:
            self.release(original)
            replacement = self.allocate()
            require(replacement['handle'] == original['handle'] and
                    replacement['pointer'] == original['pointer'] and
                    self.association(replacement['handle'])[2] == generation+1 and pub.users(s) == 1,
                    'Interleave failed to reuse the native image while source stayed leased')
        finally:
            self.stack = stack
            s.write(CALLER,caller)
            s.regs = registers
        self.drive(self.symbols['image_recipe_bind'])
        require(s.regs['d0'] == 0x9EC2 and s.regs['a0'] == 0 and pub.users(s) == 0 and
                self.association(replacement['handle'])[1] == 0 and self.live == {pub.OWNER:pub.OWNER_SIZE},
                'Stale partial copy published, leaked or retained the source')
        self.release(replacement)
        return dict(copied_before_interleave=160, same_handle_and_metadata_reused=True,
                    generation_before=generation,generation_after=generation+1,
                    stale_copy_freed=True,new_image_association_empty=True,source_lease_released=True,
                    actual_rtos_scheduling=False)


def run(stock, directory):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    built = build(image, directory)
    print('Assembled and verified own recipe/lifecycle code.', flush=True)
    h = Harness(image, built)
    s = h.state
    print('Native metadata registry and source owner initialized.', flush=True)
    helpers,_ = p.load_helpers(image)
    runtime,_ = startup_data(image)
    presets = (pt.WitnessPreset('capture-A', ((0,'s',17),), (-2,3)),
               pt.WitnessPreset('capture-B', ((0,'s',-17),), (1,-1)))
    bindings = [pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    b_curve = tuple(v+min(v,1023-v)//16 for v in struct.unpack('<256H',bindings[1]['tone']))
    pt.WitnessPreset('capture-tone-B',tone=b_curve).validate()
    bindings[1]['tone'] = struct.pack('<256H',*b_curve)
    slot_a, source_a = h.stage(bindings[0],presets[0],256)
    first = h.allocate()
    status, a = h.bind(first['handle'])
    require(status == 0 and a in PAYLOADS and s.read(a,layout.SIZE) == relocated(source_a,a),
            'First capture did not own the complete recipe')
    require(h.association(first['handle'])[3] == 104, 'Nonzero grain did not record the prepared ART mode')
    require(pub.users(s) == 0, 'First capture leaked source lease')
    print('First image owns its full v2 recipe; source lease released.', flush=True)
    slot_b, source_b = h.stage(bindings[1],presets[1],768)
    second = h.allocate()
    status,b = h.bind(second['handle'])
    require(status == 0 and b != a and s.read(b,layout.SIZE) == relocated(source_b,b),
            'Second capture did not own its distinct recipe')
    count = len(h.heap_events)
    require(h.bind(first['handle']) == (0,a) and len(h.heap_events) == count and
            s.read(a,layout.SIZE) == relocated(source_a,a), 'Rebinding changed an already captured image')
    retained = h.release_image_resources(second)
    require(s.read(b,layout.SIZE) == relocated(source_b,b) and h.association(second['handle'])[1] == b,
            'Partial picture cleanup destroyed captured recipe')
    generation = h.association(first['handle'])[2]
    h.release(first)
    require(a not in h.live and h.association(first['handle']) == (0,0,generation,0),
            'Final image release retained owned recipe')
    require(h.invoke('image_recipe_get',0,4,{'d0':first['handle']}) == (0,0), 'Released image getter retained copy')
    reused = h.allocate()
    require(reused['handle'] == first['handle'] and reused['pointer'] == first['pointer'] and
            h.association(reused['handle']) == (reused['pointer'],0,generation+1,0),
            'Native image reuse retained previous association')
    status,again = h.bind(reused['handle'])
    require(status == 0 and again == a and s.read(again,layout.SIZE) == relocated(source_b,again),
            'Reused payload address contains old recipe')
    h.release(reused)
    h.release(second)
    print('Two images, partial cleanup, full release and address reuse passed.', flush=True)
    failure = h.allocate()
    h.fail_payload = True
    require(h.bind(failure['handle']) == (0x9EC3,0) and pub.users(s) == 0 and
            h.association(failure['handle'])[1] == 0, 'Allocation failure published or leaked a recipe')
    h.fail_payload = False
    count = len(h.heap_events)
    h.call(h.symbols['image_recipe_bind'],0xF0,64,{'d0':failure['handle'],'a1':pub.OWNER},psw=0)
    require(s.regs['d0'] == 0x9EC2 and s.regs['a0'] == 0 and len(h.heap_events) == count and pub.users(s) == 0,
            'IRQ-disabled capture attempted allocation or source lease')
    s.write(pub.OWNER+pt.SOURCE_USERS,b'\xff\xff')
    require(h.bind(failure['handle']) == (0x9EC2,0) and len(h.heap_events) == count and
            pub.users(s) == 65535 and s.regs['psw'] & 0x800, 'Saturated lease counter wrapped or lost IRQ state')
    s.write(pub.OWNER+pt.SOURCE_USERS,bytes(2))
    old = s.read(slot_b+136,1)
    s.write(slot_b+136,b'\x08')
    count = len(h.heap_events)
    require(h.bind(failure['handle']) == (0x9EC2,0) and len(h.heap_events) == count and pub.users(s) == 0,
            'Invalid WB source reached allocation/publication')
    s.write(slot_b+136,old)
    require(h.bind(failure['handle'],0) == (0,0), 'Legacy source created a private association')
    h.release(failure)
    _, ordinary = h.stage(bindings[0],presets[0],0)
    plain = h.allocate()
    status, pointer = h.bind(plain['handle'])
    require(status == 0 and s.read(pointer,layout.SIZE) == relocated(ordinary,pointer) and
            h.association(plain['handle'])[3] == 3, 'Zero grain ordinary-path information differs')
    h.release(plain)
    interleave = h.copy_across_reuse()
    print('Stale copy after native image release/reuse was discarded without a leak.',flush=True)
    before = s.read(REGISTRY,REGISTRY_BYTES)
    require(h.invoke('image_recipe_init',0,4)[0] == 0x9EC2 and s.read(REGISTRY,REGISTRY_BYTES) == before,
            'Repeated startup erased live registry generations')
    for handle in (0,29,0xFFFFFFFF):
        require(h.invoke('image_recipe_get',0,4,{'d0':handle}) == (0x9EC2,0) and
                s.read(REGISTRY,REGISTRY_BYTES) == before, 'Invalid handle accessed association')
    require(h.live == {pub.OWNER:pub.OWNER_SIZE} and pub.users(s) == 0,
            'Image recipe heap/source lease not empty after releases')
    require(s.read(handles.POOL,84) == h.initial_pool, 'Native metadata pool did not return to baseline')
    require(all(h.association(i)[0:2] == (0,0) for i in range(1,29)), 'Association leak')
    return dict(passed=True, main_sha256=sha(image), stock_sha256=sha(stock),
        code_bytes=len(built[1]), code_sha256=sha(built[1]), registry_reserved_bytes=REGISTRY_BYTES,
        complete_recipes_copied=True, source_lease_released_after_copy=True,
        later_source_change_preserves_first_image=True, first_bind_is_idempotent=True,
        partial_cleanup=retained, final_release_frees_copy=True,
        same_image_and_heap_addresses_reused_with_new_recipe=True,
        allocation_failure_does_not_publish_or_leak=True, invalid_wb_refused_before_allocation=True,
        irq_disabled_and_full_lease_counter_refused=True,zero_grain_prepares_ordinary_mode=True,
        stale_copy_interleave=interleave,
        invalid_handles_and_reinitialization_refused=True, native_metadata_pool_restored=True,
        heap_events=h.heap_events, native_instructions=s.steps,
        camera_accessed=False, firmware_exported=False, automatic_recipe_selection=False,
        limits=[
            'Only metadata allocation and full-release hooks are patched into original firmware. Recipe bind is called through an explicit native API at a controlled boundary.',
            'The 480-byte registry and extension addresses are separately reserved host regions; physical placement, boot initialization and RAM availability remain unqualified.',
            'Source payloads are host-authored v2 witnesses in a natively constructed/selected/published owner; no menu or permanent preset bank exists.',
            'Source-owner and recipe malloc/free use exact bounded host heap models. Native metadata allocation remains original code with mapped backing.',
            'Borrowed recipe lookup requires the caller to retain native image ownership. Physical concurrency, alternate capture routes and repeated RAW editing are not qualified.',
            'The raw-mode field is derived for the existing ordinary/grain witness paths but is not yet written to captured metadata or passed to the job.',
            'No successful pixel pipeline, visual Fuji matching, update container or camera operation is established.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in (
            Path(__file__),ASM,own.ASM,ROOT/'e120_lab/capture_handles.py',ROOT/'e120_lab/preset_layout.py',
            ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report = run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=report['native_instructions'],
                         code_bytes=report['code_bytes'])))


if __name__ == '__main__': main()
