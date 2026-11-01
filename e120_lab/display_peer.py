"""Strict, modeled RPC transport with native display dispatch/handler/reply. MIT.

Only the observed display-color call is admitted. The original transport,
journal and task prefilters are not executed. Ready-display state and MMIO
are explicit fixtures. A reply is constructed by stock code, never a generic OK.
"""
import struct
from e120_lab.lab import require,sha
from e120_lab.native_probe import SAVED
from e120_lab.display_receiver import DISPATCH,TABLE,CASE,HANDLER

RPC,RETURN=0x602CA62C,0x602C4F1A
POLL,POLL_RETURN=0x602CA4A5,0x602C91C7
AUX_BASE,AUX_SP=0x1FA00000,0x1FA08000
REPLY_TOKEN,SENDER_TOKEN=0x1234,0x5678


class DisplayPeer:
    def __init__(self,state,image,*,quiet_input=False):
        self.state=state;self.events=[];self.rejected=[];self.active=False
        self.quiet_input=quiet_input;self.poll_events=[]
        require(struct.unpack_from('<I',image,TABLE-0x60021020+26*4)[0]==CASE,
                'Display command table changed')
        require(image[0x602CA536-0x60021020:0x602CA53C-0x60021020]==bytes.fromhex('8fffaafec867') and
                image[0x602CA5A1-0x60021020:0x602CA5A5-0x60021020]==bytes.fromhex('8cdff038'),
                'Original empty-poll tail changed')
        # This declared receiver context exists before the sender starts.
        state.ram('display_peer_stack',AUX_BASE,b'\xa5'*0x10000,aliases=False)
        state.ram('declared_display_ready',0xA1C19FB8,struct.pack('<I',1))
        state.ram('declared_display_format',0xA1C1C274,struct.pack('<I',16))
        state.ram('modeled_display_control',0x9C000004,struct.pack('<2I',0x11000000,0x22000000),aliases=False)
        state.ram('modeled_display_color',0x9C000288,b'\xa5'*16,aliases=False)

    def hooks(self):return {RPC}|({POLL} if self.quiet_input else set())

    def handle_poll(self):
        s=self.state;pointer=s.regs['a0']
        if not self.quiet_input or self.active or s.regs['pc']!=POLL or s.regs['mdr']!=POLL_RETURN:
            return False
        if pointer!=s.regs['sp']+72:return False
        words=struct.unpack('<5I',s.read(pointer,20))
        if words!=(6,0,12,0,pointer+20):return False
        before=s.read(pointer,32);stack=s.regs['sp'];start=s.steps
        # Explicit no-input scenario: an empty nonblocking receive yields the
        # reviewed -2 internal outcome. Execute the ORIGINAL wrapper tail, which
        # returns -1 and leaves the caller's initialized received-length zero.
        # RTOS receive, journal semaphore and diagnostics are outside this model.
        s.regs['d2']=0xfffffffe;s.regs['pc']=0x602CA536
        result=s.run({POLL_RETURN},limit=30)
        require(result['status']=='breakpoint' and s.regs['pc']==POLL_RETURN and
                s.regs['sp']==stack+56 and s.regs['d0']==0xffffffff and s.read(pointer,32)==before,
                'Original empty-poll continuation changed its result or caller data')
        self.poll_events.append(dict(queue=6,timeout=0,capacity=12,bytes_received=0,
            result='0xffffffff',native_empty_tail=True,native_instructions=s.steps-start,
            input_queue_explicitly_empty=True,rtos_and_journal_modeled=True))
        return True

    def admission(self):
        s=self.state
        if self.active or s.regs['pc']!=RPC or s.regs['mdr']!=RETURN:return None
        if (s.regs['d0'],s.regs['d1'])!=(0x92,0x1B):return None
        pointer=s.regs['a0']
        if pointer&3 or pointer!=s.regs['sp']+36:return None
        try:data=s.read(pointer,4)
        except ValueError:return None
        mode=struct.unpack('<I',data)[0]
        return (pointer,data,mode) if mode in (1,2) else None

    def handle(self):
        if self.state.regs['pc']==POLL:
            handled=self.handle_poll()
            if not handled:self.rejected.append({key:hex(self.state.regs[key]) for key in ('pc','mdr','a0')})
            return handled
        s=self.state;request=self.admission()
        if request is None:
            self.rejected.append({key:hex(s.regs[key]) for key in ('pc','mdr','d0','d1','a0')})
            return False
        pointer,data,mode=request;sender=dict(s.regs)
        frame_start=sender['sp']-128;frame=s.read(frame_start,256)
        before_controls=struct.unpack('<2I',s.read(0x9C000004,8));start=s.steps
        self.active=True
        try:
            # Native receiver stack layout; the packet itself retains the actual
            # sender-owned payload pointer while that caller remains suspended.
            s.write(AUX_SP+60,struct.pack('<4I',REPLY_TOKEN,SENDER_TOKEN,0x1B,pointer))
            s.write(AUX_SP+24,struct.pack('<2I',AUX_SP+152,AUX_SP+140))
            s.write(AUX_SP+140,b'\xa5'*20)
            s.regs=dict(SAVED,pc=DISPATCH,sp=AUX_SP,psw=0x800,d2=0,d3=1)
            result=s.run({HANDLER},limit=100)
            require(result['status']=='breakpoint' and s.regs['pc']==HANDLER and
                    s.regs['a0']==pointer,'Original dispatcher lost the borrowed payload')
            # Continue the same native task excerpt through the complete handler
            # and its actual common reply branch. Do not set its status in Python.
            result=s.run({0x602E4509,0x602E455B},limit=5000)
            require(result['status']=='breakpoint' and s.regs['pc']==0x602E4509 and
                    (s.regs['d0'],s.regs['d1'],s.regs['a0'])==(REPLY_TOKEN,0xffffffff,AUX_SP+152),
                    f'Native display handler/reply failed: {result.get("fault")}')
            descriptor=struct.unpack('<2I',s.read(AUX_SP+152,8))
            require(descriptor==(AUX_SP+140,12),'Native reply descriptor changed')
            reply=s.read(*descriptor)
            require(reply[4:]==struct.pack('<2I',SENDER_TOKEN,pointer),'Native reply identity does not match request')
            status=struct.unpack_from('<H',reply)[0]
            require(status==0,'Color-mode handler produced an unreviewed reply class')
            words=struct.unpack('<4I',s.read(0x9C000288,16))
            expected=(256,0x14000,0x1300000,273) if mode==1 else (0,0,0,0)
            require(words==expected and struct.unpack('<2I',s.read(0x9C000004,8))==
                    tuple(value|32 for value in before_controls),'Native display side effects differ')
            require(s.read(pointer,4)==data and s.read(frame_start,256)==frame,
                    'Receiver modified the borrowed payload or sender frame')
            event=dict(queue='0x92',command='0x1b',mode=mode,payload_pointer=hex(pointer),
                reply_hex=reply.hex(),status=status,register_words=list(words),native_instructions=s.steps-start,
                borrowed_input_preserved=True,separate_receiver_stack=True,
                native_dispatch_handler_and_reply=True,task_prefilters_assumed_admitted=True,
                transport_and_journal_modeled=True,physical_mmio=False)
        finally:
            self.active=False;s.regs=sender
        # Exact RPC boundary only. The status comes from the stock reply packet.
        s.skip_service('Display RPC transport/journal modeled; native color handler and reply builder executed',status)
        self.events.append(event)
        return True
