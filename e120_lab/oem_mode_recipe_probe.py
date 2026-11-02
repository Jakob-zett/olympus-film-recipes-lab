"""Original Picture Mode banks -> captured metadata -> fixed recipe consumers. MIT.

Provisional reuse of ordinary raw modes 2 and 4, never a camera update. Public
mode edit, bank helpers and capture excerpts have distinct execution boundaries.
"""
import argparse,copy,json,struct
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,CALLER,SAVED,Region,ENGINE
from e120_lab import capture_handles as handles,native_marker_capture as cap
from e120_lab import native_marker_consumers as consumers,native_marker_route as route
from e120_lab import oem_mode_recipe as oem,job_lifecycle as life,job_owned_preset as own
from e120_lab import job_owned_grain as grain,preset_cache as cache,pipeline_probe as pipeline
from e120_lab import preset_layout as layout,preset_transport as pt,settings_banks as banks
from e120_lab.current_settings import invoke,GET,SET
from e120_lab.edit_refresh import scalar
from e120_lab.mode_capture import select,PRODUCER,PRODUCER_END
from e120_lab.record_domains import attach
from e120_lab.settings_native_layout import initialize as relocate
from e120_lab.staged_settings import STAGED,EXTENT,SHADOW,native_copy,WRITE_INHIBIT
from e120_lab.initialization_probe import startup_data
from e120_lab.grain_cache import CACHE,native_key
from e120_lab.rec_mem_lock import ENTER,LEAVE
import penf_emulator

MAP=0x1B701000
PRESETS=(pt.WitnessPreset('A',((2,'s',17),(4,'l',-17)),(-2,3)),
         pt.WitnessPreset('B',((2,'s',-17),(4,'l',17)),(1,-1)))


