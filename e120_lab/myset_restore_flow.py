"""Joint shortcut-return integration with genuine inhibit and bounded continuation. MIT.

The positive continuation explicitly supplies a returned original core after
executing its original bank-copy primitive. It is not a completed full recall.
"""
import argparse,json,struct
from pathlib import Path
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SAVED,ENGINE
from e120_lab import complete_bundle as bundle,joint_adapter_bundle as joint,myset_ui_gates as ui
from e120_lab import joint_myset_flow as linked,recipe_bank_native as native,preset_layout as layout,recipe_bank,preset_publication as pub
import penf_emulator

CORE,FLAG,INHIBIT=0x60299225,0x615E3C70,0x61874628


def probe(stock,out):
    _,blocks=select_e120(stock);image=blocks[0].payload
    engine=Path(penf_emulator.ENGINE);digest=sha(engine.read_bytes())
    b,candidate,art=joint.build_candidate(stock,out/'joint',return_artifacts=True)
    gates,gs=ui.assemble(out/'gates',art['symbols'])
    candidate=ui.patch(image,candidate,gates,gs,len(art['gates']))
    baseline=bundle.build(image,out/'baseline-fixtures');previous=native.build(image,out/'fixtures')
    h=linked.Harness(image,previous,baseline,art,candidate);s=h.s
    obj=bytearray(288);struct.pack_into('<I',obj,284,0x19F60000)
    s.ram('original_restore_object',0x19F50000,bytes(obj),aliases=False)
    s.ram('original_restore_receiver',0x19F60000,struct.pack('<I',0x60B9483C),aliases=False)
    def invoke(name,regs=None):
        h.call(h.symbols[name],0xF0,32,regs or {})
        return s.regs['d0']
    def history():return struct.unpack('<4I',s.read(joint.RETURN_HISTORY,16))
    def enter(*,pause=False,psw=0x800):
        s.regs=dict(SAVED,pc=ui.LATE_SITE,sp=h.stack,psw=psw,d0=53,d1=2,a0=0x19F50000,a1=0,mdr=0)
        h.drive(None,{ui.LATE_RET,CORE} if pause else {ui.LATE_RET})
        if s.regs['pc']==ui.LATE_RET:
            require(s.regs['sp']==h.stack and all(s.regs[k]==v for k,v in SAVED.items()),'Restore UI ABI differs')
        return s.regs['d0']
    require(invoke('preset_embedded_start')==0 and h.choose_owned(1)==0,'Cannot initialize A')
    # The source dense transfer block is a ROM-default fixture. Execute the
    # actual patched bank0-save CALL while a real B transaction is pending.
    # This does not fabricate the enclosing original early settings path.
    require(invoke('myset_return_save_previous')==0 and
            h.runtime('prepare_owned',{'d0':2})==0,'Cannot save A/prepare B')
    s.write(joint.EARLY_HANDOFF,struct.pack('<4I',1,53,1,0))
    s.regs=dict(SAVED,pc=ui.BANK_SAVE_SITE,sp=h.stack,psw=0x800,d0=0,d1=0,a0=0,a1=0,mdr=0)
    h.drive(None,{ui.BANK_SAVE_RET})
    require(s.regs['sp']==h.stack and all(s.regs[k]==v for k,v in SAVED.items()) and
            history()[:3]==(1,3,0),'Native bank-save hook did not seal A with correct ABI')
    saved_history=history()
    require(h.runtime('finish',{'d0':1})==0,'Cannot publish B after declared prior original completion')
    s.write(joint.EARLY_HANDOFF,bytes(16))
    h.stock_set(41,5);s.ram('declared_shortcut_active',FLAG,struct.pack('<I',1))
    template=s.read(pub.word(s,pub.OWNER+14648),layout.SIZE)
    recipes=recipe_bank.decode(art['bank'])[0]
    chosen_b=h.selection();selected_b=s.read(chosen_b[1],layout.SIZE)
    row=h.allocate();h.capture_selected(row);body=h.association(row['handle'])[1]
    old_capture=s.read(body,layout.SIZE)
    require(old_capture==native.expected_payload(template,recipes[1],body),'Captured B differs from its bank recipe')
    checks=[]
    s.write(0x19F60000,bytes(4));before=(h.root(),history(),h.selection())
    require(enter()==0x9EC2 and (h.root(),history(),h.selection())==before,'Unreviewed receiver type admitted')
    s.write(0x19F60000,struct.pack('<I',0x60B9483C));checks.append('original_receiver_type_required')
    # Unknown/inactive contexts must not clear anyone else's state.
    for cpu,psw in ((1,0x800),(0,0)):
        s.write(0x8050,struct.pack('<I',cpu));before=(h.root(),history(),h.selection())
        require(enter(psw=psw)==0x9EC2 and (h.root(),history(),h.selection())==before,
                'Invalid context changed return state')
    s.write(0x8050,bytes(4));checks.append('cpu_irq_refusal')
    s.write(INHIBIT,b'\x01');events=len(h.heap_events)
    require(enter()==1 and history()==saved_history and h.selection()==chosen_b and len(h.heap_events)==events,
            'Pre-existing inhibit prepared or lost history')
    s.write(INHIBIT,b'\0');checks.append('inhibit_before_prepare_preserves_B_and_A_history')
    stored=struct.unpack('<I',s.read(0x61871804,4))[0]
    old=s.read(stored+8223,1);s.write(stored+8223,bytes((old[0]^1,)))
    require(enter()==0x9EC2 and h.root()[0]==2 and history()==saved_history and h.selection()==chosen_b,
            'Replaced bank0 reached native restore')
    s.write(stored+8223,old);checks.append('changed_bank0_refused')
    enter(pause=True)
    require(s.regs['pc']==CORE and s.regs['d0']==0 and s.regs['sp']==h.stack-80 and
            h.root()[0]==7 and h.root()[6]==1 and history()[1]==2 and
            h.selection()==chosen_b and struct.unpack('<I',s.read(joint.EARLY_HANDOFF+8,4))[0]==5,
            'Original restore entered without prepared return and protection')
    # Native write inhibit appears at the actual core entry. The original
    # core really executes and returns1; no core return is supplied by the host.
    s.write(INHIBIT,b'\x01');h.drive(None,{ui.LATE_RET})
    require(s.regs['d0']==1 and s.regs['sp']==h.stack and all(s.regs[k]==v for k,v in SAVED.items()) and h.root()[0]==2 and
            h.root()[5]==2 and history()==(1,3,1,saved_history[3]) and
            s.read(FLAG,4)==struct.pack('<I',1) and h.selection()==chosen_b and
            s.read(chosen_b[1],layout.SIZE)==selected_b and s.read(body,layout.SIZE)==old_capture,
            'Native inhibited restore did not cancel back to B with A history')
    checks.append('actual_original_inhibit_after_prepare_cancelled_without_losing_flag')
    print('Actual restore admission, bank identity, prepare and native inhibit/cancel passed.',flush=True)
    s.write(INHIBIT,b'\0');enter(pause=True)
    require(s.regs['pc']==CORE and h.root()[0]==7,'Cannot establish separate return continuation')
    registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
    frame=s.read(stack-0x800,0x800);h.stack-=0x4000
    try:
        # Execute the ORIGINAL bank0->Current primitive, with original record
        # service/lock handling. Stop on every unmodeled boundary, never ack it.
        s.write(CALLER,b'\xdd'+struct.pack('<i',0x602CB9AD-CALLER)+bytes((0xC0,12)))
        s.regs=dict(SAVED,pc=CALLER,sp=h.stack,psw=0x800,d0=0)
        start=s.steps
        r=h.rec.run_until(s,{CALLER+7},limit=1000000)
        require(r['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==h.stack and
                all(s.regs[k]==v for k,v in SAVED.items()),f'Native bank-copy boundary: {r}')
        copy_steps=s.steps-start
        current=struct.unpack('<I',s.read(0x61871808,4))[0]
        require(s.read(current,8224)==s.read(stored,8224),'Original bank0 copy differs')
        h.stock_set(41,0)  # Declared later core postcondition, not its execution.
    finally:
        h.stack=stack;s.write(CALLER,caller);s.regs=registers
    require(s.read(stack-0x800,0x800)==frame,'Continuation setup changed original pending frame')
    # Execute the real inhibited core solely to unwind its C0/16 frame, then
    # branch into a SEPARATE supplied-return continuation. Its true result1 is
    # not reported as a success: d0=0 below is explicitly a fixture.
    s.write(INHIBIT,b'\x01')
    h.drive(None,{h.symbols['restore_original_entry_return']})
    require(s.regs['d0']==1 and s.regs['sp']==stack-64,'Original core frame did not unwind')
    s.write(INHIBIT,b'\0');s.regs['d0']=0
    h.drive(None,{ui.LATE_RET})
    require(s.regs['pc']==ui.LATE_RET and s.regs['d0']==0 and s.regs['sp']==stack and all(s.regs[k]==v for k,v in SAVED.items()) and
            h.root()[0]==2 and h.root()[5]==1 and history()==(0,0,0,0) and
            s.read(FLAG,4)==bytes(4) and s.read(joint.EARLY_HANDOFF,12)==bytes(12),
            'Qualified-data return continuation did not activate A and consume history')
    require(h.selection()[0]==native.DESTINATION and s.read(body,layout.SIZE)==old_capture,
            'Return continuation changed an older B capture')
    fresh=h.allocate();h.capture_selected(fresh);new_body=h.association(fresh['handle'])[1]
    new_capture=s.read(new_body,layout.SIZE)
    require(new_capture==native.expected_payload(template,recipes[0],new_body),
            'Returned A differs from its full color/tone/WB/grain recipe')
    require(h.runtime('stop')==0 and s.read(body,layout.SIZE)==old_capture and
            s.read(new_body,layout.SIZE)==new_capture,'Stop changed captured A/B data')
    h.release(row);h.release(fresh);require(not h.live,'Restore flow leaked allocations')
    checks.append('conditional_post_core_commit_A_with_native_full_bank_copy')
    require(sha(engine.read_bytes())==digest,'Engine changed')
    report=dict(passed=True,checks=checks,native_instructions=s.steps-h.start_steps,
                original_core_inhibit_executed=True,original_full_restore_executed=False,
                positive_core_return_is_explicit_fixture=True,native_bank0_copy_executed=True,
                native_bank0_copy_instructions=copy_steps,full_bank_readback_bytes=8224,
                history_bank_identity_bound=True,native_bank0_save_hook_executed=True,
                captured_A_B_match_all_bank_parameters=True,old_B_and_new_A_captures_survive_stop=True,
                final_owned_allocations=0,candidate_main_sha256=sha(candidate),
                camera_accessed=False,firmware_exported=False,
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),Path(linked.__file__),Path(ui.__file__),ui.ASM,engine)},
                joint_source_sha256=b['source_sha256'],limits=[
                    'The positive branch is conditional on a supplied original return0 and Current[41]=0.',
                    'Dense source bank is a ROM-default fixture; native bank0-save hook executes, enclosing early path does not.',
                    'Original bank-copy primitive executes; exposure/peripheral completion and camera image effect do not.',
                    'Serialized CPU0, heap/cache/record-service fixtures; physical placement/recovery remain unproved.'])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'Choose a new output directory')
    engine=a.engine.resolve();m=json.loads(a.manifest.read_text())
    require(sha(engine.read_bytes())==m['output_sha256'] and sha(ENGINE.read_bytes())==m['stock_engine_sha256'],'Unqualified engine')
    with patch.object(penf_emulator,'ENGINE',engine):r=probe(a.stock.read_bytes(),a.out)
    print(json.dumps({'passed':r['passed'],'native_instructions':r['native_instructions']}))

if __name__=='__main__':main()
