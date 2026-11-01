"""Exact output field of api_rec_Set_Filename_Memory for observed contexts 0/1. MIT.

Only the native halfword setter executes. No filesystem or filename counter
contents are supplied, and other fields of the 628-byte structure stay absent.
"""
import argparse
import json
from pathlib import Path
import struct
from dataclasses import replace
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.selector_state import prove_clear

ENTRY,RETURN=0x6004260F,0x602D8B1A
CUSTOM,CUSTOM_RETURN=0x60042622,0x602DA271
FIELD=0xA1C468F2
CANONICAL=FIELD-0x40000000


class FilenameMemory:
    def __init__(self,state,image):
        self.state=state;self.events=[];self.image=image;self.initialized=set()
        self.range_proof=prove_clear(image)
        first=int(self.range_proof['requested_start'],16)
        require(first<=CANONICAL<CANONICAL+628+10<=first+self.range_proof['bulk_bytes'],
                'Recording output is outside the normalized native RAM-clear range')
        require(image[0x603B7A0A-BASE:0x603B7A0A-BASE+28]==b'api_rec_Set_Filename_Memory\0',
                'Recording API label changed')
        label=b'api_rec_Set_Filename_Custom\0'
        require(image[0x603B89E0-BASE:0x603B89E0-BASE+len(label)]==label,'Custom filename API label changed')

    def hooks(self):return {ENTRY,CUSTOM}

    def handle(self):
        s=self.state
        if s.regs['d0'] not in (0,1):return False
        entry=s.regs['pc'];source=None
        if entry==ENTRY and s.regs['mdr']==RETURN and s.regs['d1'] in (0,1):
            offset,size,returned,frame,span=2,2,RETURN,0,19
            expected=struct.pack('<H',s.regs['d1']);kind='memory_flag'
        elif entry==CUSTOM and s.regs['mdr']==CUSTOM_RETURN and s.regs['a0']!=0:
            offset,size,returned,frame,span=8,4,CUSTOM_RETURN,4,28
            source=s.regs['a0']
            try:expected=s.read(source,4)
            except ValueError:return False
            kind='custom_field'
        else:
            return False
        require(s.read(entry,span)==self.image[entry-BASE:entry-BASE+span],'Native recording setter changed')
        context=s.regs['d0'];before=dict(s.regs)
        canonical=CANONICAL-2+628*context+offset;field=canonical+0x40000000
        name=f'filename_memory_output_{context}_{offset}'
        if (context,offset) not in self.initialized:
            for at in (canonical,field):
                require(not any(at<r.address+len(r.data) and r.address<at+size for r in s.regions),
                        'Recording field overlaps existing memory')
            s.regions.extend((Region(name,canonical,b'\xa5'*size,'w',True),
                Region(name+'_uncached',field,b'\xa5'*size,'w',False,name)))
        begin=s.steps;result=s.run({returned},limit=200)
        require(result['status']=='breakpoint' and s.regs['pc']==returned and s.regs['sp']==before['sp']+frame and
                all(s.regs[k]==before[k] for k in SAVED) and s.read(field,size)==expected and
                (source is None or s.read(source,size)==expected),
                'Original filename-memory setter did not write its exact field/return ABI')
        s.regions=[replace(r,permissions='rw') if r.name.startswith('filename_memory_output') else r for r in s.regions]
        self.initialized.add((context,offset))
        self.events.append(dict(entry=hex(entry),kind=kind,context=context,data_hex=expected.hex(),field=hex(field),
            native_instructions=s.steps-begin,only_exact_output_bytes_mapped=size,native_store_and_return=True))
        return True


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    from e120_lab.pipeline_probe import load_helpers
    helpers,_=load_helpers(image)
    state=E120State(image,ENTRY,0,0,regions=[Region('original_copy_helpers',0x47001000,helpers,'rx')])
    model=FilenameMemory(state,image)
    prior={}
    for context,value in ((0,0),(1,1),(0,1),(1,0),(0,0)):
        state.regs=dict(SAVED,pc=0x602D8B13,sp=SP,psw=0x800,d0=context,d1=value)
        result=state.run({ENTRY},limit=2);require(result['status']=='breakpoint','Cannot enter original setter call')
        require(model.handle(),'Observed recording setter was not admitted')
        for other,saved in prior.items():
            if other!=context:require(state.read(FIELD+628*other,2)==saved,'Setter changed another recording context')
        prior[context]=struct.pack('<H',value)
    for context,data in ((0,b'ABCD'),(1,b'WXYZ'),(0,b'PQRS')):
        state.ram('custom_filename_source',0x1FB00000,data,aliases=False)
        state.regs=dict(SAVED,pc=0x602DA26A,sp=SP,psw=0x800,d0=context,a0=0x1FB00000)
        state.run({CUSTOM},limit=2);require(model.handle(),'Custom-field copy was not admitted')
        require(all(state.read(FIELD+628*i,2)==saved for i,saved in prior.items()),'Custom copy changed memory flag')
    require(state.read(FIELD+6+628,4)==b'WXYZ','Updating context zero changed context one custom data')
    refusals=[]
    for key,value in (('d0',2),('d1',2),('mdr',RETURN+1)):
        state.regs=dict(SAVED,pc=0x602D8B13,sp=SP,psw=0x800,d0=0,d1=0)
        state.run({ENTRY},limit=2);state.regs[key]=value
        before=dict(state.regs);payload=state.read(FIELD,2);steps=state.steps
        require(not model.handle() and state.regs==before and state.read(FIELD,2)==payload and state.steps==steps,
                'Unqualified recording context was executed')
        refusals.append(key)
    return dict(passed=True,stock_sha256=sha(stock),cases=model.events,refused_inputs=refusals,
        ram_range=model.range_proof,camera_accessed=False,filesystem_accessed=False,
        limits=['Only observed contexts zero/one and Boolean values from the exact original caller are admitted.',
                'Original setters define only the Boolean halfword and four custom bytes; surrounding recording state remains unmapped.',
                'No capture, filename counter, media state or hardware clear completion is inferred.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/selector_state.py',ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_setter_cases=len(report['cases']))))


if __name__=='__main__':main()
