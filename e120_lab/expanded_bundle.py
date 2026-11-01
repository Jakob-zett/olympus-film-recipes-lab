"""Experimental E120 section-3 expansion with an embedded recipe bank.

This deliberately produces an in-memory candidate only.  It does not export
an update container, access a camera, or approve physical free space.
"""
import argparse
import json
import struct
import tempfile
from pathlib import Path
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab import complete_bundle as bundle
from e120_lab import recipe_bank
from e120_lab.native_probe import ENGINE
import penf_emulator

END = 0x60665000
REGISTRY = END - bundle.REGISTRY_BYTES - bundle.RUNTIME_BYTES
RUNTIME = END - bundle.RUNTIME_BYTES
BANK = REGISTRY - recipe_bank.SIZE
SEED = BANK - 1116
STARTUP_ASM = ROOT/'e120_lab/asm/preset_embedded_start.s'
BASE = bundle.BASE


def gate_probe(image, candidate, gate_symbols, *, runtime=RUNTIME):
    site = 0x60237CE2
    state = bundle.without_section3(candidate, site, 0, 0)
    state.ram('native_loaded_flags', bundle.LOADED_FLAGS, b'\x04')
    state.ram('metadata_fixture', 0x19E00000, b'\xa5' * 20480, aliases=False)
    state.ram('handle_argument', 0x19F20000, struct.pack('<I', 1), aliases=False)
    state.regs = dict(bundle.SAVED, pc=site, sp=bundle.SP, psw=0x80B,
                      d0=111, d1=12, a0=0x1C8A0000, a1=0x19F20000, mdr=0x13572468)
    missing = state.run(set(), limit=1000)
    require(missing['status'] == 'memory_fault' and missing['fault']['address'] == runtime,
            f'Expanded producer gate used stale runtime address: {missing.get("fault")}')
    state.ram('declared_ready_runtime', runtime, struct.pack('<I', 2))
    ready = state.run(set(), limit=1000)
    require(ready['status'] == 'memory_fault' and ready['fault']['access'] == 'execute' and
            ready['fault']['address'] == gate_symbols['selected_producer'],
            f'Expanded producer gate did not target linked hook: {ready.get("fault")}')
    return {'missing_runtime_fault': missing['fault'], 'ready_without_section3_fault': ready['fault'],
            'runtime_address': hex(runtime), 'hook_address': hex(gate_symbols['selected_producer'])}


