"""Original slot initializer checked against independently derived writes. MIT.

An optional separate engine is selected only inside this process. Unknown
state stays unmapped; no camera data, message completion or pixel result exists.
"""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import struct
from unittest.mock import patch

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,ENGINE,Region,CALLER,SP,SAVED
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
import penf_emulator

INIT,INIT_END=0x605A1ED7,0x605A1FA4
GET_STATUS,MATCH=0x605A2068,0x605A2079
TABLE,MODULE=0x618A7EA0,0x618A8028


def expected_writes():
    """Derive two 196-byte blocks from the original loops, not emulator output."""
    fields={}
    def put(address,data):
        for offset,value in enumerate(data):
            require(address+offset not in fields,'Overlapping expected initializer fields')
            fields[address+offset]=value
    for outer in range(2):
        base=TABLE+196*outer
        for inner in range(2):
            at=base+88*inner
            put(at,struct.pack('<3H',*(0x7fff,)*3));put(at+72,bytes(10))
            put(base+176+10*inner,struct.pack('<4H',*(0x7fff,)*4)+b'\0')
    require(TABLE+2*196==MODULE,'Original slot/table boundary differs')
    put(MODULE,struct.pack('<I3H',TABLE,*(0x7fff,)*3))
    put(0x618A8074,bytes(10))
    put(0x618A8080,bytes(4)+struct.pack('<4H',*(0x7fff,)*4)+b'\0')
    put(0x618A8094,bytes(4));put(0x618A7E9C,bytes(3))
    runs=[]
    for address,value in sorted(fields.items()):
        if runs and address==runs[-1][0]+len(runs[-1][1]):runs[-1][1].append(value)
        else:runs.append((address,bytearray((value,))))
    return tuple((at,bytes(data)) for at,data in runs)


WRITES=expected_writes()


def initialize(state,image,fill=0xA5):
    for address,expected in WRITES:
        state.ram(f'exposure_slot_write_{address:x}',address,bytes((fill,))*len(expected))
    _,steps=invoke(state,INIT,0xF0,16)
    for address,expected in WRITES:
        require(state.read(address,len(expected))==expected,f'Original slot write differs at {address:#x}')
    return dict(entry=hex(INIT),native_instructions=steps,fill=fill,
        module_pointer=hex(TABLE),written_bytes=sum(len(data) for _,data in WRITES),
        unknown_holes_unmapped=True)


def fixture(image):
    state=E120State(b'',INIT,0xF0,16,regions=[
        Region('original_initializer',INIT,image[INIT-BASE:INIT_END-BASE],'rx'),
        Region('original_slot_getters',GET_STATUS,image[GET_STATUS-BASE:0x605A20E7-BASE],'rx')])
    state.regions=[r for r in state.regions if r.name!='main']
    return state


def run(stock,engine=None):
    _,blocks=select_e120(stock);image=blocks[0].payload
    selected=Path(engine).resolve() if engine else ENGINE
    cases=[]
    with patch.object(penf_emulator,'ENGINE',selected) if engine else nullcontext():
        for fill in (0xA5,0x5A):
            state=fixture(image)
            try:
                proof=initialize(state,image,fill)
            except ValueError as exc:
                cases.append(dict(fill=fill,initializer_returned=False,
                    error=str(exc),stop_pc=hex(state.regs['pc']),native_instructions=state.steps))
                continue
            before=tuple(state.read(at,len(data)) for at,data in WRITES)
            getters=[]
            for index in (0,1):
                status,count=invoke(state,GET_STATUS,0,0,{'d0':index})
                require(status==0,'Reset slot is not inactive')
                matched,n=invoke(state,MATCH,0x80,4,{'d0':index,'a0':0x43000000})
                require(matched==0,'Inactive slot unexpectedly requires a live input')
                getters.append(dict(index=index,status=status,match=matched,instructions=count+n))
            require(tuple(state.read(at,len(data)) for at,data in WRITES)==before,'Getter changed initialized fields')
            cases.append(dict(initialization=proof,initializer_returned=True,getters=getters,globals_unchanged=True))
        passed=all(row['initializer_returned'] for row in cases)
        control=None
        if passed:
            state=fixture(image);initialize(state,image)
            state.write(TABLE+72,struct.pack('<I',1))
            state.write(CALLER,b'\xdd'+struct.pack('<i',MATCH-CALLER)+bytes((0x80,4)))
            state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=0x43000000,d0=0)
            result=state.run({CALLER+7},limit=200)
            require(result['status']=='memory_fault' and result['fault']['address']==0x43000001,
                    'Active slot concealed missing caller data')
            control=result['fault']
    sources=(Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py')
    hashes={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources}
    key=str(selected.relative_to(ROOT)) if selected.is_relative_to(ROOT) else str(selected)
    hashes[key]=sha(selected.read_bytes())
    return dict(passed=passed,stock_sha256=sha(stock),engine_path=key,engine_sha256=hashes[key],
        cases=cases,active_missing_input_control=control,camera_accessed=False,
        full_myset_executed=False,source_sha256=hashes,
        limits=['Only the original initializer and slot predicates execute; no live attachment/task state is supplied.',
                'Unsigned immediate multiplication is an explicit engine qualification prerequisite.',
                'A failed initializer is a failed probe, never usable initialized state.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--engine',type=Path)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes(),args.engine)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=report['passed'],engine_sha256=report['engine_sha256'])))


if __name__=='__main__':main()
