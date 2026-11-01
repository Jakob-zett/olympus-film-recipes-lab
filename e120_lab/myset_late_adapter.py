"""Native late-dispatch adapter under an explicit completed-early handoff fixture. MIT.

No successful original early recall is fabricated. Only the original late
shortcut branch which legitimately skips its core is run to completion.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import ENGINE,Region
from e120_lab import expanded_bundle as expanded,complete_bundle as bundle,embedded_start as startup
from e120_lab import recipe_bank_native as native,preset_publication as pub,recipe_bank as bank,preset_layout as layout
from e120_lab.myset_early_adapter import BUSY,INHIBIT
import penf_emulator

ENTRY=0x1D920000
ORIGINAL,LOGGER=0x6077CD34,0x606731C5
ASM=ROOT/'e120_lab/asm/myset_late_adapter.s'


def build(directory,symbols):
    directory.mkdir(parents=True)
    definitions=dict(adapter_busy=BUSY,runtime_storage=expanded.RUNTIME,native_write_inhibit=INHIBIT,
        capture_registry=expanded.REGISTRY,
        original_late_dispatch=ORIGINAL,native_public_get=0x6029C1EF,
        original_normal_core=0x602992E7,native_current_get=0x602CB5F2,native_mcon_vtable=0x60B9483C,
        native_current_bank_pointer=0x61871808,native_saved_bank_pointer=0x61871804,
        preset_runtime_finish=symbols['preset_runtime_finish'])
    subprocess.run([str(bundle.build_tools.AS),'-o','late.o',str(ASM)],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.AS),'-o','normal.o',str(ROOT/'e120_lab/asm/myset_normal_apply.s')],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.LD),f'-Ttext={ENTRY:#x}','--entry=myset_late_adapter',
        *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','late.elf','late.o','normal.o'],
        cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.text','late.elf','late.bin'],
        cwd=directory,check=True,capture_output=True,text=True)
    return (directory/'late.bin').read_bytes(),bundle.listing(directory/'late.elf')


def probe(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    b,candidate,artifacts=expanded.build_candidate(stock,directory/'bundle',startup=True,return_artifacts=True)
    previous=native.build(image,directory/'fixtures')
    h=startup.Harness(image,previous,artifacts,candidate);s=h.s
    code,symbols=build(directory/'adapter',artifacts['symbols'])
    s.regions.append(Region('late_adapter_lab',ENTRY,code,'rx'));s.ram('early_handoff_fixture',BUSY,bytes(16),aliases=False)
    s.ram('declared_shortcut_active',0x615E3C70,struct.pack('<I',1))
    require(h.embedded()==0 and h.choose_owned(1)==0,'Cannot establish private A')
    old_image=h.allocate();h.capture_selected(old_image)
    old_body=h.association(old_image['handle'])[1];old_bytes=s.read(old_body,layout.SIZE)
    def handoff(key,phase=2):s.write(BUSY,struct.pack('<4I',0,key,phase,0))
    def invoke(key,action=1,forbid_original=False,psw=0x800):
        stops={LOGGER}|({ORIGINAL} if forbid_original else set())
        h.call(ENTRY,0xF0,64,{'d0':key,'d1':action,'a0':0x43000000},stops=stops,psw=psw)
        require(not forbid_original or s.regs['pc']!=ORIGINAL,'Invalid handoff reached original dispatcher')
        count=0
        while s.regs['pc']==LOGGER:
            require(s.regs['mdr']==0x6077CD7C and s.regs['d0']==0 and count==0,'Unreviewed diagnostic call')
            s.skip_service('Only stock late-dispatch diagnostic text omitted',0);count+=1;h.drive(None,{LOGGER})
        return s.regs['d0'],count
    require(h.runtime('prepare_owned',{'d0':2})==0,'Cannot prepare B')
    active=h.selection();pending=h.root();checks=[]
    # Early original execution has NOT completed here. Neither a matching bank
    # nor the already-active shortcut flag is allowed to bypass phase1.
    h.stock_set(41,6)
    handoff(54,1)
    require(invoke(54,forbid_original=True)[0]==0x9EC2 and h.root()==pending and h.selection()==active,
            'Premature late event bypassed early completion')
    checks.append('early_phase_one_rejected')
    handoff(54)
    for key,action in ((53,1),(57,1),(54,2),(54,3)):
        before=h.root();control=s.read(BUSY,16)
        require(invoke(key,action,True)[0]==0x9EC2 and h.root()==before and s.read(BUSY,16)==control,
                'Mismatched key/action changed pending state')
    checks.append('mismatched_key_and_unsupported_actions_rejected')
    s.write(INHIBIT,b'\x01')
    require(invoke(54,forbid_original=True)[0]==0x9EC2 and h.root()==pending,'Write-inhibited late call was admitted')
    s.write(INHIBIT,b'\0');checks.append('inhibit_before_original_rejected')
    # The real stock action1 with flag1 skips its original core and returns.
    # Wrong bank readback must keep the transaction pending and A selected.
    h.stock_set(41,5)
    status,logs=invoke(54)
    require(status==0x9EC2 and logs==1 and h.root()[0]==7 and h.selection()==active and
            struct.unpack('<4I',s.read(BUSY,16))==(0,54,2,0x9EC2),'Wrong bank readback activated B')
    checks.append('wrong_bank_after_native_skipped_core_rejected')
    # Now supply the explicitly declared completed-early settings/handoff.
    h.stock_set(41,6)
    status,logs=invoke(54)
    require(status==0 and logs==1 and h.root()[0]==2 and h.root()[5:7]==(2,0) and
            h.selection()[0]==native.DESTINATION and s.read(BUSY,16)==bytes(16),
            'Matched native late return did not publish prepared B')
    first=h.allocate();h.capture_selected(first)
    association=h.association(first['handle']);body=association[1]
    require(body!=0 and association[3]==3,
            'Committed B was not captured')
    template=s.read(pub.word(s,pub.OWNER+14648),layout.SIZE)
    recipe=bank.decode(artifacts['bank'])[0][1]
    require(s.read(body,layout.SIZE)==native.expected_payload(template,recipe,body),
            'Late commit captured different parameters than prepared B')
    require(s.read(old_body,layout.SIZE)==old_bytes,'Late commit changed an already captured A')
    require(invoke(54,forbid_original=True)[0]==0x9EC2,'Repeated late event reused a consumed handoff')
    checks.append('matching_handoff_commits_once_and_binds_capture')
    # The fourth Myset is stock. It uses a pending unbind (ID0), never recipe4.
    require(h.runtime('prepare_owned',{'d0':0})==0,'Cannot prepare fourth-Myset unbind')
    handoff(56);h.stock_set(41,8)
    blocked=h.allocate();h.capture_selected(blocked)
    require(h.association(blocked['handle'])[1]==0 and h.association(blocked['handle'])[3]==0x9EC2,
            'Zero pending ID bypassed the capture guard')
    h.release(blocked)
    original={key:s.read(h.records[key][0],h.records[key][1]) for key in (0x9481,0x44C1)}
    status,logs=invoke(56)
    require(status==0 and logs==1 and h.root()[0]==2 and h.root()[5:7]==(0,0) and
            h.selection()==(0,0,0) and all(s.read(h.records[k][0],len(v))==v for k,v in original.items()),
            'Fourth Myset failed to unbind without changing stock mode/variant')
    plain=h.allocate();h.capture_selected(plain)
    require(h.association(plain['handle'])[1]==0 and h.association(plain['handle'])[3]==0,
            'Fourth Myset still attached a private recipe')
    h.release(plain);checks.append('fourth_myset_unbinds_and_preserves_stock_fields')
    require(h.runtime('stop')==0 and s.read(old_body,layout.SIZE)==old_bytes and
            s.read(body,layout.SIZE)==native.expected_payload(template,recipe,body),
            'Runtime teardown changed captured recipe data')
    h.release(first);h.release(old_image)
    require(not h.live,'Late adapter teardown leaked')
    before=h.root();events=len(h.heap_events)
    status,logs=invoke(56)
    require(status==0 and logs==1 and h.root()==before and not h.live and len(h.heap_events)==events,
            'Idle fourth Myset started private runtime')
    checks.append('idle_fourth_myset_native_passthrough_without_allocation')
    return dict(passed=True,stock_sha256=sha(stock),adapter_sha256=sha(code),adapter_bytes=len(code),checks=checks,
        native_runtime_commit=True,native_late_shortcut_skip_executed=True,
        early_completion_explicit_fixture=True,successful_original_early_executed=False,
        old_and_new_captures_survive_commit_and_stop=True,
        fourth_myset_private_id=0,fourth_myset_stock_fields_preserved=True,
        original_late_core_executed=False,restore_action_supported=False,camera_hook_installed=False,
        final_owned_allocations=0,native_instructions=s.steps-h.start_steps,camera_accessed=False,
        limits=['The early-return token and expected current bank are explicitly supplied test preconditions; full early recall is not claimed.',
                'Only action1 with the existing shortcut flag1 runs through the native late dispatcher; normal apply and restore remain unqualified.',
                'Current-bank readback is a guard, not proof of peripheral/Exposure/JPEG success.',
                'The lab entry uses F0/64 and is not a drop-in patch for the original late ABI00/8.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ASM,ROOT/'e120_lab/asm/myset_normal_apply.s',ROOT/'e120_lab/myset_early_adapter.py',ROOT/'e120_lab/asm/myset_early_adapter.s',
             Path(startup.__file__),Path(expanded.__file__),ROOT/'e120_lab/preset_runtime.py',
             ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'Choose a new output')
    engine=a.engine.resolve();manifest=json.loads(a.manifest.read_text());digest=sha(engine.read_bytes())
    require(digest==manifest['output_sha256'] and sha(ENGINE.read_bytes())==manifest['stock_engine_sha256'],'Unqualified engine')
    a.out.mkdir(parents=True)
    with patch.object(penf_emulator,'ENGINE',engine):r=probe(a.stock.read_bytes(),a.out)
    require(sha(engine.read_bytes())==digest,'Engine changed during probe')
    r['source_sha256'].pop(str(ENGINE.relative_to(ROOT)),None);r['source_sha256'][str(engine.relative_to(ROOT))]=digest
    (a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(passed=True,checks=len(r['checks']),native_instructions=r['native_instructions'])))


if __name__=='__main__':main()