def constructor_probe(image, candidate, symbols, *, end=END, registry=REGISTRY, runtime=RUNTIME):
    helpers, _ = bundle.p.load_helpers(image)
    state = bundle.without_section3(candidate, bundle.loader_probe.ENTRY, 0, 0)
    state.ram('loader_globals', bundle.SELECTED, struct.pack('<III', 3, 0, 0))
    loaded = state.run({bundle.loader_probe.STORAGE_SERVICE}, limit=1000)
    require(loaded['status'] == 'breakpoint' and
            tuple(state.regs[k] for k in ('a0','a1','d0','d1'))==
            (0xA03F0000,0x806CF000,end-bundle.START,0x101),
            'Expanded loader request did not use new section extent')
    state.ram('declared_section3_transfer', bundle.START, candidate[bundle.START-BASE:end-BASE], executable=True)
    state.regions.append(bundle.Region('native_helpers', 0x47001000, helpers, 'rx'))
    state.ram('original_constructor_arena', bundle.init3.ARENA, b'\xa5'*bundle.init3.ARENA_SIZE)
    state.ram('original_internal_descriptors', bundle.init3.INTERNAL, b'\xa5'*bundle.init3.INTERNAL_SIZE, aliases=False)
    state.write(bundle.CALLER, b'\xdd'+struct.pack('<i', 0x60042108-bundle.CALLER)+bytes((0xE0,44)))
    state.regs=dict(bundle.SAVED, pc=bundle.CALLER, sp=bundle.SP, psw=0x800, a2=3, d3=4)
    entries=struct.unpack_from('<11I', image, bundle.CTOR_TABLE-BASE)+(symbols['preset_registry_constructor'],)
    visited=[]
    for _ in range(14):
        result=state.run(set(entries)|{0x60042115}, limit=500000)
        require(result['status']=='breakpoint', f'Expanded constructor stopped: {result.get("fault")}')
        if state.regs['pc']==0x60042115: break
        visited.append(state.regs['pc']); one=state.run(set(),limit=1)
        require(one['status']=='instruction_limit','Expanded constructor did not advance')
    require(visited==list(entries), 'Expanded constructor order changed')
    require(state.read(registry,bundle.REGISTRY_BYTES)==b'E2CR'+bytes(bundle.REGISTRY_BYTES-4) and
            state.read(bundle.LOADED_FLAGS,1)==b'\0' and
            state.read(runtime,bundle.RUNTIME_BYTES)==bytes(bundle.RUNTIME_BYTES),
            'Expanded constructor did not initialize relocated registry/runtime')
    result=state.run({bundle.CALLER+7},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==bundle.CALLER+7 and
            state.regs['sp']==bundle.SP and state.regs['a2']==3 and state.regs['d3']==4 and
            state.regs['d2']==bundle.SAVED['d2'] and state.regs['a3']==bundle.SAVED['a3'] and
            state.read(bundle.LOADED_FLAGS,1)==b'\x04' and state.read(bundle.SELECTED,4)==bytes(4),
            'Expanded native ready publication or return ABI differs')
    expected=bytearray(candidate[bundle.START-BASE:end-BASE])
    expected[registry-bundle.START:registry-bundle.START+4]=b'E2CR'
    require(state.read(bundle.START,end-bundle.START)==expected,
            'Expanded initialization altered bank/code or undeclared data')
    return {'constructor_order': list(map(hex, visited)), 'registry_magic': state.read(registry,4).decode('ascii'),
            'runtime_zero': True, 'loader_bytes': end-bundle.START,
            'ready_flag_published_after_constructors':True,'loaded_bank_and_code_preserved':True,
            'native_instructions':state.steps,'storage_transfer_modeled':True}


