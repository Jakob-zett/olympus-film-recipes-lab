"""Normal Myset guard: real native prefix/inhibit and conditional original tail. MIT."""
import argparse,json,struct
from pathlib import Path
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SAVED,ENGINE
from e120_lab import complete_bundle as bundle,joint_adapter_bundle as joint,myset_ui_gates as ui
from e120_lab import joint_myset_flow as linked,recipe_bank_native as native,preset_layout as layout
from e120_lab import recipe_bank,preset_publication as pub
import penf_emulator
CORE,APPLY_CALL,AFTER_APPLY=0x602992E7,0x6029932E,0x60299333
INHIBIT=0x61874628


def probe(stock,out):
    _,blocks=select_e120(stock);image=blocks[0].payload
    engine=Path(penf_emulator.ENGINE);digest=sha(engine.read_bytes())
    b,candidate,art=joint.build_candidate(stock,out/'joint',return_artifacts=True)
    gates,gs=ui.assemble(out/'gates',art['symbols']);candidate=ui.patch(image,candidate,gates,gs,len(art['gates']))
    baseline=bundle.build(image,out/'baseline');prior=native.build(image,out/'fixtures')
    h=linked.Harness(image,prior,baseline,art,candidate);s=h.s
    obj=bytearray(288);struct.pack_into('<I',obj,284,0x19F60000)
    s.ram('original_mcon_object',0x19F50000,bytes(obj),aliases=False)
    s.ram('original_mcon_receiver',0x19F60000,struct.pack('<I',0x60B9483C),aliases=False)
    def invoke(name,regs=None):
        h.call(h.symbols[name],0xF0,32,regs or {});return s.regs['d0']
    def enter(stop):
        s.regs=dict(SAVED,pc=ui.LATE_SITE,sp=h.stack,psw=0x800,d0=54,d1=0,a0=0x19F50000,a1=0,mdr=0)
        h.drive(None,{stop,ui.LATE_RET});return s.regs['d0']
    require(invoke('preset_embedded_start')==0 and h.choose_owned(1)==0,'Cannot establish A')
    template=s.read(pub.word(s,pub.OWNER+14648),layout.SIZE);recipes=recipe_bank.decode(art['bank'])[0]
    old=h.allocate();h.capture_selected(old);old_body=h.association(old['handle'])[1]
    old_bytes=s.read(old_body,layout.SIZE)
    require(old_bytes==native.expected_payload(template,recipes[0],old_body),'Captured A differs')
    require(invoke('myset_return_save_previous')==0 and h.runtime('prepare_owned',{'d0':2})==0,'Cannot prepare B')
    s.write(joint.EARLY_HANDOFF,struct.pack('<4I',1,54,1,0))
    s.regs=dict(SAVED,pc=ui.BANK_SAVE_SITE,sp=h.stack,psw=0x800,d0=0,d1=0,a0=0,a1=0,mdr=0)
    h.drive(None,{ui.BANK_SAVE_RET})
    require(struct.unpack('<I',s.read(joint.RETURN_HISTORY+4,4))[0]==3,'Native bank-save hook did not seal history')
    # This completed-early handoff and bank6 are explicit fixtures, not an
    # executed full early call. The target of normal key54 is bank2.
    s.write(joint.EARLY_HANDOFF,struct.pack('<4I',0,54,2,0));h.stock_set(41,6)
    selected=h.selection();history=s.read(joint.RETURN_HISTORY,16);pending=h.root()
    checks=[]
    s.write(0x19F60000,bytes(4))
    require(enter(CORE)==0x9EC2 and s.regs['pc']==ui.LATE_RET and h.root()==pending and
            h.selection()==selected,'Unknown normal receiver reached core')
    s.write(0x19F60000,struct.pack('<I',0x60B9483C));checks.append('receiver_type_refused')
    enter(CORE)
    require(s.regs['pc']==CORE and s.regs['sp']==h.stack-148 and s.regs['d0']==54,
            'Normal original core ABI differs')
    s.write(INHIBIT,b'\x01');h.drive(None,{ui.LATE_RET})
    require(s.regs['d0']==0x9EC2 and s.regs['sp']==h.stack and
            all(s.regs[k]==v for k,v in SAVED.items()) and h.root()==pending and
            h.selection()==selected and s.read(joint.RETURN_HISTORY,16)==history and
            struct.unpack('<4I',s.read(joint.EARLY_HANDOFF,16))==(0,54,2,0x9EC2),
            'Native inhibit published or cancelled an already-mutated early transaction')
    checks.append('actual_normal_inhibit_keeps_pending_and_prior_A')
    print('Real normal-core ABI and inhibit refusal passed.',flush=True)
    s.write(INHIBIT,b'\0');enter(APPLY_CALL)
    require(s.regs['pc']==APPLY_CALL and s.regs['d0']==2 and
            s.read(s.regs['sp']+5,1)==b'\x06','Native normal prefix did not capture prior41=6 and resolve target2')
    core_regs,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
    frame=s.read(stack-0x800,0x800);h.stack-=0x4000
    try:
        s.write(CALLER,b'\xdd'+struct.pack('<i',0x602CB9AD-CALLER)+bytes((0xC0,12)))
        s.regs=dict(SAVED,pc=CALLER,sp=h.stack,psw=0x800,d0=2)
        start=s.steps;r=h.rec.run_until(s,{CALLER+7},limit=1000000)
        require(r['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==h.stack,
                f'Normal bank2-copy boundary: {r}')
        copy_steps=s.steps-start
        current,stored=struct.unpack('<2I',s.read(0x61871804,8))[::-1]
        require(s.read(current,8224)==s.read(stored+2*8224,8224),'Native target bank2 copy differs')
    finally:
        h.stack=stack;s.write(CALLER,caller);s.regs=core_regs
    require(s.read(stack-0x800,0x800)==frame,'Nested copy changed the suspended original frame')
    # Omit only the unqualified ED00 body. Resume its actual normal caller
    # tail, which restores the previously read property41 and updates569.
    s.regs['pc']=AFTER_APPLY
    h.drive(None,{h.symbols['normal_core_return']})
    require(s.regs['d0']==0 and s.regs['sp']==stack-128,'Original normal tail did not return')
    # Inspect the real getter on a separate stack, preserving the return frame.
    registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack;h.stack-=0x4000
    try:
        h.call(0x602CB5F2,0,4,{'d0':41});actual=s.regs['d0']
    finally:h.stack=stack;s.write(CALLER,caller);s.regs=registers
    require(actual==6 and actual!=2,'Original normal tail did not demonstrate the old guard defect')
    h.drive(None,{ui.LATE_RET})
    require(s.regs['d0']==0 and s.regs['sp']==stack and all(s.regs[k]==v for k,v in SAVED.items()) and
            h.root()[0]==2 and h.root()[5]==2 and s.read(joint.EARLY_HANDOFF,12)==bytes(12),
            'Normal conditional completion did not commit B')
    fresh=h.allocate();h.capture_selected(fresh);body=h.association(fresh['handle'])[1]
    captured=s.read(body,layout.SIZE)
    require(captured==native.expected_payload(template,recipes[1],body) and s.read(old_body,layout.SIZE)==old_bytes,
            'Normal commit changed A or captured incorrect B parameters')
    require(h.runtime('stop')==0 and s.read(old_body,layout.SIZE)==old_bytes and
            s.read(body,layout.SIZE)==captured,'Stop changed old/new captured recipes')
    h.release(old);h.release(fresh);require(not h.live,'Normal flow leaked')
    checks.append('original_prefix_bank2_copy_and_tail_preserve_prior41_6')
    checks.append('conditional_commit_B_and_capture_isolation')
    require(sha(engine.read_bytes())==digest,'Engine changed')
    result=dict(passed=True,checks=checks,native_instructions=s.steps-h.start_steps,
                previous_bank=6,target_bank=2,actual_final_property41=actual,
                native_normal_prefix_and_tail=True,native_original_inhibit=True,
                native_bank_copy_instructions=copy_steps,full_original_apply_body_executed=False,
                early_handoff_explicit_fixture=True,conditional_apply_continuation=True,
                captured_A_B_match_bank=True,final_owned_allocations=0,camera_accessed=False,
                firmware_exported=False,candidate_main_sha256=sha(candidate),
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),Path(linked.__file__),Path(ui.__file__),ui.ASM,engine)},
                joint_source_sha256=b['source_sha256'],limits=[
                    'The full early and ED00 settings/exposure bodies do not run in the positive branch.',
                    'Original prefix, bank-copy primitive and original normal tail execute; the omitted ED00 return is a declared continuation.',
                    'Dense-bank equality and bank41 preservation do not certify every effective property or peripheral completion.',
                    'Heap/cache/record-service and serialized CPU0 fixtures remain; no physical placement/recovery or camera image claim.'])
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'Choose a new output')
    engine=a.engine.resolve();m=json.loads(a.manifest.read_text())
    require(sha(engine.read_bytes())==m['output_sha256'] and sha(ENGINE.read_bytes())==m['stock_engine_sha256'],'Unqualified engine')
    with patch.object(penf_emulator,'ENGINE',engine):r=probe(a.stock.read_bytes(),a.out)
    print(json.dumps({'passed':r['passed'],'native_instructions':r['native_instructions']}))

if __name__=='__main__':main()
