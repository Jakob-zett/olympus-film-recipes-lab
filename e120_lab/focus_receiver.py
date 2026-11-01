"""Native receiver contract for the observed focus-ring update RPC. MIT.

Routing and required Take snapshot are qualified without a lens response or
fabricated successful command completion.
"""
import argparse
import json
from pathlib import Path
import struct
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,CALLER,Region,ENGINE
from e120_lab.runtime import E120State

PACKET,OUTPUT=0x1F880000,0x1F890000
CONTEXT,TABLE,HANDLER=0x61844144,0x601C8CAC,0x6021B143


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(struct.unpack_from('<H',image,0x600410BC-BASE)[0]==0x68 and
            struct.unpack_from('<I',image,TABLE-BASE+0x16*4)[0]==HANDLER,
            'Original focus queue/dispatch binding changed')
    s=E120State(image,0x601C79E0,0,0)
    s.regs=dict(SAVED,pc=0x601C79E0,sp=SP,psw=0x800,a2=PACKET)
    result=s.run({0x6006932D},limit=50)
    require(result['status']=='breakpoint' and s.regs['d0']==0x68 and s.regs['d1']==0xffffffff and
            s.regs['mdr']==0x601C8682 and struct.unpack('<2I',s.read(s.regs['a0'],8))==(PACKET,16),
            'Original receive wrapper changed queue/buffer/timeout')
    routes=[]
    for command in (0x15,0x16,0x17,66):
        s=E120State(image,0x601C7A74,0,0,regions=[
            Region('declared_request',PACKET,struct.pack('<4I',0x1234,0x5678,command,0x43000000),'r')])
        s.write(SP+24,struct.pack('<I',CONTEXT))
        s.regs=dict(SAVED,pc=0x601C7A74,sp=SP,psw=0x800,d3=PACKET,a3=PACKET+8)
        result=s.run({0x601C7A8A,0x601C7A8C},limit=30)
        require(result['status']=='breakpoint','Native Take dispatch did not reach its boundary')
        if command<66:
            target=struct.unpack_from('<I',image,TABLE-BASE+4*command)[0]
            require(s.regs['pc']==0x601C7A8A and s.regs['a2']==target and
                    s.regs['a0']==PACKET and s.regs['a1']==CONTEXT,'Native dispatch arguments differ')
            require((target==HANDLER)==(command==0x16),'Adjacent command aliases focus handler')
            routes.append(dict(command=command,handler=hex(target)))
        else:
            require(s.regs['pc']==0x601C7A8C and s.regs['d0']==0x4B01,'Invalid command entered a handler')
            routes.append(dict(command=command,status='0x4b01',handler=None))
    gates=[]
    for flags in (0,8,0x28,0xA8):
        s=E120State(image,HANDLER,0,0,{'a0':0x43000000,'a1':CONTEXT,'psw':0x800},[
            Region('declared_take_flags',CONTEXT,struct.pack('<I',flags),'r')])
        result=s.run({0x6021C921,0x6021EE79},limit=50)
        expected=0x6021C921 if flags==0 else 0x6021EE79
        require(result['status']=='breakpoint' and s.regs['pc']==expected,'Focus handler readiness path differs')
        gates.append(dict(take_flags=hex(flags),next_original_entry=hex(expected),
                          caller_payload_unmapped=True,handler_completed=False))
    copies=[]
    for a,b in ((0,0),(1,0),(0,1),(1,1)):
        source=bytes((i*7+3)&255 for i in range(142))
        s=E120State(image,0x6021C945,0x30,8,{'a0':OUTPUT+4,'a1':CONTEXT,'psw':0x800},[
            Region('declared_take_snapshot',CONTEXT+4,source,'r'),
            Region('declared_extra_flags',CONTEXT+181,bytes((a,b)),'r'),
            Region('snapshot_destination',OUTPUT,b'\xa5'*150,'rw',True)])
        result=s.run({CALLER+7},limit=1000)
        require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
                all(s.regs[k]==v for k,v in SAVED.items()),'Native Take snapshot copy lost ABI')
        expected=bytearray(source)
        word=struct.unpack_from('<H',source,2)[0]|(0x8000 if a else 0)|(0x4000 if b else 0)
        struct.pack_into('<H',expected,2,word)
        require(s.read(OUTPUT,150)==b'\xa5'*4+expected+b'\xa5'*4 and
                s.read(CONTEXT+4,142)==source,'Snapshot copy changed unrelated bytes')
        copies.append(dict(flags=[a,b],copied_bytes=142,output_sha256=sha(expected),source_and_guards_preserved=True))
    return dict(passed=True,stock_sha256=sha(stock),task_entry='0x601c79d3',queue='0x68',
        dispatcher_table=hex(TABLE),routing=routes,handler_gates=gates,native_snapshot_copies=copies,
        next_apply_entry='0x6021c21d',original_snapshot_required=True,
        full_handler_completed=False,reply_delivered=False,camera_accessed=False,
        limits=['The command payload pointer is not read by the initial handler; its stale word is not a focus direction.',
                'Even the zero-flags case proceeds to an update built from 142 bytes of Take state, plus two flags.',
                'Synthetic snapshot patterns prove copying only, not valid operating-camera settings.',
                'Lens/control synchronization, actual Take state, final reply and full Myset completion remain unproved.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
             ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,routes=len(report['routing']),snapshot_cases=len(report['native_snapshot_copies']),reply_delivered=False)))


if __name__=='__main__':main()
