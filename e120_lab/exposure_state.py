"""Native E120 exposure initialization and explicit semaphore-26 boundaries. MIT.

No metering data, lens response, sensor, or successful exposure callback is modeled.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,sha,select_e120
from e120_lab.native_probe import BASE,SAVED,Region,ENGINE
from e120_lab.current_settings import invoke,DIRECTORY
from e120_lab.rec_mem_lock import RecMemLock,ENTER,LEAVE

INITIALIZER=0x605AD611
GLOBALS=0x618AA090
GLOBAL_END=0x618AA5C4
TASK_STACK=0x1F100000
TASK_SP=TASK_STACK+0x800
PAIRS={0x605B32BA:0x605B32CE,0x605B3306:0x605B331A}


def attach_recording_reset(state,image):
    """Derive the single required flag from reset stores, without guessing idle."""
    require(image[0x6023CE11-BASE:0x6023CE1E-BASE]==bytes.fromhex('00fc8154838461fc8232838461'),
            'Recording reset excerpt changed')
    state.ram('exposure_recording_reset_word',0x61848354,b'\xa5'*4)
    state.ram('exposure_recording_reset_flag',0x61848332,b'\xa5')
    state.regs=dict(SAVED,pc=0x6023CE11,sp=TASK_SP,psw=0)
    begin=state.steps;result=state.run({0x6023CE1E},limit=10)
    require(result['status']=='breakpoint' and state.regs['pc']==0x6023CE1E and
            state.read(0x61848354,4)==bytes(4) and state.read(0x61848332,1)==b'\0',
            'Native recording reset did not clear the observed flag')
    names={'exposure_recording_reset_word','exposure_recording_reset_flag'}
    state.regions=[r for r in state.regions if r.name not in names and r.alias_of not in names]
    state.regions.append(Region('declared_reset_recording_flag',0x61848332,b'\0','r'))
    return dict(excerpt=['0x6023ce11','0x6023ce1e'],instructions=state.steps-begin,
                flag='0x61848332',value=0,read_only=True,
                scope='Only reset stores; not an observed live recording state or full subsystem startup.')


def retain_initialized(state,image,fill,startup_clear=False):
    """Unmap holes that the original initializer never writes.

    The 170 fixed absolute stores were also checked in the disassembly. The
    four indirect write groups below are the two loops and two memset calls.
    This is an exact-image write-footprint audit, not a general disassembler.
    """
    stores=[]
    for pc in range(INITIALIZER,0x605AE0D8-5):
        code=image[pc-BASE:pc-BASE+6]
        if code[0]==0xFC and 0x80<=code[1]<=0x8F:
            address=struct.unpack_from('<I',code,2)[0]
            if GLOBALS<=address<GLOBAL_END or 0xA1C48FC8<=address<0xA1C48FCE:
                stores.append((pc,address,(4,4,1,2)[code[1]&3]))
    require(len(stores)==170 and sha(repr(stores).encode())==
            'a9186c4bf9d848513bd830c0d095085ccdec707d1a2e7575346f9b4819a70c9b',
            'Exposure initializer write footprint differs')
    spans=[(a-0x40000000 if a>=0xA0000000 else a,n) for _,a,n in stores]
    spans += [(0x618AA138,16),(0x618AA090,5),(0x618AA340,96)]
    for i in range(32):spans += [(0x618AA1C0+12*i,6),(0x618AA1C8+12*i,4)]
    summaries=[]
    for name,base,size in [('exposure_initializer_globals',GLOBALS,GLOBAL_END-GLOBALS),
                           ('exposure_initializer_small_fields',0x61C48FC8,6)]:
        payload=state.read(base,size);mask=bytearray(size)
        for address,count in spans:
            if base<=address<base+size:
                require(address+count<=base+size,'Initializer footprint escaped arena')
                mask[address-base:address-base+count]=b'\x01'*count
        initial=0 if startup_clear and base==GLOBALS else fill
        require(all(known or value==initial for known,value in zip(mask,payload)),
                'Native initializer wrote outside its reviewed footprint')
        native_bytes=sum(mask)
        if startup_clear and base==GLOBALS:
            # This arena was explicitly initialized by the declared DMA-clear
            # effect before executing the module initializer, never afterward.
            mask[:]=b'\x01'*size
        state.regions=[r for r in state.regions if r.name!=name and r.alias_of!=name]
        ranges=[];start=0
        while start<size:
            if not mask[start]:start+=1;continue
            end=start+1
            while end<size and mask[end]:end+=1
            state.ram(f'{name}_initialized_{start:x}',base+start,payload[start:end])
            ranges.append([hex(base+start),end-start]);start=end
        summaries.append(dict(arena=name,native_module_written_bytes=native_bytes,
                              startup_clear_supplied=bool(startup_clear and base==GLOBALS),
                              initialized_bytes=sum(mask),unmapped_bytes=size-sum(mask),
                              retained_ranges=ranges))
    return summaries


def initialize(state,image,fill=0xA5,startup_clear=False,context_ring=False,charge_reset=False,selector_startup=False,focus_trace_reset=False,focus_object=False):
    require(struct.unpack_from('<H',image,0x60040D78-BASE)[0]==26,
            'Exposure semaphore identity differs')
    clear_model=None
    if startup_clear:
        from e120_lab.pool_startup import prove
        proof=prove(image)
        start=int(proof['requested_start'],16)
        require(start<=GLOBALS<GLOBAL_END<=start+proof['bulk_bytes'],
                'Exposure globals are outside the verified bulk-clear request')
        clear_model=dict(original_command_proof=proof,
                         modeled_effect=[hex(GLOBALS),hex(GLOBAL_END)],
                         hardware_completion_executed=False,
                         scope='Declared successful startup DMA-clear effect for this arena only, before its native initializer; subsequent events remain unmodeled.')
    state.ram('exposure_initializer_globals',GLOBALS,bytes([0 if startup_clear else fill])*(GLOBAL_END-GLOBALS))
    state.ram('exposure_initializer_small_fields',0xA1C48FC8,bytes([fill])*6)
    _,steps=invoke(state,INITIALIZER,0x80,8)
    require(state.read(0x618AA14C,4)==bytes(4),'Original exposure trace reset differs')
    # Every pointer assignment in the consecutive binding sequence is checked
    # against the original directory, rather than supplying host-made pointers.
    bindings=[]
    pc=0x605AD789
    while pc<0x605AE0D8:
        code=image[pc-BASE:pc-BASE+19]
        if code[:2]==b'\xfc\xcc':
            key=struct.unpack_from('<I',code,2)[0];call=6;store=13;length=19
        elif code[:1]==b'\x2c':
            key=struct.unpack_from('<H',code,1)[0];call=3;store=10;length=16
        else:
            raise ValueError(f'Unreviewed exposure binding instruction {pc:#x}')
        require(code[call]==0xDD and pc+call+struct.unpack_from('<i',code,call+1)[0]==0x60076B5A
                and code[call+5:call+7]==b'\0\4' and code[store:store+2]==b'\xfc\x80',
                'Exposure binding call/store differs')
        destination=struct.unpack_from('<I',code,store+2)[0]
        require(GLOBALS<=destination<=GLOBAL_END-4,'Exposure cache destination escaped declared globals')
        pointer=struct.unpack('<I',state.read(destination,4))[0]
        slot=DIRECTORY+(key>>4)*8
        record,count,expected=struct.unpack('<HHI',state.read(slot,8))
        require(record==key and pointer==expected and pointer!=0,'Exposure record binding differs')
        bindings.append(dict(record=hex(key),cache=hex(destination),payload=hex(pointer),count=count))
        pc+=length
    require(pc==0x605AE0D8,'Exposure binding sequence extent differs')
    # Run the persistent exposure task prologue on a separate retained stack.
    # Stop before message receiving, without claiming an actual running task.
    state.ram('exposure_task_context_pointer',0x618AA08C,bytes([fill])*4)
    state.ram('retained_exposure_task_stack',TASK_STACK,bytes([fill])*0x1000,aliases=False)
    state.regs=dict(SAVED,pc=0x605AE0DB,sp=TASK_SP,psw=0x800)
    start=state.steps;result=state.run({0x605AE105},limit=100)
    pointer=struct.unpack('<I',state.read(0x618AA08C,4))[0]
    require(result['status']=='breakpoint' and state.regs['pc']==0x605AE105 and
            pointer==state.regs['sp']+20 and TASK_STACK<=pointer<TASK_SP and
            state.read(pointer,5)==bytes(5),'Original exposure task prefix differs')
    footprint=retain_initialized(state,image,fill,startup_clear)
    task_steps=state.steps-start
    recording=attach_recording_reset(state,image)
    context=None
    if context_ring:
        from e120_lab.exposure_context import initialize as initialize_context
        context=initialize_context(state,image,fill)
    charge=None
    if charge_reset:
        from e120_lab.charge_state import initialize as initialize_charge
        charge=initialize_charge(state,image,fill)
    selector=None
    if selector_startup:
        from e120_lab.selector_state import initialize as initialize_selector
        selector=initialize_selector(state,image)
    focus_trace=None
    if focus_trace_reset:
        from e120_lab.focus_trace_state import initialize as initialize_focus_trace
        focus_trace=initialize_focus_trace(state,image,fill)
    focus=None
    if focus_object:
        from e120_lab.focus_object import initialize as initialize_focus
        focus=initialize_focus(state,image,fill)
    return dict(initializer=hex(INITIALIZER),initializer_instructions=steps,fill=fill,
                native_record_bindings=bindings,trace_word=0,
                initialized_footprint=footprint,
                startup_clear_model=clear_model,
                task_prefix=['0x605ae0db','0x605ae105'],task_context=hex(pointer),
                task_prefix_instructions=task_steps,declared_recording_reset=recording,
                context_ring=context,
                charge_reset=charge,
                selector_startup=selector,
                focus_trace_reset=focus_trace,
                focus_object=focus,
                scope='Original initializer and task prologue only; no scheduling, queue message, live metering or device calibration.')


class ExposureLock(RecMemLock):
    """Rec-mem model plus exact uncontended exposure wait/release callsites."""
    def __init__(self):
        super().__init__()
        self.exposure_held=None
        self.exposure_events=[]

    def handle(self,state):
        reg=state.regs
        if reg['d0']!=26:
            return super().handle(state)
        pc=reg['pc'];frame=20 if pc==ENTER else 16
        require(pc in (ENTER,LEAVE),'Unreviewed exposure semaphore operation')
        require(struct.unpack('<I',state.read(reg['sp']+frame,4))[0]==reg['mdr'],
                'Exposure semaphore frame differs')
        if pc==ENTER:
            require(reg['mdr'] in PAIRS and reg['d1']==0xFFFFFFFF and self.exposure_held is None,
                    'Unexpected/reentrant exposure semaphore wait')
            self.exposure_held=reg['mdr']
        else:
            require(self.exposure_held is not None and reg['mdr']==PAIRS[self.exposure_held],
                    'Unmatched exposure semaphore release')
            self.exposure_held=None
        self.exposure_events.append(dict(operation='wait' if pc==ENTER else 'release',
                                         return_pc=hex(reg['mdr']),semaphore=26))
        state.skip_service('Explicit uncontended exposure semaphore-26 model',0)


def qualify(stock,startup_clear=False):
    from e120_lab.myset_recall import setup
    _,blocks=select_e120(stock);image=blocks[0].payload
    state,_,_,_=setup(image)
    baseline=list(state.regions);cases=[];reference=None
    for fill in (0xA5,0x5A):
        state.regions=list(baseline)
        proof=initialize(state,image,fill,startup_clear)
        ranges=[item for arena in proof['initialized_footprint'] for item in arena['retained_ranges']]
        actual=[(address,state.read(int(address,16),size)) for address,size in ranges]
        if reference is None:reference=actual
        else:require(actual==reference,'Initialized exposure fields depend on initial padding')
        absent=(0xA1C48FCB,) if startup_clear else (0x618AA1A4,0x618AA1C6,0xA1C48FCB)
        for address in absent:
            try:state.read(address,1)
            except ValueError:pass
            else:raise ValueError(f'Uninitialized exposure field still readable: {address:#x}')
        if startup_clear:
            for address in (0x618AA1A4,0x618AA1C6):
                require(state.read(address,1)==b'\0','Startup-clear byte was changed by module initialization')
        cases.append(proof)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),cases=cases,
        retained_state_independent_of_fill=True,uninitialized_read_controls=len(absent),
        startup_clear_modeled=startup_clear,modeled_clear_zero_controls=2 if startup_clear else 0,
        camera_accessed=False,full_exposure_startup=False,
        limits=['127 original record bindings and the listed reset/prologue stores execute natively.',
                'RAM holes are removed unless covered by the explicitly requested startup-clear model; its DMA completion is not executed.',
                'Task scheduling, incoming events, lens and sensor state remain unknown.',
                'The recording flag is an explicit reset scenario and is not evidence of a live idle camera.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                      (Path(__file__),ROOT/'e120_lab/myset_recall.py',ROOT/'e120_lab/settings_native_layout.py',
                       ROOT/'e120_lab/runtime.py',ROOT/'tools/penf_boot_emulator.py',ENGINE,
                       *([ROOT/'e120_lab/pool_startup.py'] if startup_clear else []))})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--startup-clear',action='store_true',help='Declare the verified startup DMA-clear request successful for exposure globals before native initialization')
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    report=qualify(args.stock.read_bytes(),args.startup_clear)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,fills=len(report['cases']),bindings=127,
                          uninitialized_read_controls=report['uninitialized_read_controls'])))


if __name__=='__main__':main()
