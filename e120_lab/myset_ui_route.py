"""Native UI mode translation, availability, ignored pre-stage status and command edges. MIT.

No UI event loop or command delivery is replaced with a successful mode change.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import current_settings as current
from e120_lab.runtime_catalog import initialize_record_caches

MODE_MAP,MODE_TABLE=0x60679149,0x60A9F124
OBJECT,COMMAND,STATE=0x19F50000,0x19F51000,0x19F52000
LISTENER,SERVICE=0x19F60000,0x19F70000
LOGGER=0x606731C5


def returned(s,result):
    require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
            all(s.regs[k]==v for k,v in SAVED.items()),f'UI boundary ABI/fault: {result.get("fault")}')


def modes(image):
    pairs=[]
    for i in range(80):
        core,ui=struct.unpack_from('<2I',image,MODE_TABLE-BASE+i*8)
        pairs.append((core,ui))
        if core==0:break
    require(len(pairs)==23 and pairs[-1]==(0,0),'UI mode map extent differs')
    rows=[]
    for ui in [value for _,value in pairs]+[26,0xFFFFFFFF]:
        s=E120State(b'',MODE_MAP,0x80,4,{'d0':ui},[
            Region('native_mode_mapper',MODE_MAP,image[MODE_MAP-BASE:0x6067916D-BASE],'rx'),
            Region('native_mode_pairs',MODE_TABLE,image[MODE_TABLE-BASE:MODE_TABLE-BASE+len(pairs)*8],'r')])
        s.regions=[r for r in s.regions if r.name!='main']
        result=s.run({CALLER+7},limit=1000);returned(s,result)
        expected=next((core for core,value in pairs if value==ui),0)
        require(s.regs['d0']==expected,'UI mode did not map to original core key')
        rows.append(dict(ui_mode=ui,core_key=expected,native_instructions=s.steps))
    require([r['core_key'] for r in rows if 15<=r['ui_mode']<=18]==[53,54,55,56],
            'Myset UI/core mapping differs')
    return rows


def availability(image):
    s,records=current.setup(image,full_mode=True)
    s.ram('bank_record_pointers',0x61871804,bytes(12))
    initialize_record_caches(s,image,records)
    rows=[]
    for index in range(4):
        for value in (0,1,2):
            current.invoke(s,current.SET,0xC0,12,{'d0':1500+index,'d1':value})
            before=s.read(current.PAYLOAD,0x20000)
            actual,steps=current.invoke(s,0x6071B297,0,4,{'d0':index,'a0':0x44000000})
            require(actual==int(value==1) and s.read(current.PAYLOAD,0x20000)==before,
                    'getCustomState did not use its registration flag exactly')
            rows.append(dict(ui_index=index,registration_property=1500+index,value=value,
                             result=actual,instructions=steps))
    for index in (4,65535,0xFFFFFFFF):
        actual,steps=current.invoke(s,0x6071B297,0,4,{'d0':index,'a0':0x44000000})
        require(actual==0,'Invalid UI Myset index was accepted')
        rows.append(dict(ui_index=index,result=actual,instructions=steps))
    return rows


def conflict_helper(image):
    rows=[]
    for key in (53,54,55,56):
        s=E120State(image,0x6071B121,0,12,{'a0':OBJECT,'d0':key},[
            Region('declared_impl_prefix',OBJECT,b'\xa5'*32,'rw',True),
            Region('original_write_inhibit',0x61874628,b'\x01','r')])
        observed=[];core_result=None
        for _ in range(8):
            result=s.run({CALLER+7,0x602991F1,0x6071B12C,LOGGER},limit=1000)
            require(result['status']=='breakpoint',f'Conflict helper stopped: {result.get("fault")}')
            pc=s.regs['pc']
            if pc==CALLER+7:break
            if pc==0x602991F1:
                require(s.regs['d0']==key,'UI helper did not forward the mapped key')
                observed.append('original_core_entered')
            elif pc==0x6071B12C:
                core_result=s.regs['d0'];require(core_result==1,'Original inhibited core did not reject')
                observed.append('original_rejection_observed')
            else:
                require(s.regs['mdr']==0x6071B147 and s.regs['d0']==4 and
                        struct.unpack('<2I',s.read(s.regs['sp']+16,8))==(0x60AFE443,446),
                        'Unreviewed diagnostic call in conflict helper')
                s.skip_service('Only diagnostic text output omitted; original core rejection executed',0)
                observed.append('error_diagnostic_omitted')
                continue
            one=s.run(set(),limit=1);require(one['status']=='instruction_limit','Cannot advance UI boundary')
        returned(s,result)
        expected=bytearray(b'\xa5'*32);struct.pack_into('<I',expected,20,key)
        require(s.regs['d0']==0 and core_result==1 and s.read(OBJECT,32)==expected,
                'UI conflict helper no longer stores key and returns zero after rejection')
        rows.append(dict(core_key=key,stored_impl_offset=20,original_core_status=core_result,
            helper_status=s.regs['d0'],events=observed,only_diagnostic_output_modeled=True))
    return rows


def command_fixture(image,entry=0x6067DA84):
    s=E120State(image,entry,0,4,{'a0':COMMAND,'a1':LISTENER},[
        Region('command_storage',COMMAND,b'\xa5'*32,'rw',True)])
    result=s.run({CALLER+7},limit=1000);returned(s,result)
    kind=0x4018 if entry==0x6067DA84 else 0x4019
    vtable=0x60AAFC60 if kind==0x4018 else 0x60AAFCA8
    expected=bytearray(b'\xa5'*32)
    struct.pack_into('<I',expected,0,vtable);struct.pack_into('<H',expected,4,kind)
    struct.pack_into('<6I',expected,8,1,0,0,0,0,LISTENER)
    require(s.read(COMMAND,32)==expected,'Original command constructor footprint differs')
    return s,bytes(expected)


def command_edges(image):
    rows=[]
    for entry in (0x6067DA84,0x6067DAAF):
        s,command=command_fixture(image,entry)
        state=bytearray(b'\xa5'*300)
        struct.pack_into('<I',state,104,COMMAND);struct.pack_into('<I',state,264,SERVICE)
        s.ram('declared_dispatch_state',STATE,state,aliases=False)
        s.write(SP+16,struct.pack('<I',STATE))
        s.regs=dict(SAVED,pc=0x608E370C,sp=SP,psw=0x800,d3=0)
        result=s.run({0x608EBE05,0x608E375F},limit=1000)
        require(result['status']=='breakpoint','Native command discriminator failed')
        kind=struct.unpack_from('<H',command,4)[0]
        if kind==0x4018:
            require(s.regs['pc']==0x608EBE05 and tuple(s.regs[k] for k in ('a0','a1','d0','d1'))==
                    (SERVICE,LISTENER,0x4018,0),'4018 response arguments differ')
            row=dict(command=hex(kind),reaches_response_boundary=True,response_status=0,
                     callback_pointer=hex(LISTENER),response_body_executed=False)
            # A separate continuation excerpt, conditional on the response
            # helper returning. Do not fake delivery or concatenate it into a
            # claim that the entire handler executed.
            s.regs=dict(SAVED,pc=0x608E3753,sp=SP,psw=0x800,d0=0xDEAD0001,d1=0xBEEF0002)
            after=s.run({0x607C0614},limit=20)
            require(after['status']=='breakpoint' and s.regs['a0']==STATE,
                    'Post-response continuation did not invoke the later transition')
            row.update(separate_return_continuation=True,next_transition='0x607c0614',
                       next_transition_executed=False)
        else:
            require(s.regs['pc']==0x608E375F,'Adjacent command 4019 entered the 4018 branch')
            row=dict(command=hex(kind),reaches_response_boundary=False)
        require(s.read(COMMAND,32)==command and s.read(STATE,300)==state,'Dispatcher prefix changed object data')
        rows.append(row)
    return rows


def late_dispatch(image):
    """Original wrapper under write-inhibit; only diagnostic output is omitted.

    This exposes dispatch and local flag behavior, never a successful recall.
    """
    rows=[]
    for action,previous,key in [(a,p,53) for a in (0,1,2) for p in (0,1)]+[(1,1,k) for k in (54,55,56)]:
        obj=bytearray(b'\xa5'*288);struct.pack_into('<I',obj,284,COMMAND)
        s=E120State(image,0x6077CD34,0,8,{'a0':OBJECT,'d0':key,'d1':action},[
            Region('late_dispatch_object',OBJECT,bytes(obj),'r'),
            Region('original_bridge_vtable',COMMAND,struct.pack('<I',0x60B9483C),'r'),
            Region('shortcut_active_flag',0x615E3C70,struct.pack('<I',previous),'rw',True),
            Region('original_write_inhibit',0x61874628,b'\x01','r')])
        core_calls=[];core_statuses=[];diagnostics=[]
        for _ in range(20):
            result=s.run({CALLER+7,LOGGER,0x602992E7,0x60299225,
                          0x608F8B8F,0x608F8BAD,0x608F8BCB},limit=1000)
            require(result['status']=='breakpoint','Late Myset dispatch failed')
            pc=s.regs['pc']
            if pc==CALLER+7:break
            if pc==LOGGER:
                require(s.regs['mdr'] in (0x608F8B9F,0x608F8BBD,0x608F8BDB,0x6077CD7C,0x6077CDA3)
                        and s.regs['d0']==0,'Unreviewed late dispatch diagnostic')
                diagnostics.append(hex(s.regs['mdr']))
                s.skip_service('Only late Myset diagnostic output omitted',0)
                continue
            if pc in (0x602992E7,0x60299225):
                core_calls.append((pc,s.regs['d0']))
            else:
                core_statuses.append(s.regs['d0'])
                require(s.regs['d0']==1,'Inhibited late Myset core did not reject')
            one=s.run(set(),limit=1)
            require(one['status']=='instruction_limit','Cannot advance late dispatch boundary')
        returned(s,result)
        expected=([(0x602992E7,key)] if action==0 else
                  [(0x60299225,key)] if action==1 and previous==0 else
                  [(0x60299225,0)] if action==2 and previous==1 else [])
        final=struct.unpack('<I',s.read(0x615E3C70,4))[0]
        require(core_calls==expected and len(core_statuses)==len(expected) and
                final==(previous if action==0 else int(action==1)),
                'Late Myset dispatch or shortcut flag differs')
        rows.append(dict(action=action,previous_shortcut_flag=previous,requested_core_key=key,
                         core_calls=[dict(entry=hex(pc),key=k,status=1) for pc,k in core_calls],
                         final_shortcut_flag=final,diagnostic_returns=diagnostics,
                         native_instructions=s.steps,successful_recall=False))
    return rows


def initialize_pending_masks(state,image):
    state.ram('native_mcon_pending_masks',0x61864CC4,b'\xa5'*22)
    _,steps=current.invoke(state,0x602A2337,0,4)
    expected=bytearray(22)
    expected[:4]=b'\xff'*4;expected[16]=1;expected[17]=0xA5
    require(state.read(0x61864CC4,22)==expected,'Original MCON mask initialization differs')
    state.ram('native_mcon_prestage_flags',0x61864CB4,b'\xa5'*6)
    flag_steps=[]
    for entry,frame in ((0x602A0177,0),(0x602A0181,4),(0x602A029F,4)):
        _,count=current.invoke(state,entry,0,frame)
        flag_steps.append(dict(entry=hex(entry),instructions=count))
    require(state.read(0x61864CB4,6)==bytes.fromhex('000001800000'),
            'Original pre-stage flag reset differs')
    return dict(entry='0x602a2337',bytes=22,native_instructions=steps,
                first_mask='0xffffffff',second_mask='0x0',padding_preserved=True,
                original_prestage_flag_initializers=flag_steps,prestage_flag_bytes='000001800000')


def prestage(stock,core_key=53,continue_exposure=False,exposure_startup_clear=False,exposure_context=False,charge_reset=False,selector_startup=False,focus_trace_reset=False,focus_object=False,kernel_context=False,snapshot_startup=False,object_defaults=False,exposure_slots=False,exposure_outputs=False,diagnostic_reset=False,seed_current_bank=False,display_peer=False,quiet_input=False,notifications=False,first_writes=False,inactive_charge=False,filename_output=False):
    from e120_lab.myset_recall import setup,EXPOSURE
    from e120_lab.take_state import attach_reset_flags
    from e120_lab.edit_refresh import scalar
    require(core_key in (53,54,55,56),'Pre-stage requires a reviewed Myset core key')
    require(not exposure_startup_clear or continue_exposure,'Startup clear requires exposure continuation')
    require(not exposure_context or continue_exposure,'Context initialization requires exposure continuation')
    require(not charge_reset or continue_exposure,'Charge reset requires exposure continuation')
    require(not selector_startup or continue_exposure,'Selector startup requires exposure continuation')
    require(not focus_trace_reset or continue_exposure,'Focus trace reset requires exposure continuation')
    require(not focus_object or continue_exposure,'Focus object requires exposure continuation')
    require(not kernel_context or continue_exposure,'Kernel context requires exposure continuation')
    require(not snapshot_startup or continue_exposure,'Snapshot startup requires exposure continuation')
    require(not object_defaults or continue_exposure,'Object defaults require exposure continuation')
    _,blocks=select_e120(stock);image=blocks[0].payload
    s,records,lock,initialization=setup(image)
    initialization['take_reset']=attach_reset_flags(s,image)
    initialization['pending_masks']=initialize_pending_masks(s,image)
    if continue_exposure:
        from e120_lab.exposure_state import initialize,ExposureLock
        initialization['exposure']=initialize(s,image,startup_clear=exposure_startup_clear,context_ring=exposure_context,charge_reset=charge_reset,selector_startup=selector_startup,focus_trace_reset=focus_trace_reset,focus_object=focus_object)
        require(lock.held is None,'Cannot replace a held rec-mem model')
        lock=ExposureLock()
    if kernel_context:
        from e120_lab.kernel_exclusion import initialize as initialize_kernel
        initialization['kernel_context']=initialize_kernel(s,image)
    if snapshot_startup:
        from e120_lab.exposure_snapshot import initialize as initialize_snapshot
        initialization['exposure_snapshot']=initialize_snapshot(s,image)
    if object_defaults:
        from e120_lab.object_parameter_defaults import initialize as initialize_defaults,STATUS
        require(s.read(STATUS,4)==bytes(4),'Object-default scenario requires the previously declared unregistered reset state')
        initialization['object_parameter_defaults']=initialize_defaults(s,image)
    if exposure_slots:
        require(continue_exposure,'Slot initialization requires exposure continuation')
        from e120_lab.exposure_slot_state import initialize as initialize_slots
        initialization['exposure_slots']=initialize_slots(s,image)
    outputs=None
    if diagnostic_reset:
        require(exposure_outputs,'Diagnostic default requires qualified output scenario')
        from e120_lab.exposure_diagnostics import initialize as initialize_diagnostic
        initialization['exposure_diagnostic_reset']=initialize_diagnostic(s,image)
    if exposure_outputs:
        require(exposure_slots,'Output copies require the slot-qualified scenario')
        from e120_lab.exposure_outputs import ExposureOutputs
        outputs=ExposureOutputs(s,image)
    if seed_current_bank:
        # Use the original save operation to build a registered, current-derived
        # bank, rather than treating default bank bytes as a user-saved Myset.
        bank=core_key-48
        s.write(CALLER,b'\xdd'+struct.pack('<i',0x6029EDF2-CALLER)+bytes((0xC0,12)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=bank)
        begin=s.steps
        while s.steps-begin<16000000:
            result=lock.run_until(s,{CALLER+7},limit=1000000)
            if result['status']!='instruction_limit':break
        returned(s,result)
        require(lock.held is None,'Native Myset save left a record lock held')
        initialization['saved_current_bank']=dict(bank=bank,entry='0x6029edf2',
            native_instructions=s.steps-begin,
            saved_payload_sha256=sha(s.read(records[0x85D4][0],records[0x85D4][1])),
            storage_backend_used=False)
        print(json.dumps(dict(native_current_bank_saved=bank,instructions=s.steps-begin)),flush=True)
    peer=None
    if display_peer:
        require(diagnostic_reset and seed_current_bank,'Display peer requires the qualified saved-current scenario')
        from e120_lab.display_peer import DisplayPeer
        peer=DisplayPeer(s,image,quiet_input=quiet_input)
    require(not quiet_input or peer is not None,'Quiet-input scenario requires the service peer')
    if notifications:
        require(quiet_input,'Notification fixture requires the reviewed quiet-input scenario')
        from e120_lab import notification_ring as notify_ring
        require(lock.held is None and lock.exposure_held is None,'Cannot replace an active lock model')
        lock=notify_ring.NotificationLock()
        initialization['notification_ring']=notify_ring.initialize(s,image,context=0)
    if inactive_charge:
        require(notifications,'Inactive-charge scenario requires the reviewed notification model')
        from e120_lab.charge_noop import ChargeNoopLock,initialize as initialize_charge_request
        lock=ChargeNoopLock()
        initialization['inactive_charge_request']=initialize_charge_request(s,image)
    before={key:scalar(s,image,records,key) for key in (26,41,109,111,362,569)}
    filename=None
    if filename_output:
        require(inactive_charge,'Recording output contract requires the reviewed service scenario')
        from e120_lab.filename_memory import FilenameMemory,ENTRY as FILENAME_ENTRY
        filename=FilenameMemory(s,image)
    write_guard=None
    if first_writes:
        require(notifications,'First-write outputs require the reviewed notification scenario')
        from e120_lab.native_first_write import NativeFirstWrite
        write_guard=NativeFirstWrite(s,image)
    s.write(CALLER,b'\xdd'+struct.pack('<i',0x602991F1-CALLER)+bytes((0xC0,16)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,d0=core_key)
    start=s.steps;checkpoints=[];copies=[];pending=None;exposure_entries=[]
    published=[];notification_pending=None
    saved=s.read(records[0x85D4][0],records[0x85D4][1])
    while s.steps-start<32000000:
        hooks={CALLER+7,0x600760CA,*EXPOSURE,0x602CB9AD,0x602CB9E9}
        if outputs:hooks.update(outputs.stops())
        if peer:hooks.update(peer.hooks())
        if notifications:hooks.add(notify_ring.PUBLISH)
        if inactive_charge:hooks.update((0x60069429,0x6006932D))
        if filename:hooks.update(filename.hooks())
        if notification_pending:hooks.add(notification_pending['return_pc'])
        if kernel_context:hooks.update((0x60036617,0x60039230))
        if pending:hooks.add(pending['return_pc'])
        result=lock.run_until(s,hooks,limit=min(1000000,32000000-(s.steps-start)))
        if result['status']=='instruction_limit':
            checkpoints.append(dict(instructions=s.steps-start,pc=hex(s.regs['pc'])))
            print(json.dumps(dict(prestage_instructions=s.steps-start,pc=hex(s.regs['pc']))),flush=True)
            continue
        if result['status']!='breakpoint':
            if write_guard and write_guard.admit(result):continue
            break
        pc=s.regs['pc']
        if filename and pc in filename.hooks():
            if filename.handle():continue
            break
        if notification_pending and pc==notification_pending['return_pc']:
            prior=notification_pending;now=notify_ring.contents(s)
            require(now['count']==prior['count']+1 and s.read(prior['write'],8)==prior['event'],
                    'Original notification publisher failed to retain its event')
            published.append(dict(event=hex(struct.unpack_from('<I',prior['event'])[0]),
                context=hex(struct.unpack_from('<I',prior['event'],4)[0]),native_published=True))
            notification_pending=None
            continue
        if notifications and pc==notify_ring.PUBLISH:
            require(notification_pending is None,'Nested notification publication')
            queued=notify_ring.contents(s)
            require(queued['count']<queued['capacity'],'Notification FIFO full; do not hide an event drop')
            notification_pending=dict(return_pc=s.regs['mdr'],count=queued['count'],
                write=int(queued['write_pointer'],16),event=s.read(s.regs['sp']+20,8))
            one=s.run(set(),limit=1);require(one['status']=='instruction_limit','Cannot enter native publisher')
            continue
        if peer and pc in peer.hooks():
            if peer.handle():continue
            break
        if outputs and outputs.observe(pc):continue
        if pc in EXPOSURE:
            exposure_entries.append(dict(entry=hex(pc),return_pc=hex(s.regs['mdr']),
                current={k:scalar(s,image,records,k) for k in before},instructions=s.steps-start))
            if continue_exposure:
                one=s.run(set(),limit=1)
                require(one['status']=='instruction_limit','Cannot enter original exposure callback')
                continue
            break
        if pending and pc==pending['return_pc']:
            require(s.read(pending['destination'],len(pending['expected']))==pending['expected'],
                    'Pre-stage original bank copy differs')
            copies.append(dict(operation=pending['operation'],bank=pending['bank'],bytes_verified=len(pending['expected']),
                               payload_sha256=sha(pending['expected']),instructions=s.steps-start))
            pending=None
            continue
        if pc in (0x602CB9AD,0x602CB9E9):
            require(pending is None,'Nested pre-stage bank copy')
            bank=s.regs['d0'];require(0<=bank<=8,'Pre-stage bank outside original extent')
            active=s.read(records[0x8B64][0],records[0x8B64][1]);stride=2056*4
            old_saved=s.read(records[0x85D4][0],len(saved))
            if pc==0x602CB9AD:
                operation='load';destination=records[0x8B64][0]
                expected=old_saved[bank*stride:(bank+1)*stride]+active[stride:]
            else:
                require(bank==0,f'Pre-stage writes user bank {bank}; review before continuing')
                operation='save';destination=records[0x85D4][0]
                expected=bytearray(old_saved);expected[:stride]=active[:stride]
            pending=dict(bank=bank,operation=operation,return_pc=s.regs['mdr'],destination=destination,
                         expected=bytes(expected))
            one=s.run(set(),limit=1)
            require(one['status']=='instruction_limit','Cannot advance original pre-stage copy')
            continue
        break
    completed=result['status']=='breakpoint' and s.regs['pc']==CALLER+7
    if completed:
        require(lock.held is None and pending is None and notification_pending is None and
                not getattr(lock,'notification_held',False) and not getattr(lock,'charge_held',False) and
                getattr(lock,'exposure_held',None) is None,'Pre-stage returned inside a lock or bank copy')
    after={key:scalar(s,image,records,key) for key in before}
    final_saved=s.read(records[0x85D4][0],len(saved))
    require(final_saved[2056*4:]==saved[2056*4:],'Pre-stage changed user Myset banks or saved tail')
    reached_exposure=bool(exposure_entries)
    if reached_exposure:
        require([(row['operation'],row['bank']) for row in copies]==[('save',0),('load',0),('load',core_key-48)] and exposure_entries[0]['current'][41]==core_key-48,
                f'Pre-stage bank order or selected bank differs: {copies}, Current[41]={after[41]}')
    if result['status']=='breakpoint' and s.regs['pc']==CALLER+7:
        returned(s,result)
        if kernel_context:
            require(s.read(0x6181581C,3)==bytes(3) and s.read(0x61815820,1)==b'\0' and
                    s.read(0x8FE00000,1)==b'\0','Myset returned with kernel exclusion still held')
    return dict(probe_completed=True,stock_sha256=sha(stock),entry='0x602991f1',core_key=core_key,
        result_status=result['status'],stop_pc=hex(s.regs['pc']),fault=result.get('fault'),
        unmodeled_semaphore=result.get('unmodeled_semaphore'),
        pending_internal_operation=dict(record_lock=lock.held,bank_copy=bool(pending),
            notification_copy=bool(notification_pending),notification_lock=getattr(lock,'notification_held',False),
            charge_lock=getattr(lock,'charge_held',False)),
        full_prestage_returned=result['status']=='breakpoint' and s.regs['pc']==CALLER+7,
        current_before=before,current_after=after,write_inhibit=s.read(0x61874628,1).hex(),
        verified_bank_copies=copies,user_banks_and_tail_unchanged=True,
        return_bank_changed=final_saved[:2056*4]!=saved[:2056*4],
        exposure_boundary_reached=reached_exposure,
        exposure_entries=exposure_entries,exposure_continued=continue_exposure,
        exposure_startup_clear_modeled=exposure_startup_clear,
        exposure_context_initialized=exposure_context,
        charge_reset_declared=charge_reset,
        selector_startup_declared=selector_startup,
        focus_trace_reset_declared=focus_trace_reset,
        focus_object_initialized=focus_object,
        kernel_context_declared=kernel_context,
        snapshot_startup_declared=snapshot_startup,
        object_defaults_initialized=object_defaults,
        exposure_slots_initialized=exposure_slots,
        exposure_output_copies=outputs.events if outputs else [],
        diagnostic_default_off=diagnostic_reset,
        target_bank_saved_from_current=seed_current_bank,
        display_peer_events=peer.events if peer else [],
        unqualified_rpc_requests=peer.rejected if peer else [],
        display_transport_modeled=bool(peer),
        input_poll_events=peer.poll_events if peer else [],
        input_queue_explicitly_empty=quiet_input,
        native_notifications=published,
        notification_ring_after=notify_ring.contents(s) if notifications else None,
        native_first_writes=write_guard.events if write_guard else [],
        first_write_range=write_guard.range_proof if write_guard else None,
        charge_command_events=getattr(lock,'charge_events',[]),
        filename_output_events=filename.events if filename else [],
        kernel_context_after=(dict(context=s.read(0x6181581C,3).hex(),
            dispatch_flags=s.read(0x61815820,1).hex(),shared_gate=s.read(0x8FE00000,1).hex()) if kernel_context else None),
        exposure_semaphore_events=getattr(lock,'exposure_events',[]),
        exposure_semaphore_held=getattr(lock,'exposure_held',None),
        boundary_registers={k:hex(s.regs[k]) for k in ('pc','sp','d0','d1','d2','d3','a0','a1','a2','a3','mdr')},
        boundary_stack=dict(address=hex(s.regs['sp']),hex=s.read(s.regs['sp'],192).hex()),
        final_masks=s.read(0x61864CC4,22).hex(),initialization=initialization,
        native_instructions=s.steps-start,quantum_checkpoints=checkpoints,
        camera_accessed=False,ui_command_submitted=False,
        limits=['The original camera-set core called by the UI helper runs to the recorded boundary.',
                'The native mask initializer produces all-ones then zero, not guessed zero-filled query masks.',
                'Only declared reset Take flags and existing laboratory state are supplied; full operating-camera state is not known.',
                'No UI command delivery, complete mode change or private recipe activation is asserted.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/myset_recall.py',ROOT/'e120_lab/settings_native_layout.py',
             ROOT/'e120_lab/take_state.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',
             ENGINE,*([ROOT/'e120_lab/exposure_state.py'] if continue_exposure else []),
             *([ROOT/'e120_lab/pool_startup.py'] if exposure_startup_clear else []),
             *([ROOT/'e120_lab/exposure_context.py'] if exposure_context else []),
             *([ROOT/'e120_lab/charge_state.py'] if charge_reset else []),
             *([ROOT/'e120_lab/selector_state.py'] if selector_startup else []),
             *([ROOT/'e120_lab/focus_trace_state.py'] if focus_trace_reset else []),
             *([ROOT/'e120_lab/focus_object.py'] if focus_object else []),
             *([ROOT/'e120_lab/kernel_exclusion.py'] if kernel_context else []),
             *([ROOT/'e120_lab/exposure_snapshot.py'] if snapshot_startup else []),
             *([ROOT/'e120_lab/object_parameter_defaults.py'] if object_defaults else []),
             *([ROOT/'e120_lab/exposure_slot_state.py'] if exposure_slots else []),
             *([ROOT/'e120_lab/exposure_outputs.py'] if exposure_outputs else []),
             *([ROOT/'e120_lab/exposure_diagnostics.py'] if diagnostic_reset else []),
             *([ROOT/'e120_lab/display_peer.py',ROOT/'e120_lab/display_receiver.py'] if display_peer else []),
             *([ROOT/'e120_lab/notification_ring.py'] if notifications else []),
             *([ROOT/'e120_lab/native_first_write.py'] if first_writes else []),
             *([ROOT/'e120_lab/charge_noop.py'] if inactive_charge else []),
             *([ROOT/'e120_lab/filename_memory.py'] if filename_output else []))})


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    mapping=modes(image);print('Native UI modes map to core Myset keys.',flush=True)
    available=availability(image);print('Native getCustomState registration predicates passed.',flush=True)
    conflict=conflict_helper(image);print('Real core rejection is logged but hidden by the zero-returning helper.',flush=True)
    edges=command_edges(image)
    late=late_dispatch(image)
    bad=E120State(image,0x6071AF7A,0xF0,76,{'d0':0,'a0':0x44000000})
    result=bad.run({CALLER+7},limit=100);returned(bad,result)
    require(bad.regs['d0']==0xF0000001,'Backend accepted UI mode zero')
    return dict(passed=True,stock_sha256=sha(stock),ui_to_core=mapping,availability=available,
        ignored_core_rejections=conflict,command_edges=edges,late_dispatch=late,ui_mode_zero_status='0xf0000001',
        camera_accessed=False,myset_hook_installed=False,full_ui_change_executed=False,
        limits=['Only local native mapping, availability, constructors and listed dispatcher excerpts execute.',
                'Diagnostic output is omitted at one exact callsite; the underlying inhibited core result is executed and observed.',
                'The response helper and later transition are boundaries, not modeled successes. The post-response excerpt is separate and conditional on helper return.',
                'Thread/CPU identity, event delivery, full mode completion, successful Myset recall and profile activation remain unqualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(current.__file__),ROOT/'e120_lab/runtime_catalog.py',
             ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--prestage',action='store_true',help='Trace the actual camera-set core with original pending-mask initialization')
    parser.add_argument('--core-key',type=int,choices=(53,54,55,56),default=53)
    parser.add_argument('--continue-exposure',action='store_true',help='Execute original exposure callback with its native initializer and declared semaphore model')
    parser.add_argument('--exposure-startup-clear',action='store_true',help='Explicitly model the startup DMA clear for exposure globals before native initialization')
    parser.add_argument('--exposure-context',action='store_true',help='Initialize the original three-slot context using its native startup argument')
    parser.add_argument('--charge-reset',action='store_true',help='Declare only the original software charge-state reset; no physical readiness is supplied')
    parser.add_argument('--selector-startup',action='store_true',help='Declare the verified early-clear effect and native reset prefix for four selector bytes')
    parser.add_argument('--focus-trace-reset',action='store_true',help='Use the original TakeFcs trace-mask reset while preserving wrapper execution')
    parser.add_argument('--focus-object',action='store_true',help='Execute the original TakeFcs object/cache startup up to its first receive')
    parser.add_argument('--kernel-context',action='store_true',help='Declare the qualified CPU0 task/no-reschedule fixture and run original exclusion code')
    parser.add_argument('--snapshot-startup',action='store_true',help='Declare the verified startup-clear effect for the exposure input/result snapshot')
    parser.add_argument('--object-defaults',action='store_true',help='Execute original ROM/default parameter initialization for the declared unregistered-object state')
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    require(not args.continue_exposure or args.prestage,'--continue-exposure requires --prestage')
    require(not args.exposure_startup_clear or args.continue_exposure,'Startup clear requires --continue-exposure')
    require(not args.exposure_context or args.continue_exposure,'Context initialization requires --continue-exposure')
    require(not args.charge_reset or args.continue_exposure,'Charge reset requires --continue-exposure')
    require(not args.selector_startup or args.continue_exposure,'Selector startup requires --continue-exposure')
    require(not args.focus_trace_reset or args.continue_exposure,'Focus trace reset requires --continue-exposure')
    require(not args.focus_object or args.continue_exposure,'Focus object requires --continue-exposure')
    require(not args.kernel_context or args.continue_exposure,'Kernel context requires --continue-exposure')
    require(not args.snapshot_startup or args.continue_exposure,'Snapshot startup requires --continue-exposure')
    require(not args.object_defaults or args.continue_exposure,'Object defaults require --continue-exposure')
    result=prestage(args.stock.read_bytes(),core_key=args.core_key,continue_exposure=args.continue_exposure,
        exposure_startup_clear=args.exposure_startup_clear,exposure_context=args.exposure_context,
        charge_reset=args.charge_reset,selector_startup=args.selector_startup,
        focus_trace_reset=args.focus_trace_reset,focus_object=args.focus_object,
        kernel_context=args.kernel_context,snapshot_startup=args.snapshot_startup,
        object_defaults=args.object_defaults) if args.prestage else run(args.stock.read_bytes())
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('passed','probe_completed','stop_pc','full_prestage_returned') if k in result}))


if __name__=='__main__':main()
