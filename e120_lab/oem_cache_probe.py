"""Apply immutable recipes on the first job with explicit per-request cache rebuild. MIT."""
import argparse
import copy
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_linked as link,oem_linked_boot as boot,oem_reserve_probe as package
from e120_lab import oem_mode_recipe_probe as fixture,oem_mode_recipe as oem
from e120_lab import job_lifecycle as life,job_owned_grain as grain,preset_cache as cache
from e120_lab import pipeline_probe as pipeline
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,ENGINE
import penf_emulator


def run(stock,output):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=link.build(image,output/'link',cache_force=True)
    modified=link.candidate(image,built)
    require(all(modified[at-BASE:at-BASE+len(raw)]==raw for at,_,raw in link.RESERVE_HOOKS),
            'A generation reservation hook is still installed')
    require(modified[link.CTOR_COUNT-BASE:link.CTOR_COUNT-BASE+4]==struct.pack('<I',44),
            'Private constructor is still installed')
    state,cold=boot.transferred_state(image,modified,built,0)
    result=state.run({boot.CALLER+7},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==boot.CALLER+7 and
            state.read(boot.section.LOADED_FLAGS,1)==bytes((4,)), 'Stock constructor tail failed')
    require(state.read(boot.section.START,link.END-boot.section.START)==modified[boot.section.START-BASE:link.END-BASE],
            'Cold constructor wrote recipe data')
    for address in (boot.LOCK,boot.GATE,boot.own.GENERATIONS):
        require(not any(r.address<=address<r.address+len(r.data) for r in state.regions),
                'Processing globals were mapped during cold start')
    for marker in (oem.MARKER_A,oem.MARKER_B):
        trial=copy.deepcopy(state)
        require(invoke(trial,built['symbols']['oem_definition_marker'],0,4,{'d0':marker})[0]==marker,
                'Cold recipe definition is ineligible')
    cases,h=boot.exercise_recipes(image,modified,built,state,output/'processing',return_fixture=True)
    s=h.s
    # All recipes were used before any regular generation-producer execution.
    select=fixture.select
    select(s,h.rec,1);owner=h.allocate();h.capture_original(owner,2)
    h.construct(owner,2,fixture.route.KEY)
    sequences=[]
    for repeat in range(2):
        tail=h.converter_tail(owner,oem.MARKER_A,fixture.PRESETS[0].wb)
        row,color,_=h.configure(0,0,bank=0)
        require(int.from_bytes(s.read(cache.REQUEST+960,4),'little')==built['bases'][0],
                'First-use request lost its private descriptor')
        require(int.from_bytes(s.read(cache.CTX+56,4),'little') & cache.GENERATION_BITS==cache.GENERATION_BITS,
                'Repeated private request did not force all three native updates')
        sequences.append(dict(repeat=repeat,prepare=tail,configuration=row))
    # A missing image-owner pointer requests the stock grain job in the same
    # live job/companion after private A. Its cached private output must reset.
    h.release(owner)
    tail=h.converter_tail(owner,oem.NEUTRAL,(0,0))
    control=copy.deepcopy(h)
    for at,_,original in (*fixture.consumers.SITES,link.CACHE_HOOK):control.s.write(at,original)
    reference_invoke=control.processing.invoke
    def reference_rebuild(entry,mask,frame,registers):
        if entry==pipeline.CONFIGURE:
            control.s.write(cache.CTX+56,struct.pack('<I',0xFFFFFFFF))
        return reference_invoke(entry,mask,frame,registers)
    control.processing.invoke=reference_rebuild
    _,ordinary_color,ordinary_mixer=control.configure(0,0)
    reset,color,mixer=h.configure(0,0)
    require(color==ordinary_color and mixer==ordinary_mixer,'Private cache did not return to original grain configuration')
    require(int.from_bytes(s.read(life.JOB+13332,4),'little')==0,'Private recipe captured an OEM lease')
    h.destroy()
    require(s.read(link.START,link.END-link.START)==state.read(link.START,link.END-link.START),
            'Processing changed immutable definitions or code')
    sources=(Path(__file__),ROOT/'e120_lab/oem_linked.py',ROOT/'e120_lab/oem_linked_boot.py',
             ROOT/'e120_lab/oem_mode_recipe_probe.py',ROOT/'e120_lab/preset_cache.py',ROOT/'tools/oly_container.py',
             *link.SOURCES[:-1],link.CACHE_ASM,penf_emulator.ENGINE)
    return dict(passed=True,initialization_strategy='per_request_rebuild',stock_sha256=sha(stock),main_sha256=sha(image),
                candidate_main_sha256=sha(modified),linked_code_sha256=built['code_sha256'],linked_code_bytes=len(built['code']),
                payload_bases=list(map(hex,built['bases'])),payload_sha256=[built['payload_a_sha256'],built['payload_b_sha256']],
                cold_start=cold,relocated_recipe_cases=cases,repeated_private_request=sequences,
                private_to_original_same_companion=dict(prepare=tail,configuration=reset,byte_equal=True),
                first_job_recipe_active=True,definitions_immutable=True,generation_hooks_installed=False,
                package=package.verify_full_container(stock,blocks,image,modified),
                camera_accessed=False,firmware_exported=False,physical_release_ready=False,
                limits=['Explicit cache refresh exercised with original context binder, configuration, table writers and companion.',
                        'Source geometry, texture and RTOS/heap boundaries retain their documented fixtures.',
                        'Full Myset UI completion, front metadata converter, physical placement and recovery remain open.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in sources})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output path')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256'] and original==proof['stock_engine_sha256'],
            'Emulator identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):report=run(args.stock.read_bytes(),args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')
    report['engine_override']=dict(actual=digest,default=original,manifest_sha256=sha(args.manifest.read_bytes()))
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('passed','linked_code_bytes','first_job_recipe_active','definitions_immutable')}))


if __name__=='__main__':main()
