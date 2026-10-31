"""Bridge stock public mode selection to captured E120 processing keys.

SPDX-License-Identifier: MIT
Full registered mode edits use the existing scoped semaphore/gate models.
The metadata producer excerpt and full key converter execute natively.
No GUI or new preset identifiers are fabricated.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import CALLER, SP, SAVED, ENGINE
from e120_lab.edit_refresh import prepare, scalar
from e120_lab.trace_control import initialize, reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock, reset, ENTER, LEAVE
from e120_lab.memory_exclusion import MemoryExclusion
from e120_lab.current_settings import invoke, SET
from e120_lab.section3_initializers import ARENA, ARENA_SIZE, INTERNAL, INTERNAL_SIZE

META, CONTEXT, KEY = 0x19E00000, 0x19F00000, 0x19F10000
META_BYTES = 0x5000
PRODUCER, PRODUCER_END = 0x60237DB8, 0x60237DE7
CONVERTER = 0x604F777C


def setup(image):
    state,records,_=prepare(image,0)
    # The broad arena must precede the narrow manager reset; never enlarge an
    # already mapped object over its neighbors to conceal a failed access.
    state.ram('native_memory_arena',ARENA,b'\xa5'*ARENA_SIZE)
    state.ram('native_internal_descriptors',INTERNAL,b'\xa5'*INTERNAL_SIZE,aliases=False)
    invoke(state,0x6006DA1C,0xA0,12,{'d0':3})
    state.ram('native_memory_lock_flags',0xA1C2B734,b'\xa5'*4)
    invoke(state,0x6050C09E,0x80,4)
    require(state.read(0xA1C2B734,4)==bytes(4),'Native memory-lock reset differs')
    initialize(state,image);reset_manager_state(state,image,0xA5)
    lock=RecMemLock();reset(state,lock,0xA5)
    metadata=bytearray(META_BYTES)
    struct.pack_into('<H',metadata,18452,3)  # Explicit reviewed scene-code scenario; no GUI name inferred.
    state.ram('mode_metadata',META,metadata,aliases=False)
    context=bytearray(288);struct.pack_into('<I',context,188,META)
    state.ram('mode_context',CONTEXT,context,aliases=False)
    state.ram('mode_key',KEY,b'\xa5'*4,aliases=False)
    return state,records,lock


def select(state,lock,public):
    memory=MemoryExclusion();start=state.steps;old_events=len(lock.events)
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x6029C270-CALLER)+bytes((0xE0,16)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0,d0=111,d1=public)
    for _ in range(100):
        result=state.run({CALLER+7,ENTER,LEAVE}|memory.hooks,limit=500000)
        if result['status']!='breakpoint' or state.regs['pc']==CALLER+7:break
        if state.regs['pc'] in memory.hooks:memory.handle(state)
        else:lock.handle(state)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and
            state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
            f'Public mode edit stopped: {result.get("fault")}')
    require(state.regs['d0']==111 and lock.held is None and memory.phase==0,'Edit left a lock or unexpected result')
    readback,_=invoke(state,0x6029C1EF,0xF0,20,{'d0':111})
    require(readback==public,'Public mode readback differs')
    return dict(public_mode=public,readback=readback,native_instructions=state.steps-start,
                rec_mem_models=lock.events[old_events:],memory_exclusion_models=memory.events)


def capture(state,expected):
    before=state.read(META,META_BYTES)
    state.write(SP+16,struct.pack('<I',META))
    state.regs=dict(SAVED,pc=PRODUCER,sp=SP,psw=0)
    result=state.run({PRODUCER_END},limit=50000)
    require(result['status']=='breakpoint' and state.regs['pc']==PRODUCER_END and state.regs['sp']==SP,
            f'Mode metadata producer stopped: {result.get("fault")}')
    wanted=bytearray(before);wanted[18475]=expected
    require(state.read(META,META_BYTES)==wanted,'Mode capture changed more than its declared byte')
    return dict(captured_raw_mode=expected,only_metadata_byte_18475_changed=True)


def processing_key(state):
    before=state.read(META,META_BYTES);context=state.read(CONTEXT,288)
    invoke(state,CONVERTER,0xF0,28,{'a0':CONTEXT,'a1':KEY})
    raw=state.read(KEY,4)
    require(state.read(META,META_BYTES)==before and state.read(CONTEXT,288)==context,
            'Key conversion mutated captured metadata or context')
    value=(raw[0]<<24)|(raw[1]<<16)|struct.unpack_from('<H',raw,2)[0]
    return dict(raw_header=raw.hex(),processing_key=hex(value))


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    state,records,lock=setup(image)
    protected={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
    rows=[]
    for public,raw,wanted_key in ((1,2,2),(12,104,0x01010068),(1,2,2)):
        edited=select(state,lock,public)
        require(scalar(state,image,records,111)==raw,'Selected raw mode differs')
        captured=capture(state,raw);key=processing_key(state)
        require(int(key['processing_key'],16)==wanted_key,'Captured mode selected the wrong native key')
        rows.append(dict(edit=edited,capture=captured,key=key))
    # The current selection changes; an already captured metadata object must
    # remain an independent input to the native key converter.
    old=state.read(META,META_BYTES);old_key=processing_key(state)
    select(state,lock,12)
    require(state.read(META,META_BYTES)==old and processing_key(state)==old_key,
            'Mode selection retroactively changed captured metadata')
    capture(state,104);new_key=processing_key(state)
    require(new_key['processing_key']=='0x1010068','Fresh capture failed to adopt the selected ART mode')
    # A raw auxiliary write is a counterexample, not an approved preset ID.
    # The metadata producer reads 0x9481 (111), not auxiliary record 0x84b1 (897).
    auxiliary=[]
    for value in (0,1):
        invoke(state,SET,0xC0,12,{'d0':897,'d1':value})
        before=state.read(META,META_BYTES)
        capture(state,104)
        require(state.read(META,META_BYTES)==before and processing_key(state)==new_key,
                'Auxiliary-value counterexample unexpectedly changed the captured mode')
        auxiliary.append(dict(raw_property_897=value,captured_mode=104,key=new_key))
    invoke(state,SET,0xC0,12,{'d0':897,'d1':0})
    select(state,lock,1)
    for k,data in protected.items():require(state.read(records[k][0],len(data))==data,'Saved/ACTIVE bank changed')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),selections=rows,
        current_change_keeps_old_metadata=True,fresh_capture_adopts_current=True,
        auxiliary_counterexamples=auxiliary,saved_and_active_banks_unchanged=True,
        producer=[hex(PRODUCER),hex(PRODUCER_END)],native_key_converter=hex(CONVERTER),
        camera_accessed=False,firmware_exported=False,new_profile_ids_allocated=False,
        limits=[
            'Complete registered public edits run with the existing narrowly checked rec_mem and memory-manager exclusion models; physical concurrency is not reproduced.',
            'The metadata producer is an excerpt with declared stack/context inputs. The full capture trigger, metadata object lifetime and GUI interaction are not executed.',
            'Scene code 3, variant byte 0 and context fields are explicit scenarios; other context overrides exist in the converter.',
            'Raw auxiliary edits deliberately bypass the public transaction. They demonstrate information loss at this producer, not safe storage for new IDs.',
            'Only existing public modes 1 and 12 are selected. No additional menu entry, independent preset bank, persistence or private recipe producer is implemented by this probe.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
            Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/edit_refresh.py',
            ROOT/'e120_lab/rec_mem_lock.py',ROOT/'e120_lab/memory_exclusion.py',
            ROOT/'e120_lab/trace_control.py',ROOT/'e120_lab/section3_initializers.py',
            ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,selections=len(report['selections']),new_profile_ids_allocated=False)))


if __name__=='__main__':main()
