"""Bounded E120 message-400 contract probe; no queue delivery or camera access. MIT."""
import argparse,json,struct
from pathlib import Path
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State

SENDER=0x6023D243; SENDER_END=0x6023D2C3; MALLOC=0x600233DF; QUEUE=0x601C85C3
HANDLER=0x605AEEB3; GETTER=0x605B49AF
MODE=0x6184831C; SUB=0x61848334; FLAGS=0x61848338
BYTE36=0x618AA1A4; BYTE37=0x618AA1BC
ALLOC=0x1F500000; DEST=0x1F501000

def sender_case(image,mode,sub,flags):
    s=E120State(image,SENDER,0x20,24,regions=[
        Region('sender_code',SENDER,image[SENDER-BASE:SENDER_END-BASE],'rx'),
        Region('sender_constants',0x600410B6,image[0x600410B6-BASE:0x600410CA-BASE],'r'),
    ])
    s.regions=[r for r in s.regions if r.name!='main']
    s.ram('mode_source',MODE,struct.pack('<I',mode),aliases=False)
    s.ram('sub_source',SUB,struct.pack('<H',sub),aliases=False)
    s.ram('flags_source',FLAGS,struct.pack('<I',flags),aliases=False)
    s.write(CALLER,b'\xdd'+struct.pack('<i',SENDER-CALLER)+bytes((0x20,24)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=0)
    r=s.run({MALLOC},limit=5000);require(r['status']=='breakpoint' and s.regs['pc']==MALLOC,'Sender did not reach malloc')
    require(s.regs['d0']==40,'Sender requested an unexpected allocation size')
    guard=b'\xc3'*16
    s.ram('message_400',ALLOC-16,guard+b'\xa5'*40+guard,aliases=False)
    s.skip_service('one 40-byte malloc only',0);s.regs['a0']=ALLOC
    r=s.run({QUEUE},limit=5000)
    require(r['status']=='breakpoint' and s.regs['pc']==QUEUE,'Sender did not stop at first queue call')
    packet=s.read(ALLOC,40)
    expected=bytearray(b'\xa5'*40);expected[36]=2 if mode==2 and sub==2 else 1 if mode==2 else 3 if flags&0x100 else 1;expected[37]=1 if flags&0x2000 else 0
    require(packet==bytes(expected),'Sender packet bytes differ')
    require(s.read(ALLOC-16,16)==guard and s.read(ALLOC+40,16)==guard,'Allocation guards changed')
    envelope=s.read(s.regs['a0'],16);words=struct.unpack('<4I',envelope)
    expected_w0=struct.unpack_from('<H',image,0x600410C6-BASE)[0]
    require(s.regs['d0']==101 and s.regs['d1']==16 and s.regs['a1']==0xffffffff and
            words==(expected_w0,11,0x400,ALLOC),'Queue envelope differs')
    return dict(mode=mode,submode=sub,flags=hex(flags),packet_hex=packet.hex(),
        byte36=packet[36],byte37=packet[37],queue_regs={k:hex(s.regs[k]) for k in ('d0','d1','a0','a1','d2','d3')},
        envelope_words=[hex(x) for x in words],
        malloc_requested_bytes=40,allocation_guards_unchanged=True,
        only_packet_bytes_36_37_changed=True,queue_envelope_checked=True,
        packet_pointer=hex(ALLOC),malloc_entry=hex(MALLOC),queue_entry=hex(QUEUE),
        native_instructions=s.steps,queue_delivered=False)

def handler_case(image,packet):
    s=E120State(image,HANDLER,0x20,16,regions=[
        Region('handler_code',HANDLER, image[HANDLER-BASE:0x605AEED5-BASE],'rx'),
        Region('packet',ALLOC,packet,'r'),Region('handler_destination',DEST,b'\xa5'*32,'rw',True),
    ])
    s.regions=[r for r in s.regions if r.name!='main']
    s.ram('message_globals',BYTE36,b'\xa5',aliases=False);s.ram('message_flag',BYTE37,b'\xa5',aliases=False)
    s.write(CALLER,b'\xdd'+struct.pack('<i',HANDLER-CALLER)+bytes((0x20,16)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=DEST,a1=ALLOC)
    r=s.run({0x605AEEC6},limit=5000)
    require(r['status']=='breakpoint' and s.regs['pc']==0x605AEEC6,'Handler prefix boundary differs')
    require(s.read(BYTE36,1)==packet[36:37] and s.read(BYTE37,1)==packet[37:38], 'Handler stores differ')
    require(s.read(DEST,32)==b'\xa5'*32,'Handler prefix changed its destination before the branch')
    return dict(status=r['status'],fault=r.get('fault'),prefix_reached=True,prefix_pc=hex(s.regs['pc']),
      stored_byte36=s.read(BYTE36,1).hex(),stored_byte37=s.read(BYTE37,1).hex(),
      destination_prefix=s.read(DEST,4).hex(),native_instructions=s.steps)

def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    cases=[]
    for mode,sub,flags in ((2,2,0),(2,1,0),(1,0,0),(1,0,0x100),(2,2,0x2000),(1,0,0x2100)):
        row=sender_case(image,mode,sub,flags); row['handler_prefix']=handler_case(image,bytes.fromhex(row['packet_hex'])); cases.append(row)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),cases=cases,
      camera_accessed=False,firmware_exported=False,queue_delivered=False,full_myset_returned=False,getter_executed=False,
      limits=['Only sender through first queue call and handler prefix 0x605aeeb3..0x605aeec6 are run.',
              'No queue, RTOS acknowledgement, task lifetime, or successful getter is modeled.',
              'Multiple source cases establish only the local packet-byte contract.'],
      source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
        (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})

def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'new output required');a.out.mkdir(parents=True);r=run(a.stock.read_bytes());(a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'passed':True,'cases':len(r['cases']),'queue_delivered':False}))
if __name__=='__main__':main()
