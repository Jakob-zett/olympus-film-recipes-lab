"""Bounded original UI/Myset exposure continuation with a composed message prefix. MIT."""
import argparse,json,struct
from pathlib import Path
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,STACK,ENGINE
from e120_lab.edit_refresh import scalar
from e120_lab.myset_message_contract import sender_case,HANDLER,BYTE36,BYTE37,ALLOC,DEST
from e120_lab.myset_recall import setup,EXPOSURE
from e120_lab.exposure_state import initialize as exposure_initialize,ExposureLock
from e120_lab.kernel_exclusion import initialize as kernel_initialize
from e120_lab.myset_ui_route import initialize_pending_masks
from e120_lab.take_state import attach_reset_flags

def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    packet=sender_case(image,2,2,0);raw=bytes.fromhex(packet['packet_hex'])
    s,records,rec_lock,initialization=setup(image)
    initialization['take_reset']=attach_reset_flags(s,image);initialize_pending_masks(s,image)
    initialization['exposure']=exposure_initialize(s,image,startup_clear=True,context_ring=True,charge_reset=True,
        selector_startup=True,focus_trace_reset=True,focus_object=True)
    initialization['kernel_context']=kernel_initialize(s,image)
    lock=ExposureLock();require(lock.held is None and lock.exposure_held is None,'Fresh exposure lock not clear')
    s.write(CALLER,b'\xdd'+struct.pack('<i',0x602991F1-CALLER)+bytes((0xC0,16)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=53)
    start=s.steps;injected=False;events=[];result=None
    while s.steps-start<32000000:
        r=lock.run_until(s,{CALLER+7,*EXPOSURE},limit=min(1000000,32000000-(s.steps-start)))
        result=r
        if r['status']=='instruction_limit':continue
        if r['status']!='breakpoint':result=r;break
        pc=s.regs['pc']
        if pc in EXPOSURE and not injected:
            events.append(dict(entry=hex(pc),return_pc=hex(s.regs['mdr']),exposure_lock_held=lock.exposure_held is not None))
            s.ram('message_packet',ALLOC,raw,aliases=False);s.ram('message_byte36',BYTE36,b'\xa5',aliases=False);s.ram('message_byte37',BYTE37,b'\xa5',aliases=False);s.ram('message_destination',DEST,b'\xa5'*32,aliases=False)
            require(s.read(BYTE36,1)==b'\xa5' and s.read(BYTE37,1)==b'\xa5','Message fields prefilled')
            saved_regs=dict(s.regs);saved_call=s.read(CALLER,7);saved_sp=s.regs['sp'];s.regs['sp']=saved_sp-0x4000
            require(s.regs['sp']>=STACK+64,'No separate handler stack window')
            live_stack=s.read(saved_sp,STACK+0x10000-saved_sp)
            saved_locks=(lock.held,lock.exposure_held)
            try:
                s.write(CALLER,b'\xdd'+struct.pack('<i',HANDLER-CALLER)+bytes((0x20,16)));s.regs.update(dict(SAVED,pc=CALLER,sp=s.regs['sp'],psw=0x800,a0=DEST,a1=ALLOC))
                hr=s.run({0x605AEEC6},limit=5000);require(hr['status']=='breakpoint' and s.regs['pc']==0x605AEEC6,'Live handler prefix boundary changed')
                require(s.read(BYTE36,1)==raw[36:37] and s.read(BYTE37,1)==raw[37:38],'Live handler stores differ')
            finally:s.write(CALLER,saved_call);s.regs=saved_regs;s.regs['sp']=saved_sp
            require(s.read(saved_sp,len(live_stack))==live_stack and
                    (lock.held,lock.exposure_held)==saved_locks and s.regs==saved_regs,
                    'Message prefix changed the live stack, registers or locks')
            one=s.run(set(),limit=1);require(one['status']=='instruction_limit','Cannot enter original exposure after message prefix')
            injected=True;events[-1].update(stored_byte36=s.read(BYTE36,1).hex(),stored_byte37=s.read(BYTE37,1).hex(),prefix_reached=True)
            continue
        break
    core_returned=result is not None and result.get('status')=='breakpoint' and s.regs['pc']==CALLER+7
    if core_returned:require(s.regs['sp']==SP and all(s.regs[k]==v for k,v in SAVED.items()),'Core return ABI differs')
    current=scalar(s,image,records,111)
    active=int.from_bytes(s.read(records[0x8B64][0]+444,4),'little')
    completed=core_returned and current==2 and active==2 and lock.held is None and lock.exposure_held is None
    return dict(stock_sha256=sha(stock),main_sha256=sha(image),packet=packet,events=events,
      injected=injected,probe_completed=True,full_myset_returned=completed,camera_accessed=False,queue_delivered=False,
      firmware_exported=False,core_entry='0x602991f1',core_returned=core_returned,current_raw=current,active_raw=active,
      stop_pc=hex(s.regs['pc']),fault=(result or {}).get('fault'),native_instructions=s.steps-start,
      exposure_semaphore_held=lock.exposure_held,record_lock_held=lock.held,
      limits=['Original sender packet and handler prefix are injected only at the actual exposure boundary.',
              'No queue delivery, RTOS acknowledgement, or success return is supplied.',
              'The separate handler stack/frame is restored before original exposure continuation.',
              'Startup-clear and exposure initialization are declared laboratory fixtures, not camera state.'],
      source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
        (Path(__file__),ROOT/'e120_lab/myset_message_contract.py',ROOT/'e120_lab/myset_ui_route.py',ROOT/'e120_lab/exposure_state.py',ROOT/'e120_lab/myset_recall.py',ROOT/'e120_lab/kernel_exclusion.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})

def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'Choose a fresh output directory');a.out.mkdir(parents=True);r=run(a.stock.read_bytes());(a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k] for k in ('probe_completed','core_returned','full_myset_returned','stop_pc')}))
if __name__=='__main__':main()
