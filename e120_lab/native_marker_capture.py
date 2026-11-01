"""Small native E120 commit -> image marker -> original job transport. MIT.

Capture producer/converter excerpts retain explicit omissions; job constructor,
Prepare, destructor and metadata allocation/release execute original code.
No camera, recipe render claim, whole-Myset claim or firmware export.
"""
import argparse
import copy
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE
from e120_lab import capture_handles as handles, native_marker_commit as commit
from e120_lab import job_lifecycle as life, preset_bind as tc
from e120_lab.current_settings import invoke
from e120_lab.mode_capture import select, PRODUCER, PRODUCER_END
from e120_lab.rec_mem_lock import ENTER, LEAVE
from e120_lab.record_domains import attach
from e120_lab.staged_settings import STAGED, EXTENT, native_copy, WRITE_INHIBIT

CODE, ROWS, OUTER = 0x1BA00000, 0x1BA01010, 0x1BA02000
ASM = ROOT/'e120_lab/asm/native_marker_capture.s'
GUARD = bytes([0xC3])*16
NEUTRAL, A, B, C = 0xE120FF00,0xE120FE01,0xE120FD02,0xE120FC03
SITES = ((handles.MATERIALIZE,'marker_new',bytes.fromhex('f1e004fa74344d')),
         (0x6022E754,'marker_free',bytes.fromhex('f91414f1e2')),
         (PRODUCER,'marker_capture',bytes.fromhex('04fccc81940000')))
PREPARE_SITE = 0x604F2DB5


def word(state, address):
    return struct.unpack('<I',state.read(address,4))[0]


def build(image, out):
    require(sha(image) == MAIN_SHA,'Exact E120 1.4 required')
    publisher = commit.build(image,out/'commit')
    allocation = life.build(image,out/'allocation')
    directory = out/'capture';directory.mkdir()
    definitions = dict(marker_rows=ROWS,native_slots=handles.SLOTS,
        native_new_resume=0x6022E181,native_free_resume=0x6022E759,
        native_capture_resume=0x60237DBF,native_write_inhibit=WRITE_INHIBIT,
        committed_marker=commit.PUBLISHED,native_prepare=life.PREPARE)
    commands = ([str(tc.AS),'-o','capture.o',str(ASM)],
        [str(tc.LD),f'-Ttext={CODE:#x}','--entry=marker_rows_init',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','capture.elf','capture.o'],
        [str(tc.OBJCOPY),'-O','binary','--only-section=.text','capture.elf','capture.bin'])
    for command in commands:
        subprocess.run(command,cwd=directory,check=True,capture_output=True,text=True)
    listing = subprocess.check_output([str(tc.NM),'-n','capture.elf'],cwd=directory,text=True)
    symbols = {r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split()) == 3}
    code = (directory/'capture.bin').read_bytes()
    require(symbols['marker_capture_end']-CODE == len(code),'Capture extent differs')
    return publisher,allocation,code,symbols


def candidate(image,built):
    publisher,allocation,code,symbols = built
    out = bytearray(life.candidate(image))
    tail = commit.TAIL-BASE
    out[tail:tail+6] = commit.candidate(image)[tail:tail+6]
    for at,name,expected in SITES:
        require(image[at-BASE:at-BASE+len(expected)] == expected,'Original capture hook differs')
        require(CODE <= symbols[name] < CODE+len(code),'Hook outside code')
        out[at-BASE:at-BASE+len(expected)] = b'\xdc'+struct.pack('<i',symbols[name]-at)+b'\xcb'*(len(expected)-5)
    require(image[PREPARE_SITE-BASE:PREPARE_SITE-BASE+7] == bytes.fromhex('dd2f33f9fff064'),
            'Original converter Prepare call differs')
    struct.pack_into('<i',out,PREPARE_SITE-BASE+1,symbols['marker_auto_prepare']-PREPARE_SITE)
    return bytes(out)


