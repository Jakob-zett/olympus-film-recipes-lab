"""Native E120 context-1 settings copies, isolation and record-value isolation boundary.

SPDX-License-Identifier: MIT
Standalone original copy routines, not the enclosing transition, scheduler,
atomic capture snapshot or new profile storage.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.mode_parameters import edit
from e120_lab.current_settings import invoke,GET,PAYLOAD
from e120_lab.record_domains import attach

STAGED=0x61871810
EXTENT=0x170C
SHADOW=STAGED+EXTENT
WORDS=1028
WRITE_INHIBIT=0x61874628
VECTOR=0x19F10000
RANGES=((0,1028,0x61871810),(1500,19,0x61872820),(3000,23,0x6187286C),
        (4000,22,0x618728C8),(15000,263,0x61872B00))


def native_copy(state,entry,mask,frame):
    state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0)
    start=state.steps;result=state.run({CALLER+7,0x600760CA},limit=1000000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
            all(state.regs[k]==v for k,v in SAVED.items()),
            f'Native staged copy stopped: {result.get("fault")} at {state.regs["pc"]:#x}')
    return state.steps-start


def context_get(state,key,context=1,channel=2):
    return invoke(state,0x6029D84F,0x80,8,{'d0':context,'d1':channel,'a0':key})[0]


def vector(state,context):
    mode=context_get(state,111,context)
    invoke(state,0x602A38C1,0xF0,96,{'d0':context,'d1':mode,'a0':VECTOR})
    return struct.unpack('<19I',state.read(VECTOR,76))


def snapshot(state,records,fill):
    before_current=state.read(PAYLOAD,0x20000)
    bank_pointers=state.read(0x61871804,12)
    inhibit=state.read(WRITE_INHIBIT,1)
    shadow_steps=native_copy(state,0x602CBD9B,0xF0,20)
    steps=native_copy(state,0x602CBFE0,0xC0,12)
    require(state.read(PAYLOAD,0x20000)==before_current,'Snapshot changed Current records')
    require(state.read(0x61871804,12)==bank_pointers,'Snapshot overwrote neighboring bank pointers')
    require(state.read(SHADOW,WORDS*4)==state.read(records[0x8B54][0],WORDS*4),
            'Native LIVE shadow is not an exact 1028-word copy')
    require(state.read(0x61872920,120*4)==bytes([fill])*480,'Skipped 10000-range was modified')
    require(state.read(SHADOW+(0x61872920-STAGED),120*4)==bytes(480),
            'Native LIVE shadow initializer did not clear its 10000-range')
    require(state.read(WRITE_INHIBIT,1)==inhibit,'Native copy changed adjacent write-inhibit flag')
    return dict(current_copy_entry='0x602cbfe0',current_copy_instructions=steps,
        live_copy_entry='0x602cbd9b',live_copy_instructions=shadow_steps,
        staged_sha256=sha(state.read(STAGED,EXTENT)),live_shadow_sha256=sha(state.read(SHADOW,WORDS*4)),
        skipped_range_bytes=480,skipped_range_fill=fill,neighbor_pointers_and_inhibit_flag_preserved=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;scenarios=[]
    selected=(111,120,8,7,59,9,39,132)
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit);initialize(state,image);reset_manager_state(state,image,fill)
        lock=RecMemLock();reset(state,lock,fill)
        domains=[attach(state,image,name) for name in ('store9','parameters_primary','store0e')]
        state.ram('native_staged_and_live_shadow',STAGED,bytes([fill])*(2*EXTENT))
        state.ram('context_vector',VECTOR,bytes([fill])*76,aliases=False)
        for key,value in ((120,1),(121,2),(122,0),(126,0),(127,1),(111,1)):
            edit(state,lock,key,value)
        protected={key:state.read(records[key][0],records[key][1]) for key in (0x85D4,0x8B64)}
        first=snapshot(state,records,fill)
        initial={key:context_get(state,key) for key in selected}
        require(initial=={111:1,120:1,8:1,7:2,59:0,9:9,39:0,132:0},
                'Initial staged public settings differ')
        prepared=vector(state,1)
        require(prepared[:3]==(1,2,0),'Initial context-1 vector differs')
        stable=state.read(STAGED,2*EXTENT)
        edits=[]
        for key,value in ((120,2),(91,-2),(133,3),(9,0),(111,3)):
            edits.append(edit(state,lock,key,value&0xFFFFFFFF))
        require(state.read(STAGED,2*EXTENT)==stable,'Current edit changed staged storage')
        staged={key:context_get(state,key) for key in selected}
        current={key:context_get(state,key,0) for key in selected}
        require(staged==initial and current=={111:3,120:2,8:0,7:1,59:0,9:0,39:0xFFFFFFFE,132:3},
                'Current/staged isolation differs')
        old_vector=vector(state,1);new_vector=vector(state,0)
        require(old_vector==prepared and new_vector[:3]==(0,1,0),'Context vector isolation differs')
        require(state.read(STAGED,2*EXTENT)==stable,'Context getters/builders altered staged storage')
        # The directory cache contains pointers, but GET dereferences the
        # record before the copy stores its value. Perturb the backing record
        # in the host fixture to distinguish a value copy from pointer aliasing.
        pointer=int(domains[0]['required_record']['fixture_payload'],16)
        copied_value=context_get(state,1516,channel=1)
        require(invoke(state,GET,0,4,{'d0':1516})[0]==copied_value==0,
                'Initial copied record value differs')
        saved_byte=state.read(pointer,1);state.write(pointer,b'\x3c')
        require(invoke(state,GET,0,4,{'d0':1516})[0]==0x3C and
                context_get(state,1516,channel=1)==copied_value and
                state.read(STAGED,2*EXTENT)==stable,
                'Staged entry aliased the backing record instead of preserving its value')
        state.write(pointer,saved_byte)
        # No claim that the skipped range is valid without other initialization.
        uninitialized=context_get(state,10000,channel=1)
        require(uninitialized==int.from_bytes(bytes([fill])*4,'little'),'Skipped-range witness differs')
        second=snapshot(state,records,fill)
        refreshed={key:context_get(state,key) for key in selected}
        require(refreshed==current and vector(state,1)==new_vector,'Explicit snapshot refresh differs')
        # Direction control: 602cbfc7 copies the shadow back INTO LIVE.
        # Perturb one test-only LIVE word and verify exact native restoration.
        live=records[0x8B54][0]
        before_restore=state.read(PAYLOAD,0x20000)
        state.write(live+8*4,struct.pack('<I',0xA55A1234))
        restored_steps=native_copy(state,0x602CBFC7,0,4)
        require(state.read(PAYLOAD,0x20000)==before_restore,
                'LIVE restore did not restore exactly the synthetic perturbation')
        for key,data in protected.items():
            require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE bank changed')
        scenarios.append(dict(query_bit9_fixture=bit,additional_record_domains=domains,
            first_snapshot=first,initial_public=initial,current_edits=edits,
            current_public=current,unchanged_staged_public=staged,
            initial_vector=list(prepared),old_staged_vector=list(old_vector),new_current_vector=list(new_vector),
            record_value_isolation=dict(property=1516,record='0xa011',record_pointer=hex(pointer),
                staged_value=copied_value,current_observed_host_mutation=0x3C,staged_value_unchanged=True,
                original_payload_restored=True,native_payload_write_claimed=False),
            skipped_range_control=dict(property=10000,observed_marker=hex(uninitialized),not_initialized_by_copy=True),
            refreshed_snapshot=second,refreshed_public=refreshed,
            restore_direction_control=dict(entry='0x602cbfc7',native_instructions=restored_steps,
                direction='shadow to LIVE',host_live_word_perturbation_restored=True,other_current_records_unchanged=True),
            saved_and_active_banks_unchanged=True))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('rec_mem_lock','edit_refresh','trace_control','runtime_catalog','runtime_state','current_settings',
         'registered_edit','record_domains','initialization_probe','runtime_query','runtime','native_probe',
         'settings_schema','pipeline_probe','mode_parameters')],ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),scenarios=scenarios,
        copied_ranges=[dict(first_key=key,count=count,destination=hex(address)) for key,count,address in RANGES],
        copied_slots=1355,live_shadow_words=WORDS,
        limits=['Complete standalone copy routines, not their enclosing transition or real capture trigger.',
                'Native caller may initialize additional ranges or apply state before copying; this probe does not assert atomicity.',
                'Record lookup caches hold pointers, but staged entries store decoded values; object-graph semantics of every value remain unqualified.',
                'The 10000..10119 group is untouched by this routine; other initialization is required before use.',
                'Added record domains contain exact ROM defaults, not device-specific persisted calibration/configuration.',
                'Current edits retain the scoped semaphore model; no scheduling, pixels, new profiles or persistent commit proved.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,scenarios=2,native_snapshot_refreshes=4,record_value_isolation_controls=2)))


if __name__=='__main__':main()
