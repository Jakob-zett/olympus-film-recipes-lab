"""Bounded four-byte status selector and explicit early-clear scenario. MIT.

The subsystem meaning is not inferred from raw enum numbers. The early DMA
command is executed only up to its first unknown status read, never completed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,STACK,SP,Region,execute,ENGINE,SAVED
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

STATUS=0xA1C2DB94
CLEAR,POLL=0x60021408,0x600214BE
STORES=(0x600214A1,0x600214A4,0x600214A7,0x600214AA,0x600214AD,0x600214B0)
RESET_START,RESET_END=0x60527E8B,0x60527E98
QUERY=0x60528387
OUTPUT=0x1F200000


def prove_clear(image):
    require(sha(image)==MAIN_SHA,'Exact E120 1.4 Main required')
    r=execute([Region('original_clear_request',0x60021068,image[0x60021068-BASE:0x6002107B-BASE],'rx'),
               Region('stack',STACK,bytes(65536),'rw')],{'pc':0x60021068,'sp':SP},CLEAR,limit=20)
    require(r['status']=='returned','Early clear request did not reach original helper')
    first,last=(r['registers'][k] for k in ('d0','d1'))
    require((first,last)==(0x61B83A40,0xA1C54D18),'Early clear bounds differ')
    end=(last&0x3FFFFFFF)|0x60000000;bulk=(end-first)&~8191
    require(first<=STATUS-0x40000000<STATUS-0x40000000+4<=first+bulk,
            'Selector bytes escaped the requested bulk-clear range')
    state=E120State(b'',CLEAR,0xE0,76,{'d0':first,'d1':last},[
        # SETLB immediately before POLL reads the following loop bytes. Include
        # the actual loop encoding, but leave its device status unreadable.
        Region('original_early_clear_prefix',CLEAR,image[CLEAR-BASE:0x600214C6-BASE],'rx'),
        Region('explicit_clock_control',0x988000D0,struct.pack('<I',0x400001),'rw',True),
        Region('write_only_dma_commands',0x9C100000,b'\xa5'*48,'w',True)])
    state.regions=[r for r in state.regions if r.name!='main'];words=[]
    for _ in range(7):
        r=state.run({POLL,*STORES},limit=200)
        require(r['status']=='breakpoint',f'Original early clear prefix failed: {r["status"]}, {r.get("fault")}, pc={state.regs["pc"]:#x}')
        if state.regs['pc']==POLL:break
        require(state.regs['pc']==STORES[len(words)] and state.regs['a0']==0x9C100028,
                'Early DMA command order differs')
        words.append(state.regs['d0'])
        one=state.run(set(),limit=1);require(one['status']=='instruction_limit','Cannot execute command store')
    require(state.regs['pc']==POLL and words==[0x510,0,(first<<3)&0xFFFFFFFF,
            0x203FF800|(((end-first)>>13)-1),255,0], 'Early clear command differs')
    require(state.read(0x988000D0,4)==struct.pack('<I',0x420001) and
            state.read(0x9C100024,4)==struct.pack('<I',2),'Native clock/start stores differ')
    fault=state.run(set(),limit=1)
    require(fault['status']=='memory_fault' and fault['fault']['address']==0x9C100004 and
            fault['fault']['access']=='read','DMA completion was silently provided')
    return dict(callsite='0x60021068',clear_function=hex(CLEAR),requested_start=hex(first),
        requested_end=hex(last),normalized_end=hex(end),bulk_bytes=bulk,
        command_words=[hex(x) for x in words],native_instructions=state.steps,
        expected_unknown_status=fault['fault'],hardware_completion_executed=False)


def initialize(state,image):
    proof=prove_clear(image)
    # Declare only these four bytes as the effect of a successful requested
    # boot clear. Then execute the separate original two-byte module reset.
    state.ram('selector_declared_startup_clear',STATUS,bytes(4))
    state.regs=dict(SAVED,pc=RESET_START,sp=SP,psw=0x800)
    start=state.steps;r=state.run({RESET_END},limit=20)
    require(r['status']=='breakpoint' and state.regs['pc']==RESET_END and
            state.read(STATUS,4)==bytes(4),'Original selector reset prefix differs')
    name='selector_declared_startup_clear'
    state.regions=[r for r in state.regions if r.name!=name and r.alias_of!=name]
    state.regions.append(Region('readonly_selector_post_clear_reset',STATUS,bytes(4),'r'))
    return dict(early_clear=proof,modeled_effect=[hex(STATUS),4],
        original_reset=[hex(RESET_START),hex(RESET_END)],reset_instructions=state.steps-start,
        read_only=True,scope='Explicit completed-clear scenario followed by original module stores; no physical DMA, full subsystem startup or later status update is executed.')


def fixture(image,values=None):
    state=E120State(b'',QUERY,0xE0,16,regions=[
        Region('original_status_query',QUERY,image[QUERY-BASE:0x6052843C-BASE],'rx'),
        Region('original_previous_status',0x60529390,image[0x60529390-BASE:0x605293DA-BASE],'rx'),
        Region('original_selector_reset',RESET_START,image[RESET_START-BASE:RESET_END-BASE],'rx'),
        Region('bounded_output',OUTPUT,b'\xa5'*8,'rw',True)])
    state.regions=[r for r in state.regions if r.name!='main']
    if values is not None:state.regions.append(Region('declared_status_values',STATUS,bytes(values),'r'))
    return state


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    state=fixture(image);initialization=initialize(state,image)
    status,steps=invoke(state,QUERY,0xE0,16,{'a0':OUTPUT+2,'d0':0})
    require(status==0 and state.read(OUTPUT,8)==b'\xa5'*2+bytes(2)+b'\xa5'*4,
            'Post-reset selector did not write exactly the output halfword')
    cases=[]
    for old,enabled,expected in ((0,0,0),(1,0,0),(1,1,1),(2,1,3),(3,1,5),(4,1,7)):
        s=fixture(image,(0,0,old,enabled))
        value,count=invoke(s,QUERY,0xE0,16,{'a0':OUTPUT+2,'d0':0})
        require(value==0 and s.read(OUTPUT,8)==b'\xa5'*2+struct.pack('<H',expected)+b'\xa5'*4 and
                s.read(STATUS,4)==bytes((0,0,old,enabled)),'Inactive selector result/footprint differs')
        cases.append(dict(previous=old,enabled=enabled,result=expected,instructions=count))
    null=fixture(image)
    value,_=invoke(null,QUERY,0xE0,16,{'a0':0,'d0':0})
    require(value==0x9D05 and null.read(OUTPUT,8)==b'\xa5'*8,'Null output accessed missing state or wrote data')
    return dict(passed=True,stock_sha256=sha(stock),initialization=initialization,
        post_reset_query_instructions=steps,query_cases=cases,null_output_status='0x9d05',
        camera_accessed=False,physical_state_known=False,
        limits=['Only the inactive selector path and explicit previous-value cases run.',
                'The successful early-clear effect is a declared model, grounded in native command construction; hardware completion is not supplied.',
                'Current physical state, active operation branches and the full subsystem remain unqualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,inactive_cases=6,null_output_checked=True)))


if __name__=='__main__':main()
