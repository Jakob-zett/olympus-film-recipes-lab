"""Native E120 preset-block publication, outstanding users and slot reuse.

SPDX-License-Identifier: MIT
Only the constructor's allocation result is modeled. Interrupt-mask functions,
slot selection, acquisition, publication and release execute original code.
Busy publication stops before the RTOS delay and is retried with a fresh frame.
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region,differences
from e120_lab.runtime import E120State
from e120_lab import pipeline_probe as p, preset_transport as pt
from e120_lab.initialization_probe import startup_data,DATA_RAM

OWNER,INPUT=0x1C000000,0x1C010000
OWNER_SIZE=14672
SLOTS=tuple(OWNER+1640+4184*i for i in range(3))
STAGE,AUXILIARY=14652,14656
CREATE,ALLOCATE=0x60482F13,0x600233DF
SELECT,PUBLISH=0x604831B5,0x60483209
WAIT=0x6003172B
CONFIG,CONTEXT=0x1C200000,0x1C210000
RESULT=0x1C220000
JOBS=tuple(0x1C100000+i*0x10000 for i in range(3))
REQUESTS=tuple(0x1C140000+i*0x10000 for i in range(3))


def word(state,address):return struct.unpack('<I',state.read(address,4))[0]
def users(state):return struct.unpack('<H',state.read(OWNER+pt.SOURCE_USERS,2))[0]


def checked_payload(slot,descriptor,color,tone):
    """Compile bytes only into a natively selected lab slot, preserving its tail."""
    require(type(slot) is int and slot in SLOTS,'Not a native owner slot')
    require(len(descriptor)==29 and len(color)==pt.TABLE_BYTES and len(tone)==512,'Payload extent mismatch')
    values=struct.unpack('<256H',tone)
    pt.WitnessPreset('curve-admission',tone=values).validate()
    at=dict(descriptor=slot,table=slot+256,tone=slot+3360)
    require(at['table']+len(color)<=at['tone'] and at['tone']+len(tone)<=slot+4184,
            'Private payload exceeds selected native slot')
    d=bytearray(descriptor)
    struct.pack_into('<I',d,8,at['tone']);struct.pack_into('<I',d,16,at['table'])
    return [(slot,bytes(d)),(at['table'],color),(at['tone'],tone)]


class Harness:
    def __init__(self,image,helpers,runtime,fill=0xA5,allocation_ok=True):
        self.image=image;self.fill=fill;self.events=[]
        self.s=E120State(image,CREATE,0xB0,16,{'a0':INPUT},[
            Region('input_descriptor',INPUT,struct.pack('<3I',0,0,0x100)),
            Region('emulator_allocation',OWNER,bytes([fill])*OWNER_SIZE,'rw',True),
            Region('cpu0',0x8050,bytes(4)),Region('helpers',p.HELPER_ADDRESS,helpers,'rx'),
            Region('runtime',DATA_RAM,runtime),Region('configuration',CONFIG,bytes(8192),'rw',True),
            Region('context',CONTEXT,bytes(192),'rw',True),Region('selection_result',RESULT,bytes(4),'rw',True)])
        self.s.regs['psw']=0x800
        r=self.s.run({ALLOCATE},limit=50000)
        require(r['status']=='breakpoint' and self.s.regs['pc']==ALLOCATE and
                self.s.regs['d0']==OWNER_SIZE and self.s.regs['mdr']==0x60482F1E,
                'Unexpected original constructor allocation contract')
        self.s.skip_service('Explicit emulator allocation result; physical allocator not run',0)
        self.s.regs['a0']=OWNER if allocation_ok else 0
        r=self.s.run({CALLER+7},limit=50000);self.returned(r)
        require(self.s.regs['d0']==(OWNER if allocation_ok else 0),'Constructor return differs')
        if not allocation_ok:
            require(self.s.read(OWNER,OWNER_SIZE)==bytes([fill])*OWNER_SIZE,'Failed allocation wrote owner memory')
            return
        require(self.s.read(OWNER+pt.SOURCE_CURRENT,12)==bytes(12) and users(self.s)==0,
                'Constructor failed to initialize publication fields')
        require(word(self.s,OWNER+14660)==OWNER+14504 and word(self.s,OWNER+14664)==OWNER+14576,
                'Original internal descriptor pointers differ')
        for slot in SLOTS:
            require(all(self.s.read(slot+offset,4)==bytes(4) for offset in (4,12,20)),
                    'Native slot initializer differs')
        self.initial=self.s.read(OWNER,OWNER_SIZE)
        self.events.append(dict(event='native_constructor',allocation_size=OWNER_SIZE,
            initialized_current=0,initialized_users=0,slots=list(map(hex,SLOTS)),fill=fill,
            allocated_address_is_model=True))

    def returned(self,result):
        require(result['status']=='breakpoint' and self.s.regs['pc']==CALLER+7,
                f"Native call failed: {result['status']} {result.get('fault')}")
        require(self.s.regs['sp']==SP and all(self.s.regs[k]==v for k,v in SAVED.items()),'Native ABI mismatch')

    def invoke(self,entry,mask,frame,registers=None,stops=()):
        self.s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        self.s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**(registers or {}))
        r=self.s.run({CALLER+7,*stops},limit=50000)
        require(r['status']=='breakpoint',f"Native execution failed: {r['status']} {r.get('fault')}")
        if self.s.regs['pc']==CALLER+7:self.returned(r)
        return self.s.regs['pc']

    def select(self):
        before=self.s.read(OWNER,OWNER_SIZE)
        self.invoke(SELECT,0xF0,24,{'a0':OWNER,'a1':OWNER+STAGE})
        selected=word(self.s,OWNER+STAGE)
        require(self.s.regs['d0']==1 and selected in SLOTS,'No native slot available for this scenario')
        expected=bytearray(before);struct.pack_into('<I',expected,STAGE,selected)
        require(self.s.read(OWNER,OWNER_SIZE)==expected,'Slot selector changed unrelated owner data')
        return selected

    def stage(self,binding):
        slot=self.select()
        require(slot!=word(self.s,OWNER+pt.SOURCE_CURRENT),'Selected active block for overwrite')
        require(slot!=word(self.s,OWNER+AUXILIARY),'Selected other in-use block for overwrite')
        chunks=checked_payload(slot,binding['extras'][0].data,binding['extras'][1].data,binding['tone'])
        before=self.s.read(OWNER,OWNER_SIZE)
        expected=bytearray(before)
        for address,data in chunks:
            self.s.write(address,data);start=address-OWNER;expected[start:start+len(data)]=data
        require(self.s.read(OWNER,OWNER_SIZE)==expected,'Payload escaped native-selected slot')
        self.events.append(dict(event='compile_staged_witness',slot=hex(slot),
            host_supplied_payload=True,users=users(self.s),changed_bytes=len(differences(before,bytes(expected)))))
        return slot

    def publish(self,expect_wait=False,replace=True):
        before=self.s.read(OWNER,OWNER_SIZE)
        held=users(self.s);current=word(self.s,OWNER+pt.SOURCE_CURRENT);pending=word(self.s,OWNER+STAGE)
        stop=self.invoke(PUBLISH,0xB0,20,{'a0':OWNER,'a1':OWNER+STAGE,'d0':int(replace)},stops=(WAIT,))
        if expect_wait:
            require(stop==WAIT and self.s.regs['d0']==1 and self.s.regs['mdr']==0x60483257,
                    'Busy publication did not stop at reviewed one-tick delay')
            require(self.s.regs['psw']&0x800,'Busy path did not re-enable interrupts before waiting')
            require(self.s.read(OWNER,OWNER_SIZE)==before,'Busy publisher changed owner or pending block')
        else:
            require(stop==CALLER+7 and held==0,'Publication returned while held')
            expected=bytearray(before)
            if replace:
                struct.pack_into('<I',expected,pt.SOURCE_CURRENT,pending);struct.pack_into('<I',expected,STAGE,0)
            elif current==0:struct.pack_into('<I',expected,pt.SOURCE_CURRENT,pending)
            require(self.s.read(OWNER,OWNER_SIZE)==expected,'Unexpected native publication footprint')
        self.events.append(dict(event='publication_wait' if expect_wait else 'publication_return',
            users=held,current_before=hex(current),pending_before=hex(pending),
            current_after=hex(word(self.s,OWNER+pt.SOURCE_CURRENT)),replace=replace,
            wait_service_executed=False,fresh_frame=True))
        return stop

    def capture(self,index,preset):
        job_addr,request_addr=JOBS[index],REQUESTS[index]
        job=bytearray(pt.input_job(self.image,preset,0,0x200));struct.pack_into('<I',job,pt.JOB_SOURCE,OWNER)
        self.s.ram(f'job{index}',job_addr,job,aliases=False)
        self.s.ram(f'request{index}',request_addr,bytes(p.REQUEST_SIZE),aliases=False)
        before=users(self.s);current=word(self.s,OWNER+pt.SOURCE_CURRENT)
        self.invoke(pt.ACQUIRE_START,0,0,{'a3':job_addr},stops=(pt.ACQUIRE_STOP,))
        require(users(self.s)==before+1 and word(self.s,job_addr+pt.JOB_DESCRIPTOR)==current,
                'Native acquisition did not bind published block')
        self.invoke(p.PACKER,0xF0,28,{'a0':job_addr,'a1':request_addr,'d0':0})
        self.invoke(0x6048EB0B,0,0,{'d3':job_addr,'a3':request_addr},stops=(0x6048EB1C,))
        self.invoke(0x60486E0B,0xA0,8,{'a0':job_addr})
        record=self.s.regs['a0'];require(record==job_addr+14044,'Unexpected native operation record')
        self.invoke(0x60486E63,0,0,{'a0':record,'a3':request_addr,'d3':record},stops=(0x60486E7D,))
        require(word(self.s,request_addr+pt.REQUEST_DESCRIPTOR)==current and
                word(self.s,request_addr+4)==record and word(self.s,record+8)==request_addr,
                'Packed request or native ownership link differs')
        request=self.s.read(request_addr,p.REQUEST_SIZE)
        require(struct.unpack_from('<4H',request,988)==pt.expected_wb(pt.BASE_GAINS,*preset.wb),
                'WB gains did not survive per-job packing')
        self.events.append(dict(event='native_job_binding',job=index,preset=preset.name,block=hex(current),users=users(self.s)))
        return request

    def configure(self,index,binding,preset):
        req_addr,job_addr=REQUESTS[index],JOBS[index]
        c=bytearray(192)
        struct.pack_into('<3I',c,4,req_addr,CONFIG,CONFIG+0x20C)
        struct.pack_into('<I',c,20,req_addr+20);struct.pack_into('<I',c,48,3)
        struct.pack_into('<I',c,56,0xFFFFFFFF)
        self.s.write(CONTEXT,c)
        self.s.write(CONFIG,bytes(8192))
        before=self.s.read(job_addr,0x3A40)
        self.invoke(p.CONFIGURE,0x20,8,{'a0':CONTEXT})
        actual=self.s.read(CONFIG,8192)
        pt.check_color(actual,binding['raw'],preset.edits)
        require(self.s.read(job_addr,0x3A40)==before,'Configuration changed captured job')
        require(word(self.s,CONFIG+0x20C+4656)==word(self.s,req_addr+960)+3360,'Wrong per-job tone source')
        self.events.append(dict(event='native_configuration',job=index,preset=preset.name,config_sha256=sha(actual)))
        return actual

    def release(self,index):
        job_addr=JOBS[index];before=self.s.read(job_addr,0x3A40);count=users(self.s)
        require(count>0 and word(self.s,job_addr+pt.JOB_DESCRIPTOR)!=0,'Refuse unowned release in harness')
        self.invoke(pt.RELEASE_START,0,0,{'a3':job_addr,'a2':job_addr+pt.JOB_SOURCE,'d0':0},stops=(pt.RELEASE_STOP,))
        wanted=bytearray(before);struct.pack_into('<I',wanted,pt.JOB_DESCRIPTOR,0)
        require(self.s.read(job_addr,0x3A40)==wanted and users(self.s)==count-1,'Native job release differs')
        self.events.append(dict(event='native_release',job=index,users=users(self.s),job_pointer_cleared=True,
            scope='Test relinquishes ownership; no actual image completion is claimed'))


def slot_matrix(image,helpers,runtime):
    h=Harness(image,helpers,runtime);s=h.s;rows=[]
    initial=s.read(OWNER,OWNER_SIZE)
    for roles in product((None,0,1,2),repeat=3):
        s.write(OWNER,initial)
        for offset,slot in zip((pt.SOURCE_CURRENT,STAGE,AUXILIARY),roles):
            s.write(OWNER+offset,struct.pack('<I',0 if slot is None else SLOTS[slot]))
        before=s.read(OWNER,OWNER_SIZE);s.write(RESULT,b'\xa5'*4)
        h.invoke(SELECT,0xF0,24,{'a0':OWNER,'a1':RESULT})
        free=next((i for i in range(3) if i not in roles),None)
        require(word(s,RESULT)==(0 if free is None else SLOTS[free]) and s.regs['d0']==int(free is not None),
                'Native selector violates occupied-slot exclusions')
        require(s.read(OWNER,OWNER_SIZE)==before,'Independent selection result changed owner')
        rows.append(dict(occupied_roles=list(roles),selected_slot=free))
    return rows


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(sha(image)==MAIN_SHA,'Exact E120 1.4 required')
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    presets=(pt.WitnessPreset('owner-A',((0,'s',17),(1,'l',-17)),(-2,3)),
             pt.WitnessPreset('owner-B',((0,'s',-17),(1,'l',17)),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,preset,0,0x200,i) for i,preset in enumerate(presets)]
    cases=[]
    for fill in (0xA5,0x5A):
        h=Harness(image,helpers,runtime,fill);s=h.s
        slot_a=h.stage(bindings[0]);h.publish()
        request_a=h.capture(0,presets[0]);a=h.configure(0,bindings[0],presets[0])
        request_b=h.capture(1,presets[0]);b=h.configure(1,bindings[0],presets[0])
        require(a==b,'Two jobs sharing immutable profile have different configuration')
        slot_b=h.stage(bindings[1]);require(slot_a!=slot_b,'Staging overwrote active slot')
        active_before=s.read(slot_a,4184)
        h.publish(expect_wait=True)
        require(h.configure(0,bindings[0],presets[0])==a and h.configure(1,bindings[0],presets[0])==b,
                'Pending profile affected outstanding job configuration')
        require(s.read(REQUESTS[0],p.REQUEST_SIZE)==request_a and s.read(REQUESTS[1],p.REQUEST_SIZE)==request_b,
                'Pending profile changed captured requests or WB gains')
        h.release(0);h.publish(expect_wait=True)
        require(h.configure(1,bindings[0],presets[0])==b,'First release changed remaining job')
        h.release(1);h.publish()
        require(word(s,OWNER+pt.SOURCE_CURRENT)==slot_b and s.read(slot_a,4184)==active_before,
                'Publication selected wrong block or modified old payload')
        h.capture(2,presets[1]);c=h.configure(2,bindings[1],presets[1])
        require(a!=c,'New preset did not affect native configuration')
        # Reusing the now-unreferenced former slot is allowed by original selector.
        recycled=h.select();require(recycled==slot_a,'Expected free former slot to be reusable')
        require(h.configure(2,bindings[1],presets[1])==c,'Reservation of old slot changed active job')
        h.release(2)
        require(users(s)==0,'References not balanced at scenario end')
        cases.append(dict(initial_fill=fill,events=h.events,old_jobs_unchanged=True,
            old_slot_reusable=True,all_references_released=True,modeled_services=s.summary()['modeled_services']))
        print(json.dumps(dict(ownership_scenario_passed=True,initial_fill=fill)),flush=True)
    selectors=slot_matrix(image,helpers,runtime)
    failed=Harness(image,helpers,runtime,allocation_ok=False)
    # Native low-level counters have no intrinsic wrap guards. These invalid
    # calls are evidence of required caller discipline, never accepted presets.
    edges=[]
    h=Harness(image,helpers,runtime)
    for name,start,entry,expected in (('release_without_acquire',0,0x604831AB,65535),
                                     ('acquire_at_counter_limit',65535,0x604831A1,0)):
        h.s.write(OWNER+pt.SOURCE_USERS,struct.pack('<H',start))
        h.invoke(entry,0,4,{'d0':OWNER})
        require(users(h.s)==expected,'Counter edge behavior differs')
        edges.append(dict(invalid_case=name,before=start,after=expected,not_safe_caller_usage=True))
    # Conditional publication is not replacement: when current exists, preserve
    # both it and the staged pointer; when empty it publishes but retains stage.
    conditions=[]
    for initially_current in (False,True):
        h=Harness(image,helpers,runtime)
        if initially_current:h.select();h.publish()
        h.select();h.publish(replace=False)
        conditions.append(dict(current_initially_present=initially_current,
            current=hex(word(h.s,OWNER+pt.SOURCE_CURRENT)),stage=hex(word(h.s,OWNER+STAGE)),
            staged_pointer_retained=True))
    paths=(Path(__file__),ROOT/'e120_lab/preset_transport.py',ROOT/'e120_lab/runtime.py',
        ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/wb_shift.py',
        ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/qualification.py',ROOT/'e120_lab/profile_audit.py',
        ROOT/'e120_lab/grain_source.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        ownership_scenarios=cases,slot_selection_cases=selectors,
        constructor_failure_preserves_memory=True,conditional_publication_cases=conditions,counter_negative_controls=edges,
        native_interrupt_control={'disable_wrapper':'0x60088500','disable_primitive':'0x6006d517',
            'enable_wrapper':'0x6008850a','enable_primitive':'0x6006d510','executed_not_stubbed':True,
            'mask_bit':'0x800','limit':'CPU-local PSW behavior, not RTOS or cross-CPU exclusion proof'},
        camera_accessed=False,firmware_exported=False,actual_pixel_jobs_completed=False,
        limits=['14672-byte allocation address is the only modeled service result; real heap behavior not qualified.',
            'Host compiler populates only natively selected inactive slots. Original payload producer and GUI settings bridge remain open.',
            'Three native working slots are not three saved user presets. No nonvolatile storage or new menu IDs.',
            'Waiting publisher stops before RTOS delay and is retried with a fresh frame after native releases; no real task scheduling.',
            'Configuration executes on preserved job/request/owner memory, but original outer capture and sensor/ISP processing are absent.',
            'WB inputs are prepared separately from the published color/tone block; atomic whole-recipe selection still unproved.',
            'Original low-level reference counter can wrap under invalid callers; actual admission and cleanup paths need qualification.',
            'Grain, cache invalidation across real hardware processing, menu choice and recovery remain open.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in paths})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,ownership_scenarios=2,slot_selection_cases=64,camera_accessed=False)))


if __name__=='__main__':main()
