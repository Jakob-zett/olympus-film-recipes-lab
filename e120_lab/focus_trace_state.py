"""Original TakeFcs trace reset and bounded wrapper, without omitted side effects. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,CALLER,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

MASK=0xA1C1C60C
RESET,RESET_END=0x60449085,0x6044908C
WRAPPER,WRAPPER_END=0x6045C742,0x6045C77F
PRINT,SIDE_EFFECT=0x600230C9,0x6045C8D6


def initialize(state,image,fill=0xA5):
    require(image[RESET-BASE:RESET_END-BASE]==bytes.fromhex('00fc810cc6c1a1'),
            'Original TakeFcs trace reset differs')
    name='takefcs_trace_reset'
    state.ram(name,MASK,bytes([fill])*4)
    state.regs=dict(SAVED,pc=RESET,sp=SP,psw=0x800)
    start=state.steps;result=state.run({RESET_END},limit=10)
    require(result['status']=='breakpoint' and state.regs['pc']==RESET_END and
            state.read(MASK,4)==bytes(4),'Native TakeFcs trace mask was not reset')
    state.regions=[r for r in state.regions if r.name!=name and r.alias_of!=name]
    state.regions.append(Region('readonly_reset_takefcs_trace_mask',MASK,bytes(4),'r'))
    return dict(excerpt=[hex(RESET),hex(RESET_END)],mask=0,native_instructions=state.steps-start,
                read_only=True,scope='Original mask reset only; full TakeFcs initialization and later mask changes remain unqualified.')


def fixture(image,mask=None):
    state=E120State(b'',WRAPPER,0xA0,12,regions=[
        Region('original_focus_trace_reset',RESET,image[RESET-BASE:RESET_END-BASE],'rx'),
        Region('original_focus_trace_wrapper',WRAPPER,image[WRAPPER-BASE:WRAPPER_END-BASE],'rx')])
    state.regions=[r for r in state.regions if r.name!='main']
    if mask is not None:state.regions.append(Region('explicit_trace_mask',MASK,struct.pack('<I',mask),'r'))
    return state


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    resets=[];calls=[]
    for fill in (0xA5,0x5A):
        s=fixture(image);resets.append(initialize(s,image,fill))
        for requested in (0,1,0x100,0x200,0x80000000):
            value,steps=invoke(s,WRAPPER,0xA0,12,{'d0':requested,'a0':0x45000000})
            require(value==requested and s.read(MASK,4)==bytes(4),
                    'Disabled wrapper did not preserve the observed return/data behavior')
            calls.append(dict(fill=fill,requested=hex(requested),returned=hex(value),
                              instructions=steps,text_pointer_unmapped=True))
    boundaries=[]
    for mask,requested,stop in ((0x200,0x200,PRINT),(0,2,SIDE_EFFECT),(0,4,SIDE_EFFECT)):
        s=fixture(image,mask)
        s.regs.update(d0=requested,a0=0x45000000)
        result=s.run({PRINT,SIDE_EFFECT,CALLER+7},limit=100)
        require(result['status']=='breakpoint' and s.regs['pc']==stop,
                'Trace-enabled or non-diagnostic wrapper boundary changed')
        require(s.read(MASK,4)==struct.pack('<I',mask),'Wrapper changed trace mask')
        boundaries.append(dict(mask=hex(mask),requested=hex(requested),stop_before=hex(stop),
                               stopped_function_executed=False))
    return dict(passed=True,stock_sha256=sha(stock),reset_cases=resets,return_cases=calls,
        boundary_controls=boundaries,camera_accessed=False,
        limits=['Observed Myset request 0x200 returns through original code with the native reset mask.',
                'Printing and the extra call for request bits 0x6 are boundaries, not fake successes.',
                'The masked word is a declared post-reset scenario, not a measured current camera trace configuration.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report path')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,resets=2,return_cases=10,boundaries=3)))


if __name__=='__main__':main()