class Harness(handles.Harness):
    def __init__(self,image,built):
        super().__init__(image)
        self.image,self.built,self.symbols = image,built,built[3]
        self.heap = None
        s = self.state
        s.write(BASE,candidate(image,built))
        for name,address,data in (('marker_commit_code',commit.HOOK,built[0]),
                                 ('marker_capture_code',CODE,built[2]),
                                 ('marker_allocation_code',life.HOOK,built[1])):
            s.ram(name,address,data,aliases=False,executable=True)
        s.ram('marker_rows',ROWS-16,GUARD+bytes([0xA5])*116+GUARD,aliases=False)
        s.ram('published_marker',commit.PUBLISHED-16,GUARD+bytes(4)+GUARD,aliases=False)
        s.ram('commit_ids',commit.IDS-16,GUARD+bytes([0xA5])*2620+GUARD,aliases=False)
        s.ram('native_staging',STAGED,bytes([0xA5])*(EXTENT*2))
        self.domains = [attach(s,image,name) for name in ('store9','parameters_primary','store0e')]
        invoke(s,self.symbols['marker_rows_init'],0,4)
        require(s.read(ROWS,116) == bytes(116),'Native sidecar initialization differs')
        for name,address,data in (('outer_context',OUTER,bytes(288)),
                                 ('job_header',life.HEADER,life.input_header(3)),
                                 ('job_status',life.ERROR,bytes(2)),
                                 ('resource_lock',0x8FF001B0,bytes([0xA5])*4),
                                 ('hardware_gate_fixture',0x8FE00006,bytes(1))):
            s.ram(name,address,data,aliases=False)
        invoke(s,0x604BC28A,0x80,4)
        require(s.read(0x8FF001B0,4) == bytes(4),'Native resource init differs')
        self.publications = []

    def drive(self,entry,stops=()):
        s = self.state;start = s.steps
        for _ in range(160):
            remaining = 1500000-(s.steps-start)
            require(remaining > 0,'Marker lifecycle instruction budget exhausted')
            r = s.run({CALLER+7,handles.MATERIALIZE,ENTER,LEAVE,life.MALLOC,life.FREE} |
                      self.memory.hooks | set(stops),limit=remaining)
            require(r['status'] == 'breakpoint',f'Marker lifecycle boundary: {r}')
            pc = s.regs['pc']
            if pc in stops or pc == CALLER+7:
                require(self.lock.held is None and self.rec.held is None and self.memory.phase == 0,
                        'Marker lifecycle leaked a modeled lock')
                if pc == CALLER+7:
                    require(s.regs['sp'] == SP and all(s.regs[k] == v for k,v in SAVED.items()),
                            'Marker lifecycle return ABI differs')
                return pc
            if pc == handles.MATERIALIZE:
                require(entry == handles.ALLOCATE and self.lock.held == 0x6022DFAF,
                        'Unreviewed materialization')
                pointer = s.regs['d0']
                require(handles.POOL_BASE <= pointer < handles.POOL_BASE+28*handles.BLOCK_BYTES and
                        (pointer-handles.POOL_BASE)%handles.BLOCK_BYTES == 0,'Metadata pool extent differs')
                if pointer not in self.blocks:
                    s.ram(f'native_metadata_{pointer:x}',pointer,bytes([0xA5])*handles.BLOCK_BYTES)
                    self.blocks.add(pointer)
                step = s.run(set(),limit=1)
                require(step['status'] == 'instruction_limit' and s.regs['pc'] == self.symbols['marker_new'],
                        'Original allocator did not enter marker hook')
            elif pc in (life.MALLOC,life.FREE):
                require(self.heap is not None,'Unexpected heap boundary')
                self.heap.handle(s)
            elif pc in self.memory.hooks:self.memory.handle(s)
            elif s.regs['d0'] == 25:self.lock.handle(s)
            else:self.rec.handle(s)
        raise ValueError('Marker lifecycle model bound exceeded')

    def call(self,entry,mask,frame,registers,stops=()):
        s = self.state
        s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        s.regs = dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**registers)
        return self.drive(entry,stops)

    def publish(self,value):
        s = self.state
        invoke(s,0x602CBA7F,0x80,8,dict(d0=931,d1=1,a0=value))
        native_copy(s,0x602CBFE0,0xC0,12)
        before = s.steps
        self.call(commit.ENTRY,0xF0,36,{'a0':commit.IDS})
        require(s.regs['d0'] == 0 and word(s,commit.PUBLISHED) == value,'Native marker commit differs')
        self.publications.append(dict(marker=hex(value),changed_native_ids=0,native_instructions=s.steps-before))

    def marker(self,row):return word(self.state,ROWS+row['handle']*4)

    def capture(self,row):
        s = self.state
        s.write(handles.HANDLE_ARGUMENT,struct.pack('<I',row['handle']))
        before = s.read(row['pointer'],handles.BLOCK_BYTES)
        s.regs = dict(SAVED,pc=0x60237CE2,sp=SP,psw=0x800,d0=0,a0=0,a1=handles.HANDLE_ARGUMENT)
        r = s.run({0x60237CF1},limit=10000)
        require(r['status'] == 'breakpoint' and s.regs['pc'] == 0x60237CF1 and
                word(s,SP+16) == row['pointer'],'Original producer lookup differs')
        s.regs['pc'] = PRODUCER
        original = copy.deepcopy(s)
        original.write(PRODUCER,self.image[PRODUCER-BASE:PRODUCER-BASE+7])
        r = s.run({PRODUCER_END},limit=50000)
        require(r['status'] == 'breakpoint' and s.regs['pc'] == PRODUCER_END,'Capture hook stopped')
        control = original.run({PRODUCER_END},limit=50000)
        require(control['status'] == 'breakpoint' and s.regs == original.regs,
                'Capture hook changed original excerpt register result')
        expected = bytearray(before);expected[18475] = 3
        require(s.read(row['pointer'],handles.BLOCK_BYTES) == expected and
                s.read(row['pointer'],handles.BLOCK_BYTES) == original.read(row['pointer'],handles.BLOCK_BYTES),
                'Capture modified original metadata beyond mode byte')
        return dict(handle=row['handle'],metadata=hex(row['pointer']),marker=hex(self.marker(row)),
                    original_registers_equal=True,only_native_mode_byte_changed=True,
                    middle_producer_executed=False)

    def construct(self):
        require(self.heap is None or not self.heap.live,'Cannot reconstruct over live job')
        self.heap = life.Heap(life.JOB_BYTES+life.TAIL_BYTES,0xA5)
        self.call(life.CREATE,0xF0,40,dict(d0=0,a0=life.HEADER,a1=life.ERROR))
        require(self.state.regs['d0'] == life.JOB and self.state.read(life.ERROR,2) == bytes(2),
                'Original job constructor failed')
        require(self.state.read(life.JOB+life.JOB_BYTES,32) == bytes(32),'Job extension not cleared')
        # Same explicit source-input fixture as job_lifecycle.prepare. The full
        # metadata-to-job parameter converter is not executed here.
        self.state.write(life.JOB+36+4942,struct.pack('<4H',512,384,256,256))
        self.state.write(life.JOB+36+4950,struct.pack('<4H',384,512,256,256))
        self.state.write(life.JOB+5704,struct.pack('<2b',-2,3))

    def convert(self,row,expected):
        s = self.state
        s.write(OUTER+188,struct.pack('<2I',row['pointer'],life.JOB))
        s.write(SP+28,struct.pack('<I',OUTER))
        s.write(SP+36,struct.pack('<I',OUTER+192))
        s.regs = dict(SAVED,pc=0x604F2DAA,sp=SP,psw=0x800)
        control = copy.deepcopy(s)
        control.write(PREPARE_SITE,self.image[PREPARE_SITE-BASE:PREPARE_SITE-BASE+7])
        r = control.run({0x604F2DBC},limit=200000)
        require(r['status'] == 'breakpoint' and control.regs['pc'] == 0x604F2DBC,
                f'Stock Prepare comparison stopped: {r}')
        self.drive(None,{0x604F2DBC})
        require(s.regs['sp'] == SP and all(s.regs[k] == v for k,v in SAVED.items()) and
                s.regs['d0'] == control.regs['d0'] == 0,'Original Prepare ABI/status differs')
        require(word(s,life.JOB+life.JOB_BYTES) == expected,'Job did not acquire image marker')
        require(s.read(life.JOB,life.JOB_BYTES) == control.read(life.JOB,life.JOB_BYTES) and
                s.read(life.COMPANION,life.COMPANION_BYTES) == control.read(life.COMPANION,life.COMPANION_BYTES),
                'Marker changed original prepared job/companion bytes')
        require(s.read(life.JOB+life.JOB_BYTES+4,28) == bytes(28),'Marker escaped its trailer word')
        require(s.read(OUTER,288) == control.read(OUTER,288),'Original outer-context stores differ')

    def destroy(self):
        self.call(life.DESTROY,0xA0,12,{'d0':life.JOB})
        require(not self.heap.live and self.heap.freed == [life.COMPANION,life.JOB],
                'Original destructor/free order differs')

    def reject_context_mismatch(self):
        s = self.state
        saved = s.read(OUTER+192,4)
        s.write(OUTER+192,struct.pack('<I',life.JOB+4))
        s.write(SP+28,struct.pack('<I',OUTER))
        before = s.read(life.JOB,life.JOB_BYTES+32)
        companion = s.read(life.COMPANION,life.COMPANION_BYTES)
        self.call(self.symbols['marker_auto_prepare'],0xF0,100,{'d0':life.JOB})
        require(s.regs['d0'] == 0x9EC2 and s.read(life.JOB,life.JOB_BYTES+32) == before and
                s.read(life.COMPANION,life.COMPANION_BYTES) == companion,
                'Context mismatch changed job/companion or was accepted')
        s.write(OUTER+192,saved)


