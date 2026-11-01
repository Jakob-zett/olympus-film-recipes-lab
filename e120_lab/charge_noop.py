"""Native charge-off command when no software charge request is active. MIT.

No physical charge state or charger response is supplied. An active request
must reach the original send boundary instead of being reported complete.
"""
import argparse
import json
from pathlib import Path
import struct
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
from e120_lab.notification_ring import NotificationLock
from e120_lab.rec_mem_lock import ENTER,LEAVE

REQUEST=0x6186978A
ENTRY=0x602B5AB2


class ChargeNoopLock(NotificationLock):
    supported_semaphores=(26,51,70,100)
    def __init__(self):
        super().__init__();self.charge_held=False;self.charge_events=[]

    def handle(self,state):
        if state.regs['d0']!=70:return super().handle(state)
        if state.regs['pc']==ENTER:
            require(state.regs['mdr']==0x602B5AC7 and state.regs['d1']==0xffffffff and
                    (state.regs['a3'],state.regs['a2'],state.regs['d2'])==(0x100,0,0) and not self.charge_held,
                    'Unreviewed charge command or repeated wait')
            self.charge_held=True;operation='wait'
        else:
            require(state.regs['pc']==LEAVE and state.regs['mdr']==0x602B5BCE and self.charge_held,
                    'Only the native no-send charge release is qualified')
            self.charge_held=False;operation='release'
        self.charge_events.append(dict(operation=operation,return_pc=hex(state.regs['mdr'])))
        state.skip_service('Exact charge-command semaphore-70 pair, uncontended model',0)


def initialize(state,image):
    require(image[0x602B5A36-BASE:0x602B5A43-BASE]==bytes.fromhex('00fc839c978661fc828a978661'),
            'Original charge-request reset changed')
    require(struct.unpack_from('<H',image,0x60040DD0-BASE)[0]==70,'Charge command semaphore differs')
    state.ram('native_charge_request',REQUEST,b'\xa5')
    state.ram('native_charge_inhibit_counter',0x6186979C,b'\xa5'*2)
    state.regs=dict(SAVED,pc=0x602B5A36,sp=SP,psw=0x800)
    result=state.run({0x602B5A43},limit=10)
    require(result['status']=='breakpoint' and state.read(REQUEST,1)==b'\0' and
            state.read(0x6186979C,2)==bytes(2),'Native charge request reset failed')
    state.ram('native_charge_diagnostic_mask',0x61868A68,b'\xa5'*4)
    invoke(state,0x602A7D2C,0,0)
    require(state.read(0x61868A68,4)==bytes(4),'Native diagnostic reset failed')
    return dict(reset_excerpt=['0x602b5a36','0x602b5a43'],diagnostic_reset='0x602a7d2c',
        software_request_active=False,physical_charge_state_proven=False)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;rows=[]
    for active in (0,1):
        s=E120State(image,ENTRY,0xF0,80);proof=initialize(s,image);lock=ChargeNoopLock()
        s.write(REQUEST,bytes((active,)))
        s.write(CALLER,b'\xdd'+struct.pack('<i',ENTRY-CALLER)+bytes((0xF0,80)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=0x100,a0=0,a1=0)
        result=lock.run_until(s,{CALLER+7,0x60069429},limit=1000)
        require(result['status']=='breakpoint','Charge command stopped before its expected boundary')
        if not active:
            require(s.regs['pc']==CALLER+7 and s.regs['sp']==SP and s.regs['d0']==0 and
                    not lock.charge_held and all(s.regs[k]==v for k,v in SAVED.items()),
                    'Inactive request did not follow the native no-send return')
        else:
            require(s.regs['pc']==0x60069429 and lock.charge_held,
                    'Active request bypassed the original transport')
        rows.append(dict(initial_request=active,native_no_send_return=not active,
            stop_pc=hex(s.regs['pc']),software_request_after=s.read(REQUEST,1).hex(),
            command_returned=s.regs['pc']==CALLER+7,charge_lock_held=lock.charge_held,events=lock.charge_events))
    return dict(passed=True,stock_sha256=sha(stock),cases=rows,camera_accessed=False,
        limits=['Only command 0x100 with null callback arguments is admitted under the declared semaphore model.',
                'Reset request zero is a software scenario, not measured capacitor readiness.',
                'An active request reaches the original send boundary and is not completed or acknowledged.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/notification_ring.py',ROOT/'e120_lab/exposure_state.py',
             ROOT/'e120_lab/rec_mem_lock.py',ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,no_send_and_active_boundary_checked=True)))


if __name__=='__main__':main()
