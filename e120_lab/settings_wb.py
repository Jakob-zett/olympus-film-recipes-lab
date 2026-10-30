"""Native WB source selection, record transport and resolved request gains.

SPDX-License-Identifier: MIT
Explicit base gains and bounded metadata/caller excerpts. No AWB estimation,
complete snapshot lifecycle, pixels or new profile capacity is claimed.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,ENGINE
from e120_lab.edit_refresh import prepare,scalar
from e120_lab.trace_control import initialize,reset_manager_state
from e120_lab.rec_mem_lock import RecMemLock,reset
from e120_lab.mode_parameters import edit,public
from e120_lab.current_settings import invoke,GET
from e120_lab.settings_request import SNAPSHOT,REFERENCE,EXTENT
from e120_lab.wb_shift import expected
from e120_lab import pipeline_probe as p

MODES=(0,6,8,7,1,3,18,17,13,14,15,16,9)
SOURCE_PAIRS=((91,133),(94,136),(96,138),(95,137),(92,134),(93,135),
              (338,339),(212,214),(144,145),(213,215),(574,575),(576,577),(2000,2000))
GAIN=(512,384,256,256)
THUMB=(384,512,256,256)


def current_shift(state):
    values=[invoke(state,GET,0,4,{'d0':key})[0] for key in (39,132)]
    return tuple(v if v<0x80000000 else v-0x100000000 for v in values)


def request_from_current(state,image,helpers,shift):
    before=state.read(SNAPSHOT,EXTENT);start=state.steps
    state.write(SP+8,struct.pack('<I',SNAPSHOT))
    state.regs=dict(SAVED,pc=0x605115B4,sp=SP,psw=0)
    result=state.run({0x605115E0},limit=20000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x605115E0 and state.regs['sp']==SP,
            f'WB metadata read excerpt failed: {result.get("fault")}')
    wanted=bytearray(before);struct.pack_into('<2h',wanted,18492,*shift)
    require(state.read(SNAPSHOT,EXTENT)==wanted,'WB producer changed unreviewed metadata')
    before_job=state.read(p.JOB,0x3A40)
    state.write(SP+4,struct.pack('<I',p.JOB+36))
    state.regs=dict(SAVED,pc=0x604E3119,sp=SP,psw=0,d3=REFERENCE)
    result=state.run({0x604E3135},limit=1000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x604E3135 and state.regs['sp']==SP,
            'WB metadata-to-parameter excerpt failed')
    wanted_job=bytearray(before_job);struct.pack_into('<2b',wanted_job,36+5668,*shift)
    require(state.read(p.JOB,0x3A40)==wanted_job,'WB consumer changed another job field')
    # Continue on this same job, retaining the native-produced shift bytes.
    state.write(SP+44,struct.pack('<I',p.JOB));state.write(SP+52,struct.pack('<I',p.JOB+4))
    state.regs=dict(SAVED,pc=0x60486294,sp=SP,psw=0,a3=p.JOB+36)
    result=state.run({0x6048631D},limit=20000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x6048631D and state.regs['sp']==SP,
            f'Native WB resolution failed: {result.get("fault")}')
    job=state.read(p.JOB,0x3A40)
    require(job[:12190]==wanted_job[:12190] and job[12206:]==wanted_job[12206:],
            'Native WB resolution changed more than two resolved vectors')
    main=struct.unpack_from('<4H',job,12190);small=struct.unpack_from('<4H',job,12198)
    require(main==expected(GAIN,*shift) and small==expected(THUMB,*shift),
            'Selected WB source did not resolve to expected integer gains')
    request,_=p.pack(image,helpers,job)
    require(request[988:1004]==job[12190:12206],'Resolved WB vectors did not reach request')
    return request,dict(shift_RB_GM=list(shift),resolved_main=list(main),resolved_thumbnail=list(small),
        native_bridge_instructions=state.steps-start,request_sha256=sha(request),
        record_to_metadata_to_job_executed=True,request_vectors_match=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;helpers,_=p.load_helpers(image)
    require(struct.unpack_from('<15h',image,0x6038EE84-BASE)==tuple(range(-7,8)),
            'Native WB shift value list differs')
    require(struct.unpack_from('<13I',image,0x6037F08C-BASE)==MODES,'Native WB public list differs')
    mapping=[];scenarios=[]
    for bit,fill in ((0,0xA5),(1,0x5A)):
        state,records,_=prepare(image,bit);initialize(state,image);reset_manager_state(state,image,fill)
        lock=RecMemLock();reset(state,lock,fill)
        for mode,pair in zip(MODES,SOURCE_PAIRS):
            actual=tuple(invoke(state,entry,0xC0,8,{'d0':mode})[0]
                         for entry in (0x6029D6EE,0x6029D70D))
            require(actual==pair,'Native WB source routing differs')
            if bit==0:
                locations=[]
                for key in pair:
                    if key==2000:locations.append(None);continue
                    record,index=struct.unpack_from('<2H',image,0x603AA9E0-BASE+4*key)
                    require(record in (0x84F9,0x9679),'WB source escaped the two record arrays')
                    locations.append(dict(property=key,record=hex(record),index=index))
                mapping.append(dict(public_wb=mode,source_properties=list(pair),record_locations=locations))
        state.ram('wb_metadata_excerpt',SNAPSHOT,bytes([fill])*EXTENT,aliases=False)
        state.ram('wb_metadata_reference',REFERENCE,struct.pack('<I',SNAPSHOT),aliases=False)
        job=bytearray(p.job_fixture(2,0,0x100))
        struct.pack_into('<4H',job,36+4942,*GAIN);struct.pack_into('<4H',job,36+4950,*THUMB)
        state.ram('wb_job',p.JOB,job,aliases=False)
        protected={k:state.read(records[k][0],records[k][1]) for k in (0x85D4,0x8B64)}
        edits=[edit(state,lock,111,1)]
        for key,value in ((91,-7),(133,7),(92,2),(134,-3)):
            edits.append(edit(state,lock,key,value&0xFFFFFFFF))
        expected_sources={91:-7,133:7,92:2,134:-3};rows=[];previous=None
        operations=((9,0,0,(-7,7)),(9,1,1,(2,-3)),(91,-1,1,(2,-3)),
                    (9,0,0,(-1,7)),(133,0,0,(-1,0)),(9,9,9,(0,0)))
        for key,value,selected,shift in operations:
            operation=edit(state,lock,key,value&0xFFFFFFFF)
            if key in expected_sources:expected_sources[key]=value
            require(public(state,9)==selected and current_shift(state)==shift,'WB selection/edit shift differs')
            require(scalar(state,image,records,111)==2,'WB edit changed picture mode')
            for source,wanted in expected_sources.items():
                actual=invoke(state,GET,0,4,{'d0':source})[0]
                require(actual==wanted&0xFFFFFFFF,'Another WB source value changed')
            request,row=request_from_current(state,image,helpers,shift)
            row.update(edit=operation,selected_public_wb=selected,source_values=dict(expected_sources))
            if key==91:
                require(request==previous,'Inactive WB source edit changed selected gains')
                row['inactive_source_request_unchanged']=True
            if previous is not None:
                require(request[:988]==previous[:988] and request[1004:]==previous[1004:],
                        'WB settings changed unrelated request bytes')
            previous=request;rows.append(row)
        # WB source 9 has no shift properties (2000 sentinel); restoration to
        # source 0 is tested before changing only the picture-mode selection.
        edit(state,lock,9,0);picture_switches=[]
        for picture in (3,1):
            operation=edit(state,lock,111,picture)
            require(public(state,9)==0 and current_shift(state)==(-1,0),
                    'Picture-mode transition changed the tested WB selection/shift')
            picture_switches.append(dict(edit=operation,wb_public=0,shift=[-1,0]))
        for key,data in protected.items():
            require(state.read(records[key][0],len(data))==data,'Saved/ACTIVE banks changed')
        require(lock.held is None,'Semaphore model remained held')
        scenarios.append(dict(query_bit9_fixture=bit,seed_edits=edits,cases=rows,
            picture_mode_switches=picture_switches,saved_and_active_banks_unchanged=True))
    sources=[Path(__file__),ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('wb_shift','settings_request','mode_parameters','rec_mem_lock','edit_refresh','trace_control',
         'runtime_catalog','runtime_state','current_settings','registered_edit','record_domains',
         'initialization_probe','runtime_query','runtime','native_probe','settings_schema','pipeline_probe')],
         ROOT/'tools/penf_boot_emulator.py']
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),wb_source_mapping=mapping,
        declared_shift_values=list(range(-7,8)),scenarios=scenarios,
        metadata_excerpt=['0x605115b4','0x605115e0'],consumer_excerpt=['0x604e3119','0x604e3135'],
        gain_excerpt=['0x60486294','0x6048631d'],base_gain_fixture=list(GAIN),thumbnail_gain_fixture=list(THUMB),
        limits=['Selected public WB numbers are not assigned GUI/preset/Kelvin names.',
                'Base gains are synthetic; AWB/preset estimation and camera sensor channels are not executed.',
                'Metadata/caller excerpts use explicit local pointers; actual route selection and capture lifetime remain open.',
                'Mode 9 selects no source via the 2000 sentinel; no inference about universal absence of WB processing.',
                'The observed preservation across picture modes 1/3 is bounded, not a global claim for every mode.',
                'Uncontended semaphore and reset/default fixtures remain; no new profiles or nonvolatile writes.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,mapped_wb_values=13,request_cases=12,picture_mode_switches=4)))


if __name__=='__main__':main()
