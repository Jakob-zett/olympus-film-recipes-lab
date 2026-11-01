"""Prepared unbinding preserves original settings, bank ownership and captured looks. MIT.

This is the private half of returning from a Myset. It does not impersonate
the still-unqualified successful original Myset recall/restore event.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,ENGINE
from e120_lab import complete_bundle as bundle,preset_runtime as managed
from e120_lab import recipe_bank_native as native,recipe_bank as bank,preset_publication as pub
from e120_lab import preset_transport as pt,preset_layout as layout,pipeline_probe as pipeline
from e120_lab import image_job_bridge as bridge
from e120_lab import job_lifecycle as life,job_owned_preset as own
from e120_lab.initialization_probe import startup_data


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    linked=bundle.build(image,directory/'linked');previous=native.build(image,directory/'fixtures')
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    baseline=pt.prepare(image,helpers,runtime,pt.WitnessPreset('unbind baseline'),0,0x200,0)
    tone=struct.unpack('<256H',baseline['tone'])
    edits=[[0]*33 for _ in range(3)];edits[0][1]=17;edits[1][1]=-17
    recipes=(bank.Recipe(1,'Keep captured A',(-2,3),256,tuple(edits[0]),tone),
             bank.Recipe(2,'Reuse bank B',(1,-1),0,tuple(edits[1]),tuple(i*1023//255 for i in range(256))),
             bank.Recipe(3,'Reserved C',(0,0),0,tuple(edits[2]),tone))
    data=bank.encode(recipes,30)
    h=managed.Harness(image,previous,data,linked);s=h.s
    # Match the established transaction probe: processing may not depend on
    # firmware sections after the declared section-3 load boundary.
    regions=[]
    for region in s.regions:
        if region.name.startswith('main') and 'x' in region.permissions:
            if region.address>=bundle.END:continue
            region=replace(region,data=region.data[:min(len(region.data),bundle.END-region.address)])
        regions.append(region)
    s.regions=regions
    require(h.start(baseline['base_request'])==0,'Cannot start unbind fixture')
    require(h.runtime('prepare_owned',{'d0':0})==0x9EC2 and h.root()[0]==2,
            'Unbind preparation bypassed owned-bank precondition')
    require(h.install(data)==0 and h.choose_owned(1)==0,'Cannot activate A')
    first=h.allocate();h.capture_selected(first)
    captured=h.association(first['handle'])[1]
    captured_bytes=s.read(captured,layout.SIZE)
    active=h.selection();live=dict(h.live);events=len(h.heap_events)

    # The zero-ID transaction reserves no workspace and cancellation keeps A.
    require(h.runtime('prepare_owned',{'d0':0})==0 and h.root()[0]==7 and h.root()[6]==0 and
            h.selection()==active and pub.word(s,native.DESTINATION+pub.STAGE)==0,
            'Preparing unbind changed selection or reserved recipe bytes')
    require(h.runtime('finish',{'d0':0})==0 and h.root()[0]==2 and h.root()[4:7]==(0,1,0) and
            h.selection()==active and h.live==live,'Cancel-unbind did not preserve A')

    # A deliberately corrupted/reserved stage must not be silently discarded.
    s.write(native.DESTINATION+pub.STAGE,struct.pack('<I',0x44000000))
    require(h.runtime('prepare_owned',{'d0':0})==0x9EC2 and h.root()[0]==2 and
            pub.word(s,native.DESTINATION+pub.STAGE)==0x44000000 and h.selection()==active,
            'Unbind swallowed an occupied stage')
    s.write(native.DESTINATION+pub.STAGE,bytes(4))

    # A lower-level foreign selection is an adversarial interference scenario.
    # The managed API must neither detach it nor decrement its reference.
    require(h.runtime('prepare_owned',{'d0':0})==0 and h.select_source(pub.OWNER)==0,
            'Cannot construct foreign-selection counterexample')
    foreign=h.selection();foreign_users=pub.users(s)
    require(h.runtime('finish',{'d0':1})==0x9EC2 and h.root()[0]==7 and
            h.selection()==foreign and pub.users(s)==foreign_users and s.regs['psw']&0x800,
            'Foreign selection was released or IRQ state was lost')
    require(h.runtime('finish',{'d0':0})==0 and h.root()[4:7]==(0,1,0),
            'Cancel after unbind refusal did not clear status/pending state')
    require(h.select_source(native.DESTINATION)==0 and pub.users(s)==0,
            'Cannot restore the reviewed destination selection')

    require(h.runtime('prepare_owned',{'d0':0})==0,'Cannot prepare final unbind')
    blocked=h.allocate();h.capture_selected(blocked)
    require(h.association(blocked['handle'])[1]==0 and h.association(blocked['handle'])[3]==0x9EC2,
            'Zero pending ID bypassed the capture gate')
    h.release(blocked)
    h.call(0x604831A1,0,4,{'d0':native.DESTINATION})
    require(struct.unpack('<H',s.read(native.DESTINATION+14668,2))[0]==2,
            'Counterexample reader did not retain the source')
    original={k:s.read(h.records[k][0],h.records[k][1]) for k in (0x9481,0x44C1)}
    h.call(h.symbols['preset_runtime_finish'],0xF0,64,{'d0':1},
           stops={h.symbols['runtime_finish_clear']})
    require(h.root()[0]==8 and not s.regs['psw']&0x800,
            'Owner check and clear are not protected by local exclusion')
    require(h.drive(None,{0x6029C270})==CALLER+7 and s.regs['d0']==0 and s.regs['psw']&0x800,
            'Unbind called a public settings setter, failed or lost IRQ state')
    require(h.root()[0]==2 and h.root()[4:7]==(0,0,0) and h.selection()==(0,0,0) and
            struct.unpack('<H',s.read(native.DESTINATION+14668,2))[0]==1 and h.live==live and
            s.read(captured,layout.SIZE)==captured_bytes,'Unbind lost a reader, bank, owner or captured A')
    require(all(s.read(h.records[k][0],len(v))==v for k,v in original.items()),
            'Unbind altered original picture mode or ART variant')
    require(h.runtime('stop')==0x9EC2 and h.live==live,'Stop destroyed an externally retained source')
    h.call(0x604831AB,0,4,{'d0':native.DESTINATION})
    plain=h.allocate();h.capture_selected(plain)
    require(h.association(plain['handle'])[1]==0 and h.association(plain['handle'])[3]==0,
            'Unbound image acquired private parameters or a spurious error')
    h.release(plain)
    require(h.runtime('prepare_owned',{'d0':0})==0 and h.runtime('finish',{'d0':1})==0,
            'Unbinding an already-unbound ready runtime failed')
    require(len(h.heap_events)==events,'Unbind allocated or freed a bank/owner')
    print('Unbind/cancel, foreign-owner refusal, source readers and zero-ID capture gate passed.',flush=True)

    require(h.choose_owned(2)==0,'Owned bank was not reusable after unbinding')
    second=h.allocate();h.capture_selected(second)
    require(h.runtime('stop')==0 and h.root()==(0,)*8,'Final runtime stop failed')
    processed=[]
    for row,recipe in ((first,recipes[0]),(second,recipes[1])):
        h.construct_job(row);require(h.caller_prepare()==(0,1),'Captured recipe was lost during unbind/rebind/stop')
        witness=pt.WitnessPreset(recipe.name,tuple((i//3,('h','s','l')[i%3],v) for i,v in enumerate(recipe.hsl) if v),recipe.wb,recipe.tone)
        binding=dict(baseline,tone=struct.pack('<256H',*recipe.tone))
        if recipe.grain:
            result=bridge.check_processing(h,binding,witness,recipe.grain)
        else:
            wanted=pt.expected_wb(pt.BASE_GAINS,*recipe.wb)
            require(struct.unpack('<4H',s.read(life.JOB+12190,8))==wanted and
                    pub.word(s,life.JOB+pt.JOB_SOURCE)==0,'Ordinary recipe lost WB or retained a global owner')
            snapshot=s.read(own.SNAPSHOT,layout.SIZE);allocations=h.heap.snapshot_allocations
            require(h.prepare()==0 and h.prepare()==0 and s.read(own.SNAPSHOT,layout.SIZE)==snapshot and
                    h.heap.snapshot_allocations==allocations,'Ordinary repeated Prepare resampled its recipe')
            stage,config,_=h.configure(0,0,0)
            pt.check_color(bytes(524)+config,baseline['raw'],witness.edits)
            require(stage['tone']==hex(own.SNAPSHOT+layout.TONE_OFFSET) and
                    s.read(own.SNAPSHOT+layout.TONE_OFFSET,512)==binding['tone'],
                    'Ordinary tone did not reach its own configuration stage')
            result=dict(wb_gains=list(wanted),stages=[stage],internal_prepare_kept_recipe=True,
                        job_source_owner_zero=True,grain_stages_not_applicable=True,cleanup=h.cleanup_job())
        h.release(row);processed.append(dict(private_id=recipe.identifier,result=result))
    require(not h.live,'Unbind/rebind test leaked an allocation')
    return dict(passed=True,stock_sha256=sha(stock),code_bytes=len(linked[0]),code_sha256=sha(linked[0]),
        gates_sha256=sha(linked[2]),cancel_preserves_selection=True,occupied_stage_rejected=True,
        foreign_owner_preserved=True,local_irq_exclusion_checked=True,extra_reader_preserved=True,
        original_mode_and_variant_unchanged=True,zero_id_pending_capture_blocked=True,
        unbound_capture_has_no_private_payload=True,owned_bank_reused=True,
        later_sections_unmapped=True,
        captured_recipes_survive_unbind_rebind_and_stop=True,processing=processed,
        final_owned_allocations=0,native_instructions=s.steps-h.start_steps,
        camera_accessed=False,myset_hook_installed=False,
        limits=['Only the private binding is removed; original camera settings are deliberately untouched.',
                'A successful original Myset restore and its automatic event connection remain unqualified.',
                'Heap, cache, original producer excerpts and semaphore models are inherited from the documented linked harness; no successful JPEG or physical camera operation is claimed.',
                'Occupied-stage and foreign-selection cases are explicit adversarial laboratory mutations.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(managed.__file__),Path(bundle.__file__),
             ROOT/'e120_lab/asm/preset_runtime.s',ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    result=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=result['native_instructions'])))


if __name__=='__main__':main()
