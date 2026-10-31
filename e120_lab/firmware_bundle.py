"""Link the preset extension into a candidate E120 section-3 load expansion.

SPDX-License-Identifier: MIT
Only an own-code object and JSON evidence are saved. No update container is
exported. A successful emulator transfer is not physical placement approval.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE, Region
from e120_lab.runtime import E120State
from e120_lab import job_owned_preset as own, job_lifecycle as life, job_owned_grain as grain
from e120_lab import preset_cycle as cycle, preset_cache as cache, preset_transport as pt
from e120_lab import preset_publication as pub, preset_bind as build_tools, pipeline_probe as p
from e120_lab.initialization_probe import startup_data, DATA_RAM
from e120_lab.loader_probe import ENTRY as LOADER, STORAGE_SERVICE, SELECTED_SECTION
from e120_lab.grain_cache import CACHE, native_key
from e120_lab import section3_initializers as init3
from penf_code_space_audit import pointer_candidates, branch_candidates

START, EXTENSION, END, NEXT = 0x603F0000, 0x60662000, 0x60663000, 0x60673000
END_OPERAND = 0x60042041
CODE_SHA = 'c5e8de9433bd586cd7cf414ee45032c0600dfcc509c9a770060f3cb92f01dcae'
SOURCES = (life.ASM, own.ASM, grain.ASM, cycle.ASM)


def build(image,directory):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    require(not directory.exists(),'Choose a new build directory')
    directory.mkdir(parents=True)
    objects=[]
    for index,source in enumerate(SOURCES):
        obj=f'part{index}.o';objects.append(obj)
        subprocess.run([str(build_tools.AS),'-o',obj,str(source)],cwd=directory,
                       check=True,capture_output=True,text=True)
    definitions={
        'native_malloc':life.MALLOC,'native_free':life.FREE,
        'native_acquire':0x604831A1,'native_release':0x604831AB,
        'native_packer_resume':0x60486F69,'native_rgb_generation':0x6047B80C,
        'native_tone_generation':0x6047B83A,'native_hsl_generation':0x6047B7DE,
        'native_main_start':BASE,'native_last_curve':BASE+len(image)-512,
        'native_config_resume':0x604B5015,'native_mixer_resume':0x604ACC3E,
        'original_prepare':life.PREPARE}
    subprocess.run([str(build_tools.LD),f'-Ttext={EXTENSION:#x}','--entry=auto_prepare',
        *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],
        '--defsym=owned_snapshot_get=snapshot_get','-o','extension.elf',*objects],
        cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(build_tools.OBJCOPY),'-O','binary','--only-section=.text',
                    'extension.elf','extension.bin'],cwd=directory,check=True,capture_output=True,text=True)
    listing=subprocess.check_output([str(build_tools.NM),'-n','extension.elf'],cwd=directory,text=True)
    symbols={r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split())==3}
    code=(directory/'extension.bin').read_bytes()
    require(0<len(code)<=END-EXTENSION,'Preset code exceeds the proposed page')
    require(sha(code)==CODE_SHA,f'Unreviewed linked preset code: {len(code)} bytes, {sha(code)}')
    return code,symbols


def candidate(image,code,symbols):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    require(image[EXTENSION-BASE:NEXT-BASE]==b'\xff'*(NEXT-EXTENSION),
            'Proposed expansion gap is not exact stock fill')
    require(0<len(code)<=END-EXTENSION and sha(code)==CODE_SHA,'Unknown extension code')
    for name in ('allocation_hook','packer_hook','job_free_hook','config_hook','mixer_hook','auto_prepare'):
        require(EXTENSION<=symbols[name]<EXTENSION+len(code),'Extension symbol escapes loaded code')
    out=bytearray(image)
    require(image[END_OPERAND-BASE-2:END_OPERAND-BASE+4]==b'\xfc\xcc'+struct.pack('<I',EXTENSION),
            'Original section-3 endpoint instruction differs')
    struct.pack_into('<I',out,END_OPERAND-BASE,END)
    require(image[0x60485CF5-BASE:0x60485CFF-BASE]==bytes.fromhex('2c283adde7d6b9ff0004'),
            'Original job-allocation site differs')
    struct.pack_into('<h',out,0x60485CF6-BASE,life.JOB_BYTES+32)
    calls=((0x60485CF8,'allocation_hook',bytes.fromhex('dde7d6b9ff0004')),
           (0x604860CB,'job_free_hook',bytes.fromhex('dd53d3b9ff0004')),
           (cycle.SITE,'auto_prepare',bytes.fromhex('dd2f33f9fff064')))
    for at,name,expected in calls:
        require(image[at-BASE:at-BASE+7]==expected,'Original direct-call site differs')
        struct.pack_into('<i',out,at-BASE+1,symbols[name]-at)
    jumps=((p.PACKER,'packer_hook',bytes.fromhex('96f1d3949f24')),*grain.SITES)
    for at,name,expected in jumps:
        require(image[at-BASE:at-BASE+len(expected)]==expected,'Original entry prefix differs')
        out[at-BASE:at-BASE+len(expected)]=b'\xdc'+struct.pack('<i',symbols[name]-at)+b'\xcb'*(len(expected)-5)
    out[EXTENSION-BASE:EXTENSION-BASE+len(code)]=code
    require(out[END-BASE:]==image[END-BASE:] and
            out[0x60661FA0-BASE:EXTENSION-BASE]==image[0x60661FA0-BASE:EXTENSION-BASE],
            'Constructor table/boundary padding or later sections changed')
    return bytes(out)


def reference_inventory(blocks):
    flash=blocks[0].address+32+EXTENSION-BASE
    rows=[]
    for name,low in (('runtime',EXTENSION),('uncached_runtime',EXTENSION+0x40000000),
                     ('logical_flash',flash),('flash_alias',flash+0x40000000)):
        for block in blocks:
            for hit in pointer_candidates(block.payload,low,low+END-EXTENSION):
                rows.append(dict(component=hex(block.kind),alias=name,**hit))
    branches=branch_candidates(blocks[0].payload,BASE,[(EXTENSION,END)])[0]
    return dict(literal_candidates=rows,relative_candidates=branches,
        caveat='Raw byte matches only: instruction/data alignment, computed references, DMA and later writes are not exhaustively resolved.',
        reviewed_main_literal_cases=[
            dict(at='0x60042041',meaning='The original exclusive section endpoint; intentionally changed.'),
            dict(at='0x609617f5',meaning='Misaligned bytes spanning mov (8,sp),a0 and mov 24678,d0; not a 32-bit pointer operand.')],
        proven_unused=False)


class BundleHeap(own.SnapshotHeap):
    def handle(self,state):
        if state.regs['pc']==life.MALLOC and state.regs['mdr'] in (self.symbols['allocation_hook']+7,0x60476CC1):
            pointer,size=((life.JOB,life.JOB_BYTES+32) if state.regs['mdr']==self.symbols['allocation_hook']+7
                          else (life.COMPANION,life.COMPANION_BYTES))
            require(state.regs['d0']==size and pointer not in self.live,'Invalid linked constructor allocation')
            state.ram(f'linked_heap_{pointer:x}',pointer,b'\xa5'*size,aliases=False)
            self.live[pointer]=size
            self.events.append(dict(operation='malloc',requested=size,pointer=hex(pointer),mapped=size))
            state.skip_service('Bounded host heap for linked-code lifecycle',0);state.regs['a0']=pointer
        else:super().handle(state)


class Harness(cycle.Harness):
    def __init__(self,image,modified,code,symbols,helpers,runtime):
        self.image=image;self.modified=modified;self.symbols=symbols;self.gs=symbols
        self.s=E120State(modified,life.CREATE,0xF0,40,{'a0':life.HEADER,'a1':life.ERROR,'d0':0},[
            Region('helpers',p.HELPER_ADDRESS,helpers,'rx'),Region('runtime',DATA_RAM,runtime),
            Region('cpu0',0x8050,bytes(4)),Region('input_header',life.HEADER,life.input_header(grain.KEY)),
            Region('constructor_status',life.ERROR,bytes(2),'rw',True),
            Region('source_owner_header',pub.INPUT,struct.pack('<3I',0,0,0x100))])
        original=self.s.regions.pop(0)
        self.s.regions[:0]=[Region('main_before_section3',BASE,original.data[:START-BASE],'rx'),
                           Region('main_after_section3',END,original.data[END-BASE:],'rx')]
        missing=self.s.run(set(),limit=50)
        require(missing['status']=='memory_fault' and missing['fault']['access']=='execute'
                and missing['fault']['address']==life.CREATE,'Unloaded code did not fault at the constructor')
        self.missing_fault=missing['fault']
        self.s.ram('section3_selection',SELECTED_SECTION,struct.pack('<I',3))
        self.loads=[];self.load()
        self.heap=BundleHeap(life.Heap(life.JOB_BYTES+32,0xA5),symbols)
        # Same native section-3 initializers and bounded arenas qualified by
        # section3_initializers; execute them from the loaded candidate bytes.
        self.s.ram('section3_descriptor_arena',init3.ARENA,b'\xa5'*init3.ARENA_SIZE)
        self.s.ram('section3_internal_descriptors',init3.INTERNAL,b'\xa5'*init3.INTERNAL_SIZE,aliases=False)
        self.invoke(init3.ENTRY,0xA0,12,{'d0':3})
        require(self.s.read(EXTENSION,len(code))==code,'Native initializers changed the extension')
        self.s.ram('resource_lock_state',0x8FF001B0,bytes(4),aliases=False)
        self.s.ram('resource_hardware_gate_fixture',0x8FE00006,bytes(1),aliases=False)
        self.invoke(0x604BC28A,0x80,4,{})
        self.s.regions.extend((Region('ready_cache_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
            Region('unreadable_cached_texture',CACHE+8,b'\xa5'*88,'w',True),
            Region('ready_cache_reference',CACHE+96,struct.pack('<HBB',1,2,0xA5),'rw',True)))
        self.s.ram('native_generation_counter_fixture',own.GENERATIONS,struct.pack('<3I',*own.GENERATION_SEED))
        self.s.ram('outer_image_context',cycle.OUTER,bytes(256),aliases=False)
        self.processing=cache.CacheRun(self)
        self.recreate()

    def load(self):
        self.s.write(CALLER,b'\xdd'+struct.pack('<i',LOADER-CALLER)+bytes(2))
        self.s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800)
        result=self.s.run({STORAGE_SERVICE},limit=1000)
        require(result['status']=='breakpoint' and self.s.regs['pc']==STORAGE_SERVICE,
                f'Expanded loader did not reach storage boundary: {result.get("fault")}')
        actual=tuple(self.s.regs[k] for k in ('a0','a1','d0','d1'))
        require(actual==(START+0x40000000,0x806CF000,END-START,0x101),'Expanded load request differs')
        data=self.modified[START-BASE:END-BASE]
        self.s.ram('loaded_candidate_section3',START,data,executable=True)
        require(self.s.read(START,len(data))==data and self.s.read(START+0x40000000,len(data))==data,
                'Modeled logical transfer/alias differs')
        self.loads.append(dict(destination_alias=hex(actual[0]),source_alias=hex(actual[1]),bytes=actual[2],
                               flags=hex(actual[3]),loaded_sha256=sha(data),storage_backend_executed=False,
                               loader_completion_executed=False,loader_frame_discarded=True))


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    refs=reference_inventory(blocks)
    code,symbols=build(image,directory)
    modified=candidate(image,code,symbols)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    h=Harness(image,modified,code,symbols,helpers,runtime)
    presets=(pt.WitnessPreset('loaded-A',((0,'s',17),),(-2,3)),
             pt.WitnessPreset('loaded-B',((0,'s',-17),),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    bindings[1]['tone']=struct.pack('<256H',*(v+min(v,1023-v)//16 for v in struct.unpack('<256H',bindings[1]['tone'])))
    results=cycle.exercise(h,bindings,presets)
    require(h.s.read(EXTENSION,len(code))==code,'Processing changed the loaded extension')
    # Explicit RAM corruption followed by the same native load request. This
    # tests file-source identity on reload, not hardware cache invalidation.
    h.s.write(EXTENSION,b'\x55'*len(code));h.load()
    require(h.s.read(EXTENSION,len(code))==code,'Reload did not restore the extension')
    external=[r.name for r in h.s.regions if 'x' in r.permissions and 0x1B000000<=r.address<0x1C000000]
    require(not external,'An external extension code region was still required')
    return dict(passed=True,main_sha256=sha(image),candidate_memory_sha256=sha(modified),stock_sha256=sha(stock),
        extension_start=hex(EXTENSION),extension_code_bytes=len(code),extension_sha256=sha(code),
        original_section_end=hex(EXTENSION),candidate_section_end=hex(END),next_section_start=hex(NEXT),
        physical_file_size_unchanged=True,native_section3_initializers_executed=True,
        missing_section_fault=h.missing_fault,loads=h.loads,reload_restored_code=True,
        no_external_extension_code=True,symbols={k:hex(symbols[k]) for k in (
            'allocation_hook','snapshot_take','snapshot_get','snapshot_drop','packer_hook',
            'job_free_hook','config_hook','mixer_hook','linear_tone','auto_prepare')},
        reference_inventory=refs,**results,modeled_processing_services=h.processing.models,
        heap_events=h.heap.events,camera_accessed=False,firmware_exported=False,pixels_executed=False,
        physical_placement_approved=False,
        limits=['One page of formerly unloaded fill is proposed as an extension of section 3. This is not proof that every physical/runtime consumer leaves that RAM unused.',
                'Native load-request generation and initializers execute; exact file-byte transfer/aliases are explicit host models. Storage completion, cache maintenance, MPU and boot/recovery are not qualified.',
                'Raw literal/branch references need classification beyond the explicitly reviewed cases; computed access and DMA are not exhausted.',
                'Heap, ready texture cache, processing IDs/task and image descriptors retain the declared cycle/grain fixtures. Driver calls/return trampolines remain test code; only the firmware extension has moved into section 3.',
                'Automatic metadata binding is still a bounded caller path. Menu, persistence, recipe production, successful pixel processing and physical installation remain open.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (
            Path(__file__),*SOURCES,ROOT/'e120_lab/preset_cycle.py',ROOT/'e120_lab/job_owned_grain.py',
            ROOT/'e120_lab/job_owned_preset.py',ROOT/'e120_lab/job_lifecycle.py',ROOT/'e120_lab/preset_cache.py',
            ROOT/'e120_lab/preset_layout.py',ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_code_space_audit.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,extension_bytes=report['extension_code_bytes'],
                         firmware_exported=False,physical_placement_approved=False)))


if __name__=='__main__':main()
