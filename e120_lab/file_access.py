"""E120 read-only FILECLBK wrapper/dispatch contracts in bounded emulator RAM. MIT.

Task identity, transport delivery, file-open and file-data reads are explicit
models. Native wrappers, router, handle-list validation, seek/tell and read-only
close run. No filesystem, card, mount, update or physical I/O is performed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State

OPEN,CLOSE,READ,TELL,SEEK = 0x60564829,0x60564832,0x605649BB,0x60564A4A,0x60564AB4
ROUTER,TRANSPORT,TASK = 0x60564414,0x6006D2DA,0x60031BE2
ALLOC,FREE,TRACE = 0x6002347B,0x600234BA,0x605696E3
DIAGNOSTIC = 0x60569E38
LOW_OPEN,LOW_READ = 0x60570DC0,0x60571FB1
PATH,MODE,BUFFER,PACKET,MESSAGE,NODE,HANDLE = (0x1CA00000,0x1CA00100,0x1CA01000,
    0x1CA10000,0x1CA20000,0x1CA21000,0x1CA22000)
SERVICE_STACK,SERVICE_SP = 0x1CB00000,0x1CB08000
LIST = 0x618A17CC
OPS = {0x10001:'open',0x10002:'close',0x10005:'read',0x10007:'tell',0x10008:'seek'}
TRANSPORT_RETURNS = {0x10001:0x6056575C,0x10002:0x60564875,0x10005:0x60564A11,
                     0x10007:0x60564A8D,0x10008:0x60564B01}
ALLOC_RETURNS = {0x6056485D,0x605649EE,0x60564A75,0x60564AE3}
FREE_RETURNS = {0x60564883,0x60564A1F,0x60564A9B,0x60564B0F,
                0x6056488E,0x60564A2A,0x60564AA6,0x60564B1A}


class FilePeer:
    def __init__(self,image,data):
        self.image,self.data = image,data
        self.s = E120State(b'',OPEN,0,4)
        self.s.regions = [r for r in self.s.regions if r.name != 'main']
        # Exact original function windows plus their literal dispatch table.
        windows = ((0x6056480E,0x60564B28),(0x6056570C,0x605657E0),
            (0x6056FBDF,0x6056FC07),(0x60564414,0x605645AA),
            (0x60569DF0,0x60569E38),(0x6057024A,0x605704E0),
            (0x6057226D,0x6057236C),(0x60571318,0x60571553),(0x60572686,0x6057268F))
        for start,end in windows:self.s.regions.append(Region(f'native_{start:x}',start,image[start-BASE:end-BASE],'rx'))
        for start,size in ((0x60040C52,2),(0x60041030,2),(0x6062B1F4,19*4),(0x6062B1E8,9)):
            self.s.regions.append(Region(f'constant_{start:x}',start,image[start-BASE:start-BASE+size],'r'))
        require(struct.unpack_from('<H',image,0x60040C52-BASE)[0] == 17 and
                struct.unpack_from('<H',image,0x60041030-BASE)[0] == 34,'Filesystem task/queue IDs differ')
        self.s.regions.append(Region('cpu_zero',0x8050,bytes(4),'r'))
        self.s.ram('path',PATH,b'C:\\OLYLAB\\BANK.E1B\0',aliases=False)
        self.s.ram('read_only_mode',MODE,b'r\0',aliases=False)
        self.s.ram('destination',BUFFER,b'\xa5'*4096,aliases=False)
        self.s.ram('router_message',MESSAGE,bytes(16),aliases=False)
        self.s.ram('service_stack',SERVICE_STACK,bytes(0x10000),aliases=False)
        # Declared file-backend state: one registered slot, initially unopened.
        self.s.ram('file_list',LIST,struct.pack('<3I',1,NODE,NODE),aliases=False)
        self.s.ram('file_list_node',NODE,struct.pack('<4I',0,0,0,HANDLE),aliases=False)
        self.s.ram('modeled_file_descriptor',HANDLE,bytes(512),aliases=False)
        self.s.ram('filesystem_error_word',0x618A19E0,bytes(4),aliases=False)
        self.packet_live = False
        self.events = []
        self.route_events = []

    def word(self,address):return struct.unpack('<I',self.s.read(address,4))[0]

    def cstring(self,address,limit=96):
        result = bytearray()
        for i in range(limit):
            byte = self.s.read(address+i,1)[0]
            if byte == 0:return bytes(result)
            result.append(byte)
        raise ValueError('Unterminated filesystem string')

    def backend(self,command):
        s = self.s
        if command == 0x10001:
            require(s.regs['pc'] == LOW_OPEN and s.regs['mdr'] == 0x6056445D and
                    s.regs['d0'] == 0 and self.cstring(s.regs['a1']) == b'r' and
                    self.cstring(s.regs['a0']) == b'C:\\OLYLAB\\BANK.E1B','Unreviewed read-only open dispatch')
            found = self.data is not None
            if found:
                descriptor = bytearray(512)
                struct.pack_into('<H',descriptor,0,1)
                struct.pack_into('<I',descriptor,268,len(self.data))
                struct.pack_into('<I',descriptor,312,1)  # read-only, no dirty/write flags
                struct.pack_into('<I',descriptor,492,512) # static backend-buffer scenario
                s.write(HANDLE,descriptor)
            s.skip_service('Modeled file-open result; no filesystem operation',0)
            s.regs['a0'] = HANDLE if found else 0
            self.route_events.append(dict(operation='open',backend_modeled=True,found=found))
        elif command == 0x10005:
            require(s.regs['pc'] == LOW_READ and s.regs['mdr'] == 0x605644BB and
                    s.regs['a0'] == BUFFER and s.regs['a1'] == HANDLE and s.regs['d0'] == 1 and
                    0 <= s.regs['d1'] <= 4096 and self.data is not None and s.read(HANDLE,2) == b'\x01\0',
                    'Unreviewed file-read dispatch')
            position = self.word(HANDLE+308)
            chunk = self.data[position:position+s.regs['d1']]
            if chunk:s.write(BUFFER,chunk)
            s.write(HANDLE+308,struct.pack('<I',position+len(chunk)))
            requested = s.regs['d1']
            s.skip_service('Modeled file-data read; no storage operation',len(chunk))
            self.route_events.append(dict(operation='read',backend_modeled=True,requested=requested,
                                         bytes_returned=len(chunk),offset=position))
        else:raise ValueError('Unexpected modeled filesystem backend')

    def route(self,command,parameters):
        s = self.s
        registers,caller = dict(s.regs),s.read(CALLER,7)
        s.write(MESSAGE,struct.pack('<4I',0x7701,7,command,parameters))
        s.write(CALLER,b'\xdd'+struct.pack('<i',ROUTER-CALLER)+bytes((0xE0,16)))
        s.regs = dict(SAVED,pc=CALLER,sp=SERVICE_SP,psw=0x800,a0=MESSAGE)
        lower_seen = []
        direct = {LOW_OPEN,LOW_READ,0x60571318,0x6057226D,0x605722A1}
        observed = set()
        for _ in range(20):
            result = s.run({CALLER+7,TRACE,LOW_OPEN,LOW_READ}|(direct-observed),limit=50000)
            require(result['status'] == 'breakpoint',f'Filesystem router stopped: {result.get("fault")}')
            pc = s.regs['pc']
            if pc == CALLER+7:break
            if pc == TRACE:
                require(s.regs['mdr'] == 0x60569E12,'Unreviewed trace append')
                packet = s.read(s.regs['a0'],16)
                require(packet[:4] == bytes.fromhex('f7050000') and struct.unpack_from('<I',packet,4)[0] == command,
                        'Filesystem trace header differs')
                s.skip_service('Disabled diagnostic recorder token; no persistent trace output',1000)
            elif pc in (LOW_OPEN,LOW_READ):
                lower_seen.append(hex(pc));self.backend(command);observed.add(pc)
            else:
                lower_seen.append(hex(pc));observed.add(pc)
                step = s.run(set(),limit=1)
                require(step['status'] == 'instruction_limit','Cannot advance native file operation')
        else:raise ValueError('Filesystem router event bound')
        require(s.regs['pc'] == CALLER+7 and s.regs['d0'] == 0 and s.regs['sp'] == SERVICE_SP and
                all(s.regs[k] == v for k,v in SAVED.items()),'Filesystem router ABI/status differs')
        expected = {0x10001:LOW_OPEN,0x10002:0x60571318,0x10005:LOW_READ,
                    0x10007:0x6057226D,0x10008:0x605722A1}[command]
        require(lower_seen == [hex(expected)],'Router used another file operation')
        self.route_events.append(dict(command=hex(command),lower_entries=lower_seen,
            native_seek_tell_or_close=command in (0x10002,0x10007,0x10008)))
        s.write(CALLER,caller);s.regs = registers
        s.skip_service('Explicit synchronous queue-34 delivery to native FILECLBK router; RTOS not executed',0)

    def service(self):
        s = self.s
        pc = s.regs['pc']
        if pc == TASK:
            require(s.regs['mdr'] == 0x6056FBEF,'Unreviewed task-ID request')
            s.write(s.regs['a0'],struct.pack('<H',7))
            s.skip_service('Explicit CPU0 caller task 7, outside FILECLBK task 17',0)
        elif pc == ALLOC:
            require(s.regs['d0'] == 128 and s.regs['mdr'] in ALLOC_RETURNS and not self.packet_live,
                    'Unreviewed filesystem packet allocation')
            s.ram('filesystem_packet',PACKET,b'\xa5'*128,aliases=False);self.packet_live = True
            s.skip_service('Exact shared request-packet allocation model',0);s.regs['a0'] = PACKET
        elif pc == FREE:
            require(s.regs['a0'] == PACKET and s.regs['mdr'] in FREE_RETURNS and self.packet_live,
                    'Unexpected filesystem packet free')
            self.packet_live = False
            s.skip_service('Shared request-packet free with immediate unmap',0)
            s.regions = [r for r in s.regions if r.address != PACKET]
        elif pc == DIAGNOSTIC:
            lines = {0x605648A2:1197,0x60564A3E:1332,0x6056481C:1133}
            require(s.regs['mdr'] in lines and s.regs['d0'] == 0x9417 and
                    s.regs['a0'] == 0x6062B1E8 and s.regs['d1'] == lines[s.regs['mdr']],
                    'Unreviewed filesystem diagnostic')
            s.skip_service('Diagnostic output only; original filesystem error retained',0x9417)
        else:
            require(pc == TRANSPORT,'Unknown filesystem service boundary')
            command,parameters = s.regs['d1'],s.regs['a0']
            require(s.regs['d0'] == 34 and command in OPS and s.regs['mdr'] == TRANSPORT_RETURNS[command],
                    'Unreviewed filesystem transport request')
            count = {0x10001:16,0x10002:8,0x10005:20,0x10007:8,0x10008:16}[command]
            request = s.read(parameters,count)
            self.events.append(dict(operation=OPS[command],queue=34,command=hex(command),
                parameter_bytes=request.hex(),packet_on_stack=command == 0x10001))
            self.route(command,parameters)

    def call(self,entry,mask,frame,registers,*,expected_requests=1,max_events=20):
        s = self.s
        s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        s.regs = dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**registers)
        before_events = len(self.events)
        for _ in range(max_events):
            result = s.run({CALLER+7,TASK,ALLOC,FREE,TRANSPORT,DIAGNOSTIC},limit=500000)
            require(result['status'] == 'breakpoint',f'File wrapper stopped: {result.get("fault")}')
            pc = s.regs['pc']
            if pc == CALLER+7:break
            self.service()
        else:raise ValueError('File wrapper event bound')
        require(s.regs['pc'] == CALLER+7 and s.regs['sp'] == SP and
                all(s.regs[k] == v for k,v in SAVED.items()) and not self.packet_live,
                'File wrapper leaked packet or changed ABI')
        if expected_requests is not None:
            require(len(self.events) == before_events+expected_requests,'Unexpected number of filesystem requests')
        return s.regs['d0'],s.regs['a0']


def run(stock):
    _,blocks = select_e120(stock);image = blocks[0].payload
    data = bytes((i*17+3)&255 for i in range(1984))
    h = FilePeer(image,data)
    require(h.call(OPEN,0,4,{'a0':PATH,'a1':MODE})[1] == HANDLE,'Open wrapper lost native result')
    seek_cases=[]
    for offset,origin,wanted in ((0,1,1984),(0,2,0),(10,0,10),(-20,0,0),(-10,1,1974),(3000,2,1984),(0,2,0)):
        require(h.call(SEEK,0xF0,20,{'a0':HANDLE,'d0':offset&0xFFFFFFFF,'d1':origin})[0] == 0,'Native seek failed')
        actual = h.call(TELL,0xB0,16,{'a0':HANDLE})[0]
        require(actual == wanted,'Native seek origin differs')
        seek_cases.append(dict(offset=offset,origin=origin,position=actual))
    require(h.call(READ,0xF0,24,{'a0':BUFFER,'a1':HANDLE,'d0':1,'d1':1984})[0] == 1984 and
            h.s.read(BUFFER,1984) == data,'Read request/data count differs')
    require(h.call(READ,0xF0,24,{'a0':BUFFER,'a1':HANDLE,'d0':1,'d1':1})[0] == 0,'EOF scenario differs')
    require(h.call(CLOSE,0xB0,16,{'a0':HANDLE})[0] == 0 and h.s.read(HANDLE,2) == bytes(2),
            'Native read-only close did not clear handle validity')
    require(h.s.read(LIST,12) == struct.pack('<3I',1,NODE,NODE),'Native handle-list operations damaged registry')
    missing = FilePeer(image,None)
    require(missing.call(OPEN,0,4,{'a0':PATH,'a1':MODE})[1] == 0,'Missing-file result was not propagated')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        seek_cases=seek_cases,requests=h.events,routing=h.route_events,native_instructions=h.s.steps,
        seek_origins=dict(relative=0,end=1,absolute=2),caller_task=7,filesystem_task=17,request_queue=34,
        packet_allocations_freed=True,native_read_only_close_clears_validity=True,
        missing_file_returns_null=True,camera_accessed=False,physical_storage_accessed=False,
        limits=['Open and file bytes are backend models with one declared handle; no file was opened on a camera or mounted image.',
                'Queue delivery/reply and current task identity are explicit models. Original wrappers, router and trace formatting execute.',
                'Seek, tell, list validation/reordering and the clean read-only close path execute fully in bounded synthetic state.',
                'Transport failures, dirty/write-mode close, concurrent handle reuse, media readiness and physical task scheduling remain open.',
                'C: is a synthetic camera-style test path. Its physical medium mapping is not established by the volume-letter arithmetic.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,seek_cases=len(report['seek_cases']),requests=len(report['requests']))))


if __name__ == '__main__':main()
