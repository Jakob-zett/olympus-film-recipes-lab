"""Native 300-entry notification ring under an explicit uncontended semaphore. MIT.

The event context is a declared caller input set by the original setter. Events
are retained by the original publisher, not discarded or marked as consumed.
"""
import argparse
import json
from pathlib import Path
import struct
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.current_settings import invoke
from e120_lab.exposure_state import ExposureLock
from e120_lab.rec_mem_lock import ENTER,LEAVE
from e120_lab.runtime import E120State

INIT,PUBLISH=0x602C9AB9,0x602C9C7A
META,BUFFER,FLAG=0x6186C664,0x6186C674,0x6186CFD4
CONTEXT,SET_CONTEXT=0xA1C184D4,0x602C90CE
CREATE=0x60069598


class NotificationLock(ExposureLock):
    supported_semaphores=(26,51,100)
    def __init__(self):
        super().__init__();self.notification_held=False;self.notification_events=[]

    def run_until(self,state,hooks,limit=1000000):
        start=state.steps
        for _ in range(256):
            remaining=limit-(state.steps-start)
            require(remaining>0,'Notification execution quantum exhausted')
            result=state.run(set(hooks)|{ENTER,LEAVE},limit=remaining)
            if result['status']!='breakpoint' or state.regs['pc'] not in (ENTER,LEAVE):return result
            if state.regs['d0'] not in self.supported_semaphores:
                result['unmodeled_semaphore']={key:hex(state.regs[key]) for key in ('pc','mdr','d0','d1')}
                return result
            self.handle(state)
        raise ValueError('Notification model-call budget exhausted')

    def handle(self,state):
        if state.regs['pc'] not in (ENTER,LEAVE) or state.regs['d0']!=51:
            return super().handle(state)
        if state.regs['pc']==ENTER:
            require(state.regs['mdr']==0x602C9EC3 and state.regs['d1']==0xffffffff and
                    not self.notification_held,'Unreviewed/reentrant notification lock')
            self.notification_held=True;operation='wait'
        else:
            require(state.regs['mdr']==0x602C9EA0 and self.notification_held,
                    'Unmatched notification release')
            self.notification_held=False;operation='release'
        self.notification_events.append(dict(operation=operation,return_pc=hex(state.regs['mdr'])))
        state.skip_service('Exact notification semaphore-51 pair, uncontended model',0)


def initialize(state,image,context=0):
    require(struct.unpack_from('<H',image,0x60040DAA-BASE)[0]==51,'Notification semaphore ID differs')
    state.ram('native_notification_metadata',META,b'\xa5'*16)
    state.ram('native_notification_storage',BUFFER,b'\xa5'*2400)
    state.ram('native_notification_lock_flag',FLAG,b'\xa5')
    state.write(CALLER,b'\xdd'+struct.pack('<i',INIT-CALLER)+bytes((0,4)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800)
    start=state.steps;result=state.run({CREATE},limit=100)
    require(result['status']=='breakpoint' and state.regs['pc']==CREATE and
            (state.regs['d0'],state.regs['d1'],state.regs['a0'],state.regs['mdr'])==
            (51,1,0x603A94C4,0x602C9AFD),'Original notification create request differs')
    state.skip_service('Semaphore 51 created with one available token in the local model',0)
    result=state.run({CALLER+7},limit=30)
    require(result['status']=='breakpoint' and state.regs['sp']==SP and state.regs['d0']==0 and
            struct.unpack('<3I2H',state.read(META,16))==(BUFFER,BUFFER,BUFFER,300,0) and
            state.read(FLAG,1)==b'\x01','Native ring initializer differs')
    state.ram('declared_event_context',CONTEXT,b'\xa5'*4)
    invoke(state,SET_CONTEXT,0,0,{'d0':context})
    require(state.read(CONTEXT,4)==struct.pack('<I',context),'Native event-context setter differs')
    # Explicit diagnostic setting, not a claimed camera boot default. Execute
    # the exact original diagnostic-command store with its declared value zero.
    require(image[0x602BD9FA-BASE:0x602BDA00-BASE]==bytes.fromhex('fc81d4a28661'),
            'Original diagnostic mask store changed')
    state.ram('declared_mcon_diagnostic_mask',0x6186A2D4,b'\xa5'*4)
    state.regs=dict(SAVED,pc=0x602BD9FA,sp=SP,psw=0x800,d0=0)
    result=state.run({0x602BDA00},limit=3)
    require(result['status']=='breakpoint' and state.read(0x6186A2D4,4)==bytes(4),'Diagnostic mask store failed')
    return dict(native_initializer=hex(INIT),capacity=300,buffer=hex(BUFFER),context=hex(context),
        native_instructions=state.steps-start,create_semaphore_modeled=True,diagnostic_mask_explicitly_zero=True)


def contents(state):
    read,write,base,capacity,count=struct.unpack('<3I2H',state.read(META,16))
    require(base==BUFFER and capacity==300 and count<=capacity and
            base<=read<base+2400 and base<=write<base+2400 and (read-base)%8==0 and (write-base)%8==0,
            'Native ring metadata escaped its extent')
    rows=[]
    for index in range(count):
        at=base+((read-base)//8+index)%capacity*8
        event,context=struct.unpack('<2I',state.read(at,8));rows.append(dict(event=hex(event),context=hex(context)))
    return dict(count=count,capacity=capacity,read_pointer=hex(read),write_pointer=hex(write),events=rows)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;cases=[]
    for context in (0,0x13579BDF):
        state=E120State(image,INIT,0,4);proof=initialize(state,image,context);lock=NotificationLock()
        # Invoke original publisher with its by-value 8-byte event at caller
        # SP+4. Native CALL F80/16 makes it visible at callee SP+20.
        events=(0x04020060,0x04030020,0x12345678)
        for event in events:
            state.write(SP+4,struct.pack('<2I',event,context))
            state.write(CALLER,b'\xdd'+struct.pack('<i',PUBLISH-CALLER)+bytes((0x80,16)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=0)
            result=lock.run_until(state,{CALLER+7},limit=1000)
            require(result['status']=='breakpoint' and state.regs['sp']==SP and not lock.notification_held and
                    all(state.regs[k]==v for k,v in SAVED.items()),'Native event publication ABI differs')
        queued=contents(state)
        require(queued['events']==[dict(event=hex(event),context=hex(context)) for event in events],
                'Native FIFO lost, reordered or changed opaque events')
        cases.append(dict(initialization=proof,queued=queued,lock_pairs=len(lock.notification_events)//2))
    return dict(passed=True,stock_sha256=sha(stock),cases=cases,camera_accessed=False,
        limits=['Capacity and FIFO state come from original initialization; backing RAM and semaphore availability are laboratory fixtures.',
                'Caller-provided event context is explicit and forwarded, not a measured camera state.',
                'No consumer/UI processing or full event-system startup is claimed.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/exposure_state.py',ROOT/'e120_lab/rec_mem_lock.py',
             ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,contexts=len(report['cases']))))


if __name__=='__main__':main()
