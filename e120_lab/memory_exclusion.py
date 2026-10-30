"""Scoped exclusion model for the E120 memory manager.

SPDX-License-Identifier: MIT
Opaque saved-mask witness and uncontended/denied hardware gate. No allocator
result, address, task scheduling or pixel operation is modeled.
"""
from e120_lab.lab import require

ENTER=0x60088483
ACQUIRE=0x6007265B
RELEASE=0x6007274E
RESTORE=0x600884CC
GATE=0x1E18001E
WITNESS=0x2400


class MemoryExclusion:
    hooks={ENTER,ACQUIRE,RELEASE,RESTORE}

    def __init__(self,allow_acquire=True):
        self.allow_acquire=allow_acquire
        self.phase=0
        self.events=[]

    def handle(self,state):
        contracts={0:(ENTER,0x6050C134,0),1:(ACQUIRE,0x6050C143,GATE),
                   2:(RELEASE,0x6050C171,GATE),3:(RESTORE,0x6050C179,WITNESS),
                   4:(RESTORE,0x6050C14F,WITNESS)}
        actual=tuple(state.regs[k] for k in ('pc','mdr','d0'))
        require(actual==contracts[self.phase],'Unreviewed memory-manager exclusion call/order/argument')
        if self.phase==1:require(state.regs['d1']==0,'Unreviewed hardware-gate wait policy')
        old=self.phase
        if old==0:result=WITNESS;self.phase=1
        elif old==1:
            result=30 if self.allow_acquire else 0
            self.phase=2 if self.allow_acquire else 4
        elif old==2:result=0;self.phase=3
        else:result=0;self.phase=0
        self.events.append(dict(phase=old,entry=hex(actual[0]),caller_return=hex(actual[1]),
                                argument=hex(actual[2]),modeled_result=hex(result)))
        state.skip_service('Scoped memory-manager exclusion fixture',result)
