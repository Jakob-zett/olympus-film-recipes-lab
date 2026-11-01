"""Native early adapter with real runtime preparation and stock rejection. MIT.

A lab-only link. No UI patch/camera candidate installation; successful original
recall and a later commit are intentionally not synthesized.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,Region,ENGINE
from e120_lab import expanded_bundle as expanded,complete_bundle as bundle
from e120_lab import embedded_start as startup,recipe_bank_native as native
from e120_lab import preset_publication as pub,preset_layout as layout
import penf_emulator

ENTRY,BUSY,OBJECT=0x1D900000,0x1D910000,0x19F50000
HISTORY,RETURN_BUSY=0x1D910020,0x1D910040
ORIGINAL,INHIBIT=0x602991F1,0x61874628
ASM=ROOT/'e120_lab/asm/myset_early_adapter.s'


def build(directory,symbols):
    directory.mkdir(parents=True)
    definitions={name:symbols[name] for name in ('preset_runtime_prepare_owned','preset_runtime_finish','preset_embedded_start')}
    definitions.update(adapter_busy=BUSY,runtime_storage=expanded.RUNTIME,capture_registry=expanded.REGISTRY,
                       original_early_core=ORIGINAL,return_history=HISTORY,return_busy=RETURN_BUSY,
                       return_registry=expanded.REGISTRY,return_runtime=expanded.RUNTIME,native_public_get=0x6029C1EF,
                       native_saved_bank_pointer=0x61871804,native_current_bank_pointer=0x61871808)
    subprocess.run([str(bundle.build_tools.AS),'-o','adapter.o',str(ASM)],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.AS),'-o','return.o',str(ROOT/'e120_lab/asm/myset_return_adapter.s')],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.AS),'-o','bank_guard.o',str(ROOT/'e120_lab/asm/myset_bank_guard.s')],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.LD),f'-Ttext={ENTRY:#x}','--entry=myset_early_adapter',
        *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','adapter.elf','adapter.o','return.o','bank_guard.o'],
        cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.text','adapter.elf','adapter.bin'],
                   cwd=directory,check=True,capture_output=True,text=True)
    return (directory/'adapter.bin').read_bytes(),bundle.listing(directory/'adapter.elf')


def probe(stock,directory,*,scope="all"):
    require(scope in ("all","history"),"Unknown early-adapter probe scope")
    _,blocks=select_e120(stock);image=blocks[0].payload
    build_report,candidate,artifacts=expanded.build_candidate(stock,directory/'bundle',startup=True,return_artifacts=True)
    previous=native.build(image,directory/'fixtures')
    h=startup.Harness(image,previous,artifacts,candidate);s=h.s
    code,symbols=build(directory/'adapter',artifacts['symbols'])
    s.regions.append(Region('early_adapter_lab_code',ENTRY,code,'rx'))
    s.ram('early_adapter_busy',BUSY,bytes(16),aliases=False)
    s.ram('return_history',HISTORY,bytes(16),aliases=False)
    s.ram('return_busy',RETURN_BUSY,bytes(4),aliases=False)
    s.ram('early_adapter_object',OBJECT,b'\xa5'*32,aliases=False)
    def call(key,stops=(),psw=0x800):
        h.call(ENTRY,0xC0,16,{'d0':key,'a0':OBJECT},stops=stops,psw=psw)
        return s.regs['d0']
    def stock_bank(value):
        # The fixture setter itself honors the native write inhibit. Change
        # the declared bank while writable, read it back, then restore inhibit.
        prior=s.read(INHIBIT,1);s.write(INHIBIT,b'\0')
        try:
            h.stock_set(41,value)
            h.call(0x6029C1EF,0xF0,20,{'d0':41})
            require(s.regs['d0']==value,'Declared bank fixture was not written')
        finally:s.write(INHIBIT,prior)
    require(h.embedded()==0 and h.choose_owned(1)==0,'Cannot establish original private selection')
    selected=h.selection();initial_live=dict(h.live)
    protected={k:s.read(h.records[k][0],h.records[k][1]) for k in (0x9481,0x44C1)}
    cases=[]
    for key,identifier in (((53,1),(54,2),(55,3),(56,0)) if scope=="all" else ()):

        s.write(INHIBIT,b'\x01')
        call(key,stops={ORIGINAL})
        require(s.regs['pc']==ORIGINAL and s.regs['d0']==key and s.regs['a0']==OBJECT and
                s.regs['sp']==h.stack-52 and h.root()[0]==7 and h.root()[6]==identifier and
                h.selection()==selected and s.read(BUSY,4)==struct.pack('<I',1),
                'Preparation/ABI is not established before original core entry')
        require(struct.unpack('<4I',s.read(HISTORY,16))==(1,1,0,0),
                'Original core entered before native prior-selection save')
        require(struct.unpack('<2I',s.read(BUSY+4,8))==(key,1),'Early handoff did not mark original execution pending')
        # Reenter and try a capture on a separate stack while the outer frame is
        # suspended. Actual capture hooks must reject before binding any recipe.
        regs,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
        frame=s.read(stack-0x800,0x800);h.stack-=0x4000
        try:
            require(call(54)==0x9EC2 and h.root()[0]==7 and h.root()[6]==identifier,
                    'Reentrant adapter replaced the pending transaction')
            row=h.allocate();h.capture_selected(row)
            require(h.association(row['handle'])[1]==0 and h.association(row['handle'])[3]==0x9EC2,
                    'Capture entered a half-applied recipe')
            h.release(row)
        finally:h.stack=stack;s.write(CALLER,caller);s.regs=regs
        require(s.read(stack-0x800,0x800)==frame,'Nested probe damaged the original frame')
        # Execute the actual, write-inhibited stock core. No core/runtime return
        # is modeled here. Its original status1 causes native finish(cancel).
        h.drive(None)
        require(s.regs['d0']==1 and h.root()[0]==2 and h.root()[5:7]==(1,0) and
                pub.word(s,native.DESTINATION+pub.STAGE)==0 and h.selection()==selected and
                h.live==initial_live and s.read(BUSY,4)==bytes(4) and
                s.read(BUSY+4,8)==bytes(8) and
                all(s.read(h.records[k][0],len(v))==v for k,v in protected.items()),
                'Actual stock rejection did not preserve the previous private/stock state')
        require(s.read(HISTORY,16)==bytes(16),'Known inhibit retained newly created history')
        cases.append(dict(key=key,private_id=identifier,pending_before_original=True,
            capture_blocked=True,reentry_rejected=True,original_inhibited_core_executed=True,
            original_status=1,native_cancel=True,prior_selection_preserved=True))
        print(json.dumps(dict(history_case_key=key,original_inhibit_and_cancel=True)),flush=True)
    s.write(INHIBIT,b'\x01')
    # Reject an existing native bank with no private return history. No
    # successful prior UI path is invented to fill the missing information.
    stock_bank(5)
    before=h.root();require(call(54)==0x9EC2 and h.root()==before and s.read(HISTORY,16)==bytes(16),
                            'Missing history for active native bank was invented')
    stock_bank(0)
    # Failed preparation must discard only the history made by this attempt.
    bank_address=h.root()[3];saved_byte=s.read(bank_address+200,1)
    s.write(bank_address+200,bytes((saved_byte[0]^1,)))
    try:require(call(54)==0x9EC2 and h.root()[0]==2 and s.read(HISTORY,16)==bytes(16),
                'Prepare rejection left newly created return history')
    finally:s.write(bank_address+200,saved_byte)
    # Existing history is a declared prior successful session. The save itself
    # is native; only Current[41]=5 is supplied as an explicit handoff fixture.
    h.call(symbols['myset_return_save_previous'],0xF0,32,{})
    require(s.regs['d0']==0,'Cannot establish previous saved private A')
    h.call(0x602CB9E9,0xC0,12,{'d0':0})  # Native bank0 copy for this declared prior-save fixture.
    h.call(symbols['myset_return_seal_history'],0xF0,32,{})
    require(s.regs['d0']==0,'Cannot seal declared prior bank0 fixture')
    prior=s.read(HISTORY,16)
    s.write(INHIBIT,b'\0')
    require(h.choose_owned(2)==0,'Cannot establish current B with prior A history')
    s.write(INHIBIT,b'\x01');stock_bank(5)
    selected_b=h.selection();body_b=s.read(selected_b[1],layout.SIZE)
    require(call(55)==1 and s.read(HISTORY,16)==prior and h.selection()==selected_b and
            h.root()[5]==2 and s.read(selected_b[1],layout.SIZE)==body_b,
            'Inhibited C selection changed current B or prior A history')
    stock_bank(0)
    before=h.root();require(call(54)==0x9EC2 and h.root()==before and s.read(HISTORY,16)==prior,
                           'Existing history accepted a contradictory native bank')
    # A runtime restart cannot silently attach the old return information.
    require(h.runtime('stop')==0 and not h.live,'Cannot stop for stale history check')
    events=len(h.heap_events)
    require(call(53)==0x9EC2 and h.root()==(0,)*8 and s.read(HISTORY,16)==prior and
            len(h.heap_events)==events,'Idle runtime inherited stale history')
    s.write(HISTORY,bytes(16))  # Explicit new-session fixture, not a camera reset API.
    s.write(INHIBIT,b'\0')
    require(h.embedded()==0 and h.choose_owned(1)==0,'Cannot re-establish A after declared test reset')
    selected=h.selection()
    print('History preservation, preparation failure and stale-session guards passed.',flush=True)
    s.write(INHIBIT,b'\0')
    rejected=[]
    for key in (57,52,0,0xFFFFFFFF):
        before=h.root();events=len(h.heap_events)
        require(call(key)==0x9EC2 and h.root()==before and h.selection()==selected and
                len(h.heap_events)==events and s.read(BUSY,4)==bytes(4), 'Unsupported key changed runtime')
        rejected.append(key)
    for cpu,psw in ((1,0x800),(2,0x800),(0,0)):
        s.write(0x8050,struct.pack('<I',cpu));before=h.root()
        require(call(53,psw=psw)==0x9EC2 and h.root()==before and s.read(BUSY,4)==bytes(4),
                'Disallowed CPU/IRQ context mutated the adapter')
    s.write(0x8050,bytes(4))
    require(h.runtime('prepare_owned',{'d0':2})==0,'Cannot prepare foreign pending transaction')
    before=h.root();require(call(53)==0x9EC2 and h.root()==before and s.read(BUSY,4)==bytes(4),
                           'Adapter cancelled another pending transaction')
    require(h.runtime('finish',{'d0':0})==0 and h.runtime('stop')==0 and not h.live,
            'Explicit runtime cleanup failed')
    # Fourth Myset remains stock when no private runtime/binding exists. Even
    # its actual inhibited call must not allocate/start our private subsystem.
    s.write(INHIBIT,b'\x01');events=len(h.heap_events)
    require(call(56)==1 and h.root()==(0,)*8 and not h.live and len(h.heap_events)==events and
            s.read(BUSY,12)==bytes(12),'Idle fourth Myset acquired private runtime state')
    # Start-on-demand from state0 uses the actual embedded startup function.
    s.write(INHIBIT,b'\x01');require(call(53)==1 and h.root()[0]==2 and h.root()[3]!=0 and
        h.selection()==(0,0,0),'Lazy native start or original rejection failed')
    require(h.runtime('stop')==0 and not h.live,'Adapter lifecycle leaked owned allocations')
    require(s.read(OBJECT,32)==b'\xa5'*32,'Adapter changed its caller object')
    return dict(passed=True,scope=scope,all_four_key_cases_run=scope=="all",stock_sha256=sha(stock),adapter_bytes=len(code),adapter_sha256=sha(code),
        entry=hex(ENTRY),caller_abi='C0/16 plus 20 private local bytes',cases=cases,rejected_keys=rejected,
        actual_runtime_apis_executed=True,lazy_embedded_start=True,final_owned_allocations=0,
        key56_private_id=0,key56_idle_stock_passthrough_without_allocation=True,
        history_saved_before_original=True,new_history_cleared_on_inhibit=True,
        existing_history_preserved_on_inhibit=True,missing_history_for_active_bank_rejected=True,
        idle_runtime_with_stale_history_rejected=True,
        native_prepare_failure_discards_only_new_history=True,
        native_instructions=s.steps-h.start_steps,successful_original_core_executed=False,
        camera_hook_installed=False,camera_accessed=False,bundle_code_sha256=build_report['code_sha256'],
        limits=['Only the actual inhibited stock core path returns in this probe; no successful original/UI completion is synthesized.',
                'A zero original return retains pending state and saved history; successful original recall and active restore are not qualified.',
                'Key56 uses private unbind ID0 or idle stock passthrough; a successful full original fourth-Myset application remains unqualified.',
                'Existing heap/cache/semaphore fixtures remain in use; this does not establish physical placement or camera task serialization.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ASM,ROOT/'e120_lab/asm/myset_return_adapter.s',ROOT/'e120_lab/asm/myset_bank_guard.s',Path(startup.__file__),Path(expanded.__file__),
             ROOT/'e120_lab/preset_runtime.py',ROOT/'e120_lab/asm/preset_runtime.s',
             ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--scope',choices=('all','history'),default='all')
    p.add_argument('--out',type=Path,required=True);args=p.parse_args();require(not args.out.exists(),'Choose a new output')
    engine=args.engine.resolve();manifest=json.loads(args.manifest.read_text());digest=sha(engine.read_bytes())
    require(digest==manifest['output_sha256'] and sha(ENGINE.read_bytes())==manifest['stock_engine_sha256'],
            'Unqualified engine identity')
    args.out.mkdir(parents=True)
    with patch.object(penf_emulator,'ENGINE',engine):report=probe(args.stock.read_bytes(),args.out,scope=args.scope)
    require(sha(engine.read_bytes())==digest,'Engine changed during probe')
    report['source_sha256'].pop(str(ENGINE.relative_to(ROOT)),None)
    report['source_sha256'][str(engine.relative_to(ROOT))]=digest
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_cases=len(report['cases']),native_instructions=report['native_instructions'])))


if __name__=='__main__':main()