def fixture_bank(*,startup=False):
    tone = tuple((i * 1023) // 255 for i in range(256))
    zero_hsl = (0,) * 33
    recipes = tuple(recipe_bank.Recipe(i, name, ((-2,3) if startup and i==1 else (0,0)), gain,
                    tuple(17 if startup and i==1 and j==1 else 0 for j in range(33)),tone)
                    for i,(name,gain) in enumerate((("Embedded test A",256),("Embedded test B",0),
                                                    ("Embedded test C",768)),1))
    return recipe_bank.encode(recipes, revision=1)


def defs(image):
    life, own, grain, cycle, capture, bridge, selection, bank, importer = bundle.life, bundle.own, bundle.grain, bundle.cycle, bundle.capture, bundle.bridge, bundle.selection, bundle.bank, bundle.importer
    return dict(native_malloc=life.MALLOC, native_free=life.FREE, native_acquire=0x604831A1,
        native_release=0x604831AB, native_packer_resume=0x60486F69, native_rgb_generation=0x6047B80C,
        native_tone_generation=0x6047B83A, native_hsl_generation=0x6047B7DE, native_main_start=BASE,
        native_last_curve=BASE+len(image)-512, native_config_resume=0x604B5015,
        native_mixer_resume=0x604ACC3E, original_prepare=life.PREPARE, capture_registry=REGISTRY,
        native_metadata_new_resume=0x6022E181, native_metadata_free_resume=0x6022E759,
        native_public_set=0x6029C270, native_public_get=0x6029C1EF, native_metadata_get=0x6022E4A7,
        native_record_get=0x60076B84, native_setter_resume=0x6029C275, native_producer_resume=0x60237CE7,
        native_select=0x604831B5, native_publish=0x60483209, native_open=0x60564829,
        native_close=0x60564832, native_read=0x605649BB, native_seek=0x60564AB4,
        native_tell=0x60564A4A, native_main_end=BASE+len(image), native_rgb_select=0x604B8098,
        native_hsl_select=0x604B8F1A, native_extra_select=0x604B4B24, native_control_select=0x604B8B8E,
        native_tone_select=0x604B9E61, runtime_storage=RUNTIME, native_owner_create=0x60482F13,
        native_owner_destroy=0x60483148, native_write_inhibit=0x61874628)


def link(image, work, baseline_symbols,*,startup=False):
    objects=[]
    for i, source in enumerate((*bundle.SOURCES,*((STARTUP_ASM,) if startup else ()))):
        obj=f"part{i}.o"; objects.append(obj)
        subprocess.run([str(bundle.build_tools.AS), "-o", obj, str(source)], cwd=work, check=True,
                       capture_output=True, text=True)
    bank_source=work/'embedded_bank.s'
    raw=fixture_bank(startup=startup)
    lines=['.section .bank,"a"','.global embedded_recipe_bank','embedded_recipe_bank:']
    for i in range(0,len(raw),16): lines.append('  .byte '+','.join(f'0x{x:02x}' for x in raw[i:i+16]))
    if startup:
        from e120_lab.baseline_seed import selector_seed
        seed=selector_seed()
        lines.extend(('.section .seed,"a"','.global embedded_selector_seed','embedded_selector_seed:'))
        for i in range(0,len(seed),16):lines.append('  .byte '+','.join(f'0x{x:02x}' for x in seed[i:i+16]))
    bank_source.write_text('\n'.join(lines)+'\n')
    bank_obj='embedded_bank.o'
    subprocess.run([str(bundle.build_tools.AS), '-o', bank_obj, str(bank_source)], cwd=work, check=True,
                   capture_output=True, text=True)
    objects.append(bank_obj)
    command=[str(bundle.build_tools.LD), f'-Ttext={bundle.EXTENSION:#x}', f'--section-start=.bank={BANK:#x}',
             *([f'--section-start=.seed={SEED:#x}'] if startup else []),
             '--entry=preset_registry_constructor', *[f'--defsym={k}={v:#x}' for k,v in defs(image).items()],
             '--defsym=owned_snapshot_get=snapshot_get','--defsym=prior_auto_prepare=auto_prepare',
             '-o','expanded.elf',*objects]
    subprocess.run(command,cwd=work,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.text','expanded.elf','expanded.bin'],cwd=work,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.bank','expanded.elf','bank.bin'],cwd=work,check=True,capture_output=True,text=True)
    code=(work/'expanded.bin').read_bytes(); embedded=(work/'bank.bin').read_bytes()
    require(len(embedded)==recipe_bank.SIZE and embedded==raw,'Embedded bank extraction mismatch')
    symbols = bundle.listing(work/'expanded.elf')
    if startup:
        subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.seed','expanded.elf','seed.bin'],
                       cwd=work,check=True,capture_output=True,text=True)
        require((work/'seed.bin').read_bytes()==seed and symbols['embedded_selector_seed']==SEED,
                'Selector seed extraction/placement differs')
    require(symbols['preset_registry_constructor'] == baseline_symbols['preset_registry_constructor'],
            'Constructor entry moved unexpectedly')
    for name, address in baseline_symbols.items():
        if startup and name in ('___ctors','___ctors_end','___dtors','___dtors_end','__bss_start','_edata','_end'):
            require(address==baseline_symbols['runtime_end'],'Unexpected baseline linker end marker')
            continue
        if bundle.EXTENSION <= address < bundle.REGISTRY:
            require(symbols.get(name) == address, f'Symbol offset changed: {name}')
    require(symbols.get('capture_registry') == REGISTRY and symbols.get('runtime_storage') == RUNTIME,
            'Relink retained stale registry/runtime symbols')
    gate_defs=dict(native_section_ready=0x60041F97, runtime_storage=RUNTIME,
        image_registry_entry=symbols['image_registry_entry'], native_setter_resume=0x6029C275,
        native_producer_resume=0x60237CE7, native_metadata_new_resume=0x6022E181,
        native_metadata_free_resume=0x6022E759, selected_setter=symbols['selection_setter_hook'],
        selected_producer=symbols['selection_producer_hook'],
        selected_metadata_new=symbols['image_metadata_new_hook'],
        selected_metadata_free=symbols['image_metadata_free_hook'])
    subprocess.run([str(bundle.build_tools.AS), '-o', 'gates.o', str(bundle.GATE_ASM)], cwd=work, check=True, capture_output=True, text=True)
    subprocess.run([str(bundle.build_tools.LD), f'-Ttext={bundle.GATE_START:#x}', '--entry=gate_setter',
                    *[f'--defsym={k}={v:#x}' for k,v in gate_defs.items()], '-o', 'gates.elf', 'gates.o'],
                   cwd=work, check=True, capture_output=True, text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY), '-O', 'binary', '--only-section=.text', 'gates.elf', 'gates.bin'], cwd=work, check=True, capture_output=True, text=True)
    gates=(work/'gates.bin').read_bytes(); gate_symbols=bundle.listing(work/'gates.elf')
    require(bundle.GATE_START+len(gates)<=bundle.GATE_LIMIT, 'Expanded gates exceed section-2 space')
    return code, raw, gates, symbols, gate_symbols


