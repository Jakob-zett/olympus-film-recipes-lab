"""Self-contained native bank0 identity and full readback qualification. MIT."""
import argparse
import json
import struct
import subprocess
import zlib
from pathlib import Path

from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import CALLER,SP,SAVED,Region
from e120_lab.runtime import E120State
from e120_lab import complete_bundle as bundle
import penf_emulator

ASM=ROOT/'e120_lab/asm/myset_bank_guard.s'
ENTRY,HISTORY=0x1D950000,0x1D960000
CURRENT,STORED,SIZE=0x1DA00000,0x1DA10000,8224


def build(out):
    out.mkdir(parents=True,exist_ok=False);t=bundle.build_tools
    defs=dict(native_current_bank_pointer=0x61871808,native_saved_bank_pointer=0x61871804,
              return_history=HISTORY)
    subprocess.run([str(t.AS),'-o','guard.o',str(ASM)],cwd=out,check=True,capture_output=True)
    subprocess.run([str(t.LD),f'-Ttext={ENTRY:#x}','--entry=myset_bank_crc',
                    *[f'--defsym={k}={v:#x}' for k,v in defs.items()],'-o','guard.elf','guard.o'],
                   cwd=out,check=True,capture_output=True)
    subprocess.run([str(t.OBJCOPY),'-O','binary','--only-section=.text','guard.elf','guard.bin'],
                   cwd=out,check=True,capture_output=True)
    return (out/'guard.bin').read_bytes(),bundle.listing(out/'guard.elf')


def probe(out):
    code,symbols=build(out/'build')
    engine=Path(penf_emulator.ENGINE);digest=sha(engine.read_bytes())
    data=bytes((i*37+19)&255 for i in range(SIZE))
    s=E120State(b'',ENTRY,0xF0,32,regions=[Region('guard',ENTRY,code,'rx')])
    s.regions=[r for r in s.regions if r.name!='main']
    s.ram('current',CURRENT,data,aliases=False);s.ram('stored',STORED,data,aliases=False)
    s.ram('bank_pointers',0x61871804,struct.pack('<2I',STORED,CURRENT))
    s.ram('history',HISTORY,struct.pack('<4I',2,1,0,0),aliases=False)
    def call(name,regs=None):
        s.write(CALLER,b'\xdd'+struct.pack('<i',symbols[name]-CALLER)+bytes((0xF0,32)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**(regs or {}))
        r=s.run({CALLER+7},limit=1000000)
        require(r['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
                all(s.regs[k]==v for k,v in SAVED.items()),f'Guard ABI/execution: {r}')
        return s.regs['d0']
    rows=[]
    for name,raw in [('zero',bytes(SIZE)),('pattern',data),('ones',b'\xff'*SIZE)]:
        s.write(CURRENT,raw)
        value=call('myset_bank_crc',{'a0':CURRENT})
        require(value==zlib.crc32(raw),'Native CRC32 disagrees with independent oracle')
        rows.append(dict(case=name,crc32=hex(value)))
    s.write(CURRENT,data)
    s.write(CURRENT+SIZE-1,bytes((data[-1]^1,)))
    before=s.read(HISTORY,16)
    require(call('myset_return_seal_history')==0x9EC2 and s.read(HISTORY,16)==before,
            'Failed native transfer was sealed')
    s.write(CURRENT,data)
    require(call('myset_return_seal_history')==0 and
            s.read(HISTORY,16)==struct.pack('<4I',2,3,0,zlib.crc32(data)), 'History was not sealed')
    sealed=s.read(HISTORY,16)
    require(call('myset_return_bank_intact')==0 and call('myset_return_settings_match')==0,
            'Unchanged bank0/readback rejected')
    for offset in (0,4112,SIZE-4):
        s.write(CURRENT+offset,bytes((data[offset]^1,)))
        require(call('myset_return_settings_match')==0x9EC2 and s.read(HISTORY,16)==sealed,
                'Wrong current field or history mutation escaped detection')
        s.write(CURRENT+offset,data[offset:offset+1])
        rows.append(dict(case='current_mismatch',offset=offset))
    s.write(STORED+SIZE-1,bytes((data[-1]^1,)))
    require(call('myset_return_bank_intact')==0x9EC2 and s.read(HISTORY,16)==sealed,
            'Changed original bank0 accepted')
    s.write(STORED,data)
    require(call('myset_return_seal_history')==0x9EC2 and s.read(HISTORY,16)==sealed,
            'Repeated seal overwrote prior identity')
    for current,stored in ((0,STORED),(CURRENT,0),(CURRENT+1,STORED),
                           (CURRENT,CURRENT),(CURRENT,CURRENT+4),(0xFFFFF000,STORED)):
        s.write(0x61871804,struct.pack('<2I',stored,current))
        require(call('myset_return_bank_intact')==0x9EC2 and s.read(HISTORY,16)==sealed,
                'Invalid pointers were dereferenced or history changed')
        rows.append(dict(case='invalid_pointer',current=hex(current),stored=hex(stored)))
    require(s.read(CURRENT,SIZE)==data and s.read(STORED,SIZE)==data,'Guard modified settings')
    require(sha(engine.read_bytes())==digest,'Engine changed')
    report=dict(passed=True,rows=rows,bank_words=2056,bank_bytes=SIZE,
                native_instructions=s.steps,code_sha256=sha(code),executing_engine_sha256=digest,
                firmware_executed=False,camera_accessed=False,
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                               (Path(__file__),ASM,ROOT/'e120_lab/runtime.py',engine)},
                limits=['Synthetic bank bytes and original-format pointer cells; no successful original restore.',
                        'CRC32 detects accidental changes; serialized access and initialized original pointers are prerequisites.'])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    require(not a.out.exists(),'Choose a new output directory')
    r=probe(a.out);print(json.dumps({'passed':r['passed'],'cases':len(r['rows'])}))

if __name__=='__main__':main()
