"""Explicit uncontended model for reviewed E120 rec_mem semaphore-100 pairs.

SPDX-License-Identifier: MIT
Not a scheduler, task-context, timing or physical concurrency implementation.
"""
import struct
from e120_lab.lab import require
from e120_lab.native_probe import CALLER,SP,SAVED

ENTER,LEAVE=0x60069606,0x600696F9
PAIRS={0x604F9C10:0x604F9C36,0x604FA161:0x604FA201}


class RecMemLock:
    def __init__(self):
        self.held=None
        self.events=[]

    def handle(self,state):
        pc=state.regs['pc'];reg=state.regs
        require(pc in (ENTER,LEAVE) and reg['d0']==100,'Unreviewed semaphore operation')
        frame=20 if pc==ENTER else 16
        require(reg['mdr']==(0x604FB872 if pc==ENTER else 0x604FB87C),
                'Unreviewed semaphore wrapper')
        caller=struct.unpack('<I',state.read(reg['sp']+frame+4,4))[0]
        require(struct.unpack('<I',state.read(reg['sp']+frame,4))[0]==reg['mdr'],
                'Semaphore frame return differs')
        if pc==ENTER:
            require(caller in PAIRS and reg['d1']==0xFFFFFFFF and self.held is None,
                    'Unexpected/reentrant semaphore wait')
            self.held=caller
        else:
            require(self.held is not None and caller==PAIRS[self.held],
                    'Unmatched semaphore release')
            self.held=None
        self.events.append(dict(entry=hex(pc),caller_return=hex(caller),semaphore=100,
            operation='wait' if pc==ENTER else 'release',modeled_result=0))
        state.skip_service('Explicit uncontended rec_mem semaphore-100 model',0)

    def run_until(self,state,hooks,limit=1000000):
        start=state.steps
        for _ in range(256):
            remaining=limit-(state.steps-start)
            require(remaining>0,'Bounded rec_mem execution exhausted instruction budget')
            result=state.run(set(hooks)|{ENTER,LEAVE},limit=remaining)
            if result['status']!='breakpoint' or state.regs['pc'] not in (ENTER,LEAVE):
                return result
            self.handle(state)
        raise ValueError('Bounded rec_mem execution exhausted model-call budget')


def reset(state,lock,fill=0xA5):
    # Execute the original protected clear; stop before the subsequent refresh
    # at 604f9c36. The unfinished initializer frame is discarded before edit.
    state.ram('native_rec_mem_empty_state',0xA1C27DE4,bytes([fill])*8)
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x604F9C02-CALLER)+bytes((0x80,8)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0)
    result=lock.run_until(state,{0x604F9C36},limit=10000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x604F9C36 and
            state.read(0xA1C27DE4,8)==b'\0'+bytes([fill])*3+bytes(4) and lock.held is None,
            'Native rec_mem protected clear differs')
    return dict(entry='0x604f9c02',stop_before='0x604f9c36',initial_fill=fill,
                native_reset=True,semaphore_model=True,padding_preserved=True,
                scope='Bounded protected clear only; next initializer refresh and full recording-memory lifecycle not executed.')
