"""Bounded native display-command routing, color handler and reply construction. MIT.

Task prefilters, physical registers and queue transport remain explicit scope
boundaries. No complete display-task execution or actual reply delivery.
"""
import argparse
import json
from pathlib import Path
import struct
from unittest.mock import patch
from contextlib import nullcontext
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import pipeline_probe as pipeline
import penf_emulator

DISPATCH,TABLE=0x602E3D46,0x603C2CA8
CASE,HANDLER=0x602E43FB,0x602F3B29
PAYLOAD=0x1F800000


def run(stock,engine=None):
    _,blocks=select_e120(stock);image=blocks[0].payload
    selected=Path(engine).resolve() if engine else ENGINE
    before=sha(selected.read_bytes())
    routing=[];handlers=[];replies=[]
    with patch.object(penf_emulator,'ENGINE',selected) if engine else nullcontext():
        # The receive binding executes its original queue-ID load and arguments.
        s=E120State(b'',0x602E3BE0,0,0,regions=[
            Region('receive_prefix',0x602E3BE0,image[0x602E3BE0-BASE:0x602E3BF2-BASE],'rx'),
            Region('original_queue_identifier',0x60041110,image[0x60041110-BASE:0x60041112-BASE],'r')])
        s.regions=[r for r in s.regions if r.name!='main']
        s.write(SP+16,struct.pack('<I',SP+76));s.write(SP+76,struct.pack('<2I',SP+60,16))
        s.regs=dict(SAVED,pc=0x602E3BE0,sp=SP,psw=0x800)
        r=s.run({0x602E3BEB},limit=20)
        require(r['status']=='breakpoint' and (s.regs['d0'],s.regs['d1'],s.regs['a0'])==
                (0x92,0xffffffff,SP+76),'Receiver queue binding differs')
        entries=struct.unpack_from('<44I',image,TABLE-BASE)
        require(entries[26]==CASE and struct.unpack_from('<I',image,0x60039D7C-BASE)[0]==0x602E3B97,
                'Original command table or task-entry reference differs')
        for command in (0x1A,0x1B,0x1C):
            s=E120State(image,DISPATCH,0,0)
            s.write(SP+68,struct.pack('<2I',command,PAYLOAD))
            s.regs=dict(SAVED,pc=DISPATCH,sp=SP,psw=0x800,d2=0,d3=1)
            r=s.run(set(entries)|{0x602E448A},limit=30)
            require(r['status']=='breakpoint' and s.regs['pc']==entries[command-1],
                    'Original dispatch selected wrong command case')
            row=dict(command=hex(command),case=hex(s.regs['pc']))
            if command==0x1B:
                r=s.run({HANDLER},limit=10)
                require(r['status']=='breakpoint' and s.regs['a0']==PAYLOAD and s.regs['mdr']==0x602E4404,
                        'Color command did not forward its original payload')
                row['handler']=hex(HANDLER)
            else:require(s.regs['pc']!=CASE,'Adjacent command entered color-mode handler')
            routing.append(row)
        helpers,_=pipeline.load_helpers(image)
        for active,mode,format_word in ((0,2,None),(1,1,16),(1,2,16),(1,2,0)):
            regions=[Region('handler',HANDLER,image[HANDLER-BASE:0x602F3B3E-BASE],'rx'),
                Region('active_getter',0x602E47F9,image[0x602E47F9-BASE:0x602E4802-BASE],'rx'),
                Region('declared_display_active',0xA1C19FB8,struct.pack('<I',active),'r')]
            if active:
                regions.extend((Region('color_apply',0x602F1833,image[0x602F1833-BASE:0x602F18A0-BASE],'rx'),
                    Region('update_control',0x602F5FB6,image[0x602F5FB6-BASE:0x602F5FDD-BASE],'rx'),
                    Region('color_register_writer',0x602F71FE,image[0x602F71FE-BASE:0x602F7223-BASE],'rx'),
                    Region('original_helpers',0x47001000,helpers,'rx'),
                    Region('request_word',PAYLOAD,struct.pack('<I',mode),'r'),
                    Region('declared_format_word',0xA1C1C274,struct.pack('<I',format_word),'r'),
                    Region('modeled_display_control',0x9C000004,struct.pack('<2I',0x11000000,0x22000000),'rw',True),
                    Region('modeled_color_registers',0x9C000288,b'\xa5'*16,'w',True)))
            s=E120State(b'',HANDLER,0x20,8,{'a0':PAYLOAD,'psw':0x800},regions)
            s.regions=[r for r in s.regions if r.name!='main']
            result=s.run({CALLER+7},limit=5000)
            require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
                    all(s.regs[k]==v for k,v in SAVED.items()),'Original color handler ABI/fault differs')
            row=dict(active=active,mode=mode,format_word=format_word,instructions=s.steps,
                     return_d0=hex(s.regs['d0']),handler_completed=True)
            if active:
                expected=(256,0x14000,0x1300000,273) if mode==1 else (0,0,0,0)
                require(struct.unpack('<4I',s.read(0x9C000288,16))==expected,'Native color-register values differ')
                bits=32 if format_word==16 else 96
                require(struct.unpack('<2I',s.read(0x9C000004,8))==(0x11000000|bits,0x22000000|bits),
                        'Native update controls lost unrelated bits')
                row.update(register_words=list(expected),control_or_mask=hex(bits),mmio_is_surrogate=True)
            else:row['payload_and_mmio_unmapped']=True
            handlers.append(row)
        # Conditional on the original dispatcher admitting the request and
        # producing status zero; this is not delivery or physical success.
        for token in (0,0x1234):
            s=E120State(image,0x602E44D9,0,0)
            s.write(SP+60,struct.pack('<4I',token,0x5678,0x1B,PAYLOAD))
            s.write(SP+24,struct.pack('<2I',SP+152,SP+140))
            s.write(SP+140,b'\xa5'*20)
            s.regs=dict(SAVED,pc=0x602E44D9,sp=SP,psw=0x800,d2=0)
            result=s.run({0x602E4509,0x602E455B},limit=100)
            require(result['status']=='breakpoint','Original reply builder failed')
            if token:
                require(s.regs['pc']==0x602E4509 and (s.regs['d0'],s.regs['d1'],s.regs['a0'])==
                        (token,0xffffffff,SP+152) and struct.unpack('<2I',s.read(SP+152,8))==(SP+140,12),
                        'Native reply queue/descriptor differs')
                require(s.read(SP+140,12)==b'\0\0\xa5\xa5'+struct.pack('<2I',0x5678,PAYLOAD),
                        'Native reply payload differs')
            else:require(s.regs['pc']==0x602E455B,'Missing reply token was sent')
            replies.append(dict(declared_reply_token=hex(token),send_requested=bool(token),transport_executed=False))
    require(sha(selected.read_bytes())==before,'Engine changed during receiver probe')
    key=str(selected.relative_to(ROOT)) if selected.is_relative_to(ROOT) else str(selected)
    return dict(passed=True,stock_sha256=sha(stock),queue_id='0x92',task_entry='0x602e3b97',
        task_entry_reference='0x60039d7c',routing=routing,handlers=handlers,replies=replies,
        full_task_executed=False,queue_transport_executed=False,camera_accessed=False,
        limits=['Receive frame and post-prefilter dispatcher conditions are explicit fixtures; full task startup/prefilters do not execute.',
                'Display-active, format and register contents are declared scenarios, not measured camera values.',
                'Native handler writes are captured in surrogate MMIO; no physical display/pixel claim.',
                'Reply construction is native but conditional on status zero; no reply was delivered to the Myset sender.'],
        source_sha256={**{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
             ROOT/'e120_lab/pipeline_probe.py',ROOT/'tools/penf_boot_emulator.py')},key:before})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes(),args.engine);args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,handlers=len(report['handlers']),queue_transport_executed=False)))


if __name__=='__main__':main()