def build_candidate(stock, out, keep_bytes=False,*,startup=False,return_artifacts=False):
    _, blocks=select_e120(stock); image=blocks[0].payload
    require(sha(image)==bundle.MAIN_SHA,'Exact E120 1.4 main required')
    executing_engine=penf_emulator.ENGINE.resolve()
    executing_engine_sha=sha(executing_engine.read_bytes())
    with tempfile.TemporaryDirectory(prefix='e120-expanded-') as temp:
        work=Path(temp)/'build'; baseline_dir=Path(temp)/'baseline'
        work.mkdir()
        baseline=bundle.build(image, baseline_dir)
        code, raw, gates, symbols, gate_symbols=link(image, work, baseline[1],startup=startup)
        require(all(gate_symbols[name]==baseline[3][name] for _,name,_,_ in bundle.GATE_SITES),
                'Gate entry offset changed')
        baseline_candidate=bundle.candidate(image, baseline)
        candidate=bytearray(baseline_candidate)
        require(bundle.EXTENSION+len(code)<(SEED if startup else BANK),'Expanded code overlaps embedded data')
        require(image[bundle.EXTENSION-BASE:END-BASE]==bytes([0xff])*(END-bundle.EXTENSION), 'Original expanded tail is not fill')
        candidate[bundle.EXTENSION-BASE:END-BASE]=bytes(END-bundle.EXTENSION)
        candidate[bundle.EXTENSION-BASE:bundle.EXTENSION-BASE+len(code)]=code
        candidate[bundle.GATE_START-BASE:bundle.GATE_START-BASE+len(gates)]=gates
        candidate[BANK-BASE:REGISTRY-BASE]=raw
        if startup:
            from e120_lab.baseline_seed import selector_seed
            candidate[SEED-BASE:BANK-BASE]=selector_seed()
        candidate[REGISTRY-BASE:REGISTRY-BASE+bundle.REGISTRY_BYTES]=bytes(bundle.REGISTRY_BYTES)
        candidate[RUNTIME-BASE:RUNTIME-BASE+bundle.RUNTIME_BYTES]=bytes(bundle.RUNTIME_BYTES)
        struct.pack_into('<I',candidate,0x60042041-BASE,END)
        struct.pack_into('<I',candidate,bundle.CTOR_APPEND-BASE,symbols['preset_registry_constructor'])
        require(candidate[BANK-BASE:REGISTRY-BASE]==raw,'Bank placement changed')
        recipe_bank.decode(raw)
        require(candidate[REGISTRY-BASE:RUNTIME-BASE]==bytes(bundle.REGISTRY_BYTES), f'Registry placement not cleared: len={len(candidate[REGISTRY-BASE:RUNTIME-BASE])} expected={bundle.REGISTRY_BYTES} tail={candidate[REGISTRY-BASE:RUNTIME-BASE][-8:].hex()}')
        require(candidate[RUNTIME-BASE:RUNTIME-BASE+bundle.RUNTIME_BYTES]==bytes(bundle.RUNTIME_BYTES),'Runtime not cleared')
        gate_evidence = gate_probe(image, bytes(candidate), gate_symbols)
        constructor_evidence = constructor_probe(image, bytes(candidate), symbols)
        require(len(candidate)==len(image) and END<=bundle.NEXT,'Expanded candidate changed image length or crossed next section')
        changed=[i for i,(a,b) in enumerate(zip(image,candidate)) if a!=b]
        allowed=set(range(bundle.EXTENSION-BASE,END-BASE))|set(range(bundle.GATE_START-BASE,bundle.GATE_START-BASE+len(gates)))
        allowed.update(range(0x60042041-BASE,0x60042045-BASE)); allowed.update(range(bundle.CTOR_APPEND-BASE,bundle.CTOR_APPEND-BASE+4))
        # Existing call-site edits must remain byte-identical to the pinned
        # baseline candidate; only these relocation-related ranges may differ.
        outside=[i for i,(a,b) in enumerate(zip(baseline_candidate,candidate)) if a!=b and i not in allowed]
        require(not outside, f'Unexpected changed byte outside expanded candidate ranges: {[hex(BASE+i) for i in outside[:16]]}')
        report={'passed':True,'stock_sha256':sha(stock),'main_sha256':sha(image),'end':hex(END),'registry':hex(REGISTRY),'runtime':hex(RUNTIME),'bank':hex(BANK),'bank_bytes':len(raw),'code_bytes':len(code),'gates_bytes':len(gates),'loader_endpoint':hex(END),'changed_bytes':len(changed),'gate_probe':gate_evidence,'constructor_probe':constructor_evidence,'physical_space_proven':False,'camera_accessed':False,'firmware_exported':False,'limits':['Experimental relink and in-memory decoded candidate only.','Section references, cache/MPU/DMA, reload, boot, flash and recovery remain unqualified.']}
        report.update(code_sha256=sha(code),gates_sha256=sha(gates),bank_sha256=sha(raw),
            candidate_main_sha256=sha(candidate),code_to_bank_slack=BANK-(bundle.EXTENSION+len(code)),
            embedded_start_entry=hex(symbols['preset_embedded_start']) if startup else None,
            embedded_seed=hex(SEED) if startup else None,
            code_to_data_slack=(SEED if startup else BANK)-(bundle.EXTENSION+len(code)),
            automatic_bank_install=False,source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(bundle.__file__),Path(recipe_bank.__file__),*bundle.SOURCES,bundle.GATE_ASM,
             *((STARTUP_ASM,ROOT/'e120_lab/baseline_seed.py') if startup else ()),
             ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',executing_engine)})
        require(sha(executing_engine.read_bytes())==executing_engine_sha,'Engine changed during native build probes')
        report['executing_engine_sha256']=executing_engine_sha
        out.mkdir(parents=True,exist_ok=False); (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        if return_artifacts:
            return report,bytes(candidate),dict(baseline=baseline,symbols=symbols,bank=raw,
                linked=(code,symbols,gates,gate_symbols))
        return (report, bytes(candidate)) if keep_bytes else report


def main():
    p=argparse.ArgumentParser(); p.add_argument('--stock',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); require(not a.out.exists(),'Choose a new output directory'); print(json.dumps(build_candidate(a.stock.read_bytes(),a.out),indent=2))

if __name__=='__main__': main()
