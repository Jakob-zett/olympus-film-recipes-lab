"""Original TakeFcs task initialization through its first queue receive. MIT.

The queue receive and subsequent task events are not modeled. Native object
defaults and record-cache bindings are checked before any Myset continuation.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SAVED,SP,ENGINE
from e120_lab.current_settings import DIRECTORY

ENTRY,RECEIVE=0x60449185,0x6006932D
POINTER,OBJECT,SIZE=0xA1C1C3EC,0xA1C1C3F0,392
CACHE,END_CACHE=0xA1C1C598,0xA1C1C608
TASK_STACK,TASK_SP=0x1F300000,0x1F300800


def preinitialize(state,image,fill):
    # A previous narrow trace-mask proof may have installed this exact word
    # read-only. Replace only that known reset scenario before replaying the
    # larger original prefix; never overwrite unknown overlapping state.
    name='readonly_reset_takefcs_trace_mask'
    if any(r.name==name for r in state.regions):
        require(state.read(0xA1C1C60C,4)==bytes(4),'TakeFcs mask changed before preinitialization')
        state.regions=[r for r in state.regions if r.name!=name]
    state.ram('native_focus_preinit_control',0xA1C1C608,bytes([fill])*9)
    state.ram('native_focus_region_defaults',0xA1C1C578,bytes([fill])*32)
    state.regs=dict(SAVED,pc=0x60449085,sp=SP,psw=0x800)
    start=state.steps;result=state.run({0x604490A7},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x604490A7 and
            state.read(0xA1C1C608,9)==bytes(9) and state.read(0xA1C1C578,32)==bytes(32),
            f'Original focus preinit prefix failed: {result.get("fault")}')
    return dict(excerpt=['0x60449085','0x604490a7'],region='0xa1c1c578',region_bytes=32,
                control='0xa1c1c608',control_bytes=9,native_instructions=state.steps-start,
                scope='Original control reset and 32-byte region clear only; later mapping-table initialization and trace-buffer allocations are not executed.')


def initialize(state,image,fill=0xA5):
    preinit=preinitialize(state,image,fill)
    # The cache range extends through C604, separate from the object and trace
    # globals. Never provide a blanket zero page for this subsystem.
    cache_end=0xA1C1C608
    state.ram('native_focus_object_and_pointer',POINTER,bytes([fill])*(SIZE+4))
    state.ram('native_focus_record_bindings',CACHE,bytes([fill])*(cache_end-CACHE))
    state.ram('retained_focus_task_stack',TASK_STACK,bytes([fill])*4096,aliases=False)
    state.regs=dict(SAVED,pc=ENTRY,sp=TASK_SP,psw=0x800)
    before=state.steps;r=state.run({RECEIVE,0x600760CA},limit=200000)
    require(r['status']=='breakpoint' and state.regs['pc']==RECEIVE and
            state.regs['mdr']==0x60449440,f'Focus initializer stopped early: {r.get("fault")}')
    expected=bytearray(SIZE);expected[:4]=b'\xff'*4
    for offset in (0x35,0x39,0x3A):expected[offset]=1
    expected[0x3E]=255
    for offset in (0x42,0x4A,0x52):struct.pack_into('<H',expected,offset,100)
    require(state.read(POINTER,4)==struct.pack('<I',OBJECT) and state.read(OBJECT,SIZE)==expected,
            'Native focus object defaults or pointer differ')
    bindings=[];pc=0x60449203
    while pc<0x6044940E:
        code=image[pc-BASE:pc-BASE+19]
        if code[:2]==b'\xfc\xcc':
            key=struct.unpack_from('<I',code,2)[0];call,store,length=6,13,19
        elif code[:1]==b'\x2c':
            key=struct.unpack_from('<H',code,1)[0];call,store,length=3,10,16
        else:raise ValueError(f'Unreviewed focus binding instruction {pc:#x}')
        require(code[call]==0xDD and pc+call+struct.unpack_from('<i',code,call+1)[0]==0x60076B5A and
                code[call+5:call+7]==b'\0\4' and code[store:store+2]==b'\xfc\x80',
                'Focus record-cache initializer changed')
        destination=struct.unpack_from('<I',code,store+2)[0]
        require(CACHE<=destination<cache_end,'Focus cache destination escaped reviewed range')
        record,count,pointer=struct.unpack('<HHI',state.read(DIRECTORY+(key>>4)*8,8))
        actual=struct.unpack('<I',state.read(destination,4))[0]
        require(record==key and pointer==actual and pointer!=0,'Native focus record binding differs')
        bindings.append(dict(record=hex(key),cache=hex(destination),payload=hex(pointer),count=count))
        pc+=length
    require(pc==0x6044940E and len(bindings)==28,'Focus cache extent differs')
    queue=struct.unpack_from('<H',image,0x600410BA-BASE)[0]
    require(state.regs['d0']==queue and state.regs['d1']==0xFFFFFFFF,
            'Original focus task receive arguments differ')
    return dict(entry=hex(ENTRY),stop_before=hex(RECEIVE),receive_return='0x60449440',queue=queue,
        pointer=hex(POINTER),object=hex(OBJECT),object_bytes=SIZE,object_sha256=sha(bytes(expected)),
        native_record_bindings=bindings,native_instructions=state.steps-before,fill=fill,
        preinitialization=preinit,
        getter_fields={'8':0,'62':255,'63':0},queue_executed=False,
        scope='Original task prefix and its 392-byte object/28 record bindings only; no task message, device response or complete TakeFcs lifecycle.')


def run(stock):
    from e120_lab.myset_recall import setup
    _,blocks=select_e120(stock);image=blocks[0].payload
    state,_,_,_=setup(image);baseline=list(state.regions);cases=[];original=None
    for fill in (0xA5,0x5A):
        state.regions=list(baseline)
        proof=initialize(state,image,fill)
        payload=state.read(OBJECT,SIZE)+state.read(CACHE,0x70)+state.read(0xA1C1C578,32)+state.read(0xA1C1C608,9)
        if original is None:original=payload
        else:require(payload==original,'Focus defaults depend on initial RAM fill')
        cases.append(proof)
    return dict(passed=True,stock_sha256=sha(stock),cases=cases,camera_accessed=False,
        full_task_initialized=False,limits=['Only the prefix before the first receive executes.',
        'Records use the existing exact-stock default fixture; current camera settings and subsequent object updates remain unknown.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/myset_recall.py',ROOT/'e120_lab/settings_native_layout.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,initializations=2,bindings=28,queue_executed=False)))


if __name__=='__main__':main()
