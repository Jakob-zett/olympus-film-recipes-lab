"""Native start/choose/stop lifecycle with independent captured recipes. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,ENGINE
from e120_lab import complete_bundle as bundle, complete_bundle_functional as linked
from e120_lab import recipe_bank_native as native, recipe_bank as bank
from e120_lab import preset_publication as pub,preset_transport as pt,preset_layout as layout
from e120_lab import image_job_bridge as bridge,job_lifecycle as life,job_owned_preset as own
from e120_lab import preset_cycle as cycle,pipeline_probe as pipeline
from e120_lab.initialization_probe import startup_data
from e120_lab.grain_cache import CACHE
from e120_lab.baseline_admission import REQUEST

OWNERS=(pub.OWNER,native.DESTINATION)
BANK_STORAGE=0x1C980000


class ManagedHeap(native.DestinationHeap):
    def __call__(self):
        h,s=self.h,self.h.s
        if s.regs['pc']==life.MALLOC and s.regs['mdr']==h.symbols['runtime_bank_malloc_return']:
            require(s.regs['d0']==bank.SIZE and BANK_STORAGE not in h.live,'Unexpected bank allocation')
            if h.mutate_bank:
                value=s.read(native.BANK+200,1)[0]^1
                s.write(native.BANK+200,bytes((value,)))
            if not h.fail_bank:
                s.ram('runtime_owned_bank',BANK_STORAGE,b'\xa5'*bank.SIZE,aliases=False)
                h.live[BANK_STORAGE]=bank.SIZE
            h.heap_events.append(dict(operation='owned_bank_malloc',failed=h.fail_bank,
                                     input_changed_after_first_validation=h.mutate_bank))
            s.skip_service('Exact owned-bank allocation result',0)
            s.regs['a0']=0 if h.fail_bank else BANK_STORAGE
        elif s.regs['pc']==life.FREE and s.regs['mdr'] in (
                h.symbols['runtime_bank_free_return'],h.symbols['runtime_bank_discard_return']):
            require(s.regs['a0']==BANK_STORAGE and h.live.get(BANK_STORAGE)==bank.SIZE,
                    'Unknown or repeated owned-bank free')
            h.live.pop(BANK_STORAGE)
            s.skip_service('Owned bank free with immediate unmap',0)
            s.regions=[r for r in s.regions if r.address!=BANK_STORAGE]
            h.heap_events.append(dict(operation='owned_bank_free'))
        elif s.regs['pc']==life.MALLOC and s.regs['mdr']==0x60482F1E:
            require(s.regs['d0']==pub.OWNER_SIZE,'Unexpected owner allocation size')
            h.owner_attempts+=1
            if h.reenter_start and h.owner_attempts==1:
                registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
                root=s.read(bundle.RUNTIME_STORAGE,bundle.RUNTIME_BYTES)
                h.stack-=0x4000
                try:
                    require(h.runtime('start',{'a0':REQUEST,'d0':1116})==0x9EC2 and
                            s.read(bundle.RUNTIME_STORAGE,bundle.RUNTIME_BYTES)==root,
                            'Reentrant start changed the in-progress runtime')
                    h.reentrant_checked=True
                finally:
                    h.stack=stack;s.write(CALLER,caller);s.regs=registers
            pointer=next((p for p in OWNERS if p not in h.live),None)
            require(pointer is not None,'Unexpected third managed owner')
            failed=h.owner_attempts==h.fail_owner_at
            if not failed:
                s.ram(f'managed_owner_{pointer:x}',pointer,b'\xa5'*pub.OWNER_SIZE,aliases=False)
                h.live[pointer]=pub.OWNER_SIZE
            h.heap_events.append(dict(operation='managed_owner_malloc',attempt=h.owner_attempts,
                                     pointer=hex(0 if failed else pointer),requested=pub.OWNER_SIZE))
            s.skip_service('Exact native SourceOwner allocation result',0)
            s.regs['a0']=0 if failed else pointer
        elif s.regs['pc']==life.FREE and s.regs['mdr']==0x6048319D:
            pointer=s.regs['a0']
            require(pointer in OWNERS and h.live.get(pointer)==pub.OWNER_SIZE,
                    'Unknown or repeated SourceOwner destruction')
            require(struct.unpack('<H',s.read(pointer+14668,2))[0]==0,'Owner freed with readers')
            h.live.pop(pointer);s.skip_service('Exact native owner free with immediate unmap',0)
            s.regions=[r for r in s.regions if r.address!=pointer]
            h.heap_events.append(dict(operation='managed_owner_free',pointer=hex(pointer)))
        else:super().__call__()


class Harness(linked.LinkedBankHarness):
    def __init__(self,image,previous,data,code):
        super().__init__(image,previous,data,code)
        self.owner_attempts=0;self.fail_owner_at=None
        self.reenter_start=False;self.reentrant_checked=False
        self.fail_bank=False;self.mutate_bank=False
        self.heap=ManagedHeap(self.heap)
        # Remove the inherited setup fixtures through the real destructor.
        # The tested start begins with no live owners; no host writes a payload.
        for pointer in reversed(OWNERS):
            self.invoke(0x60483148,0xB0,16,{'d0':pointer})
        require(not self.live,'Fixture cleanup left owners allocated')
        self.s.ram('preset_runtime_storage',bundle.RUNTIME_STORAGE,bytes(bundle.RUNTIME_BYTES))
        self.start_steps=self.s.steps
        self.heap_events=[]

    def runtime(self,name,registers=None):
        self.call(self.symbols['preset_runtime_'+name],0xF0,64,registers or {})
        return self.s.regs['d0']

    def start(self,request,fail_at=None,reenter=False):
        self.owner_attempts=0;self.fail_owner_at=fail_at;self.reenter_start=reenter
        self.s.ram('runtime_stock_request',REQUEST,request,aliases=False)
        try:return self.runtime('start',{'a0':REQUEST,'d0':len(request)})
        finally:self.fail_owner_at=None;self.reenter_start=False

    def root(self):return struct.unpack('<8I',self.s.read(bundle.RUNTIME_STORAGE,bundle.RUNTIME_BYTES))

    def choose_runtime(self,identifier):
        return self.runtime('choose',{'a0':native.BANK,'d0':bank.SIZE,'d1':identifier})

    def choose_owned(self,identifier):
        return self.runtime('choose_owned',{'d0':identifier})

    def install(self,data):
        self.s.write(native.BANK,data)
        return self.runtime('install_bank',{'a0':native.BANK,'d0':len(data)})

    def cleanup_job(self):
        if pub.OWNER in self.live:return super().cleanup_job()
        require(all(p not in self.live for p in OWNERS),'Partially stopped owner fixture')
        before=len(self.heap.freed)
        self.invoke(0x604F322C,0x30,28,{'a0':cycle.OUTER})
        freed=self.heap.freed[before:]
        require(freed==[life.COMPANION,own.SNAPSHOT,life.JOB] and
                not any(p in self.live for p in (life.COMPANION,own.SNAPSHOT,life.JOB)) and
                pub.word(self.s,cycle.OUTER+196)==0 and
                struct.unpack('<H',self.s.read(CACHE+96,2))[0]==1,
                'Post-stop processing cleanup leaked or accessed an old owner')
        return dict(native_cleanup='0x604f322c',free_order=list(map(hex,freed)),
                    authoring_bank_retained=False,owners_already_unmapped=True)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    code=bundle.build(image,directory/'linked')
    previous=native.build(image,directory/'fixtures')
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    neutral=pt.WitnessPreset('runtime baseline')
    baseline=pt.prepare(image,helpers,runtime,neutral,0,0x200,0)
    tone=struct.unpack('<256H',baseline['tone'])
    edits=[[0]*33 for _ in range(3)];edits[0][1]=17;edits[1][1]=-17;edits[2][5]=17
    recipes=(bank.Recipe(1,'Runtime A',(-2,3),256,tuple(edits[0]),tone),
             bank.Recipe(2,'Runtime B',(1,-1),768,tuple(edits[1]),tuple(v+min(v,1023-v)//16 for v in tone)),
             bank.Recipe(3,'Runtime C',(0,0),0,tuple(edits[2]),tuple(i*1023//255 for i in range(256))))
    data=bank.encode(recipes,19)
    h=Harness(image,previous,data,code);s=h.s
    failures=[]
    for attempt in (1,2):
        status=h.start(baseline['base_request'],fail_at=attempt)
        require(status==0x9EC3 and not h.live and h.root()[:3]==(0,0,0),
                'Failed owner allocation leaked or published runtime')
        failures.append(dict(case=f'owner_allocation_{attempt}',status=hex(status),no_live_allocations=True))
    bad=bytearray(baseline['base_request']);bad[10:12]=b'\x05\0'
    status=h.start(bytes(bad))
    require(status==0x9EC2 and not h.live and h.root()[:3]==(0,0,0),'Bad baseline did not roll back both owners')
    failures.append(dict(case='baseline_rejected',status=hex(status),no_live_allocations=True))
    require(h.start(baseline['base_request'],reenter=True)==0 and h.reentrant_checked and
            h.root()[:3]==(2,*OWNERS),'Managed runtime did not publish two owners')
    slot=pub.word(s,pub.OWNER+pt.SOURCE_CURRENT)
    extra,_=layout.native_extra(image,baseline['base_request'])
    template=layout.compile_payload(slot,baseline['extras'][0].data,extra,
        baseline['extras'][1].data,baseline['tone'],(0,0),0)
    require(s.read(slot,layout.SIZE)==template,'Runtime baseline differs from oracle')
    state=h.root();events=len(h.heap_events)
    require(h.start(baseline['base_request'])==0x9EC2 and h.root()==state and len(h.heap_events)==events,
            'Repeated start mutated existing runtime')
    for cpu in (1,2):
        s.write(0x8050,struct.pack('<I',cpu))
        require(h.runtime('stop')==0x9EC2 and h.root()==state,'Non-CPU0 runtime mutation was admitted')
    s.write(0x8050,bytes(4))
    bank_failures=[]
    bad_data=bytearray(data);bad_data[200]^=1
    events=len(h.heap_events)
    require(h.install(bytes(bad_data))==0x9EC2 and h.root()[3]==0 and len(h.heap_events)==events,
            'Malformed bank reached allocation or publication')
    bank_failures.append('invalid_crc_before_allocation')
    h.fail_bank=True
    try:require(h.install(data)==0x9EC3 and BANK_STORAGE not in h.live and h.root()[3]==0,
                'Failed bank allocation changed runtime')
    finally:h.fail_bank=False
    bank_failures.append('bank_allocation_failure')
    h.mutate_bank=True
    try:require(h.install(data)==0x9EC2 and BANK_STORAGE not in h.live and h.root()[3]==0,
                'Changed input bank escaped post-copy validation or leaked')
    finally:h.mutate_bank=False
    bank_failures.append('input_changed_after_validation')
    s.write(native.BANK,data)
    require(h.choose_runtime(3)==0,'Legacy unowned selection failed')
    selected=h.selection()
    require(h.install(data)==0x9EC2 and h.selection()==selected and h.root()[3]==0,
            'Installing a bank silently rebound an active selection')
    bank_failures.append('active_selection_blocks_install')
    require(h.select_source(0)==0,'Cannot release legacy selection')
    require(h.install(data)==0 and h.root()[3]==BANK_STORAGE and s.read(BANK_STORAGE,bank.SIZE)==data,
            'Runtime did not own an exact private bank copy')
    require(h.install(data)==0x9EC2 and s.read(BANK_STORAGE,bank.SIZE)==data,
            'Immutable installed bank was overwritten')
    print('Managed lifecycle and immutable bank ownership cases passed.',flush=True)
    captures=[]
    for recipe in recipes[:2]:
        require(h.choose_owned(recipe.identifier)==0,'Owned-bank choice failed')
        row=h.allocate();h.capture_selected(row)
        body=h.association(row['handle'])[1]
        require(s.read(body,layout.SIZE)==native.expected_payload(template,recipe,body),'Managed capture differs')
        captures.append((recipe,row,body,s.read(body,layout.SIZE)))
    h.call(0x604831A1,0,4,{'d0':native.DESTINATION})
    state=h.root();selected=h.selection()
    require(h.runtime('stop')==0x9EC2 and h.root()==state and h.selection()==selected,
            'Stop invalidated an outstanding source reader')
    h.call(0x604831AB,0,4,{'d0':native.DESTINATION})
    require(h.runtime('stop')==0 and h.root()[:4]==(0,0,0,0) and h.selection()==(0,0,0) and
            all(p not in h.live for p in (*OWNERS,BANK_STORAGE)),'Stop failed to release selection and both owners')
    processed=[]
    for recipe,row,body,saved in captures:
        require(s.read(body,layout.SIZE)==saved,'Stopping runtime changed captured image data')
        h.construct_job(row);require(h.caller_prepare()==(0,1),'Post-stop image Prepare failed')
        witness=pt.WitnessPreset(recipe.name,tuple((i//3,('h','s','l')[i%3],d) for i,d in enumerate(recipe.hsl) if d),recipe.wb,recipe.tone)
        result=bridge.check_processing(h,dict(baseline,tone=struct.pack('<256H',*recipe.tone)),witness,recipe.grain)
        h.release(row);processed.append(dict(private_id=recipe.identifier,result=result))
    require(not h.live and h.runtime('stop')==0x9EC2,'Post-stop lifecycle leaked or double-freed')
    require(h.start(baseline['base_request'])==0 and h.choose_owned(3)==0x9EC2,
            'Clean restart accepted an absent owned bank')
    require(h.install(data)==0 and h.choose_owned(3)==0,'Restart/third owned choice failed')
    before=h.selection();bad_data=bytearray(data);bad_data[-1]^=1;s.write(native.BANK,bad_data)
    require(h.choose_runtime(1)==0x9EC2 and h.selection()==before and h.root()[0]==2,
            'External bank was accepted after installing a private bank')
    require(s.read(BANK_STORAGE,bank.SIZE)==data and h.choose_owned(1)==0,
            'Changing the original input buffer changed the owned definitions')
    before=h.selection()
    require(h.choose_owned(4)==0x9EC2 and h.selection()==before and h.root()[0]==2,
            'Invalid owned ID changed selection or kept runtime locked')
    require(h.runtime('stop')==0 and not h.live and h.root()[:4]==(0,0,0,0),
            'Final runtime teardown leaked the bank or owners')
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(code[0]),
        native_instructions=s.steps-h.start_steps,allocation_failures=failures,
        reentrant_start_rejected=True,non_cpu0_rejected=True,reader_blocks_stop=True,
        bank_install_failure_cases=bank_failures,owned_bank_input_independent=True,
        bank_and_owners_unmapped_before_image_processing=True,
        captures_survive_owner_destruction=True,processing_after_stop=processed,
        restart_and_third_choice=True,final_live_allocations=0,heap_events=h.heap_events,
        camera_accessed=False,automatic_camera_event=False,
        limits=['Explicit CPU0 task API. No Myset/UI callback or automatic startup event is connected yet.',
                'Allocation results, source request, records, locks and cache/pixel fixtures remain declared models; original constructors/destructors and processing execute.',
                'Local IRQ exclusion and deliberate same-core reentry do not prove inter-CPU safety or real RTOS scheduling.',
                'Run reaches the original buffer error; successful JPEGs, durable storage and physical placement/recovery are not qualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/asm/preset_runtime.s',Path(bundle.__file__),
             Path(linked.__file__),Path(native.__file__),ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    result=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=result['native_instructions'])))


if __name__=='__main__':main()
