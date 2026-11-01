"""Image recipe -> automatic job snapshot -> original E120 processing stages. MIT.

Single retained emulator state, native image allocation/free and job lifecycle.
No camera access, successful pixels, GUI presets or installable firmware.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE, Region
from e120_lab import capture_recipe as capture, job_owned_preset as own, job_lifecycle as life
from e120_lab import preset_cycle as cycle, job_owned_grain as grain, preset_cache as cache
from e120_lab import preset_transport as pt, preset_publication as pub, preset_bind as build_tools
from e120_lab import pipeline_probe as p, preset_layout as layout
from e120_lab.grain_cache import CACHE, native_key
from e120_lab.initialization_probe import startup_data
from e120_lab import art_variant

CODE = 0x1C840000
ASM = ROOT/'e120_lab/asm/image_job_bridge.s'
CODE_SHA = '60a32cd4476bcb8eb647cf1c5e3fce9f40ed8489b0bfc25c323e4b70aba1d823'


def build(image,directory):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    captured = capture.build(image,directory/'capture')
    processing = cycle.build(image,directory/'processing')
    target = directory/'bridge';target.mkdir()
    defs = dict(capture_registry=capture.REGISTRY,
        image_recipe_acquire=captured[2]['image_recipe_acquire'],
        image_recipe_release=captured[2]['image_recipe_release'],
        image_registry_entry=captured[2]['registry_entry'],
        prior_auto_prepare=cycle.HOOK,native_malloc=life.MALLOC,native_free=life.FREE,
        native_rgb_generation=0x6047B80C,native_tone_generation=0x6047B83A,native_hsl_generation=0x6047B7DE)
    for command in ([str(build_tools.AS),'-o','bridge.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={CODE:#x}','--entry=image_auto_prepare',
         *[f'--defsym={k}={v:#x}' for k,v in defs.items()],'-o','bridge.elf','bridge.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','bridge.elf','bridge.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    listing = subprocess.check_output([str(build_tools.NM),'-n','bridge.elf'],cwd=target,text=True)
    symbols = {r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split())==3}
    code = (target/'bridge.bin').read_bytes()
    require(sha(code) == CODE_SHA,f'Unreviewed image-job bridge: {len(code)} bytes, {sha(code)}')
    return captured,processing,code,symbols


def candidate(image,built):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    captured,processing,code,symbols = built
    require(sha(code) == CODE_SHA,'Unreviewed image-job bridge')
    out = bytearray(capture.candidate(image,captured[1],captured[2]))
    processed = cycle.candidate(image,processing)
    for i,(original,changed) in enumerate(zip(image,processed)):
        if original != changed:
            require(out[i] == original,'Capture and processing patches overlap')
            out[i] = changed
    require(CODE <= symbols['image_auto_prepare'] < CODE+len(code),'Bridge entry escapes own code')
    struct.pack_into('<i',out,cycle.SITE-BASE+1,symbols['image_auto_prepare']-cycle.SITE)
    return bytes(out)


class ProcessingHeap:
    """Callable capture heap adapter and the existing processing-runner interface."""
    def __init__(self,h,fallback):
        self.h,self.fallback = h,fallback
        self.stops,self.freed,self.fail_snapshot,self.snapshot_allocations = set(),[],False,0

    @property
    def live(self): return self.h.live

    def __call__(self):
        h,s = self.h,self.h.s
        pc,ret = s.regs['pc'],s.regs['mdr']
        allocations = {getattr(h,'allocation_hook',life.HOOK)+7:(life.JOB,life.JOB_BYTES+32),
                       0x60476CC1:(life.COMPANION,life.COMPANION_BYTES),
                       h.bridge_symbols['image_job_malloc_return']:(own.SNAPSHOT,layout.SIZE)}
        if pc == life.MALLOC and ret in allocations:
            pointer,size = allocations[ret]
            require(s.regs['d0'] == size and pointer not in h.live,'Unexpected processing allocation')
            failed = pointer == own.SNAPSHOT and self.fail_snapshot
            if pointer == own.SNAPSHOT:self.snapshot_allocations += 1
            if not failed:
                s.ram(f'image_processing_{pointer:x}',pointer,b'\xa5'*size,aliases=False)
                h.live[pointer] = size
            h.heap_events.append(dict(operation='malloc',requested=size,pointer=hex(0 if failed else pointer),
                                     caller_return=hex(ret),modeled=True))
            s.skip_service('Bounded native-job/image-to-job copy allocation',0)
            s.regs['a0'] = 0 if failed else pointer
        elif pc == life.FREE and s.regs['a0'] in (life.JOB,life.COMPANION,own.SNAPSHOT):
            pointer = s.regs['a0']
            require(pointer in h.live,'Repeated processing free')
            h.live.pop(pointer);self.freed.append(pointer)
            s.skip_service('Bounded processing free with immediate unmap',0)
            s.regions = [r for r in s.regions if r.address != pointer]
            h.heap_events.append(dict(operation='free',pointer=hex(pointer),caller_return=hex(ret),modeled=True))
        else:self.fallback()

    def run(self,state):
        require(state is self.h.s,'Processing runner received another state')
        self.h.drive(None,self.stops)
        return dict(status='breakpoint')


class Harness(capture.Harness):
    def __init__(self,image,built):
        super().__init__(image,built[0])
        self.s = self.state
        self.bridge_symbols = built[3]
        processing,auto_code = built[1]
        self.job_symbols,self.gs = processing[2],processing[4]
        require(processing[1] == built[0][0][1],'Shared validation/snapshot code differs')
        self.s.write(BASE,candidate(image,built))
        self.s.regions.extend((Region('job_allocation_adapter',life.HOOK,processing[0],'rx'),
            Region('owned_grain_adapters',grain.HOOK,processing[3],'rx'),
            Region('prior_auto_prepare',cycle.HOOK,auto_code,'rx'),
            Region('image_job_bridge',CODE,built[2],'rx')))
        self.heap = ProcessingHeap(self,super().heap)
        self.s.ram('image_outer_context',cycle.OUTER,bytes(288),aliases=False)
        self.s.ram('image_constructor_header',life.HEADER,bytes(32),aliases=False)
        self.s.ram('image_constructor_status',life.ERROR,bytes(2),aliases=False)
        self.s.ram('resource_lock_state',0x8FF001B0,b'\xa5'*4,aliases=False)
        self.s.ram('resource_hardware_gate_fixture',0x8FE00006,bytes(1),aliases=False)
        self.invoke(0x604BC28A,0x80,4,{})
        require(self.s.read(0x8FF001B0,4) == bytes(4),'Resource lock initialization differs')
        self.s.ram('processing_generation_fixture',own.GENERATIONS,struct.pack('<3I',*own.GENERATION_SEED))
        self.s.regions.extend((Region('ready_cache_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
            Region('unreadable_cached_texture',CACHE+8,b'\xa5'*88,'w',True),
            Region('ready_cache_reference',CACHE+96,struct.pack('<HBB',1,2,0xA5),'rw',True)))
        self.processing = cache.CacheRun(self)

    def invoke(self,entry,mask,frame,registers=None,stops=()):
        if isinstance(entry,str):return super().invoke(entry,mask,frame,registers,stops)
        self.call(entry,mask,frame,registers or {},stops)
        return self.s.regs['d0']

    excerpt = own.Harness.excerpt
    request = grain.Harness.request
    configure = grain.Harness.configure

    def prepare(self):return self.invoke(life.PREPARE,0xF0,100,{'d0':life.JOB})

    def construct_job(self,row,*,override_key=None):
        require(not any(p in self.live for p in (life.JOB,life.COMPANION,own.SNAPSHOT)),
                'Cannot replace a live processing job')
        s = self.s
        context = bytearray(288)
        struct.pack_into('<4I',context,184,row['handle'],row['pointer'],0,0)
        s.write(cycle.OUTER,context)
        # Scene remains an explicit scenario. Variant comes from its original
        # capture producer; do not overwrite it with a successful fixture here.
        s.write(row['pointer']+18452,struct.pack('<H',3))
        header = bytearray(32);header[8:12] = b'\xa5'*4;header[19] = 1
        s.write(life.HEADER,header)
        self.invoke(0x604F777C,0xF0,28,{'a0':cycle.OUTER,'a1':life.HEADER+8})
        raw = s.read(life.HEADER+8,4)
        key = raw[0]<<24 | raw[1]<<16 | int.from_bytes(raw[2:4],'little')
        require(key in (3,grain.KEY),'Unqualified captured processing key')
        if override_key is not None:
            require(override_key == 3,'Only reviewed negative constructor-key control')
            s.write(life.HEADER,life.input_header(override_key));key = override_key
        self.invoke(life.CREATE,0xF0,40,{'a0':life.HEADER,'a1':life.ERROR,'d0':0})
        require(s.regs['d0'] == life.JOB and pub.word(s,life.JOB+12176) == key and
                pub.word(s,life.JOB+pt.JOB_SOURCE) == 0,'Native constructor state differs')
        s.write(cycle.OUTER+192,struct.pack('<I',life.JOB))
        # Declared post-converter source inputs, as in the prior complete Prepare
        # qualification. The full metadata parameter converter is NOT executed.
        s.write(life.JOB+36,p.job_fixture(3,0,0x200)[36:100])
        s.write(life.JOB+36+4942,struct.pack('<4H',*pt.BASE_GAINS))
        s.write(life.JOB+36+4950,struct.pack('<4H',*pt.THUMB_GAINS))
        s.write(life.JOB+5704,struct.pack('<2b',6,-6))
        s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))
        return key

    def finish_caller(self,*,pause_copy=False):
        old = set(self.heap.stops)
        self.heap.stops.update((0x604F2DBC,life.PREPARE))
        if pause_copy:self.heap.stops.add(self.bridge_symbols['image_job_copy_loop'])
        entered = 0
        try:
            for _ in range(8):
                self.heap.run(self.s)
                pc = self.s.regs['pc']
                if pause_copy and pc == self.bridge_symbols['image_job_copy_loop']:return 'paused',entered
                if pc == 0x604F2DBC:break
                require(pc == life.PREPARE,'Unexpected image-job Prepare boundary')
                entered += 1
                result = self.s.run(set(),limit=1)
                require(result['status'] == 'instruction_limit','Cannot advance native Prepare')
            else:raise ValueError('Image-job Prepare observation bound')
            require(self.s.regs['sp'] == self.stack and all(self.s.regs[k] == v for k,v in SAVED.items()),
                    'Original Prepare caller ABI differs')
            return self.s.regs['d0'],entered
        finally:self.heap.stops = old

    def caller_prepare(self,*,pause_copy=False):
        self.s.write(self.stack+28,struct.pack('<I',cycle.OUTER))
        self.s.write(self.stack+36,struct.pack('<I',cycle.OUTER+192))
        self.s.regs = dict(SAVED,pc=0x604F2DAA,sp=self.stack,psw=0x800)
        return self.finish_caller(pause_copy=pause_copy)

    def cleanup_job(self):
        before = len(self.heap.freed)
        self.invoke(0x604F322C,0x30,28,{'a0':cycle.OUTER})
        freed = self.heap.freed[before:]
        require(freed in ([life.COMPANION,own.SNAPSHOT,life.JOB],[life.COMPANION,life.JOB]) and
                not any(p in self.live for p in (life.JOB,life.COMPANION,own.SNAPSHOT)),
                'Original context cleanup leaked a processing allocation')
        require(pub.word(self.s,cycle.OUTER+196) == 0 and pub.OWNER in self.live and
                struct.unpack('<H',self.s.read(CACHE+96,2))[0] == 1,'Processing cleanup changed capture/bank ownership')
        return dict(native_cleanup='0x604f322c',free_order=list(map(hex,freed)),authoring_bank_retained=True)

    run_failure = cycle.Harness.run_failure


def check_processing(h,binding,preset,gain):
    s = h.s
    wanted = pt.expected_wb(pt.BASE_GAINS,*preset.wb)
    require(struct.unpack('<4H',s.read(life.JOB+12190,8)) == wanted,'Image WB did not reach original Prepare')
    require(pub.word(s,life.JOB+pt.JOB_SOURCE) == 0,'Bridge attached a global source owner')
    before = s.read(own.SNAPSHOT,layout.SIZE)
    count = h.heap.snapshot_allocations
    require(h.prepare() == 0 and h.prepare() == 0 and h.heap.snapshot_allocations == count and
            s.read(own.SNAPSHOT,layout.SIZE) == before,'Internal Prepare resampled image/global state')
    stages = []
    for kind,stage in ((0,0),(3,0x100),(3,0x101)):
        row,config,_ = h.configure(kind,stage,0)
        require(row['mono'] == 0,'Image-owned color grain retained monochrome')
        if kind == 0:pt.check_color(bytes(524)+config,binding['raw'],preset.edits)
        if stage == 0x100:require(row['source1'] == [gain,0,0],'Grain gain came from another image')
        if stage == 0x101:
            require(row['tone'] == hex(own.SNAPSHOT+layout.TONE_OFFSET) and
                    s.read(own.SNAPSHOT+layout.TONE_OFFSET,512) == binding['tone'],'Image tone did not reach final stage')
        stages.append(row)
    return dict(wb_gains=list(wanted),stages=stages,internal_prepare_kept_recipe=True,
                job_source_owner_zero=True,run_failure=h.run_failure(),cleanup=h.cleanup_job())


def run(stock,directory):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = build(image,directory)
    h = Harness(image,built);s = h.s
    print('Shared capture/processing state initialized.',flush=True)
    helpers,_ = p.load_helpers(image);runtime,_ = startup_data(image)
    presets = (pt.WitnessPreset('image-A',((0,'s',17),),(-2,3)),
               pt.WitnessPreset('image-B',((0,'s',-17),),(1,-1)))
    bindings = [pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    bindings[1]['tone'] = struct.pack('<256H',*(v+min(v,1023-v)//16
                        for v in struct.unpack('<256H',bindings[1]['tone'])))
    h.stage(bindings[0],presets[0],256)
    first = h.allocate();require(h.bind(first['handle'])[0] == 0,'Image A bind failed')
    a = h.association(first['handle'])[1]
    captured_a = s.read(a,layout.SIZE)
    h.capture_mode(first,12,104)
    art_variant.edit(h,1);art_variant.capture(h,first)
    require(h.construct_job(first) == grain.KEY,'Native metadata did not construct ART job')
    generation_before = struct.unpack('<3I',s.read(own.GENERATIONS,12))
    require(h.caller_prepare(pause_copy=True) == ('paused',0) and h.references(a) == 2,
            'Automatic bridge did not acquire an image reader')
    result = s.run(set(),limit=7*40)
    require(result['status'] == 'instruction_limit' and s.regs['pc'] == h.bridge_symbols['image_job_copy_loop'] and
            s.regs['d2'] == 1046-40,'Unexpected partial job-copy checkpoint')
    registers,caller = dict(s.regs),s.read(CALLER,7)
    h.stack = SP-0x4000
    try:
        h.release(first)
        require(h.references(a) == 1 and s.read(a,layout.SIZE) == captured_a,'Image release broke reader lease')
        h.stage(bindings[1],presets[1],768)
        second = h.allocate();require(h.bind(second['handle'])[0] == 0,'Image B bind failed')
        require(second['handle'] == first['handle'] and second['pointer'] == first['pointer'],
                'Native image addresses were not reused during job copy')
    finally:
        h.stack = SP;s.write(CALLER,caller);s.regs = registers
    require(h.finish_caller() == (0,1) and a-capture.NODE_HEADER not in h.live,
            'Automatic job copy did not finish and release the retired image node')
    job_copy = s.read(own.SNAPSHOT,layout.SIZE)
    expected = bytearray(capture.relocated(captured_a,own.SNAPSHOT))
    for offset in (4,12,20):expected[offset:offset+4] = job_copy[offset:offset+4]
    require(job_copy == expected,
            f'Job recipe differs at {[i for i,(a,b) in enumerate(zip(job_copy,expected)) if a != b][:40]}')
    actual_generations = cache.generation_tuple(s,own.SNAPSHOT)
    expected_generations = [((generation_before[i]+1)&0xFFFFFFFF) or 1 for i in (1,2,0)]
    require(actual_generations == expected_generations,
            f'Fresh native generations differ: before HSL/RGB/tone {generation_before}, '
            f'actual RGB/tone/HSL {actual_generations}, expected {expected_generations}')
    print(json.dumps(dict(job_copy_matches_image=True,generation_before=list(generation_before),
                          generation_after=actual_generations)),flush=True)
    cycles = [check_processing(h,bindings[0],presets[0],256)]
    print('Image A survived native image reuse through all three processing stages.',flush=True)
    h.capture_mode(second,12,104)
    art_variant.edit(h,1);art_variant.capture(h,second)
    h.construct_job(second)
    require(h.caller_prepare() == (0,1),'Image B automatic job binding failed')
    cycles.append(check_processing(h,bindings[1],presets[1],768))
    failures = []
    body_b = h.association(second['handle'])[1]
    for name in ('allocation_failure','constructor_key_mismatch'):
        h.construct_job(second,override_key=3 if name == 'constructor_key_mismatch' else None)
        h.heap.fail_snapshot = name == 'allocation_failure'
        status,entered = h.caller_prepare()
        require(status == (0x9EC3 if h.heap.fail_snapshot else 0x9EC2) and entered == 0 and
                h.references(body_b) == 1 and own.SNAPSHOT not in h.live and
                s.read(life.JOB+life.JOB_BYTES,32) == bytes(32),'Rejected bridge leaked a copy/lease or entered Prepare')
        failures.append(dict(case=name,status=hex(status),cleanup=h.cleanup_job()))
        h.heap.fail_snapshot = False
    h.release(second)
    legacy_row = h.allocate();h.capture_mode(legacy_row,12,104)
    art_variant.edit(h,1);art_variant.capture(h,legacy_row)
    legacy = []
    patched_call = s.read(cycle.SITE,7)
    for patched in (True,False):
        h.construct_job(legacy_row)
        s.write(cycle.SITE,patched_call if patched else image[cycle.SITE-BASE:cycle.SITE-BASE+7])
        require(h.caller_prepare() == (0,1),'Unbound legacy Prepare failed')
        legacy.append(s.read(life.JOB,life.JOB_BYTES+32));h.cleanup_job()
    s.write(cycle.SITE,patched_call)
    require(legacy[0] == legacy[1],'Bridge changed the full unbound stock job')
    h.release(legacy_row)
    require(h.live == {pub.OWNER:pub.OWNER_SIZE} and pub.users(s) == 0,'Capture/processing allocation or lease leaked')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        bridge_code_bytes=len(built[2]),bridge_code_sha256=sha(built[2]),native_instructions=s.steps,
        native_image_reused_during_job_copy=True,retired_image_node_freed_after_copy=True,
        fresh_native_generation_ids=True,cycles=cycles,failure_cases=failures,
        generation_before_first_bridge_hsl_rgb_tone=list(generation_before),
        first_job_generations_rgb_tone_hsl=actual_generations,
        unbound_full_job_byte_identical=True,authoring_bank_only_remaining_allocation=True,
        variant_captured_by_original_producer=True,variant_metadata_forced_by_host=False,
        heap_events=h.heap_events,camera_accessed=False,firmware_exported=False,pixels_executed=False,
        limits=[
            'Only the metadata converter Prepare call is redirected. The real caller excerpt and key converter run; the full parameter converter and all seven clients do not.',
            'Image recipes are bound via explicit native API. Existing public mode 12 is captured; extra menu entries, automatic recipe selection and permanent storage are absent.',
            'Post-converter source gains/format/matrix and ready grain texture descriptors remain declared fixtures. No successful pixel allocator or ISP output is supplied.',
            'Image acquire uses a bounded same-core interrupt mask. Physical multicore ownership/scheduling and other capture paths remain unqualified.',
            'Registry, code placement, heap backing, processing IDs/task and hardware gates remain explicit laboratory models; boot/loading and recovery are open.',
            'The only full Run outcome exercised is the original missing-buffer failure 0x9ec3. No JPEG or Fuji visual match is claimed.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in (
            Path(__file__),ASM,capture.ASM,ROOT/'e120_lab/capture_recipe.py',ROOT/'e120_lab/art_variant.py',own.ASM,grain.ASM,cycle.ASM,
            ROOT/'e120_lab/preset_cache.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report = run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,bridge_bytes=report['bridge_code_bytes'],cycles=len(report['cycles']))))


if __name__ == '__main__':main()
