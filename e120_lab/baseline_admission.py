"""Native admission boundaries for baseline creation, with vendor code absent. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import complete_bundle as bundle,preset_publication as pub

REQUEST=0x1C960000


def run(stock,directory):
    _,blocks=select_e120(stock)
    code,symbols,_,_=bundle.build(blocks[0].payload,directory)
    cases=[('extent',{},None,None,1115,0x800),
           ('null_owner',{'a0':0},None,None,1116,0x800),
           ('null_request',{'a1':0},None,None,1116,0x800),
           ('unaligned_owner',{'a0':pub.OWNER+1},None,None,1116,0x800),
           ('unaligned_request',{'a1':REQUEST+1},None,None,1116,0x800),
           ('irq_disabled',{},None,None,1116,0)]
    for name,offset,value in (
        ('current',14648,struct.pack('<I',0x43000000)),
        ('staging',14652,struct.pack('<I',0x43000000)),
        ('auxiliary',14656,struct.pack('<I',0x43000000)),
        ('users',14668,b'\x01\x00')):
        cases.append((name,{},(offset,value),None,1116,0x800))
    for name,offset,value in (
        ('mode_prefix',8,b'\x01\x00'),('mode',10,b'\x05\x00'),
        ('kind',16,b'\x03'),('format',28,b'\x02\x03'),
        ('color_space',1063,b'\x02'),('private_pointer',960,struct.pack('<I',0x43000000))):
        cases.append((name,{},None,(offset,value),1116,0x800))
    rows=[]
    for name,registers,owner_edit,request_edit,size,flags in cases+[('valid_requires_native',{},None,None,1116,0x800)]:
        owner=bytearray(pub.OWNER_SIZE)
        request=bytearray(1116);struct.pack_into('<H',request,10,3);struct.pack_into('<H',request,28,0x200)
        if owner_edit:
            offset,value=owner_edit;owner[offset:offset+len(value)]=value
        if request_edit:
            offset,value=request_edit;request[offset:offset+len(value)]=value
        args=dict(a0=pub.OWNER,a1=REQUEST,d0=size,psw=flags);args.update(registers)
        s=E120State(b'',symbols['preset_baseline'],0xF0,96,args,[
            Region('linked_module',bundle.EXTENSION,code,'rx'),
            Region('owner',pub.OWNER,bytes(owner),'rw',True),
            Region('request',REQUEST,bytes(request),'r')])
        s.regions=[r for r in s.regions if r.name!='main']
        result=s.run({CALLER+7},limit=1000)
        if name=='valid_requires_native':
            require(result['status']=='memory_fault' and result['fault']['access']=='execute' and
                    result['fault']['address']==0x604B8098,'Valid input bypassed original selectors')
            row=dict(case=name,expected_fault=result['fault'])
        else:
            require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and
                    s.regs['sp']==SP and s.regs['d0']==0x9EC2 and s.regs['a0']==0 and
                    all(s.regs[k]==v for k,v in SAVED.items()),f'Admission/ABI failed: {name}')
            row=dict(case=name,status='0x9ec2',abi_preserved=True)
        require(s.read(pub.OWNER,pub.OWNER_SIZE)==owner and s.read(REQUEST,1116)==request,
                f'Admission changed owner/request: {name}')
        rows.append(dict(row,owner_and_request_unchanged=True,native_instructions=s.steps))
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(code),cases=rows,
        original_code_mapped=False,camera_accessed=False,
        scope='Admission/ABI only; successful native construction and processing are covered by complete_bundle_functional.',
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/asm/preset_baseline.s',Path(bundle.__file__),ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out/'build')
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']))))


if __name__=='__main__':main()
