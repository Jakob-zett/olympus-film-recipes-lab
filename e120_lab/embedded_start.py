"""One native start call using only the linked selector seed and recipe bank. MIT.

Explicit serialized CPU0 task invocation; not an installed camera event hook.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct
from unittest.mock import patch

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,Region,ENGINE
from e120_lab import expanded_bundle as expanded,complete_bundle as bundle
from e120_lab import preset_runtime as managed,recipe_bank_native as native,recipe_bank as bank
from e120_lab import preset_publication as pub,preset_layout as layout,preset_transport as pt
from e120_lab import pipeline_probe as pipeline,image_job_bridge as bridge
from e120_lab.initialization_probe import startup_data
import penf_emulator


class Harness(managed.Harness):
    def __init__(self,image,previous,artifacts,candidate):
        super().__init__(image,previous,artifacts['bank'],artifacts['baseline'])
        require(not self.live and self.selection()==(0,0,0),'Relocation requires an idle empty fixture')
        regions=[]
        for region in self.s.regions:
            if region.name.startswith(('linked_registry','preset_runtime_storage')):continue
            if region.name.startswith('main') and 'x' in region.permissions:continue
            require(not (BASE<=region.address<BASE+len(image)),'Unreviewed region inside relinked Main')
            regions.append(region)
        self.s.regions=[Region('startup_candidate_main',BASE,candidate,'rx'),*regions]
        self.registry=expanded.REGISTRY
        self.s.ram('startup_registry',self.registry,bytes(bundle.REGISTRY_BYTES))
        self.s.ram('startup_runtime',expanded.RUNTIME,bytes(bundle.RUNTIME_BYTES))
        symbols=artifacts['symbols']
        self.symbols=self.bridge_symbols=self.selection_symbols=symbols
        self.bank_symbols=self.loader_symbols=self.gs=self.job_symbols=symbols
        self.allocation_hook=symbols['allocation_hook']
        self.invoke('image_recipe_init',0,4)
        # Eliminate the old lab bank and request before invoking firmware start.
        self.s.regions=[r for r in self.s.regions if r.address not in (native.BANK,managed.REQUEST)]
        self.start_steps=self.s.steps

    def root(self):return struct.unpack('<8I',self.s.read(expanded.RUNTIME,bundle.RUNTIME_BYTES))

    def embedded(self,*,stops=(),psw=0x800):
        self.owner_attempts=0
        self.call(self.symbols['preset_embedded_start'],0xF0,32,{},stops=stops,psw=psw)
        return self.s.regs['d0']


def probe(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built,candidate,artifacts=expanded.build_candidate(stock,directory/'build',startup=True,return_artifacts=True)
    previous=native.build(image,directory/'fixtures')
    h=Harness(image,previous,artifacts,candidate);s=h.s;failures=[]
    immutable_seed=s.read(expanded.SEED,1116);data=artifacts['bank']
    for cpu,psw in ((1,0x800),(2,0x800),(0,0)):
        s.write(0x8050,struct.pack('<I',cpu));before=h.root();events=len(h.heap_events)
        require(h.embedded(psw=psw)==0x9EC2 and h.root()==before and not h.live and
                len(h.heap_events)==events,'Invalid startup context changed runtime')
        failures.append(dict(case=f'context_cpu{cpu}_psw{psw:x}',status='0x9ec2',allocations=0))
    s.write(0x8050,bytes(4))
    for attempt in (1,2):
        h.fail_owner_at=attempt
        try:status=h.embedded()
        finally:h.fail_owner_at=None
        require(status==0x9EC3 and not h.live and h.root()[:3]==(0,0,0),'Owner failure leaked startup state')
        failures.append(dict(case=f'owner_{attempt}',status=hex(status),allocations=0))
    # Invalid compile-time data never survives as a usable runtime.
    for name,address,bad in (('seed_mode',expanded.SEED+10,b'\x05\0'),
                             ('bank_crc',expanded.BANK+200,bytes((data[200]^1,)))):
        old=s.read(address,len(bad));s.write(address,bad)
        try:status=h.embedded()
        finally:s.write(address,old)
        require(status==0x9EC2 and not h.live and h.root()[:4]==(0,0,0,0),
                'Rejected embedded data retained owners or bank')
        failures.append(dict(case=name,status=hex(status),allocations=0))
    h.fail_bank=True
    try:status=h.embedded()
    finally:h.fail_bank=False
    require(status==0x9EC3 and not h.live and h.root()==(0,)*8,'Bank failure did not roll back started runtime')
    failures.append(dict(case='bank_allocation',status=hex(status),allocations=0))

    # Reentry at an actual original owner-constructor entry must reject, using
    # a separate stack so the pending outer call is not overwritten by the test.
    h.embedded(stops={0x60482F13})
    require(h.root()[0]==1,'Reentry checkpoint is not inside native startup')
    registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
    frame=s.read(stack-0x800,0x800);root=h.root();h.stack-=0x4000
    try:require(h.embedded()==0x9EC2 and h.root()==root and not h.live,'Reentry changed pending startup')
    finally:
        h.stack=stack;s.write(CALLER,caller);s.regs=registers
    require(s.read(stack-0x800,0x800)==frame,'Reentry changed the caller frame')
    h.drive(None)
    require(s.regs['d0']==0 and h.root()[:4]==(2,*managed.OWNERS,managed.BANK_STORAGE),
            'Single native startup did not own both owners and bank')
    require(s.read(managed.BANK_STORAGE,bank.SIZE)==data and h.selection()==(0,0,0),
            'Startup changed bank data or implicitly selected a look')
    state=h.root();live=dict(h.live);events=len(h.heap_events)
    require(h.embedded()==0x9EC2 and h.root()==state and h.live==live and len(h.heap_events)==events,
            'Repeated startup destroyed or replaced an existing runtime')
    print('Embedded start, allocation/data failures, reentry and existing-runtime preservation passed.',flush=True)

    # An outstanding reader must make cleanup failure explicit, not claim idle.
    require(h.runtime('stop')==0 and not h.live,'Cannot reset startup for cleanup counterexample')
    h.embedded(stops={h.symbols['preset_runtime_install_bank']})
    registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack;h.stack-=0x4000
    try:h.call(0x604831A1,0,4,{'d0':pub.OWNER})
    finally:h.stack=stack;s.write(CALLER,caller);s.regs=registers
    h.fail_bank=True
    try:h.drive(None)
    finally:h.fail_bank=False
    require(s.regs['d0']==0x9EC5 and h.root()[0]==2 and h.live==
            {owner:pub.OWNER_SIZE for owner in managed.OWNERS},'Failed cleanup was hidden or freed a retained owner')
    h.call(0x604831AB,0,4,{'d0':pub.OWNER})
    require(h.runtime('stop')==0 and not h.live,'Explicit post-reader cleanup failed')
    failures.append(dict(case='cleanup_reader',status='0x9ec5',explicit_cleanup_after_release=True))

    require(h.embedded()==0 and h.choose_owned(1)==0,'Cannot select embedded grain recipe')
    recipe=bank.decode(data)[0][0]
    row=h.allocate();h.capture_selected(row)
    require(h.runtime('stop')==0,'Captured recipe prevented runtime teardown')
    # The immutable bank/seed must be untouched by all tested operations.
    require(s.read(expanded.SEED,1116)==immutable_seed and s.read(expanded.BANK,bank.SIZE)==data,
            'Startup or selection changed linked constants')
    # Remove embedded data before consuming the independently owned image.
    for address,size in ((expanded.SEED,1116),(expanded.BANK,bank.SIZE)):
        rebuilt=[]
        for region in s.regions:
            end=region.address+len(region.data)
            if region.address<=address and address+size<=end:
                if region.address<address:rebuilt.append(replace(region,name=region.name+'_lo',data=region.data[:address-region.address]))
                if address+size<end:rebuilt.append(replace(region,name=region.name+'_hi',address=address+size,data=region.data[address+size-region.address:]))
            else:rebuilt.append(region)
        s.regions=rebuilt
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    oracle=pt.prepare(image,helpers,runtime,pt.WitnessPreset('embedded baseline oracle'),0,0x200,0)
    h.construct_job(row);require(h.caller_prepare()==(0,1),'Embedded recipe lost after runtime teardown')
    witness=pt.WitnessPreset(recipe.name,((0,'s',17),),recipe.wb,recipe.tone)
    processing=bridge.check_processing(h,dict(oracle,tone=struct.pack('<256H',*recipe.tone)),witness,recipe.grain)
    h.release(row);require(not h.live,'Embedded startup/capture lifecycle leaked')
    return dict(passed=True,stock_sha256=sha(stock),build=built,native_instructions=s.steps-h.start_steps,
        failure_cases=failures,single_firmware_start_call=True,host_request_or_bank_used=False,
        reentry_rejected=True,repeated_start_preserves_runtime=True,constants_unchanged=True,
        processing_after_embedded_data_and_runtime_removed=processing,final_owned_allocations=0,
        camera_event_hook_installed=False,camera_accessed=False,firmware_exported=False,
        limits=['Explicit serialized CPU0 task invocation; automatic camera start/Myset callback is not installed.',
                'Concurrent unrelated runtime mutations are not qualified; the eventual caller must serialize them.',
                'Heap/cache/record-service and capture-excerpt fixtures are inherited; no ISP/JPEG pixels or physical loading.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(expanded.__file__),expanded.STARTUP_ASM,Path(managed.__file__),
             ROOT/'e120_lab/baseline_seed.py',ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--engine',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new result directory')
    engine=args.engine.resolve();manifest=json.loads(args.manifest.read_text())
    digest=sha(engine.read_bytes());old=sha(ENGINE.read_bytes())
    require(digest==manifest['output_sha256'] and old==manifest['stock_engine_sha256'],'Unqualified engine')
    args.out.mkdir(parents=True)
    with patch.object(penf_emulator,'ENGINE',engine):report=probe(args.stock.read_bytes(),args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==old,'Engine changed during probe')
    for part in (report,report['build']):
        part['source_sha256'].pop(str(ENGINE.relative_to(ROOT)),None)
        part['source_sha256'][str(engine.relative_to(ROOT))]=digest
    report['engine_override']=dict(path=str(engine.relative_to(ROOT)),sha256=digest,default_engine_unchanged=True)
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=report['native_instructions'],failures=len(report['failure_cases']))))


if __name__=='__main__':main()