def run(stock,out):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = build(image,out/'build')
    h = Harness(image,built);s = h.state
    # Use a single native ordinary Picture Mode so that only marker changes
    # distinguish the two images, rather than relying on a different mode key.
    selected = select(s,h.rec,2)  # Original ordinary public mode 2 -> raw mode 3.
    h.publish(A)
    first = h.allocate();require(h.marker(first) == 0,'New row retained poison')
    captures = [h.capture(first)]
    require(h.marker(first) == A,'First image did not freeze committed marker')
    h.construct();h.convert(first,A)
    h.reject_context_mismatch()
    h.publish(B)
    second = h.allocate();captures.append(h.capture(second))
    captures.append(h.capture(first))
    require(h.marker(first) == A and h.marker(second) == B,'New preset contaminated old image')
    h.convert(first,A)
    h.release_image_resources(second)
    require(h.marker(second) == B,'Partial native cleanup erased live image marker')
    h.release(first)
    require(h.marker(first) == 0 and word(s,life.JOB+life.JOB_BYTES) == A,
            'Metadata release erased job copy or retained sidecar')
    h.call(life.PREPARE,0xF0,100,{'d0':life.JOB})
    require(s.regs['d0'] == 0 and word(s,life.JOB+life.JOB_BYTES) == A,
            'Internal Prepare replaced retained job marker')
    # Stale pointer with no live slot must not produce an old recipe.
    invoke(s,h.symbols['marker_find'],0xF0,20,{'a0':first['pointer']})
    require(s.regs['a0'] == 0 and s.regs['d0'] == NEUTRAL,'Released metadata accepted')
    h.publish(C)
    reused = h.allocate()
    require((reused['handle'],reused['pointer']) == (first['handle'],first['pointer']) and
            h.marker(reused) == 0,'Original address reuse did not clear marker')
    captures.append(h.capture(reused))
    require(h.marker(reused) == C and h.marker(second) == B and word(s,life.JOB+life.JOB_BYTES) == A,
            'Reuse contaminated another owner/job')
    h.convert(second,B)
    h.convert(reused,C)
    # A fresh image captured while original edits are inhibited is explicitly
    # neutral and remains neutral after inhibit ends, not recaptured later.
    third = h.allocate()
    h.convert(third,NEUTRAL)
    require(h.marker(third) == 0,'Job copy prematurely captured an unacquired image')
    s.write(WRITE_INHIBIT,b'\x01')
    captures.append(h.capture(third));s.write(WRITE_INHIBIT,b'\x00')
    captures.append(h.capture(third))
    require(h.marker(third) == NEUTRAL,'Inhibited image acquired a later marker')
    h.convert(third,NEUTRAL)
    # Negative identity control: duplicate live pointers are rejected rather
    # than choosing the first sidecar. This is a host fault injection only.
    duplicate_at = handles.SLOTS+second['handle']*handles.STRIDE+12
    pointer_before = s.read(duplicate_at,4)
    s.write(duplicate_at,struct.pack('<I',reused['pointer']))
    invoke(s,h.symbols['marker_find'],0xF0,20,{'a0':reused['pointer']})
    require(s.regs['a0'] == 0 and s.regs['d0'] == NEUTRAL,'Ambiguous live owner accepted')
    s.write(duplicate_at,pointer_before)
    h.destroy();h.construct()
    require(word(s,life.JOB+life.JOB_BYTES) == 0,'Reconstructed job retained marker')
    h.convert(second,B);h.destroy()
    for row in (second,reused,third):h.release(row)
    require(s.read(ROWS,116) == bytes(116) and s.read(handles.POOL,84) == h.initial_pool,
            'Final sidecar/pool cleanup differs')
    for address,size in ((ROWS,116),(commit.PUBLISHED,4),(commit.IDS,2620)):
        require(s.read(address-16,16) == GUARD and s.read(address+size,16) == GUARD,'Guard overwritten')
    sources = [Path(__file__),ASM,commit.ASM,life.ASM,ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('native_marker_commit','capture_handles','mode_capture','job_lifecycle','current_settings',
         'record_domains','staged_settings','runtime','native_probe','rec_mem_lock','memory_exclusion')]]
    report = dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        code_bytes=dict(commit=len(built[0]),allocation=len(built[1]),capture_and_job=len(built[2])),
        code_sha256=dict(commit=sha(built[0]),allocation=sha(built[1]),capture_and_job=sha(built[2])),
        sidecar_bytes=116,committed_bytes=4,job_extension_bytes=32,used_job_extension_bytes=4,
        selected_original_mode=selected,native_commits=h.publications,captures=captures,
        old_new_reused_images_isolated=True,released_identity_rejected=True,
        duplicate_live_identity_rejected=True,inhibited_capture_remains_neutral=True,
        mismatched_context_rejected_without_job_write=True,unacquired_image_copies_neutral=True,
        partial_cleanup_retains_marker=True,job_copy_survives_metadata_release_and_internal_prepare=True,
        conversion_refreshes_job_marker_including_neutral=True,reconstructed_job_starts_zero=True,
        original_prepared_job_and_companion_equal_stock=True,final_native_pool_and_rows_clean=True,
        native_instructions=s.steps,capture_lock_models=h.lock.events,rec_mem_models=h.rec.events,
        memory_exclusion_models=h.memory.events,source_cell_ownership_proven=False,
        capture_trigger_complete=False,render_consumers_connected=False,
        camera_accessed=False,firmware_exported=False,
        limits=['Explicit startup initialization of reserved lab sidecar; no physical placement or boot hook.',
                'Original allocation/release execute with narrowly checked uncontended semaphore/memory models; host supplies selected backing.',
                'Producer executes handle-lookup and Picture Mode read excerpts, skipping its middle; actual trigger timing/concurrency remains unqualified.',
                'Exact native metadata pointer only; aliases, other owner pools, stale use after address reuse and inter-CPU races are not qualified.',
                'The native owner must remain live through conversion. The copied job word survives later metadata release.',
                'Full original job constructor/Prepare/destructor with explicit two-allocation heap; original converter CALL excerpt with declared parameter inputs.',
                'Same ordinary raw mode 3 used for all images. No grain cache, HSL/tone/WB/grain recipe consumers or pixel effects are claimed.',
                'Updating a trailer alone does not invalidate native rendering caches; that remains consumer integration work.',
                'Candidate 931/part1 ownership, NV save/reload, full Myset route, boot/refresh publication and recovery remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a = p.parse_args();require(not a.out.exists(),'Choose a new output path')
    report = run(a.stock.read_bytes(),a.out)
    print(json.dumps({k:report[k] for k in ('passed','code_bytes','sidecar_bytes',
        'old_new_reused_images_isolated','original_prepared_job_and_companion_equal_stock','native_instructions')}))


if __name__ == '__main__':main()
