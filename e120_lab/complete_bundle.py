"""Link current preset/import code, explicit data and early-call readiness gates. MIT.

Own binaries/reports only. Space is a candidate, not a physical safety approval.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import job_lifecycle as life,job_owned_preset as own,job_owned_grain as grain
from e120_lab import preset_cycle as cycle,capture_recipe as capture,image_job_bridge as bridge
from e120_lab import preset_selection as selection,recipe_bank_native as bank,bank_import as importer
from e120_lab import preset_bind as build_tools,pipeline_probe as p,section3_initializers as init3
from e120_lab import loader_probe
from penf_code_space_audit import pointer_candidates

START,EXTENSION,END,NEXT = 0x603F0000,0x60662000,0x60664000,0x60673000
REGISTRY,REGISTRY_BYTES = 0x60663E00,480
RUNTIME_STORAGE,RUNTIME_BYTES = 0x60663FE0,32
GATE_START,GATE_LIMIT = 0x603D7B10,0x603D8000
CTOR_TABLE,CTOR_APPEND,CTOR_COUNT = 0x60661FA0,0x60661FCC,0x6006DA5C
LOADED_FLAGS,SELECTED = 0xA1C18044,0xA1C1803C
SOURCES = (life.ASM,own.ASM,grain.ASM,cycle.ASM,capture.ASM,bridge.ASM,
           selection.ASM,bank.ASM,importer.ASM,ROOT/'e120_lab/asm/preset_boot.s',
           ROOT/'e120_lab/asm/preset_baseline.s',ROOT/'e120_lab/asm/preset_runtime.s')
GATE_ASM = ROOT/'e120_lab/asm/preset_load_gates.s'
CODE_SHA = '1ccdf2070f127603480d66e73389dfbee6aa0a416b860fe6f5ac73afd2f1faf8'
GATES_SHA = '6074b00479a383601a688aa28fe5fff2ac2007fafcb013f47b5e351867d59aaf'
GATE_SITES = ((0x6029C270,'gate_setter','selection_setter_hook',bytes.fromhex('878e1cf1e2')),
    (0x60237CE2,'gate_producer','selection_producer_hook',bytes.fromhex('4214431871')),
    (0x6022E17A,'gate_metadata_new','image_metadata_new_hook',bytes.fromhex('f1e004fa74344d')),
    (0x6022E754,'gate_metadata_free','image_metadata_free_hook',bytes.fromhex('f91414f1e2')))


def listing(path):
    output=subprocess.check_output([str(build_tools.NM),'-n',str(path)],text=True)
    return {r.split()[2]:int(r.split()[0],16) for r in output.splitlines() if len(r.split())==3}


def build(image,directory):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    require(not directory.exists(),'Choose a new build directory');directory.mkdir(parents=True)
    objects=[]
    for index,source in enumerate(SOURCES):
        obj=f'part{index}.o';objects.append(obj)
        subprocess.run([str(build_tools.AS),'-o',obj,str(source)],cwd=directory,check=True,capture_output=True,text=True)
    defs=dict(native_malloc=life.MALLOC,native_free=life.FREE,native_acquire=0x604831A1,native_release=0x604831AB,
        native_packer_resume=0x60486F69,native_rgb_generation=0x6047B80C,native_tone_generation=0x6047B83A,
        native_hsl_generation=0x6047B7DE,native_main_start=BASE,native_last_curve=BASE+len(image)-512,
        native_config_resume=0x604B5015,native_mixer_resume=0x604ACC3E,original_prepare=life.PREPARE,
        capture_registry=REGISTRY,native_metadata_new_resume=0x6022E181,native_metadata_free_resume=0x6022E759,
        native_public_set=0x6029C270,native_public_get=0x6029C1EF,native_metadata_get=0x6022E4A7,
        native_record_get=0x60076B84,native_setter_resume=0x6029C275,native_producer_resume=0x60237CE7,
        native_select=0x604831B5,native_publish=0x60483209,native_open=0x60564829,native_close=0x60564832,
        native_read=0x605649BB,native_seek=0x60564AB4,native_tell=0x60564A4A,
        native_main_end=BASE+len(image),native_rgb_select=0x604B8098,native_hsl_select=0x604B8F1A,
        native_extra_select=0x604B4B24,native_control_select=0x604B8B8E,native_tone_select=0x604B9E61,runtime_storage=RUNTIME_STORAGE,
        native_owner_create=0x60482F13,native_owner_destroy=0x60483148,native_write_inhibit=0x61874628)
    subprocess.run([str(build_tools.LD),f'-Ttext={EXTENSION:#x}','--entry=preset_registry_constructor',
        *[f'--defsym={k}={v:#x}' for k,v in defs.items()],
        '--defsym=owned_snapshot_get=snapshot_get','--defsym=prior_auto_prepare=auto_prepare',
        '-o','complete.elf',*objects],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','complete.elf','complete.bin'],
                   cwd=directory,check=True,capture_output=True,text=True)
    symbols=listing(directory/'complete.elf');code=(directory/'complete.bin').read_bytes()
    require(EXTENSION+len(code)<=REGISTRY,'Code overlaps explicit registry data')
    gate_defs=dict(native_section_ready=0x60041F97,runtime_storage=RUNTIME_STORAGE,
        image_registry_entry=symbols['image_registry_entry'],
        native_setter_resume=0x6029C275,native_producer_resume=0x60237CE7,
        native_metadata_new_resume=0x6022E181,native_metadata_free_resume=0x6022E759,
        selected_setter=symbols['selection_setter_hook'],selected_producer=symbols['selection_producer_hook'],
        selected_metadata_new=symbols['image_metadata_new_hook'],selected_metadata_free=symbols['image_metadata_free_hook'])
    subprocess.run([str(build_tools.AS),'-o','gates.o',str(GATE_ASM)],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(build_tools.LD),f'-Ttext={GATE_START:#x}','--entry=gate_setter',
        *[f'--defsym={k}={v:#x}' for k,v in gate_defs.items()],'-o','gates.elf','gates.o'],
        cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','gates.elf','gates.bin'],
        cwd=directory,check=True,capture_output=True,text=True)
    gate_symbols=listing(directory/'gates.elf');gates=(directory/'gates.bin').read_bytes()
    require(GATE_START+len(gates)<=GATE_LIMIT,'Readiness gates exceed section-2 candidate space')
    require(sha(code)==CODE_SHA and sha(gates)==GATES_SHA,
            f'Unreviewed complete bundle: code {len(code)} {sha(code)}, gates {len(gates)} {sha(gates)}')
    return code,symbols,gates,gate_symbols


def candidate(image,built):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    code,symbols,gates,gate_symbols=built
    require(REGISTRY+REGISTRY_BYTES==RUNTIME_STORAGE and RUNTIME_STORAGE+RUNTIME_BYTES<=END,
            'Runtime record overlaps registry or exceeds section')
    require(sha(code)==CODE_SHA and sha(gates)==GATES_SHA,'Unknown linked code')
    require(image[EXTENSION-BASE:NEXT-BASE]==b'\xff'*(NEXT-EXTENSION) and
            image[GATE_START-BASE:GATE_LIMIT-BASE]==b'\xff'*(GATE_LIMIT-GATE_START),
            'Candidate section fill differs')
    require(image[CTOR_APPEND-BASE:CTOR_APPEND-BASE+4]==b'\xff'*4 and
            image[CTOR_COUNT-BASE-2:CTOR_COUNT-BASE+4]==b'\xfc\xce'+struct.pack('<I',44),
            'Original section-3 constructor registration differs')
    out=bytearray(image)
    require(image[0x6004203F-BASE:0x60042045-BASE]==b'\xfc\xcc'+struct.pack('<I',EXTENSION),
            'Original section-3 endpoint differs')
    struct.pack_into('<I',out,0x60042041-BASE,END)
    struct.pack_into('<I',out,CTOR_COUNT-BASE,48)
    struct.pack_into('<I',out,CTOR_APPEND-BASE,symbols['preset_registry_constructor'])
    require(image[0x60485CF5-BASE:0x60485CFF-BASE]==bytes.fromhex('2c283adde7d6b9ff0004'),
            'Job allocation site differs')
    struct.pack_into('<h',out,0x60485CF6-BASE,life.JOB_BYTES+32)
    for at,name,expected in ((0x60485CF8,'allocation_hook',bytes.fromhex('dde7d6b9ff0004')),
        (0x604860CB,'job_free_hook',bytes.fromhex('dd53d3b9ff0004')),
        (cycle.SITE,'image_auto_prepare',bytes.fromhex('dd2f33f9fff064'))):
        require(image[at-BASE:at-BASE+7]==expected,'Original linked call differs')
        struct.pack_into('<i',out,at-BASE+1,symbols[name]-at)
    for at,name,expected in ((p.PACKER,'packer_hook',bytes.fromhex('96f1d3949f24')),*grain.SITES):
        require(image[at-BASE:at-BASE+len(expected)]==expected,'Original processing prefix differs')
        out[at-BASE:at-BASE+len(expected)]=b'\xdc'+struct.pack('<i',symbols[name]-at)+b'\xcb'*(len(expected)-5)
    for at,gate,_,expected in GATE_SITES:
        require(image[at-BASE:at-BASE+len(expected)]==expected,'Original gated prefix differs')
        out[at-BASE:at-BASE+len(expected)]=b'\xdc'+struct.pack('<i',gate_symbols[gate]-at)+b'\xcb'*(len(expected)-5)
    out[GATE_START-BASE:GATE_START-BASE+len(gates)]=gates
    out[EXTENSION-BASE:EXTENSION-BASE+len(code)]=code
    out[REGISTRY-BASE:REGISTRY-BASE+REGISTRY_BYTES]=bytes(REGISTRY_BYTES)
    out[RUNTIME_STORAGE-BASE:RUNTIME_STORAGE-BASE+RUNTIME_BYTES]=bytes(RUNTIME_BYTES)
    require(out[CTOR_TABLE-BASE:CTOR_APPEND-BASE]==image[CTOR_TABLE-BASE:CTOR_APPEND-BASE] and
            out[END-BASE:]==image[END-BASE:] and len(out)==len(image),'Candidate changed protected original areas')
    return bytes(out)


def without_section3(image,entry,mask,frame,regs=None):
    s=E120State(image,entry,mask,frame,regs)
    # Later sections are not prerequisites of these early gates/initializers.
    # Keep them unmapped so the test detects hidden late-code dependencies.
    s.regions=[r for r in s.regions if r.name!='main']+[
        Region('before_section3',BASE,image[:START-BASE],'rx')]
    return s


def gate_state(image,site,flags):
    s=without_section3(image,site,0,0)
    s.ram('native_loaded_flags',LOADED_FLAGS,bytes((flags,)))
    s.ram('metadata_fixture',0x19E00000,b'\xa5'*20480,aliases=False)
    s.ram('handle_argument',0x19F20000,struct.pack('<I',1),aliases=False)
    s.regs=dict(SAVED,pc=site,sp=SP,psw=0x80B,d0=111,d1=12,a0=0x1C8A0000,a1=0x19F20000,mdr=0x13572468)
    if site==0x6022E17A:s.regs['d0']=0x19E00000
    if site==0x6022E754:s.regs['d0']=1
    return s


def gates_probe(image,modified,built):
    rows=[]
    for at,gate,target,prefix in GATE_SITES:
        resume=at+len(prefix)
        for flags in (0,1,2,0xFB):
            stock=gate_state(image,at,flags);actual=gate_state(modified,at,flags)
            a=stock.run({resume},limit=100)
            b=actual.run({resume},limit=1000)
            require(a['status']==b['status']=='breakpoint' and stock.regs==actual.regs and
                    stock.read(SP,44)==actual.read(SP,44) and
                    stock.read(0x19E00000,20480)==actual.read(0x19E00000,20480) and
                    actual.read(LOADED_FLAGS,1)==bytes((flags,)),
                    f'Preload gate changed original prefix state at {at:#x}')
            rows.append(dict(site=hex(at),flags=hex(flags),original_prefix_state_preserved=True,
                             section3_unmapped=True))
        s=gate_state(modified,at,4);before=dict(s.regs)
        if at==0x60237CE2:
            missing=s.run(set(),limit=1000)
            require(missing['status']=='memory_fault' and missing['fault']['access']=='read' and
                    missing['fault']['address']==RUNTIME_STORAGE,'Producer did not require loaded runtime state')
            rows.append(dict(site=hex(at),flags='0x4',missing_runtime_data_fault=missing['fault']))
            s=gate_state(modified,at,4)
            s.ram('declared_ready_runtime',RUNTIME_STORAGE,struct.pack('<I',2))
        result=s.run(set(),limit=1000)
        require(result['status']=='memory_fault' and result['fault']['access']=='execute' and
                result['fault']['address']==built[1][target],'Ready gate did not target linked extension')
        require(all(s.regs[k]==v for k,v in before.items() if k!='pc') and
                s.read(SP,44)==bytes(44), 'Ready gate changed caller state before its extension')
        rows.append(dict(site=hex(at),flags='0x4',missing_loaded_code_fault=result['fault'],
                         caller_registers_preserved=True))
    return rows


def boot_probe(image,modified,built):
    helpers,_=p.load_helpers(image)
    s=without_section3(modified,loader_probe.ENTRY,0,0)
    globals_data=bytearray(12);struct.pack_into('<I',globals_data,0,3)
    s.ram('loader_globals',SELECTED,globals_data)
    result=s.run({loader_probe.STORAGE_SERVICE},limit=1000)
    require(result['status']=='breakpoint' and tuple(s.regs[k] for k in ('a0','a1','d0','d1'))==
            (0xA03F0000,0x806CF000,END-START,0x101),'Expanded native load request differs')
    request={k:hex(s.regs[k]) for k in ('a0','a1','d0','d1')}
    s.ram('declared_section3_transfer',START,modified[START-BASE:END-BASE],executable=True)
    s.regions.append(Region('native_helpers',0x47001000,helpers,'rx'))
    s.ram('original_constructor_arena',init3.ARENA,b'\xa5'*init3.ARENA_SIZE)
    s.ram('original_internal_descriptors',init3.INTERNAL,b'\xa5'*init3.INTERNAL_SIZE,aliases=False)
    s.write(CALLER,b'\xdd'+struct.pack('<i',0x60042108-CALLER)+bytes((0xE0,44)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a2=3,d3=4)
    entries=struct.unpack_from('<11I',image,CTOR_TABLE-BASE)+(built[1]['preset_registry_constructor'],)
    visited=[]
    for _ in range(14):
        result=s.run(set(entries)|{0x60042115},limit=500000)
        require(result['status']=='breakpoint',f'Linked constructors stopped: {result.get("fault")}')
        if s.regs['pc']==0x60042115:break
        visited.append(s.regs['pc'])
        one=s.run(set(),limit=1);require(one['status']=='instruction_limit','Cannot advance constructor')
    require(visited==list(entries) and s.read(LOADED_FLAGS,1)==b'\0' and
            s.read(REGISTRY,REGISTRY_BYTES)==b'E2CR'+bytes(REGISTRY_BYTES-4),
            'Own registry was not initialized before the native ready flag')
    result=s.run({CALLER+7},limit=1000)
    require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
            s.regs['a2']==3 and s.regs['d3']==4 and s.regs['d2']==SAVED['d2'] and s.regs['a3']==SAVED['a3'] and
            s.read(LOADED_FLAGS,1)==b'\x04' and s.read(SELECTED,4)==bytes(4),
            'Native post-initializer ready publication differs')
    expected=bytearray(modified[START-BASE:END-BASE]);at=REGISTRY-START;expected[at:at+4]=b'E2CR'
    require(s.read(START,END-START)==expected,'Initialization changed code or undeclared section bytes')
    return dict(loader_request=request,constructor_order=list(map(hex,visited)),
        own_registry_ready_before_flag=True,native_ready_flag_published=True,
        loaded_code_unchanged=True,only_declared_registry_magic_changed=True,later_sections_unmapped=True,runtime_state_zero_at_boot=s.read(RUNTIME_STORAGE,RUNTIME_BYTES)==bytes(RUNTIME_BYTES),
        storage_transfer_modeled=True,loader_callback_executed=False,native_instructions=s.steps)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=build(image,directory);modified=candidate(image,built)
    gates=gates_probe(image,modified,built)
    print('Early gates preserve original execution while section 3 is absent.',flush=True)
    boot=boot_probe(image,modified,built)
    print('Original constructor loop initializes all original entries and the own registry before readiness.',flush=True)
    refs=[]
    for label,lo,hi in (('section2_gates',GATE_START,GATE_START+len(built[2])),('section3_extension',EXTENSION,END)):
        for alias,delta in (('runtime',0),('uncached',0x40000000)):
            for block in blocks:
                for hit in pointer_candidates(block.payload,lo+delta,hi+delta):
                    refs.append(dict(area=label,alias=alias,component=hex(block.kind),**hit))
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        code_bytes=len(built[0]),code_sha256=sha(built[0]),gates_bytes=len(built[2]),gates_sha256=sha(built[2]),
        code_start=hex(EXTENSION),data_start=hex(REGISTRY),data_bytes=REGISTRY_BYTES,section_end=hex(END),
        runtime_state_start=hex(RUNTIME_STORAGE),runtime_state_bytes=RUNTIME_BYTES,
        gate_start=hex(GATE_START),gates=gates,boot=boot,raw_reference_candidates=refs,
        native_source_prefixes_guarded=True,original_eleven_constructor_entries_preserved=True,
        physical_space_proven_unused=False,camera_accessed=False,firmware_exported=False,
        limits=['Original section request and post-wait constructor/ready tail execute; storage transfer is an exact host copy, not full boot or NAND execution.',
                'Section-2 gates use the original section-3 ready getter. Every false-bit case runs with section 3 unmapped; ready-with-missing-code is a deliberate fault control.',
                'Candidate fill and constructor extent are not proof of physical free space, cache/MPU permissions, DMA safety or runtime reload safety.',
                'The new registry is initialized; baseline/destination owners, filesystem readiness, menu entry and persistent bank lifecycle are not boot-initialized by this constructor.',
                'Functional selection/processing of the newly linked full bundle still needs its own replay; prior host-address proofs do not qualify these new addresses.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),*SOURCES,GATE_ASM,ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,code_bytes=report['code_bytes'],gates_bytes=report['gates_bytes'])))


if __name__=='__main__':main()