class Harness(handles.Harness):
    def __init__(self,image,out):
        super().__init__(image);self.s=self.state;self.image=image;s=self.s
        self.domains=[attach(s,image,n) for n in ('store9','parameters_primary','store0e')]
        self.records,self.native_layout=relocate(s,image,self.records)
        s.ram('myset_stage_shadow',STAGED,bytes([0xA5])*2*EXTENT)
        s.ram('myset_change_ids',0x61864270,bytes([0xA5])*2620)
        code,symbols=oem.build(image,out/'oem');cc,self.gs=consumers.build(image,out/'consumers')
        self.oem_symbols=symbols
        allocation=life.build(image,out/'allocation')
        candidate=oem.candidate(image,consumers.candidate(image,life.candidate(image),self.gs),symbols)
        s.write(BASE,candidate)
        for name,address,data in (('oem_mode_bridge',oem.CODE,code),('fixed_consumers',consumers.CODE,cc),
                                  ('job_alloc',life.HOOK,allocation)):
            s.regions.append(Region(name,address,data,'rx'))
        self.code_bytes=(len(code),len(cc),len(allocation));self.candidate_sha=sha(candidate)
        for at,n in ((cap.commit.TAIL,6),(handles.MATERIALIZE,7),(0x6022E754,5),(PRODUCER,7)):
            require(s.read(at,n)==image[at-BASE:at-BASE+n],'Unexpected marker commit/capture lifecycle patch')
        for at in (cap.ROWS,cap.commit.PUBLISHED):
            require(not any(r.address<=at<r.address+len(r.data) for r in s.regions),'Private sidecar/publication mapped')
        for name,at,data in (('oem_map_result',MAP,bytes(64)),('oem_outer',cap.OUTER,bytes(288)),
                             ('oem_header',life.HEADER,life.input_header(3)),('oem_status',life.ERROR,bytes(2)),
                             ('resource_lock',0x8FF001B0,bytes([0xA5])*4),('resource_gate',0x8FE00006,bytes(1))):
            s.ram(name,at,data,aliases=False)
        invoke(s,0x604BC28A,0x80,4)
        s.regions.extend((Region('texture_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
            Region('texture_unreadable',CACHE+8,bytes([0xA5])*88,'w',True),
            Region('texture_ref',CACHE+96,struct.pack('<HBB',1,2,0xA5),'rw',True)))
        self.heap=life.Heap(life.JOB_BYTES+32,0xA5)
        helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
        self.bindings=[]
        for i,preset in enumerate(PRESETS):
            binding=pt.prepare(image,helpers,runtime,preset,0,0x200,i);self.bindings.append(binding)
            tone=tuple(v+min(v,1023-v)//(32 if i==0 else 16) for v in struct.unpack('<256H',binding['tone']))
            extra,_=layout.native_extra(image,binding['base_request'])
            at=(consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[i]
            payload=consumers.immutable_descriptor(at,binding['extras'][0].data,extra,binding['extras'][1].data,
                struct.pack('<256H',*tone),preset.wb,(256,768)[i])
            s.regions.append(Region(f'fixed_recipe_{i}',at,payload,'rw',True))
        s.ram('native_generation_fixture',own.GENERATIONS,struct.pack('<3I',*own.GENERATION_SEED))
        self.invoke(self.gs['marker_generations_init'],0x20,8,{})
        s.regions=[replace(r,permissions='r',capture=False) if r.name.startswith('fixed_recipe_') else r for r in s.regions]
        self.processing=cache.CacheRun(self)

    def invoke(self,entry,mask,frame,registers):
        r=life.invoke(self.s,self.heap,entry,mask,frame,registers);life.completed(self.s,r)
        return self.s.regs['d0']

    excerpt=own.Harness.excerpt
    request=grain.Harness.request
    configure=grain.Harness.configure

    def prepare(self):return self.invoke(life.PREPARE,0xF0,100,{'d0':life.JOB})

    def resolver(self,key,style):
        invoke(self.s,0x60299123,0xE0,16,{'d0':key,'d1':style,'a0':MAP})
        return self.s.read(MAP,1)[0]

    def settings_call(self,entry,mask,frame,args):
        s=self.s;s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**args);start=s.steps
        for _ in range(256):
            left=32000000-(s.steps-start)
            require(left>0,f'Original settings instruction bound at {s.regs["pc"]:#x}')
            r=s.run({CALLER+7,ENTER,LEAVE,0x600760CA}|self.memory.hooks,limit=min(left,1000000))
            if r['status']=='instruction_limit':continue
            pc=s.regs['pc']
            require(r['status']=='breakpoint' and pc!=0x600760CA,
                    f'Original settings boundary: {r["status"]} at {pc:#x} fault={r.get("fault")}')
            if pc==CALLER+7:
                require(s.regs['sp']==SP and all(s.regs[k]==v for k,v in SAVED.items()) and
                        self.rec.held is None and self.memory.phase==0,'Settings return ABI/locks differ')
                return s.steps-start
            if pc in self.memory.hooks:self.memory.handle(s)
            else:self.rec.handle(s)
        raise ValueError('Too many settings observation/service boundaries')

    def save_mode(self,key,public,raw):
        s=self.s;bank=self.resolver(key,1)
        select(s,self.rec,public)
        require(invoke(s,GET,0,4,{'d0':111})[0]==raw,'Wrong registered mode after edit')
        saved_at,size,_=self.records[0x85D4];prior=s.read(saved_at,size)
        steps=self.settings_call(0x6029EDF2,0xC0,12,{'d0':bank})
        saved=invoke(s,0x602CBA25,0xC0,12,{'d0':111,'d1':bank,'a0':0})[0]
        require(saved==raw,f'Full native bank save did not carry raw mode {raw}: {saved}')
        after=s.read(saved_at,size)
        require(prior[:bank*banks.STRIDE]==after[:bank*banks.STRIDE] and
                prior[(bank+1)*banks.STRIDE:]==after[(bank+1)*banks.STRIDE:],
                'Bank save escaped selected original Saved block')
        return dict(key=key,normal_bank=bank,shortcut_bank=self.resolver(key,2),public=public,raw=saved,
                    original_save_instructions=steps)

    def recall_data(self,bank,wanted):
        # Exact primitive composition, not an enclosing UI or durable backend.
        # No host injection of the raw mode/public setter after bank load.
        s=self.s
        self.call(0x602CB9AD,0xC0,12,{'d0':bank})
        self.call(0x602A4748,0xF0,24,{'d0':3,'d1':0})
        live=cap.word(s,self.records[0x8B54][0]+4*111)
        require(live==wanted,'Loaded original mode did not reach LIVE')
        native_copy(s,0x602CBD9B,0xF0,20)
        require(cap.word(s,SHADOW+4*111)==wanted,'LIVE mode not copied to native shadow')
        prior=cap.word(s,STAGED+4*111)
        native_copy(s,0x602CBE81,0,4)
        require(cap.word(s,STAGED+4*111)==wanted,'Shadow did not supply native staged mode')
        self.call(cap.commit.ENTRY,0xF0,36,{'a0':0x61864270})
        changes=s.regs['d0']
        require(invoke(s,GET,0,4,{'d0':111})[0]==wanted,'Stock commit did not restore original raw mode')
        return dict(bank=bank,live=live,previous_staged=prior,staged=wanted,current=wanted,changed_ids=changes,
                    enclosing_myset_recall_completed=False)

    def normal_core_boundary(self,key):
        # An independent clone: never manufacture an exposure return before
        # starting the data-path probe. If this actually completes, record it.
        s=copy.deepcopy(self.s);rec=copy.deepcopy(self.rec);memory=copy.deepcopy(self.memory)
        entry=0x602992E7;endpoints={CALLER+7,0x605B3285,0x605B32D1,0x600760CA}
        s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((0xC0,20)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=key);start=s.steps
        for _ in range(128):
            remaining=8000000-(s.steps-start)
            if remaining<=0:break
            r=s.run(endpoints|{ENTER,LEAVE}|memory.hooks,limit=min(remaining,1000000));pc=s.regs['pc']
            if r['status']=='instruction_limit':continue
            if r['status']!='breakpoint' or pc in endpoints:break
            if pc in memory.hooks:memory.handle(s)
            else:rec.handle(s)
        returned=r['status']=='breakpoint' and s.regs['pc']==CALLER+7
        if returned:require(s.regs['sp']==SP and all(s.regs[k]==v for k,v in SAVED.items()),'Normal core ABI differs')
        return dict(entry=hex(entry),input_key=key,status=r['status'],pc=hex(s.regs['pc']),fault=r.get('fault'),
                    instructions=s.steps-start,core_returned=returned,return_d0=s.regs['d0'] if returned else None,
                    active_raw=cap.word(s,self.records[0x8B64][0]+444),staged_raw=cap.word(s,STAGED+444),
                    current_raw=scalar(s,self.image,self.records,111),no_success_injected=True)

    def capture_original(self,row,raw):
        s=self.s
        s.write(handles.HANDLE_ARGUMENT,struct.pack('<I',row['handle']))
        s.regs=dict(SAVED,pc=0x60237CE2,sp=SP,psw=0x800,d0=0,a0=0,a1=handles.HANDLE_ARGUMENT)
        r=s.run({0x60237CF1},limit=10000)
        require(r['status']=='breakpoint' and s.regs['pc']==0x60237CF1 and cap.word(s,SP+16)==row['pointer'],
                'Original capture handle lookup differs')
        s.regs['pc']=PRODUCER;r=s.run({PRODUCER_END},limit=50000)
        require(r['status']=='breakpoint' and s.regs['pc']==PRODUCER_END and s.read(row['pointer']+18475,1)==bytes((raw,)),
                'Unmodified native picture-mode capture differs')

    def construct(self,row,raw,key):
        s=self.s;meta=row['pointer']
        s.write(meta+18452,struct.pack('<H',3));s.write(cap.OUTER+188,struct.pack('<I',meta))
        s.write(life.HEADER,life.input_header(3));control=copy.deepcopy(s)
        control.write(oem.KEY_CONVERTER,self.image[oem.KEY_CONVERTER-BASE:oem.KEY_CONVERTER-BASE+6])
        args={'a0':cap.OUTER,'a1':life.HEADER+8}
        invoke(control,oem.KEY_CONVERTER,0xF0,28,args);invoke(s,oem.KEY_CONVERTER,0xF0,28,args)
        require(control.read(life.HEADER+8,4)==struct.pack('<I',raw<<16) and s.regs==control.regs,
                'Route changed original registers or source key differs')
        expected=struct.pack('<BBH',key>>24,(key>>16)&255,key&65535)
        require(s.read(life.HEADER+8,4)==expected,f'Wrong constructed header for raw{raw}: {s.read(life.HEADER+8,4).hex()}')
        self.heap=life.Heap(life.JOB_BYTES+32,0xA5)
        self.invoke(life.CREATE,0xF0,40,{'d0':0,'a0':life.HEADER,'a1':life.ERROR})
        require(s.regs['d0']==life.JOB and cap.word(s,life.JOB+12176)==key,'Constructor selected wrong key')
        s.write(life.JOB+36,pipeline.job_fixture(3,0,0x200)[36:100])
        s.write(life.JOB+36+4942,struct.pack('<4H',*pt.BASE_GAINS));s.write(life.JOB+36+4950,struct.pack('<4H',*pt.THUMB_GAINS))
        s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))

    def converter_tail(self,row,marker,wb):
        s=self.s;meta=row['pointer']
        s.write(cap.OUTER+188,struct.pack('<2I',meta,life.JOB));s.write(meta+19185,b'\0')
        s.write(life.JOB+5704,bytes((6,250)))
        parameters=life.JOB+36
        clear_target=parameters+5704
        s.write(clear_target,bytes.fromhex('efbe'))
        for offset,value in ((16,parameters),(24,meta),(28,cap.OUTER),(36,cap.OUTER+192)):
            s.write(SP+offset,struct.pack('<I',value))
        key=cap.word(s,life.JOB+12176);count=int.from_bytes(s.read(life.JOB+12182,2),'little')
        original_list=s.read(life.JOB+11852,count*12)
        s.regs=dict(SAVED,pc=0x604F2D2A,sp=SP,psw=0x800)
        r=s.run({0x604F2D31},limit=16)
        require(r['status']=='breakpoint' and s.regs['pc']==0x604F2D31 and
                s.read(clear_target,2)==bytes(2) and s.read(life.JOB+5704,2)==bytes((6,250)),
                'Original source-relative clear or independent WB shift differs')
        r=s.run({0x604F2DBC},limit=160000)
        require(r['status']=='breakpoint' and s.regs['pc']==0x604F2DBC and s.regs['d0']==0 and s.regs['sp']==SP,
                f'Converter tail/Prepare failed: {r.get("fault")}')
        require(cap.word(s,life.JOB+life.JOB_BYTES)==marker and cap.word(s,life.JOB+12176)==key and
                s.read(life.JOB+11852,len(original_list))==original_list and
                s.read(life.JOB+5704,2)==bytes((6,250)),
                'Wrong marker, changed constructor list/key, or WB source not restored')
        main=struct.unpack('<4H',s.read(life.JOB+12190,8));thumb=struct.unpack('<4H',s.read(life.JOB+12198,8))
        effective_shift=(6,-6) if marker==cap.NEUTRAL else wb
        require(main==pt.expected_wb(pt.BASE_GAINS,*effective_shift) and
                thumb==pt.expected_wb(pt.THUMB_GAINS,*effective_shift),
                'Original converter WB clear defeated recipe shift')
        return dict(entry='0x604f2d2a',stop='0x604f2dbc',source_pointer=hex(parameters),
                    source_relative_5704_cleared=True,wb_source_preserved=True,marker=hex(marker),
                    main_gains=main,thumbnail_gains=thumb,key_and_worker_list_preserved=True)

    def destroy(self):
        self.invoke(life.DESTROY,0xA0,12,{'d0':life.JOB});require(not self.heap.live,'Job heap leak')


