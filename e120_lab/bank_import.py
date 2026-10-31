"""Read-only bank staging via original E120 file wrappers and native router. MIT.

File/media data and RTOS delivery remain explicit models. No camera access or
filesystem write occurs. Only validated staging bytes are returned to a caller.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import MAIN_SHA,Region,ENGINE
from e120_lab import file_access as fs,recipe_bank as bank,recipe_bank_native as native
from e120_lab import preset_bind as build_tools

CODE,REQUEST = 0x1C940000,0x1CA00200
ASM = ROOT/'e120_lab/asm/bank_import.s'
CODE_SHA = '22d819a69b500c6d9754a29208af489031c50a155bbc37cb17e269abc67989c7'


def build(image,directory):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    previous = native.build(image,directory/'bank')
    target = directory/'import';target.mkdir()
    definitions = dict(native_open=fs.OPEN,native_close=fs.CLOSE,native_read=fs.READ,
        native_seek=fs.SEEK,native_tell=fs.TELL,bank_validate=previous[2]['bank_validate'],
        bank_select=previous[2]['bank_select'])
    for command in ([str(build_tools.AS),'-o','import.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={CODE:#x}','--entry=bank_import',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','import.elf','import.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','import.elf','import.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    listing=subprocess.check_output([str(build_tools.NM),'-n','import.elf'],cwd=target,text=True)
    symbols={r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split())==3}
    code=(target/'import.bin').read_bytes()
    require(sha(code) == CODE_SHA,f'Unreviewed bank import code: {len(code)} bytes, {sha(code)}')
    return previous,code,symbols


class ImportPeer(fs.FilePeer):
    def __init__(self,image,built,data,scenario):
        super().__init__(image,data)
        self.scenario,self.failed_transport = scenario,False
        self.s.regions += [Region('native_bank_validator',native.CODE,built[0][1],'rx'),
                           Region('read_only_bank_import',CODE,built[1],'rx')]
        self.s.ram('bank_import_request',REQUEST,struct.pack('<4I',fs.PATH,fs.BUFFER,bank.SIZE,0),aliases=False)
        self.entry = built[2]['bank_import']

    def route(self,command,parameters):
        failed = {'open_transport_failure':0x10001,'seek_transport_failure':0x10008,
                  'read_transport_failure':0x10005,'close_transport_failure':0x10002}.get(self.scenario)
        if command == failed and not self.failed_transport:
            self.failed_transport = True
            self.route_events.append(dict(command=hex(command),transport_rejected_before_delivery=True,
                                          physical_completion_known=False))
            self.s.skip_service('Explicit transport rejection before modeled delivery',1)
        else:super().route(command,parameters)

    def backend(self,command):
        if command == 0x10005 and self.scenario == 'short_read':
            saved = self.data;self.data = self.data[:-1]
            try:super().backend(command)
            finally:self.data = saved
        else:super().backend(command)
        if command == 0x10005 and self.scenario == 'grows_during_read':
            self.s.write(fs.HANDLE+268,struct.pack('<I',len(self.data)+1))

    def load(self):
        return self.call(self.entry,0xF0,64,{'a0':REQUEST},expected_requests=None,max_events=80)


def examples():
    tone = tuple(i*1023//255 for i in range(256))
    recipes = tuple(bank.Recipe(i,f'Import test {i}',(0,0),(0,256,768)[i-1],(0,)*33,tone) for i in (1,2,3))
    return recipes,bank.encode(recipes,11)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=build(image,directory)
    recipes,valid=examples()
    corrupted=bytearray(valid);corrupted[200]^=1
    cases=[('valid',valid),('missing',None),('short_file',valid[:-1]),('long_file',valid+b'\0'),
           ('bad_crc',bytes(corrupted)),('short_read',valid),('grows_during_read',valid),
           ('open_transport_failure',valid),('seek_transport_failure',valid),
           ('read_transport_failure',valid),('close_transport_failure',valid)]
    rows=[]
    for name,data in cases:
        h=ImportPeer(image,built,data,name)
        before=h.s.read(fs.BUFFER,4096)
        status,pointer=h.load()
        pending=h.word(REQUEST+12)
        if name == 'valid':
            require((status,pointer) == (0,fs.BUFFER) and h.s.read(fs.BUFFER,bank.SIZE) == valid and
                    bank.decode(h.s.read(fs.BUFFER,bank.SIZE)) == (recipes,11),'Valid file import differs')
        else:
            require((status,pointer) == (0x9EC2,0) and h.s.read(fs.BUFFER,4) == bytes(4),
                    f'Failed import {name} retained usable staging data')
        require(h.s.read(fs.BUFFER+bank.SIZE,4096-bank.SIZE) == before[bank.SIZE:],
                'Import wrote beyond its staging capacity')
        require(not h.packet_live,'Import retained an RPC request packet')
        if name == 'close_transport_failure':
            require(pending == fs.HANDLE and h.s.read(fs.HANDLE,2) == b'\x01\0',
                    'Undelivered close lost its unresolved token')
            requests=len(h.events);state=h.s.read(fs.BUFFER,4096)
            require(h.load() == (0x9EC2,0) and len(h.events)==requests and
                    h.s.read(fs.BUFFER,4096)==state and h.word(REQUEST+12)==pending,
                    'Unresolved close allowed another import or overwrote ownership evidence')
        else:
            require(pending == 0 and h.s.read(fs.HANDLE,2) == bytes(2),
                    f'Completed import {name} left a modeled file active')
        require(all(e['command'] in ('0x10001','0x10002','0x10005','0x10007','0x10008') for e in h.events),
                'Importer submitted a write/mount/update command')
        rows.append(dict(case=name,status=hex(status),returned_buffer=hex(pointer),
            requests=h.events,routing=h.route_events,unresolved_close_token=hex(pending),
            request_packets_freed=True,staging_bounds_preserved=True,native_instructions=h.s.steps))
        print(json.dumps(dict(case=name,passed=True,requests=len(h.events))),flush=True)
    # An invalid caller request must not even open the file or touch staging.
    guards=[]
    for field,value in ((8,1983),(4,fs.BUFFER+1),(0,0),(12,fs.HANDLE)):
        h=ImportPeer(image,built,valid,'guard');h.s.write(REQUEST+field,struct.pack('<I',value))
        before=h.s.read(fs.BUFFER,4096);request=h.s.read(REQUEST,16)
        require(h.load() == (0x9EC2,0) and not h.events and h.s.read(fs.BUFFER,4096)==before and
                h.s.read(REQUEST,16)==request,'Bad import request reached file I/O or changed data')
        guards.append(dict(field_offset=field,value=hex(value),rejected_before_io=True))
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        code_bytes=len(built[1]),code_sha256=sha(built[1]),cases=rows,request_guards=guards,
        native_file_seek_tell_close=True,bank_validator_executed=True,readonly_commands_only=True,
        camera_accessed=False,physical_storage_accessed=False,active_recipe_selection_changed=False,
        limits=[
            'This returns validated staging bytes to a caller. It does not automatically replace the active bank, register menus or persist settings.',
            'File open/data and queue delivery are models; native wrappers, router, handle validation, seek/tell and clean read-only close execute.',
            'A rejected close retains an unresolved token and blocks reuse. Physical ambiguous completion/handle-generation recovery is not qualified; the token must not be blindly retried as an owned live handle.',
            'The caller supplies valid private staging memory and an immutable path. The C: test path does not establish the physical SD volume.',
            'Before/after file size and bank CRC guard the modeled read; concurrent physical writers, mounts, power loss and camera I/O remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
            Path(__file__),ASM,ROOT/'e120_lab/file_access.py',native.ASM,ROOT/'e120_lab/recipe_bank.py',
            ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),guards=len(report['request_guards']))))


if __name__ == '__main__':main()
