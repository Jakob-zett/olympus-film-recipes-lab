"""Native prepared recipe changes: cancel, guarded commit and explicit late failure. MIT."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import ENGINE,CALLER
from e120_lab import complete_bundle as bundle,preset_runtime as managed
from e120_lab import recipe_bank_native as native,recipe_bank as bank,preset_publication as pub
from e120_lab import preset_transport as pt,preset_layout as layout,pipeline_probe as pipeline
from e120_lab import image_job_bridge as bridge,job_owned_preset as own
from e120_lab.initialization_probe import startup_data

INHIBIT=0x61874628


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    linked=bundle.build(image,directory/'linked');previous=native.build(image,directory/'fixtures')
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    baseline=pt.prepare(image,helpers,runtime,pt.WitnessPreset('transaction baseline'),0,0x200,0)
    tone=struct.unpack('<256H',baseline['tone'])
    edits=[[0]*33 for _ in range(3)];edits[0][1]=17;edits[1][1]=-17;edits[2][5]=17
    recipes=(bank.Recipe(1,'Transaction A',(-2,3),256,tuple(edits[0]),tone),
             bank.Recipe(2,'Transaction B',(1,-1),768,tuple(edits[1]),tuple(v+min(v,1023-v)//16 for v in tone)),
             bank.Recipe(3,'Transaction C',(0,0),0,tuple(edits[2]),tuple(i*1023//255 for i in range(256))))
    data=bank.encode(recipes,29)
    h=managed.Harness(image,previous,data,linked);s=h.s
    regions=[]
    for r in s.regions:
        if r.name.startswith('main') and 'x' in r.permissions:
            if r.address>=bundle.END:continue
            r=replace(r,data=r.data[:min(len(r.data),bundle.END-r.address)])
        regions.append(r)
    s.regions=regions
    require(h.start(baseline['base_request'])==0 and h.install(data)==0 and h.choose_owned(1)==0,
            'Transaction fixture could not activate A')
    template=s.read(pub.word(s,pub.OWNER+pt.SOURCE_CURRENT),layout.SIZE)
    blocked_captures=[]
    def busy_capture(expected_state,*,nested=False,row=None,wanted=0x9EC2):
        require(h.root()[0]==expected_state,'Busy probe has wrong runtime state')
        registers,caller,stack=dict(s.regs),s.read(CALLER,7),h.stack
        saved_frame=s.read(stack-0x800,0x800)
        before_live=dict(h.live)
        if nested:h.stack-=0x4000
        try:
            sample=h.allocate() if row is None else row
            before_count=h.heap.snapshot_allocations
            h.capture_selected(sample)
            association=h.association(sample['handle'])
            require(association[1]==0 and association[3]==wanted,
                    'Busy capture created a recipe, fell back, or replaced an earlier error')
            h.construct_job(sample)
            require(h.caller_prepare()==(wanted,0) and own.SNAPSHOT not in h.live and
                    h.heap.snapshot_allocations==before_count,
                    'Busy capture entered original Prepare or allocated a private snapshot')
            cleanup=h.cleanup_job();h.release(sample)
            require(h.live==before_live,'Busy capture leaked a job or recipe allocation')
            blocked_captures.append(dict(state=expected_state,status=hex(wanted),
                original_prepare_entered=False,separate_stack=nested,cleanup=cleanup))
        finally:
            if nested:
                require(s.read(stack-0x800,0x800)==saved_frame,'Nested capture changed pending parent frame')
                h.stack=stack;s.write(CALLER,caller);s.regs=registers

    # A selection already in progress must not silently capture its previous
    # recipe. Re-enter using a disjoint stack and actual native metadata/jobs.
    h.call(h.symbols['preset_runtime_choose_owned'],0xF0,64,{'d0':2},stops={h.symbols['bank_select']})
    busy_capture(4,nested=True)
    h.drive(None);require(s.regs['d0']==0 and h.choose_owned(1)==0,'Selection did not resume after rejected capture')
    active=h.selection();old_payload=s.read(active[1],layout.SIZE)
    first=h.allocate();h.capture_selected(first)
    failed_row=h.allocate();h.fail_payload=True
    try:h.capture_selected(failed_row)
    finally:h.fail_payload=False
    require(h.association(failed_row['handle'])[1]==0 and h.association(failed_row['handle'])[3]==0x9EC3,
            'Original allocation-failure capture was not latched')
    require(h.runtime('prepare_owned',{'d0':2})==0 and h.root()[0]==7 and h.root()[6]==2,
            'Prepared change did not reserve pending ID 2')
    staged=pub.word(s,native.DESTINATION+pub.STAGE)
    require(staged!=active[1] and s.read(staged,layout.SIZE)==native.expected_payload(template,recipes[1],staged)
            and h.selection()==active and s.read(active[1],layout.SIZE)==old_payload,
            'Preparation changed active recipe or produced wrong pending bytes')
    pending=s.read(staged,layout.SIZE)
    captured=h.association(first['handle'])[1];saved_capture=s.read(captured,layout.SIZE)
    h.capture_selected(first)
    require(h.association(first['handle'])[1]==captured and s.read(captured,layout.SIZE)==saved_capture,
            'Busy gate invalidated an already captured recipe')
    busy_capture(7)
    busy_capture(7,row=failed_row,wanted=0x9EC3)
    for operation,args in (('choose_owned',{'d0':3}),('prepare_owned',{'d0':3}),('stop',{})):
        require(h.runtime(operation,args)==0x9EC2 and h.root()[0]==7 and h.selection()==active and
                s.read(staged,layout.SIZE)==pending,'Pending stage was replaced or stopped')
    # Real original rejection path, not a fabricated original-call result.
    s.write(INHIBIT,b'\x01')
    h.call(0x60299225,0xC0,16,{'d0':53})
    require(s.regs['d0']==1 and h.selection()==active,'Original inhibited Myset changed selection')
    require(h.runtime('finish',{'d0':0})==0 and h.root()[0]==2 and h.root()[5:7]==(1,0) and
            pub.word(s,native.DESTINATION+pub.STAGE)==0 and h.selection()==active and
            s.read(active[1],layout.SIZE)==old_payload,'Cancel after rejected Myset lost A')
    s.write(INHIBIT,b'\0')
    print('Prepared B remains private; rejected original Myset cancels without replacing A.',flush=True)
    require(h.runtime('prepare_owned',{'d0':2})==0,'Cannot prepare B again')
    staged=pub.word(s,native.DESTINATION+pub.STAGE)
    h.call(0x604831A1,0,4,{'d0':native.DESTINATION})
    require(h.runtime('finish',{'d0':1})==0x9EC2 and h.root()[0]==7 and
            pub.word(s,native.DESTINATION+pub.STAGE)==staged and h.selection()==active,
            'Commit invalidated an outstanding reader')
    h.call(0x604831AB,0,4,{'d0':native.DESTINATION})
    s.write(INHIBIT,b'\x01')
    require(h.runtime('finish',{'d0':1})==0x9EC2 and h.root()[0]==7 and h.selection()==active,
            'Write-inhibited commit changed active selection')
    s.write(INHIBIT,b'\0')
    require(h.runtime('finish',{'d0':1})==0 and h.root()[0]==2 and h.root()[5:7]==(2,0) and
            h.selection()[1]==staged and s.read(staged,layout.SIZE)==native.expected_payload(template,recipes[1],staged),
            'Successful commit did not publish B')
    second=h.allocate();h.capture_selected(second)
    require(h.runtime('finish',{'d0':1})==0x9EC2,'Repeated finish was accepted')
    print('Reader/write guards preserve A; later commit activates B.',flush=True)
    # Force a real late mode-setting failure after publication: C needs the
    # ordinary base, while the inhibited original setter leaves ART active.
    require(h.runtime('prepare_owned',{'d0':3})==0,'Cannot prepare C')
    h.call(h.symbols['preset_runtime_finish'],0xF0,64,{'d0':1},
           stops={h.symbols['bank_commit_select']})
    require(h.root()[0]==8 and pub.word(s,native.DESTINATION+pub.STAGE)==0 and
            h.selection()==(0,0,0),'Late-failure checkpoint is not after publication')
    busy_capture(8,nested=True)
    s.write(INHIBIT,b'\x01')
    h.drive(None)
    require(s.regs['d0']==0x9EC5 and h.root()[0]==9 and h.root()[5:7]==(0,3) and
            h.selection()==(0,0,0),'Late failure was misreported as an intact/active old recipe')
    busy_capture(9)
    require(h.choose_owned(1)==0x9EC2 and h.runtime('finish',{'d0':0})==0x9EC2,
            'Failed publication allowed ordinary selection/cancel')
    h.call(h.symbols['preset_runtime_stop'],0xF0,64,{},stops={0x60483148})
    busy_capture(3,nested=True)
    h.drive(None)
    require(s.regs['d0']==0 and all(p not in h.live for p in (*managed.OWNERS,managed.BANK_STORAGE)) and
            h.root()==(0,)*8,'Explicit failed-state teardown leaked or left pending state')
    s.write(INHIBIT,b'\0')
    processed=[]
    for recipe,row in zip(recipes[:2],(first,second)):
        h.construct_job(row);require(h.caller_prepare()==(0,1),'Captured recipe did not survive transaction teardown')
        witness=pt.WitnessPreset(recipe.name,tuple((i//3,('h','s','l')[i%3],d) for i,d in enumerate(recipe.hsl) if d),recipe.wb,recipe.tone)
        result=bridge.check_processing(h,dict(baseline,tone=struct.pack('<256H',*recipe.tone)),witness,recipe.grain)
        h.release(row);processed.append(dict(private_id=recipe.identifier,result=result))
    require(not h.live,'Transaction test leaked an allocation')
    stock_row=h.allocate();h.capture_selected(stock_row)
    require(h.association(stock_row['handle'])[1]==0 and h.association(stock_row['handle'])[3]==0,
            'Idle runtime blocked ordinary unselected capture')
    h.release(stock_row)
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(linked[0]),gates_sha256=sha(linked[2]),
        pending_does_not_change_active=True,original_inhibited_myset_executed=True,
        cancel_preserves_previous_recipe=True,reader_and_write_inhibit_block_commit=True,
        retry_then_commit=True,late_failure_status='0x9ec5',late_failure_requires_teardown=True,
        original_late_setter_failure_executed=True,captures_survive_transaction_and_teardown=True,
        blocked_new_captures=blocked_captures,existing_capture_preserved_while_pending=True,
        idle_stock_capture_unchanged=True,processing=processed,final_owned_allocations=0,native_instructions=s.steps-h.start_steps,
        camera_accessed=False,myset_hook_installed=False,
        limits=['Prepare/finish are explicit native APIs; successful original Myset recall is not claimed or replaced by a fake success.',
                'Only the actual inhibited original Myset return is executed between prepare/cancel. Successful commit is requested by the laboratory caller.',
                'The late failure uses a deliberate same-core write-inhibit change at the exact post-publication boundary; actual failed setters execute.',
                'Busy capture uses the real producer gate but bounded producer excerpts; full shutter/UI behavior, automatic Myset event hookup, RTOS/inter-CPU races, durable state and successful JPEGs remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(managed.__file__),Path(native.__file__),Path(bundle.__file__),
             ROOT/'e120_lab/asm/recipe_bank.s',ROOT/'e120_lab/asm/preset_runtime.s',
             bundle.GATE_ASM,ROOT/'e120_lab/preset_selection.py',ROOT/'e120_lab/art_variant.py',
             ROOT/'e120_lab/image_job_bridge.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    result=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=result['native_instructions'])))


if __name__=='__main__':main()
