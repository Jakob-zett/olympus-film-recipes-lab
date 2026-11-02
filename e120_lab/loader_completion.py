"""Execute E120 loader/read wrappers through return with bounded read models.

SPDX-License-Identifier: MIT
Native chunk planning, aliases, indication stores and wrapper control flow run.
NAND reads, RTOS semaphores, trace output and event delivery remain models.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, SP, SAVED, ENGINE
from e120_lab.runtime import E120State
from e120_lab import firmware_bundle as bundle
from e120_lab.loader_probe import ENTRY, SELECTED_SECTION

SMALL_READ, BULK_READ = 0x600219CF, 0x60021D40
LOCK, UNLOCK, TRACE, SIGNAL = 0x60069606, 0x600696F9, 0x6006BE17, 0x6006906E
INDICATE = 0x600226F7
HISTORY, COUNTER, INDICATOR = 0xA1BE7900, 0xA1BE80D0, 0x6166C144
GUARD = b'\xd7'*16


def run_case(image, *, expanded, mode, omit_tail=False, maximum_end=bundle.END, return_state=False):
    require(mode in (0,7),'Only declared startup-mode scenarios')
    require(maximum_end in (bundle.END, 0x60665000), 'Unreviewed loader endpoint')
    end=maximum_end if expanded else bundle.EXTENSION
    expected=image[bundle.START-BASE:end-BASE]
    state=E120State(image,ENTRY,0,0)
    state.ram('selected_section',SELECTED_SECTION,struct.pack('<I',3))
    state.ram('destination_and_unused_tail',bundle.START,b'\xa5'*(maximum_end-bundle.START),executable=True)
    # Adjacent bytes are guarded as part of the main mapping where available.
    state.write(bundle.START-16,GUARD);state.write(maximum_end,GUARD)
    state.ram('explicit_startup_mode',0x8FF00078,struct.pack('<I',mode),aliases=False)
    state.ram('diagnostic_verbose_disabled',0x61151198,bytes(4))
    state.ram('diagnostic_read_history',HISTORY,b'\xa5'*2000)
    state.ram('diagnostic_read_count',COUNTER,bytes(4))
    state.ram('read_indication',INDICATOR,b'\xa5'*4)
    state.ram('fixed_hardware_timer_scenario',0x98900074,struct.pack('<I',0x3FFFF000),aliases=False)
    reads=[];locks=[];held=set();signals=[];indications=[];traces=[]
    hooks={SMALL_READ,BULK_READ,LOCK,UNLOCK,TRACE,SIGNAL,INDICATE,CALLER+7}
    for _ in range(30):
        result=state.run(hooks,limit=50000)
        require(result['status']=='breakpoint',f'Loader wrapper stopped unexpectedly: {result.get("fault")}')
        pc=state.regs['pc']
        if pc==CALLER+7:break
        if pc in (SMALL_READ,BULK_READ):
            size,destination,source=(state.regs[k] for k in ('a0','d0','d1'))
            physical=source-0x40000000
            offset=physical-0x40300020
            runtime=destination-0x40000000
            require(size>0 and size%2048==0 and bundle.START<=runtime<runtime+size<=end,
                    'Read extent/alignment escaped the requested section')
            require(offset==runtime-BASE,'Read source/destination mapping changed')
            require(len(reads)<3,'Unexpected extra NAND read chunk')
            wanted=((SMALL_READ,0x11000,0x806CF000,0xA03F0000),
                    (BULK_READ,0x260000,0x806E0000,0xA0401000),
                    (SMALL_READ,end - 0x60661000,0x80940000,0xA0661000))[len(reads)]
            require((pc,size,source,destination)==wanted,'Native chunk plan differs')
            skipped=omit_tail and len(reads)==2
            if not skipped:state.write(destination,image[offset:offset+size])
            reads.append(dict(entry=hex(pc),source_alias=hex(source),destination_alias=hex(destination),
                              bytes=size,file_offset=hex(offset),transferred=not skipped,
                              source_sha256=sha(image[offset:offset+size])))
            # The omitted-tail case intentionally violates the read-success
            # contract. It is a counterexample to relying on callback return,
            # not an assertion about actual NAND error handling.
            state.skip_service('Exact file-byte NAND transfer model' if not skipped else
                               'Counterfactual success without the last byte transfer',0)
        elif pc in (LOCK,UNLOCK):
            identifier=state.regs['d0']
            require(identifier in ((114,95) if mode==7 else (114,)),'Unreviewed semaphore ID')
            if pc==LOCK:
                require(identifier not in held and state.regs['d1']==0xFFFFFFFF,'Lock contract differs')
                held.add(identifier)
            else:
                require(identifier in held,'Unpaired semaphore release');held.remove(identifier)
            locks.append(dict(entry=hex(pc),identifier=identifier))
            state.skip_service('Explicit uncontended RTOS semaphore scenario',0)
        elif pc==TRACE:
            pointer=state.regs['a0']
            require(BASE<=pointer<BASE+len(image),'Trace argument outside the pinned image')
            text=image[pointer-BASE:pointer-BASE+80].split(b'\0',1)[0].decode('ascii')
            traces.append(text);state.skip_service('Diagnostic trace output omitted',0)
        elif pc==INDICATE:
            indications.append(state.regs['d0'])
            one=state.run(hooks-{INDICATE},limit=1)
            require(one['status']=='instruction_limit','Cannot advance native indication entry')
        else:
            require(pc==SIGNAL and state.regs['d0']==182 and state.regs['d1']==4,
                    'Completion event differs')
            signals.append(dict(identifier=state.regs['d0'],bits=state.regs['d1']))
            state.skip_service('Completion event delivery modeled; no waiting task is run',0)
    else:raise ValueError('Loader service observation limit')
    require(state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),'Loader callback ABI did not return')
    require(not held and len(signals)==1 and len(reads)==3 and indications==[1,0],
            'Loader lock/indication/event sequence incomplete')
    require(state.read(INDICATOR,4)==bytes(4) and state.read(COUNTER,4)==struct.pack('<I',1),
            'Native indication/history writes differ')
    history=struct.unpack('<5I',state.read(HISTORY,20))
    require(history[1:]==(0x806CF000,0xA03F0000,end-bundle.START,0),'Native read-history fields differ')
    require(state.read(bundle.START-16,16)==GUARD and state.read(maximum_end,16)==GUARD,
            'Read transfer crossed guarded section bounds')
    actual=state.read(bundle.START,end-bundle.START)
    if omit_tail:
        require(actual!=expected and actual[-reads[-1]['bytes']:]==b'\xa5'*reads[-1]['bytes'],
                'Missing-tail counterexample did not retain poison bytes')
    else:require(actual==expected,'Returned loader bytes differ from supplied logical image')
    if not expanded:
        require(state.read(bundle.EXTENSION,maximum_end-bundle.EXTENSION)==b'\xa5'*(maximum_end-bundle.EXTENSION),
                'Stock load unexpectedly touched the proposed extension page')
    report = dict(expanded=expanded,startup_mode_fixture=mode,omitted_tail_counterexample=omit_tail,
                callback_return=state.regs['d0'],callback_returned=True,stack_and_saved_registers_restored=True,
                reads=reads,locks=locks,indications=indications,completion_events=signals,
                trace_messages=traces,history_words=list(map(hex,history)),bytes_match=actual==expected,
                loaded_sha256=sha(actual),guards_preserved=True,native_instructions=state.steps,
                physical_nand_executed=False,actual_waiter_or_event_object_executed=False)
    return (report, state) if return_state else report


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    code,symbols=bundle.build(image,directory)
    modified=bundle.candidate(image,code,symbols)
    cases=[]
    for mode in (0,7):
        for expanded in (False,True):
            cases.append(run_case(modified if expanded else image,expanded=expanded,mode=mode))
            print(json.dumps(dict(loader_case_passed=True,expanded=expanded,mode=mode)),flush=True)
    negative=run_case(modified,expanded=True,mode=7,omit_tail=True)
    require(negative['callback_return']==0 and not negative['bytes_match'],
            'Counterfactual completion/byte-content distinction changed')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
                candidate_memory_sha256=sha(modified),cases=cases,missing_transfer_control=negative,
                camera_accessed=False,firmware_exported=False,physical_placement_approved=False,
                limits=[
                    'The complete native loader callback, storage wrapper, read splitter and native read-indicator/history stores execute.',
                    'The two NAND transfer routines are exact file-byte models; no controller, ECC, bad-block handling, cache maintenance or physical flash operation executes.',
                    'RTOS semaphores, diagnostic output and event delivery are modeled. Startup mode and frozen timer are explicit fixtures, not whole-boot evidence.',
                    'The deliberately omitted transfer returns success in the model. This tests the weakness of return/event-only validation and is not an actual NAND failure model or a diagnosis of a firmware bug.',
                    'Seven unresolved reference candidates, computed/DMA access, later RAM lifetime, boot/recovery, menu/persistence and successful image processing remain open.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
                    Path(__file__),ROOT/'e120_lab/firmware_bundle.py',*bundle.SOURCES,
                    ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),physical_nand_executed=False)))


if __name__=='__main__':main()
