"""Native E120 settings-schema initialization and mode-value conversion.

SPDX-License-Identifier: MIT
No setting is saved or edited. Type conversion is distinct from callbacks,
menu eligibility, effective setting propagation and nonvolatile persistence.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, SP, SAVED, Region, call, ENGINE
from e120_lab.runtime import E120State
from e120_lab.pipeline_probe import load_helpers

INIT,LOOKUP=0x602A55BB,0x602A5612
HASH,NODES,COUNT,TABLE=0x61864CDC,0x61864EDC,753,0x6038FF24
DIRECTORY,KEY_COUNT=0x603AA9E0,1028
MODE_DESCRIPTOR=0x60390208


def initialize(image):
    size=NODES-HASH+COUNT*8
    state=E120State(image,INIT,0xB0,12,regions=[Region('registry',HASH,b'\xa5'*size,'rw',True)])
    result=state.run({CALLER+7},limit=200000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            'Schema initializer did not return')
    require(all(state.regs[k]==v for k,v in SAVED.items()),'Schema initializer changed saved registers')
    registry=state.read(HASH,size);seen=set();descriptors={};chains=[]
    for bucket in range(128):
        pointer=struct.unpack_from('<I',registry,4*bucket)[0];chain=[]
        while pointer:
            require(NODES<=pointer<NODES+COUNT*8 and (pointer-NODES)%8==0 and pointer not in seen,
                    'Invalid/cyclic/duplicate native registry link')
            seen.add(pointer)
            descriptor,next_=struct.unpack_from('<2I',registry,pointer-HASH)
            index=(descriptor-TABLE)//20
            require(0<=index<COUNT and descriptor==TABLE+index*20,'Descriptor outside stock table')
            key=struct.unpack_from('<H',image,descriptor-BASE)[0]
            require(key&127==bucket,'Registry key/bucket mismatch')
            descriptors.setdefault(key,[]).append(descriptor);chain.append(key);pointer=next_
        chains.append(chain)
    require(len(seen)==COUNT,'Native registry omitted descriptors')
    return registry,descriptors,dict(instructions=state.steps,buckets=128,nodes=COUNT,
        longest_chain=max(map(len,chains)),registry_sha256=sha(registry),all_native_links_valid=True,
        distinct_keys=len(descriptors),duplicate_descriptor_keys={str(k):[hex(v) for v in values] for k,values in descriptors.items() if len(values)>1})


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    registry,descriptors,initialization=initialize(image)
    regions=[Region('registry',HASH,registry)]
    selected=(3,5,9,476,530,41,111,897,906,910,912,919,931,977,1027,1028,1048,1049,1050,1083,1086,65535)
    lookups=[]
    for key in selected:
        result=call(image,LOOKUP,0,0,{'d0':key},regions)
        pointer=result['registers']['a0']
        require(pointer==descriptors.get(key,[0])[0],'Native schema lookup differs')
        lookups.append(dict(key=key,descriptor=hex(pointer),registered=bool(pointer)))
    require(descriptors[111]==[MODE_DESCRIPTOR],'Mode descriptor moved')
    member_lookup=call(image,0x6029CC99,0x80,4,{'d0':111},[])
    member_pointer=member_lookup['registers']['a0']
    require(member_pointer==0x6033A434,'Compound member-list pointer differs')
    members=struct.unpack_from('<17H',image,member_pointer-BASE)
    require(members[:4]==(111,111,897,2000),'Compound property members differ')
    data=image[MODE_DESCRIPTOR-BASE:MODE_DESCRIPTOR-BASE+20]
    raw_table,public_table=struct.unpack_from('<2I',data,4)
    size,stride=struct.unpack_from('<2H',data,12)
    require((raw_table,public_table,size,stride,data[17])==(0x60387F94,0x6037F7C0,1472,64,6),
            'Mode conversion layout differs')
    count=size//stride
    values=struct.unpack_from(f'<{count}I',image,public_table-BASE)
    modes=[]
    for index,value in enumerate(values):
        result=call(image,0x602A4E8E,0xE0,16,{'d0':111,'d1':value},regions)
        pointer=result['registers']['d0']
        require(pointer==raw_table+index*stride,'Public-to-compound conversion differs')
        reverse=call(image,0x602A4E67,0xE0,16,{'d0':111,'d1':pointer},regions)
        require(reverse['registers']['d0']==value,'Compound/public round trip differs')
        row=list(struct.unpack_from('<16I',image,pointer-BASE))
        modes.append(dict(public_value=value,row=hex(pointer),compound_words=row,roundtrip=True))
    fallback=[]
    for value in (4,22,23,28,54,55,56,0xFFFFFFFF):
        require(value not in values,'Negative mode value is a stock entry')
        result=call(image,0x602A4E8E,0xE0,16,{'d0':111,'d1':value},regions)
        require(result['registers']['d0']==raw_table,'Unknown value did not use native fallback')
        fallback.append(dict(public_value=value,fallback_public_value=values[0],fallback_row=hex(raw_table)))
    helpers,_=load_helpers(image);compositions=[]
    for raw_mode,aux,public in ((2,0,1),(5,1,3),(5,0,27)):
        destination=0x19010000
        state=E120State(image,0x6029C442,0xF0,88,{'d0':111},
            [Region('helpers',0x47001000,helpers,'rx'),
             Region('compound_output',destination,b'\xa5'*64,'w',True)])
        reads=[]
        for _ in range(5):
            result=state.run({CALLER+7,0x602CB5F2,0x6029C3E2},limit=5000)
            require(result['status']=='breakpoint','Native compound getter stopped unexpectedly')
            pc=state.regs['pc']
            if pc==CALLER+7:break
            if pc==0x602CB5F2:
                key=state.regs['d0'];require(key in (111,897),'Unexpected compound setting read')
                reads.append(key)
                state.skip_service('Explicit current-setting fixture',raw_mode if key==111 else aux)
            else:
                state.skip_service('Explicit compound scratch-buffer pointer')
                state.regs['a0']=destination
        require(pc==CALLER+7 and state.regs['sp']==SP and reads==[111,897],
                'Compound getter did not finish its reviewed reads')
        compound=state.read(destination,64)
        require(compound==struct.pack('<16I',raw_mode,aux,*([0]*14)),
                'Unused compound output words were not zeroed')
        decoded=call(image,0x602A4E67,0xE0,16,{'d0':111,'d1':destination},
                     [*regions,Region('compound_fixture',destination,compound)])
        require(decoded['registers']['d0']==public,'Compound fixture conversion differs')
        compositions.append(dict(current_setting_fixtures={'111':raw_mode,'897':aux},
            native_read_keys=reads,public_value=public,padding_zeroed=True,
            matches_stock_compound=any(compound==image[raw_table-BASE+i*stride:raw_table-BASE+(i+1)*stride] for i in range(count)),
            actual_settings_store_read=False))
    directory=[]
    for key in selected:
        if key>=KEY_COUNT:continue
        record,index=struct.unpack_from('<2H',image,DIRECTORY-BASE+4*key)
        directory.append(dict(key=key,record=hex(record),index=index))
    bank_requests=[]
    for bank in (0,1,2):
        state=E120State(image,0x602CB9AD,0xC0,12,{'d0':bank},
            [Region('opaque_bank_pointer_fixture',0x61871804,struct.pack('<I',0x19080000))])
        result=state.run({0x602CC1CB},limit=100)
        require(result['status']=='breakpoint' and state.regs['pc']==0x602CC1CB,
                'Bank copy did not reach its scalar read boundary')
        require((state.regs['d0'],state.regs['d1'],state.regs['a0']) ==
                (0x85D4,bank*2056,0x19080000),'Bank index/record calculation differs')
        bank_requests.append(dict(bank_index_fixture=bank,record='0x85d4',
                                  first_scalar_index=bank*2056,storage_read_executed=False))
    return dict(passed=True,main_sha256=sha(image),initialization=initialization,
        native_registry_initializer=hex(INIT),native_lookup=hex(LOOKUP),
        base_setting_directory=dict(address=hex(DIRECTORY),entries=KEY_COUNT,
            bank_part_words=1028,bank_stride_words=2056,
            note='Constants from E120 native bounds/bank routines; no bank storage instantiated.'),
        selected_registry_lookups=lookups,selected_record_mappings=directory,
        native_bank_read_requests=bank_requests,
        mode_property=111,stock_mode_conversions=modes,unknown_public_values=fallback,
        compound_members=dict(table=hex(member_pointer),properties=[111,897],terminator=2000,
                              scalar_fixtures=compositions),
        limits=['Type registry and conversion only; no property callbacks, dependency registry or GUI eligibility replay.',
                'A missing type descriptor is not proof of an unused setting ID or free storage.',
                'Compound row padding is not declared spare profile capacity.',
                'Unknown public modes silently fall back; returned data does not prove a new profile was selected.',
                'No saved bank or nonvolatile write, camera access, extra mode or recipe created.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/pipeline_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,registry_nodes=COUNT,mode_roundtrips=23,unknown_value_controls=8)))


if __name__=='__main__':main()
