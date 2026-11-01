"""Admit unmapped, literal RAM outputs only after the original store executes. MIT.

No zero-filled input memory, indirect stores, MMIO or permission relaxation.
The range is the pinned E120 startup bulk-clear request; each exact instruction
and resulting value is recorded. This is RAM availability, not camera state.
"""
import struct
from dataclasses import replace
from e120_lab.lab import require
from e120_lab.native_probe import BASE,Region
from e120_lab.pool_startup import prove


class NativeFirstWrite:
    def __init__(self,state,image,limit=64):
        self.state=state;self.image=image;self.events=[];self.limit=limit
        self.range_proof=prove(image)
        self.low=int(self.range_proof['requested_start'],16)
        self.high=self.low+self.range_proof['bulk_bytes']

    def admit(self,result):
        s=self.state;fault=result.get('fault') or {}
        if result.get('status')!='memory_fault' or fault.get('access')!='write':return False
        pc=s.regs['pc']
        if fault.get('pc')!=pc or not BASE<=pc<=BASE+len(self.image)-6:return False
        code=self.image[pc-BASE:pc-BASE+6]
        if code[0]!=0xFC or not 0x80<=code[1]<=0x8F or s.read(pc,6)!=code:return False
        kind=code[1]&3;size=(4,4,1,2)[kind]
        address=struct.unpack_from('<I',code,2)[0]
        if fault.get('address')!=address or fault.get('size')!=size or address%size:return False
        canonical=address-0x40000000 if 0xA0000000<=address<0xC0000000 else address
        if not self.low<=canonical or canonical+size>self.high:return False
        locations=(canonical,canonical+0x40000000)
        if any(at<r.address+len(r.data) and r.address<at+size for r in s.regions for at in locations):return False
        require(len(self.events)<self.limit,'Bounded first-write limit reached; review required')
        register=('a' if kind==0 else 'd')+str((code[1]>>2)&3)
        value=s.regs[register]&((1<<(size*8))-1)
        before=dict(s.regs);name=f'native_first_write_{canonical:x}'
        s.regions.extend((Region(name,canonical,b'\xa5'*size,'w',True),
                          Region(name+'_uncached',canonical+0x40000000,b'\xa5'*size,'w',False,name)))
        step=s.run(set(),limit=1)
        require(step['status']=='instruction_limit' and s.regs['pc']==pc+6 and
                all(s.regs[k]==v for k,v in before.items() if k!='pc') and
                s.read(canonical,size)==value.to_bytes(size,'little'),
                'Original absolute store did not produce the reviewed RAM output')
        s.regions=[replace(r,permissions='rw') if r.name in (name,name+'_uncached') else r for r in s.regions]
        self.events.append(dict(pc=hex(pc),opcode=code.hex(),address=hex(address),canonical=hex(canonical),
            bytes=size,source_register=register,value=hex(value),native_store_executed=True,
            became_readable_after_write=True))
        return True