def run(stock,out):
    _,blocks=select_e120(stock);image=blocks[0].payload;h=Harness(image,out);s=h.s
    # Reviewed filter (3,0) includes Picture Mode111 and auxiliary897, part0.
    # Explicit photographic-mode/variant fixture, not an inferred camera state.
    for k,v in ((26,3),(109,0)):invoke(s,SET,0xC0,12,{'d0':k,'d1':v})
    saves=[h.save_mode(53,1,2),h.save_mode(54,5,4)]
    require([(r['normal_bank'],r['shortcut_bank']) for r in saves]==[(1,5),(2,6)],'Native bank mapping differs')
    select(s,h.rec,2)
    core=h.normal_core_boundary(53)
    print(json.dumps(dict(normal_core=core)),flush=True)
    recalls=[];rows=[]
    for bank,raw in ((1,2),(2,4)):
        recalls.append(h.recall_data(bank,raw));row=h.allocate();h.capture_original(row,raw);rows.append(row)
    # The selection is now B, yet the first image must still render with A.
    cases=[]
    for idx in (0,1,0):
        row,raw,marker=rows[idx],(2,4)[idx],(cap.A,cap.B)[idx]
        h.construct(row,raw,route.KEY);tail=h.converter_tail(row,marker,PRESETS[idx].wb)
        outputs=[]
        for kind,stage in ((0,0),(3,0x100),(3,0x101)):
            result,color,_=h.configure(kind,stage,bank=0)
            at=(consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[idx]
            if kind==0:
                require(cap.word(s,cache.REQUEST+960)==at,'Wrong fixed HSL descriptor')
                for record,axis,_ in PRESETS[idx].edits:
                    src,dst=pt.AXES[axis]
                    require(color[676+record*24+dst:678+record*24+dst]==s.read(at+256+record*28+src,2),'HSL mismatch')
            if stage==0x100:require(result['source1'][0]==(256,768)[idx] and result['source0']==[1024]*3,'Grain mismatch')
            if stage==0x101:require(result['tone']==hex(at+3360),'Wrong final tone')
            outputs.append(result)
        h.destroy();cases.append(dict(raw=raw,tail=tail,stages=outputs))
    select(s,h.rec,2);neutral=h.allocate();h.capture_original(neutral,3);h.construct(neutral,3,3)
    neutral_tail=h.converter_tail(neutral,cap.NEUTRAL,(0,0));h.destroy()
    # Deliberately ambiguous owner; original header stays ordinary. Both
    # positive owners have actual native (non-group) resource IDs at row+16.
    at=handles.SLOTS+rows[1]['handle']*handles.STRIDE+12
    previous=s.read(at,4);s.write(at,struct.pack('<I',rows[0]['pointer']))
    h.construct(rows[0],2,2)
    duplicate_tail=h.converter_tail(rows[0],cap.NEUTRAL,(0,0))
    payload=s.read(life.JOB,life.JOB_BYTES+32)
    s.write(cap.OUTER+192,struct.pack('<I',life.JOB+4));s.write(SP+28,struct.pack('<I',cap.OUTER))
    for bad_job in (life.JOB,0):
        require(h.invoke(h.oem_symbols['oem_prepare_hook'],0xF0,100,{'d0':bad_job})==0x9EC2 and
                s.read(life.JOB,len(payload))==payload,'Bad context/null job wrote storage')
    s.write(at,previous);h.destroy()
    for row in (*rows,neutral):h.release(row)
    require(s.read(handles.POOL,84)==h.initial_pool and int.from_bytes(s.read(CACHE+96,2),'little')==1,'Original resource leak')
    files=[Path(__file__),oem.ASM,consumers.ASM,life.ASM,grain.ASM,penf_emulator.ENGINE,
           *[ROOT/f'e120_lab/{n}.py' for n in ('oem_mode_recipe','native_marker_consumers','capture_handles',
             'mode_capture','job_lifecycle','settings_native_layout','staged_settings','job_owned_grain','preset_layout','preset_transport')]]
    report=dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),candidate_main_lab_sha256=h.candidate_sha,
        module_bytes=h.code_bytes,bank_saves=saves,normal_core_observation=core,recall_primitive_sequences=recalls,
        cases=cases,neutral=neutral_tail,ambiguous_owner_neutral=duplicate_tail,context_mismatch_and_null_rejected=True,
        new_setting_cells=0,private_marker_rows=0,private_publisher_bytes=0,capture_lifecycle_hooks=0,
        actual_normal_ui_recall_complete=False,nv_backend_tested=False,firmware_exported=False,camera_accessed=False,
        limits=['Normal bank keys resolved natively; full native save entry executes, recall is a composed sequence of native primitives.',
                'Original LIVE -> shadow -> staged -> Current proved in RAM, no persisted camera state/power cycle.',
                'In this variant raw2/public1 and raw4/public5 acquire alternative looks everywhere, not only when selected via Myset.',
                'These are provisional lab choices, not finalized GUI labels; Myset4 is not written by the test.',
                'Original mode capture uses two excerpts. The rest of the parameter converter before 604f2d2a remains unqualified.',
                'Uncontended lock, two original heap allocations, ready texture and source-geometry fixtures; no completed pixels or hardware.',
                'Exact live metadata pointer and valid owner lifetime required; aliases, startup, physical placement and recovery remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files})
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('stock','out','engine','manifest'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();require(not a.out.exists(),'Choose new output path');proof=json.loads(a.manifest.read_text())
    engine=a.engine.resolve();digest=sha(engine.read_bytes());original=sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256'] and original==proof['stock_engine_sha256'] and
            proof['default_engine_unchanged'],'Engine provenance differs')
    with patch.object(penf_emulator,'ENGINE',engine):r=run(a.stock.read_bytes(),a.out)
    require(sha(ENGINE.read_bytes())==original and sha(engine.read_bytes())==digest,'Engine changed')
    r['engine_override']=dict(sha256=digest,default_sha256=original,manifest_sha256=sha(a.manifest.read_bytes()))
    (a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(passed=True,saves=len(r['bank_saves']),recipes=len(r['cases']),new_settings=0)))


if __name__=='__main__':main()
