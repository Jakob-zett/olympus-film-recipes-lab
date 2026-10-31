"""Native owned preset snapshots on exact-size E120 jobs.

SPDX-License-Identifier: MIT
This supplies capture/drop primitives and native packer/destructor adapters.
The correct whole-capture invocation point and ART setup are not claimed solved.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region
from e120_lab import job_lifecycle as life,preset_bind as wb,preset_publication as pub,preset_transport as pt,pipeline_probe as p
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab import preset_layout as layout

HOOK=0x1BD00000
ASM=ROOT/'e120_lab/asm/job_owned_preset.s'
SNAPSHOT=0x1E000000
SNAPSHOT_BYTES=4184
TAIL_MAGIC=0x534A3145
CODE_SHA='af8ca4db8f98b147dc098ca41f0f207ebcf6be917deb7c54716013d87e9b4d91'
GENERATIONS=0xA1C21644
GENERATION_SEED=(0x100,0x200,0x300) # Native HSL / RGB / tone counters.


def build(image,directory):
    require(not directory.exists(),'Choose a new build path');directory.mkdir(parents=True)
    allocation=life.build(image,directory/'allocation')
    target=directory/'snapshot';target.mkdir()
    defs={'native_acquire':0x604831A1,'native_release':0x604831AB,'native_malloc':life.MALLOC,
          'native_free':life.FREE,'native_packer_resume':0x60486F69,
          'native_rgb_generation':0x6047B80C,'native_tone_generation':0x6047B83A,
          'native_hsl_generation':0x6047B7DE,
          'native_main_start':BASE,'native_last_curve':BASE+len(image)-512}
    for command in ([str(wb.AS),'-o','owned.o',str(ASM)],
        [str(wb.LD),f'-Ttext={HOOK:#x}','--entry=snapshot_take',
         *[f'--defsym={k}={v:#x}' for k,v in defs.items()],'-o','owned.elf','owned.o'],
        [str(wb.OBJCOPY),'-O','binary','--only-section=.text','owned.elf','owned.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    out=subprocess.check_output([str(wb.NM),'-n','owned.elf'],cwd=target,text=True)
    symbols={r.split()[2]:int(r.split()[0],16) for r in out.splitlines() if len(r.split())==3}
    code=(target/'owned.bin').read_bytes()
    require(symbols['owned_code_end']-HOOK==len(code),'Snapshot code extent differs')
    require(sha(code)==CODE_SHA,'Unreviewed snapshot code bytes')
    return allocation,code,symbols


def candidate(image,symbols):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    require(image[p.PACKER-BASE:p.PACKER-BASE+6]==bytes.fromhex('96f1d3949f24'),'Packer prefix differs')
    require(image[0x604860CB-BASE:0x604860D2-BASE]==bytes.fromhex('dd53d3b9ff0004'),'Job free call differs')
    out=bytearray(life.candidate(image))
    out[p.PACKER-BASE:p.PACKER-BASE+6]=b'\xdc'+struct.pack('<i',symbols['packer_hook']-p.PACKER)+b'\xcb'
    struct.pack_into('<i',out,0x604860CC-BASE,symbols['job_free_hook']-0x604860CB)
    return bytes(out)


class SnapshotHeap(life.Heap):
    def __init__(self,previous,symbols):
        self.__dict__.update(previous.__dict__)
        self.symbols=symbols;self.fail_snapshot=False
        self.snapshot_allocations=0

    def handle(self,state):
        if state.regs['pc']!=life.MALLOC:return super().handle(state)
        size=state.regs['d0'];ret=state.regs['mdr']
        if (size,ret)==(14672,0x60482F1E):pointer=pub.OWNER;failed=False
        else:
            require((size,ret)==(SNAPSHOT_BYTES,self.symbols['snapshot_malloc_return']),
                    'Unreviewed owned snapshot allocation')
            pointer=SNAPSHOT;failed=self.fail_snapshot;self.snapshot_allocations+=1
        require(pointer not in self.live,'Snapshot allocation would overwrite live data')
        self.attempts.append(dict(bytes=size,return_pc=hex(ret),failed=failed))
        if not failed:
            state.ram(f'owned_heap_{pointer:x}',pointer,b'\xa5'*size,aliases=False);self.live[pointer]=size
        self.events.append(dict(operation='malloc',requested=size,mapped=0 if failed else size,pointer=hex(0 if failed else pointer)))
        state.skip_service('Explicit owned-buffer malloc fixture',0);state.regs['a0']=0 if failed else pointer


class Harness:
    def __init__(self,image,helpers,runtime,allocation,code,symbols,*,key=3):
        self.image=image;self.symbols=symbols
        self.s,heap,r=life.construct(image,helpers,runtime,allocation,extended=True,key=key)
        life.completed(self.s,r)
        self.heap=SnapshotHeap(heap,symbols)
        self.s.write(BASE,candidate(image,symbols))
        self.s.regions.append(Region('owned_snapshot_code',HOOK,code,'rx'))
        self.s.ram('native_generation_counter_fixture',GENERATIONS,struct.pack('<3I',*GENERATION_SEED))
        self.s.ram('source_owner_header',pub.INPUT,struct.pack('<3I',0,0,0x100),aliases=False)
        self.invoke(pub.CREATE,0xB0,16,{'a0':pub.INPUT})
        require(self.s.regs['d0']==pub.OWNER,'Native source owner constructor failed')
        self.s.write(life.JOB+pt.JOB_SOURCE,struct.pack('<I',pub.OWNER))
        self.s.write(life.JOB+36,p.job_fixture(3,0,0x200)[36:100])
        self.s.write(life.JOB+36+4942,struct.pack('<4H',*pt.BASE_GAINS))
        self.s.write(life.JOB+36+4950,struct.pack('<4H',*pt.THUMB_GAINS))
        self.s.write(life.JOB+5704,struct.pack('<2b',6,-6))
        self.s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))

    def invoke(self,entry,mask,frame,registers):
        r=life.invoke(self.s,self.heap,entry,mask,frame,registers);life.completed(self.s,r)
        return self.s.regs['d0']

    def excerpt(self,start,stop,registers):
        self.s.regs=dict(SAVED,pc=start,sp=SP,psw=0x800,**registers)
        result=self.s.run({stop},limit=50000)
        require(result['status']=='breakpoint' and self.s.regs['pc']==stop and self.s.regs['sp']==SP,
                f'Native excerpt failed: {result.get("fault")}')

    def stage(self,binding,preset,*,grain=0):
        self.invoke(pub.SELECT,0xF0,24,{'a0':pub.OWNER,'a1':pub.OWNER+pub.STAGE})
        require(self.s.regs['d0']==1,'No native stage slot')
        slot=pub.word(self.s,pub.OWNER+pub.STAGE)
        require(slot!=pub.word(self.s,pub.OWNER+pt.SOURCE_CURRENT),'Selected live source slot')
        extra,_=layout.native_extra(self.image,binding['base_request'])
        data=layout.compile_payload(slot,binding['extras'][0].data,extra,binding['extras'][1].data,
                                    binding['tone'],preset.wb,grain)
        self.s.write(slot,data)
        return slot

    def publish(self):
        self.invoke(pub.PUBLISH,0xB0,20,{'a0':pub.OWNER,'a1':pub.OWNER+pub.STAGE,'d0':1})

    def take(self):
        status=self.invoke(self.symbols['snapshot_take'],0xF0,64,{'a0':life.JOB})
        return status,self.s.regs['a0']

    def take_with_pending_publish(self):
        s=self.s;loop=self.symbols['snapshot_copy_loop']
        self.heap.stops.add(loop)
        r=life.invoke(s,self.heap,self.symbols['snapshot_take'],0xF0,64,{'a0':life.JOB})
        require(r['status']=='breakpoint' and s.regs['pc']==loop and pub.users(s)==1,'Copy did not retain source')
        r=s.run(set(),limit=7*40)
        require(r['status']=='instruction_limit' and s.regs['pc']==loop and s.regs['d2']==1046-40,
                'Unexpected word-copy split point')
        require(s.regs['psw']&0x800,'Long copy left interrupts masked')
        regs=dict(s.regs);caller=s.read(CALLER,7);source=s.read(pub.OWNER,14672)
        s.write(CALLER,b'\xdd'+struct.pack('<i',pub.PUBLISH-CALLER)+bytes((0xB0,20)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP-0x4000,psw=0x800,
                    a0=pub.OWNER,a1=pub.OWNER+pub.STAGE,d0=1)
        r=s.run({pub.WAIT,CALLER+7},limit=50000)
        require(r['status']=='breakpoint' and s.regs['pc']==pub.WAIT and s.regs['d0']==1 and
                s.read(pub.OWNER,14672)==source,'Publication changed the half-copied source')
        s.write(CALLER,caller);s.regs=regs;self.heap.stops.remove(loop)
        r=self.heap.run(s);life.completed(s,r)
        require(s.regs['d0']==0 and s.regs['a0']==SNAPSHOT and pub.users(s)==0,'Interrupted copy did not finish/unpin')
        return dict(copied_bytes_before_interleave=160,native_publication_waited=True,
                    source_unchanged_while_leased=True,source_released_after_copy=True,
                    actual_rtos_scheduling=False)

    def drop(self):return self.invoke(self.symbols['snapshot_drop'],0xF0,32,{'a0':life.JOB})

    def apply(self):return self.invoke(self.symbols['snapshot_apply_wb'],0x20,8,{'a0':life.JOB})

    def prepare(self):
        return self.invoke(life.PREPARE,0xF0,100,{'d0':life.JOB})

    def pack(self):
        request=life.JOB+12212
        self.invoke(p.PACKER,0xF0,28,{'a0':life.JOB,'a1':request,'d0':0})
        self.excerpt(0x6048EB0B,0x6048EB1C,{'d3':life.JOB,'a3':request})
        self.invoke(0x60486E0B,0xA0,8,{'a0':life.JOB})
        record=self.s.regs['a0'];require(record==life.JOB+14044,'Unexpected operation record')
        self.excerpt(0x60486E63,0x60486E7D,{'a0':record,'a3':request,'d3':record})
        return self.s.read(request,p.REQUEST_SIZE)

    def configuration(self):
        config,ctx=0x1D030000,0x1D040000;request=life.JOB+12212
        c=bytearray(192);struct.pack_into('<3I',c,4,request,config,config+0x20C)
        struct.pack_into('<I',c,20,request+20);struct.pack_into('<I',c,48,3)
        struct.pack_into('<I',c,56,0xFFFFFFFF)
        self.s.ram('owned_configuration',config,bytes(8192),aliases=False)
        self.s.ram('owned_context',ctx,c,aliases=False)
        source=self.s.read(SNAPSHOT,SNAPSHOT_BYTES)
        self.invoke(p.CONFIGURE,0x20,8,{'a0':ctx})
        require(self.s.read(SNAPSHOT,SNAPSHOT_BYTES)==source,'Native configuration mutated owned recipe')
        return self.s.read(config,8192)

    def destroy(self):
        status=self.invoke(life.DESTROY,0xA0,12,{'d0':life.JOB})
        require(status==0 and life.JOB not in self.heap.live and life.COMPANION not in self.heap.live,
                'Original destructor failed')


def expected_copy(source,sequence=1,destination=SNAPSHOT):
    require(len(source)==SNAPSHOT_BYTES,'Wrong snapshot size')
    expected=bytearray(source)
    struct.pack_into('<I',expected,8,destination+3360)
    struct.pack_into('<I',expected,16,destination+256)
    for at,seed in ((4,GENERATION_SEED[1]),(12,GENERATION_SEED[2]),(20,GENERATION_SEED[0])):
        struct.pack_into('<I',expected,at,seed+sequence)
    return bytes(expected)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    allocation,code,symbols=build(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    presets=(pt.WitnessPreset('snapshot-A',((0,'s',17),(1,'l',-17)),(-2,3)),
             pt.WitnessPreset('snapshot-B',((0,'s',-17),(1,'l',17)),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    b_curve=tuple(v+min(v,1023-v)//16 for v in struct.unpack('<256H',bindings[1]['tone']))
    pt.WitnessPreset('different-tone',tone=b_curve).validate()
    bindings[1]['tone']=struct.pack('<256H',*b_curve)
    h=Harness(image,helpers,runtime,allocation,code,symbols)
    slot_a=h.stage(bindings[0],presets[0]);h.publish();source_a=h.s.read(slot_a,SNAPSHOT_BYTES)
    slot_b=h.stage(bindings[1],presets[1])
    interleave=h.take_with_pending_publish()
    require(h.s.read(SNAPSHOT,SNAPSHOT_BYTES)==expected_copy(source_a),'Snapshot differs beyond pointers and native generations')
    require(pub.users(h.s)==0 and h.s.read(slot_a,SNAPSHOT_BYTES)==source_a,'Source lease leaked or source was modified')
    require(h.apply()==0 and h.prepare()==0,'Snapshot WB/whole Prepare failed')
    require(struct.unpack('<4H',h.s.read(life.JOB+12190,8))==pt.expected_wb(pt.BASE_GAINS,*presets[0].wb),'Wrong snapshot WB gains')
    before=h.s.read(SNAPSHOT,SNAPSHOT_BYTES)
    h.publish()
    reused=h.stage(bindings[1],presets[1]);h.publish()
    require(reused==slot_a and h.s.read(slot_a,SNAPSHOT_BYTES)!=source_a,'Did not reuse old source working slot')
    require(h.s.read(SNAPSHOT,SNAPSHOT_BYTES)==before,'Global changes modified image-owned recipe')
    allocations_before=h.heap.snapshot_allocations
    tags_before=h.s.read(GENERATIONS,12)
    require(h.take()==(0,SNAPSHOT) and h.heap.snapshot_allocations==allocations_before,'Repeated take resampled or allocated twice')
    require(h.s.read(GENERATIONS,12)==tags_before,'Repeated take generated new identities')
    # Original per-stage acquire AND its binding store deliberately see B.
    h.excerpt(0x6049A20A,0x6049A21F,{'a3':life.JOB})
    require(pub.word(h.s,life.JOB+pt.JOB_DESCRIPTOR)==reused,'Legacy acquire did not see updated Current')
    packet=h.pack()
    require(struct.unpack_from('<I',packet,960)[0]==SNAPSHOT and packet[988:1004]==h.s.read(life.JOB+12190,16),
            'Original packer did not consume owned A after a global B acquire')
    configuration=h.configuration()
    pt.check_color(configuration,bindings[0]['raw'],presets[0].edits)
    require(struct.unpack_from('<I',configuration,0x20C+4656)[0]==SNAPSHOT+3360,
            'Native configuration selected a global rather than owned tone curve')
    require(h.s.read(SNAPSHOT+3360,512)==bindings[0]['tone'] and
            h.s.read(reused+3360,512)==bindings[1]['tone'] and bindings[0]['tone']!=bindings[1]['tone'],
            'Tone comparison did not distinguish the two presets')
    h.excerpt(0x6049A24B,0x6049A258,{'a2':life.JOB+pt.JOB_SOURCE,'a3':life.JOB})
    require(pub.users(h.s)==0 and h.s.read(SNAPSHOT,SNAPSHOT_BYTES)==before,'Legacy release damaged owned snapshot')
    # Explicit snapshot drop defines a processing-cycle boundary here. It is
    # not yet automatically tied to every native image completion/abort path.
    require(h.drop()==0 and SNAPSHOT not in h.heap.live,'Owned snapshot did not free')
    require(h.s.read(life.JOB+life.JOB_BYTES,32)==bytes(32) and h.s.read(life.JOB+5704,2)==struct.pack('<2b',6,-6),
            'Drop failed to clear tail or restore WB source')
    freed=len(h.heap.freed);require(h.drop()==0 and len(h.heap.freed)==freed,'Repeated drop double-freed')
    require(h.take()==(0,SNAPSHOT),'Next processing cycle did not acquire a fresh recipe')
    require(h.s.read(SNAPSHOT,SNAPSHOT_BYTES)==expected_copy(h.s.read(reused,SNAPSHOT_BYTES),sequence=2),
            'Reused allocator address retained stale A data')
    require(h.apply()==0 and h.prepare()==0,'B preparation failed')
    require(struct.unpack('<4H',h.s.read(life.JOB+12190,8))==pt.expected_wb(pt.BASE_GAINS,*presets[1].wb),'B gains stale')
    h.destroy()
    require(SNAPSHOT not in h.heap.live and pub.users(h.s)==0,'Destructor adapter leaked snapshot/source reference')
    lifecycle=dict(old_working_slot_reused=True,image_copy_unchanged=True,legacy_stage_saw_new_global=True,
        native_packer_kept_old_recipe=True,native_color_and_tone_use_old_snapshot=True,
        repeat_take_idempotent=True,repeat_drop_idempotent=True,
        next_cycle_reuses_address_with_new_data=True,destructor_freed_snapshot=True,
        heap_events=h.heap.events)
    print(json.dumps(dict(owned_snapshot_lifecycle_passed=True)),flush=True)
    # Allocation failure must unwind the source lease and not publish a tail.
    fail=Harness(image,helpers,runtime,allocation,code,symbols)
    fail.stage(bindings[0],presets[0]);fail.publish();fail.heap.fail_snapshot=True
    original=fail.s.read(life.JOB,life.JOB_BYTES+life.TAIL_BYTES)
    status,ptr=fail.take()
    require((status,ptr)==(0x9EC3,0) and pub.users(fail.s)==0 and SNAPSHOT not in fail.heap.live and
            fail.s.read(life.JOB,life.JOB_BYTES+life.TAIL_BYTES)==original,'Failed capture changed job or retained source')
    fail.destroy()
    negative=[]
    for name,mutate in (
        ('bad_wb',lambda s,slot:s.write(slot+136,b'\x08')),
        ('bad_tone_pointer',lambda s,slot:s.write(slot+8,bytes(4))),
        ('bad_table_pointer',lambda s,slot:s.write(slot+16,bytes(4))),
        ('bad_rgb_pointer',lambda s,slot:s.write(slot,bytes(4))),
        ('unaligned_rgb_pointer',lambda s,slot:s.write(slot,struct.pack('<I',BASE+1))),
        ('bad_version',lambda s,slot:s.write(slot+132,b'\x03\x00')),
        ('old_v1_layout',lambda s,slot:(s.write(slot+128,bytes(4)),s.write(slot+32,b'E1PR'))),
        ('bad_grain_magic',lambda s,slot:s.write(slot+140,bytes(4))),
        ('bad_grain_version',lambda s,slot:s.write(slot+144,b'\x01\x00')),
        ('bad_grain_gain',lambda s,slot:s.write(slot+148,struct.pack('<H',1025))),
        ('reference_counter_full',lambda s,slot:s.write(pub.OWNER+pt.SOURCE_USERS,b'\xff\xff'))):
        case=Harness(image,helpers,runtime,allocation,code,symbols)
        slot=case.stage(bindings[0],presets[0]);case.publish();mutate(case.s,slot)
        count=pub.users(case.s);before=case.s.read(life.JOB,life.JOB_BYTES+32)
        status,ptr=case.take()
        require((status,ptr)==(0x9EC2,0) and pub.users(case.s)==count and case.heap.snapshot_allocations==0 and
                case.s.read(life.JOB,life.JOB_BYTES+32)==before,'Invalid snapshot source was partially applied')
        negative.append(dict(case=name,source_reference_unchanged=True,no_snapshot_allocated=True))
        case.destroy()
    legacy=[]
    for name in ('no_source_owner','unmarked_source'):
        case=Harness(image,helpers,runtime,allocation,code,symbols)
        slot=case.stage(bindings[0],presets[0]);case.publish()
        if name=='no_source_owner':case.s.write(life.JOB+pt.JOB_SOURCE,bytes(4))
        else:case.s.write(slot+128,bytes(4))
        before=case.s.read(life.JOB,life.JOB_BYTES+32)
        require(case.take()==(0,0) and case.s.read(life.JOB,life.JOB_BYTES+32)==before and
                case.heap.snapshot_allocations==0 and pub.users(case.s)==0,'Legacy source was captured or changed')
        packet=life.JOB+12212
        case.invoke(p.PACKER,0xF0,28,{'a0':life.JOB,'a1':packet,'d0':0})
        patched_packet=case.s.read(packet,p.REQUEST_SIZE)
        case.s.write(p.PACKER,image[p.PACKER-BASE:p.PACKER-BASE+6])
        case.invoke(p.PACKER,0xF0,28,{'a0':life.JOB,'a1':packet,'d0':0})
        require(case.s.read(packet,p.REQUEST_SIZE)==patched_packet,'Legacy packer output changed')
        case.destroy()
        legacy.append(dict(case=name,no_capture=True,packet_byte_identical=True))
    # Cross-check field roles with the original producer's complete tag tail.
    stamps=Harness(image,helpers,runtime,allocation,code,symbols)
    reference,descriptor=0x1D050000,0x1D060000
    stamps.s.ram('native_descriptor_reference',reference,struct.pack('<I',descriptor),aliases=False)
    stamps.s.ram('native_descriptor_fixture',descriptor,bytes(29),aliases=False)
    stamps.s.write(SP+12,struct.pack('<I',reference))
    stamps.excerpt(0x60480020,0x6048003C,{})
    actual=stamps.s.read(descriptor,29)
    expected=bytearray(29)
    for at,value in ((4,0x201),(12,0x301),(20,0x101)):struct.pack_into('<I',expected,at,value)
    require(actual==expected,'Native descriptor generation field mapping differs')
    wrap=Harness(image,helpers,runtime,allocation,code,symbols)
    wrap.stage(bindings[0],presets[0]);wrap.publish();wrap.s.write(GENERATIONS,b'\xff'*12)
    require(wrap.take()==(0,SNAPSHOT) and wrap.s.read(GENERATIONS,12)==struct.pack('<3I',1,1,1),
            'Native generation rollover did not skip zero')
    require(all(pub.word(wrap.s,SNAPSHOT+at)==1 for at in (4,12,20)),'Wrapped tags not copied to descriptor')
    require(wrap.s.read(0x8FF001B0,4)==bytes(4) and wrap.s.read(0x8FE00006,1)==bytes(1),
            'Native generation resource locks remained held')
    wrap.destroy()
    irq=Harness(image,helpers,runtime,allocation,code,symbols)
    irq.stage(bindings[0],presets[0]);irq.publish()
    irq.s.write(CALLER,b'\xdd'+struct.pack('<i',symbols['snapshot_take']-CALLER)+bytes((0xF0,64)))
    irq.s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,a0=life.JOB)
    irq_result=irq.heap.run(irq.s);life.completed(irq.s,irq_result)
    require(irq.s.regs['d0']==0x9EC2 and not irq.s.regs['psw']&0x800 and
            irq.heap.snapshot_allocations==0 and pub.users(irq.s)==0,'Disabled-interrupt capture was not refused')
    irq.destroy()
    paths=(Path(__file__),ASM,ROOT/'e120_lab/job_lifecycle.py',ROOT/'e120_lab/asm/job_snapshot_allocation.s',
           ROOT/'e120_lab/preset_bind.py',ROOT/'e120_lab/preset_publication.py',ROOT/'e120_lab/preset_transport.py',
           ROOT/'e120_lab/preset_layout.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/pipeline_probe.py',
           ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/wb_shift.py',ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),snapshot_code_bytes=len(code),snapshot_code_sha256=sha(code),
        lifecycle=lifecycle,copy_interleave=interleave,allocation_failure_unwinds_source=True,negative_controls=negative,
        legacy_controls=legacy,
        native_generation_fields={'rgb':4,'tone':12,'hsl':20},native_generation_reference_tail=['0x60480020','0x6048003c'],
        generation_rollover_skips_zero=True,interrupt_disabled_capture_rejected=True,
        source_header_fixture=True,owning_snapshot_bytes=SNAPSHOT_BYTES,private_layout_version=layout.VERSION,
        camera_accessed=False,firmware_exported=False,full_capture_qualified=False,
        limits=['Capture/apply/drop are native library operations invoked at explicit test boundaries; automatic complete capture-cycle integration is still open.',
            'Malloc/free use bounded host heap results. No physical heap, code placement, cross-CPU or cache-coherency qualification.',
            'The source owner is created/published natively, but compiled preset data and job source parameters are supplied fixtures; no camera menu or persistence.',
            'Normal per-stage overwrite is countered by a real packer hook; ART configuration lookup still needs the owned-snapshot resolver.',
            'Native nonzero generation IDs are assigned to each new copy. The separate preset_cache probe qualifies ordinary-kind-0 cache switching; full capture/ART remains open.',
            'Destructor frees the private copy. Success/partial completion/abort and repeated native Prepare calls need an audited automatic boundary before camera testing.',
            'No image rendering, ISP completion, physical JPEG or firmware update.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in paths})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    r=run(args.stock.read_bytes(),args.build_dir.resolve());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(passed=True,snapshot_bytes=SNAPSHOT_BYTES,code_bytes=r['snapshot_code_bytes'])))


if __name__=='__main__':main()
