"""Native CPU0 exclusion pair under explicit no-reschedule task fixtures. MIT.

Original CPU configuration and wrapper/kernel instructions execute. This is
not full RTOS startup, physical inter-core arbitration or the camera's live task.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State

CONFIG=0x60041410
TABLE,MARKER=0x8FF00004,0x8FF003FC
ENTER,LEAVE=0x60088483,0x600884CC
GATE=0x8FE00000


def initialize(state,image,*,context=(0,0,0),dispatch_flags=0,marker=0x77777777):
    require(sha(image)==MAIN_SHA,'Exact E120 1.4 Main required')
    word=lambda off:struct.unpack_from('<I',image,CONFIG-BASE+off)[0]
    expected={12:0x61815810,16:0x61815820,28:0x6181581C,68:0x618158AC,
              96:0x6181580C,328:0x618158B0,344:0}
    require(all(word(k)==v for k,v in expected.items()),'CPU0 kernel configuration differs')
    try:cpu=state.read(0x8050,4)
    except ValueError:
        state.regions.append(Region('declared_kernel_cpu0',0x8050,bytes(4),'r'))
    else:require(cpu==bytes(4),'Only explicit CPU0 scenarios supported')
    state.ram('kernel_cpu0_configuration_slot',TABLE,b'\xa5'*4,aliases=False)
    state.regs=dict(SAVED,pc=0x60032A3F,sp=SP,psw=0xF00)
    r=state.run({0x60032A53},limit=20)
    require(r['status']=='breakpoint' and state.read(TABLE,4)==struct.pack('<I',CONFIG),
            'Original CPU0 configuration binding differs')
    state.ram('declared_kernel_ready_marker',MARKER,b'\xa5'*4,aliases=False)
    state.regs=dict(SAVED,pc=0x600727C2,sp=SP,psw=0xF00)
    r=state.run({0x600727CE},limit=10)
    require(r['status']=='breakpoint' and state.read(MARKER,4)==b'\x77'*4,
            'Original ready-marker store differs')
    if marker!=0x77777777:state.write(MARKER,struct.pack('<I',marker))
    task_table=word(204);task=struct.unpack_from('<I',image,task_table-BASE)[0]
    ready_queue=word(64);inbox=word(332);inbox_count=word(320)
    require(task==0x618022C0 and ready_queue==0x61801E00 and
            inbox==0xA1C64740 and inbox_count==64,'Kernel task/queue fixture bounds differ')
    require(task!=word(100),'Declared task must not be the idle-task object')
    state.ram('declared_task_context',word(28),bytes(context))
    state.ram('declared_dispatch_flags',word(16),bytes((dispatch_flags,)))
    state.ram('kernel_saved_psw',word(12),b'\xa5'*4)
    state.ram('declared_gate_not_held',word(328),b'\0')
    state.ram('declared_current_task',word(96),struct.pack('<I',task))
    state.ram('declared_ready_head',word(68),struct.pack('<I',ready_queue))
    state.ram('declared_first_ready_task',ready_queue,struct.pack('<I',task))
    # Only the fields actually read in the no-reschedule path are available.
    state.ram('declared_task_no_pending_callback',task+48,struct.pack('<H',1))
    state.ram('declared_empty_intercore_inbox',inbox,b'\xff'*(inbox_count*4))
    state.ram('uncontended_shared_gate',GATE,b'\0',aliases=False)
    return dict(configuration=hex(CONFIG),native_binding='0x60032a3f..0x60032a53',
        native_ready_store='0x600727c2..0x600727ce',marker=hex(marker),task=hex(task),
        context=list(context),dispatch_flags=dispatch_flags,ready_head=hex(ready_queue),
        inbox=hex(inbox),inbox_entries=inbox_count,
        scope='Declared CPU0 task with no pending callbacks/messages and current task at the ready head. The marker store is executed, not the complete boot. Shared gate bytes model uncontended readback.')


def call(state,entry,value,psw=None,stops=()):
    prior=state.regs.get('psw',0xF00) if psw is None else psw
    state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((0x80,8)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=prior,d0=value)
    result=state.run({CALLER+7,*stops},limit=10000)
    require(result['status']=='breakpoint',f'Kernel pair failed: {result.get("fault")}, pc={state.regs["pc"]:#x}')
    if state.regs['pc']==CALLER+7:
        require(state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
                'Kernel pair lost caller ABI')
    return result


def fixture(image,**kwargs):
    ranges=((0x60030020,0x60039600),(CONFIG,CONFIG+400),(0x6006D510,0x6006D547),
            (0x600727C2,0x600727CE),(ENTER,0x60088500))
    state=E120State(b'',ENTER,0x80,8,regions=[
        Region(f'original_kernel_window_{lo:x}',lo,image[lo-BASE:hi-BASE],'rx') for lo,hi in ranges])
    state.regions=[r for r in state.regions if r.name!='main']
    return state,initialize(state,image,**kwargs)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[]
    for psw in (0x800,0xD00,0xF00):
        state,setup=fixture(image);before=state.steps
        call(state,ENTER,5,psw);token=state.regs['d0']
        expected=(psw&0x800)|min(psw&0x700,0x500)
        require(token&0x80000000 and state.read(0x6181581C,3)==b'\0\0\1' and
                state.read(0x61815820,1)==b'\x04' and state.regs['psw']&0xF00==expected,
                'Native task enter did not disable dispatch/set priority')
        call(state,LEAVE,token)
        require(state.read(0x6181581C,3)==bytes(3) and state.read(0x61815820,1)==b'\0' and
                state.regs['psw']&0xF00==psw and state.read(GATE,1)==b'\0' and
                state.read(0xA1C64740,256)==b'\xff'*256,'Native task restore differs')
        cases.append(dict(initial_control=hex(psw),saved_token=hex(token),native_instructions=state.steps-before))
    nested,_=fixture(image)
    call(nested,ENTER,5,0xF00);outer=nested.regs['d0']
    call(nested,ENTER,3);inner=nested.regs['d0']
    require(not inner&0x80000000 and nested.regs['psw']&0xF00==0xB00,
            'Nested entry took ownership of the outer dispatch lock')
    call(nested,LEAVE,inner)
    require(nested.read(0x6181581C+2,1)==b'\1' and nested.regs['psw']&0xF00==0xD00,
            'Inner restore released outer exclusion')
    call(nested,LEAVE,outer)
    require(nested.read(0x6181581C,3)==bytes(3) and nested.regs['psw']&0xF00==0xF00,
            'Outer restore did not finish nested exclusion')
    irq,_=fixture(image,context=(1,0,0),dispatch_flags=1)
    call(irq,ENTER,5,0xF00);irq_token=irq.regs['d0']
    require(not irq_token&0x80000000,'IRQ path claimed task-dispatch ownership')
    call(irq,LEAVE,irq_token)
    require(irq.read(0x6181581C,3)==b'\1\0\0' and irq.read(0x61815820,1)==b'\1' and
            irq.regs['psw']&0xF00==0xF00,'IRQ path changed task state')
    boot=E120State(image,ENTER,0x80,8,regions=[Region('early_boot_marker',MARKER,bytes(4),'r')])
    call(boot,ENTER,5,0xF00);boot_token=boot.regs['d0']
    require(not boot_token&0x80000000,'Boot path claimed scheduler exclusion')
    call(boot,LEAVE,boot_token)
    require(boot.regs['psw']&0xF00==0xF00,'Boot-only local mask was not restored')
    forbidden,_=fixture(image,context=(0,1,0))
    call(forbidden,ENTER,5,0xF00,stops={0x600884B1})
    require(forbidden.regs['d0']==0xFFFFFFE7 and forbidden.read(0x61815820,1)==b'\0',
            'Forbidden-context counterexample did not reject dispatch disable')
    r=forbidden.run({CALLER+7},limit=1000)
    require(r['status']=='breakpoint' and forbidden.regs['pc']==CALLER+7 and
            forbidden.regs['d0']&0x80000000 and forbidden.read(0x6181581C,3)==b'\0\1\0',
            'Wrapper no longer tags its token after an ignored kernel error')
    pending,_=fixture(image)
    call(pending,ENTER,5,0xF00);pending_token=pending.regs['d0']
    pending.write(0x61801E00,struct.pack('<I',0x61802338))
    call(pending,LEAVE,pending_token,stops={0x60036617})
    require(pending.regs['pc']==0x60036617,'Ready-task mismatch was silently treated as no-reschedule')
    return dict(passed=True,stock_sha256=sha(stock),fixture=setup,task_cases=cases,
                nested_tokens=[hex(outer),hex(inner)],nested_dispatch_ownership_preserved=True,
                irq_saved_token=hex(irq_token),irq_does_not_take_task_lock=True,
                boot_saved_token=hex(boot_token),boot_path_requires_no_kernel_configuration=True,
                forbidden_context=dict(dispatch_result='0xffffffe7',wrapper_token=hex(forbidden.regs['d0']),
                    dispatch_not_acquired=True,token_tag_alone_does_not_prove_success=True),
                changed_ready_head_stops_before='0x60036617',changed_ready_task_executed=False,
                physical_scheduler_proven=False,camera_accessed=False,
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
                     ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,task_cases=len(report['task_cases']),nested=True,irq=True,boot=True,
                          forbidden_context_checked=True,
                          changed_ready_task_executed=False)))


if __name__=='__main__':main()
