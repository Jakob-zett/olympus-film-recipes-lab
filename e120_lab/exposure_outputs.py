"""Admit exact original output copies only after their native writer returns. MIT."""
from dataclasses import replace
import struct
from e120_lab.lab import require,sha
from e120_lab.native_probe import BASE,Region

HELPER=0x47001C8B
COPIES=((0x6058C4D0,0x6058C4D7,0x618A1D40,64),
        (0x6058C4E4,0x6058C4EB,0x618A1D80,58),
        (0x6058C4F8,0x6058C4FF,0x618A1DBA,16))


class ExposureOutputs:
    def __init__(self,state,image):
        self.state=state;self.pending=None;self.events=[]
        for call,returned,destination,size in COPIES:
            require(image[call-BASE:call-BASE+7]==
                    b'\xdd'+struct.pack('<i',HELPER-call)+bytes((0xF0,28)),
                    'Original output-copy call changed')
            name=f'exposure_output_{destination:x}'
            state.regions.append(Region(name,destination,b'\xa5'*size,'w',True))

    def stops(self):
        return {row[0] for row in COPIES}|({self.pending['return_pc']} if self.pending else set())

    def observe(self,pc):
        state=self.state
        if self.pending and pc==self.pending['return_pc']:
            row=self.pending
            require(state.read(row['destination'],row['size'])==row['data'] and
                    all(state.regs[k]==v for k,v in row['saved'].items()),
                    'Original output copy changed data extent or return ABI')
            name=f"exposure_output_{row['destination']:x}"
            state.regions=[replace(region,permissions='rw') if region.name==name else region
                           for region in state.regions]
            self.events.append(dict(destination=hex(row['destination']),bytes=row['size'],
                sha256=sha(row['data']),native_copy_returned=True,readable_only_after_write=True))
            self.pending=None
            return True
        match=next((row for row in COPIES if row[0]==pc),None)
        if match:
            require(self.pending is None,'Nested output copy')
            _,returned,destination,size=match
            require(state.regs['a0']==destination and state.regs['d0']==size,
                    'Output copy no longer has reviewed destination/extent')
            self.pending=dict(return_pc=returned,destination=destination,size=size,
                data=state.read(state.regs['a1'],size),
                saved={key:state.regs[key] for key in ('sp','d2','d3','a2','a3')})
            result=state.run(set(),limit=1)
            require(result['status']=='instruction_limit','Cannot enter native output copy')
            return True
        return False
