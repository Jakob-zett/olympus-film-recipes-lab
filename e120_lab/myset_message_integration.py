"""Attach the verified message-400 packet to the bounded exposure fixture.

The original sender, exposure initializer, handler prefix and getter execute.
Queue delivery, task scheduling and Myset success are deliberately absent.
"""
import argparse,json,struct
from pathlib import Path
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.myset_message_contract import sender_case,HANDLER,BYTE36,BYTE37,ALLOC,DEST,GETTER
from e120_lab.myset_recall import setup
from e120_lab.exposure_state import initialize as exposure_initialize
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.current_settings import invoke

HANDLER_PREFIX=0x605AEEC6

def integrate(image,mode,sub,flags):
    packet=sender_case(image,mode,sub,flags)
    raw=bytes.fromhex(packet['packet_hex'])
    state,records,lock,initialization=setup(image)
    exposure=exposure_initialize(state,image,fill=0xA5)
    # These two bytes come only from the original sender packet. They are not
    # initialized with a chosen value or treated as a boot-clear side effect.
    state.ram('message_packet',ALLOC,raw,aliases=False)
    state.ram('message_byte36',BYTE36,b'\xa5',aliases=False)
    state.ram('message_byte37',BYTE37,b'\xa5',aliases=False)
    state.ram('handler_destination',DEST,b'\xa5'*32,aliases=False)
    require(state.read(BYTE36,1)==b'\xa5' and state.read(BYTE37,1)==b'\xa5','Message fields were prefilled')
    state.write(CALLER,b'\xdd'+struct.pack('<i',HANDLER-CALLER)+bytes((0x20,16)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=DEST,a1=ALLOC)
    prefix_start=state.steps
    result=state.run({HANDLER_PREFIX},limit=5000)
    require(result['status']=='breakpoint' and state.regs['pc']==HANDLER_PREFIX,'Handler prefix boundary changed')
    require(state.read(BYTE36,1)==raw[36:37] and state.read(BYTE37,1)==raw[37:38],'Receiver stores differ')
    prefix_pc=hex(state.regs['pc']);prefix_steps=state.steps-prefix_start
    require(state.read(DEST,32)==b'\xa5'*32,'Receiver prefix modified destination')
    getter={'attempted':True}
    state.write(CALLER,b'\xdd'+struct.pack('<i',GETTER-CALLER)+bytes((0x00,4)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800)
    getter_start=state.steps
    gr=state.run({CALLER+7},limit=200000)
    getter.update(status=gr['status'],fault=gr.get('fault'),pc=hex(state.regs['pc']),instructions=state.steps-getter_start)
    if gr['status']=='breakpoint' and state.regs['pc']==CALLER+7:
        require(state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),'Getter ABI changed')
        getter['returned']=True
        getter['value']=state.regs['d0']
        getter['abi_preserved']=True
    else:
        getter['returned']=False
    return dict(mode=mode,submode=sub,flags=hex(flags),sender_packet=packet,
        exposure_initializer=exposure,handler_prefix_pc=prefix_pc,
        stored_byte36=state.read(BYTE36,1).hex(),stored_byte37=state.read(BYTE37,1).hex(),
        handler_instructions=prefix_steps, getter_attempted=True,
        record_lock_held=lock.held,live_exposure_lock_not_entered=True,getter=getter,
        full_myset_returned=False,camera_accessed=False,queue_delivered=False)

def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[integrate(image,2,2,0),integrate(image,1,0,0x2100)]
    return dict(passed=all(row['getter']['returned'] for row in cases),stock_sha256=sha(stock),main_sha256=sha(image),cases=cases,
      camera_accessed=False,firmware_exported=False,queue_delivered=False,full_myset_returned=False,getter_executed=True,
      limits=['Original sender package is attached to the bounded exposure fixture only.',
              'Handler executes through 0x605aeec6; no queue, RTOS task, acknowledgement or full handler.',
              'The getter executes on initialized laboratory records with its original mask0/frame4 ABI; its return does not prove an enclosing Myset recall.',
              'Exposure initialization uses firmware defaults and declared laboratory state, not current camera state.'],
      source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
        (Path(__file__),ROOT/'e120_lab/myset_message_contract.py',ROOT/'e120_lab/exposure_state.py',ROOT/'e120_lab/myset_recall.py',ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})

def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'new output required');a.out.mkdir(parents=True);r=run(a.stock.read_bytes());(a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k] for k in ('passed','queue_delivered','getter_executed')}))
if __name__=='__main__':main()
