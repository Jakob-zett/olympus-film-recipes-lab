"""Original optional exposure snapshot gate, default off after native reset. MIT.

This is an on/off diagnostic capture buffer, not a sensor completion flag.
Only the reset excerpt and inactive gate are qualified here.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

RESET,RESET_END=0x605993B3,0x605993C0
FLAG,GATE=0x618A407C,0x6059CFAF
MARKER,MARKER_RESET,MARKER_END=0xA1C184DA,0x601C786C,0x601C7874


def initialize(state,image):
    require(image[RESET-BASE:RESET_END-BASE]==bytes.fromhex('00fc827c408a61fc827d408a61'),
            'Original diagnostic reset stores changed')
    state.ram('native_exposure_diagnostic_flags',FLAG,b'\xa5\x5a')
    state.regs=dict(SAVED,pc=RESET,sp=SP,psw=0x800)
    start=state.steps;result=state.run({RESET_END},limit=10)
    require(result['status']=='breakpoint' and state.regs['pc']==RESET_END and
            state.read(FLAG,2)==bytes(2),'Original diagnostic reset failed')
    require(image[MARKER_RESET-BASE:MARKER_END-BASE]==bytes.fromhex('8077fc82da84c1a1'),
            'Original Take event-filter marker changed')
    state.ram('native_take_event_marker',MARKER,b'\xa5')
    state.regs=dict(SAVED,pc=MARKER_RESET,sp=SP,psw=0x800)
    result=state.run({MARKER_END},limit=10)
    require(result['status']=='breakpoint' and state.regs['pc']==MARKER_END and state.read(MARKER,1)==b'\x77',
            'Original event-filter marker store failed')
    return dict(reset=[hex(RESET),hex(RESET_END)],native_instructions=state.steps-start,
        flag_bytes='0000',event_marker='0x77',marker_reset=[hex(MARKER_RESET),hex(MARKER_END)],
        scope='Declared native diagnostic reset and Take event-marker initialization; no live camera state supplied.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    state=E120State(b'',GATE,0x20,8,regions=[
        Region('diagnostic_reset',RESET,image[RESET-BASE:RESET_END-BASE],'rx'),
        Region('take_marker_reset',MARKER_RESET,image[MARKER_RESET-BASE:MARKER_END-BASE],'rx'),
        Region('diagnostic_gate_prefix',GATE,image[GATE-BASE:0x6059CFC3-BASE],'rx')])
    state.regions=[r for r in state.regions if r.name!='main']
    proof=initialize(state,image);rows=[]
    for flag in (0,2,255):
        state.write(FLAG,bytes((flag,)))
        result,count=invoke(state,GATE,0x20,8,{'a0':0x43000000})
        require(state.read(FLAG,2)==bytes((flag,0)),'Inactive diagnostic modified flags')
        rows.append(dict(flag=flag,returned=True,instructions=count,input_and_destination_unmapped=True))
    state.write(FLAG,b'\x01')
    state.write(CALLER,b'\xdd'+(GATE-CALLER).to_bytes(4,'little',signed=True)+bytes((0x20,8)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=0x43000000)
    result=state.run({CALLER+7},limit=20)
    require(result['status']=='memory_fault' and result['fault']['address']==0x43000000,
            'Enabled diagnostic unexpectedly bypassed its input')
    labels={hex(at):image[at-BASE:at-BASE+32].split(b'\0')[0].decode('ascii') for at in
            (0x6063DCF8,0x6063DCFB,0x6063BC8D,0x6063DD06)}
    require(list(labels.values())==['on','already on','off','already off'],'Diagnostic command labels changed')
    return dict(passed=True,stock_sha256=sha(stock),initialization=proof,inactive_cases=rows,
        active_missing_input_fault=result['fault'],command_labels=labels,camera_accessed=False,
        limits=['The default-off gate is qualified; full diagnostic allocation/copy/printing is not.',
                'An operating camera may enable this feature. No assumption about the actual body is made.',
                'No required exposure calculation or hardware completion is bypassed.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    require(not args.out.exists(),'Choose a new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,inactive_cases=3,active_missing_input_rejected=True)))


if __name__=='__main__':main()
