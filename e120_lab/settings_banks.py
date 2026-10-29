"""Native E120 whole-bank copies with guarded, synthetic u32 record payloads.

SPDX-License-Identifier: MIT
Executes scalar record readers/writers and alias conversion on CPU0. The
nine allocated banks are fixtures, not a claim about camera bank count.
A stock record suffix is parsed separately. No complete store initialization,
callbacks, checksums or nonvolatile backend are modeled.
"""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import Region, CALLER, SP, SAVED, ENGINE
from e120_lab.runtime import E120State

WORDS=1028
BANK_COUNT=9
BANK_WORDS=18540
ACTIVE_WORDS=2060
STRIDE=2*WORDS*4
BANKS,ACTIVE=0x19100010,0x19200010
GUARD=b'\xc3'*16


def record_declarations(image):
    directory=0x19300000
    state=E120State(image,0x600760D6,0xF0,44,
        {'a0':0x600FB9F0,'a1':0,'d0':directory},
        [Region('record_directory',directory,bytes(4096*8),'rw',True)])
    result=state.run({CALLER+7},limit=200000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            f"Native record parser stopped: {result['status']} {result.get('fault')}")
    require(all(state.regs[k]==v for k,v in SAVED.items()),'Record parser changed saved registers')
    data=state.read(directory,4096*8);rows=[]
    for key,count,payload in ((0x85D4,BANK_WORDS,0x600FB9F4),
                               (0x8B54,1030,0x6010DD64),(0x8B64,ACTIVE_WORDS,0x6010ED80)):
        actual=struct.unpack_from('<HHI',data,(key>>4)*8)
        require(actual==(key,count,payload),'Native record descriptor differs')
        rows.append(dict(record=hex(key),declared_u32_elements=count,stock_payload=hex(payload)))
    return dict(native_parser='0x600760d6',source_suffix_start='0x600fb9f0',
        instructions=state.steps,registered_records=sum(bool(struct.unpack_from('<I',data,i+4)[0]) for i in range(0,len(data),8)),
        selected_records=rows,
        scope='Native parsing of a stock record suffix into a synthetic directory, with direct readonly ROM payload pointers; not whole Mode-store initialization or saved camera data.')


def markers(tag,count):
    return b''.join(struct.pack('<I',((tag<<24) ^ (i*0x10001))&0xFFFFFFFF) for i in range(count))


def execute(image, entry, registers, banks, active):
    require(len(banks)==BANK_WORDS*4 and len(active)==ACTIVE_WORDS*4,'Unexpected fixture extent')
    frame=12
    state=E120State(image,entry,0xC0,frame,registers,
        [Region('cpu0',0x8050,bytes(4)),
         Region('bank_pointers',0x61871804,struct.pack('<2I',BANKS,ACTIVE)),
         Region('banks',BANKS-16,GUARD+banks+GUARD,'rw',True),
         Region('active',ACTIVE-16,GUARD+active+GUARD,'rw',True)])
    result=state.run({CALLER+7},limit=1000000)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP,
            f"Native bank call stopped: {result['status']} {result.get('fault')}")
    require(all(state.regs[k]==(registers.get(k,v)) for k,v in SAVED.items()),'Saved register changed')
    for pointer,length in ((BANKS,len(banks)),(ACTIVE,len(active))):
        require(state.read(pointer-16,16)==GUARD and state.read(pointer+length,16)==GUARD,
                'Bank copy crossed a payload boundary')
    return state.read(BANKS,len(banks)),state.read(ACTIVE,len(active)),state


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    declarations=record_declarations(image)
    headers=[]
    for address,key,count in ((0x600FB9F0,0x85D4,BANK_WORDS),(0x6010DD60,0x8B54,1030),(0x6010ED7C,0x8B64,ACTIVE_WORDS)):
        require(struct.unpack_from('<2H',image,address-0x60021020)==(key,count),'Stock record-header candidate differs')
        headers.append(dict(address=hex(address),record=hex(key),declared_u32_elements=count))
    original=b''.join(markers(0x11*(i+1),2*WORDS) for i in range(BANK_COUNT)) + markers(0xEF,36)
    active=markers(0x44,ACTIVE_WORDS);cases=[]
    for bank in range(BANK_COUNT):
        banks,loaded,state=execute(image,0x602CB9AD,{'d0':bank},original,active)
        require(banks==original and loaded==original[bank*STRIDE:(bank+1)*STRIDE]+active[STRIDE:],
                'Bank load did not copy exactly both parts')
        cases.append(dict(operation='load',bank_fixture=bank,instructions=state.steps,
                          copied_words=2*WORDS,other_storage_unchanged=True,guards_preserved=True))
        saved,current,state=execute(image,0x602CB9E9,{'d0':bank},original,active)
        expected=bytearray(original);expected[bank*STRIDE:(bank+1)*STRIDE]=active[:STRIDE]
        require(saved==expected and current==active,'Save changed another bank or source')
        cases.append(dict(operation='save',bank_fixture=bank,instructions=state.steps,
                          copied_words=2*WORDS,other_storage_unchanged=True,guards_preserved=True))
        again,roundtrip,state=execute(image,0x602CB9AD,{'d0':bank},saved,bytes(ACTIVE_WORDS*4))
        require(again==saved and roundtrip==active[:STRIDE]+bytes(16),'Save/load round trip differs')
        cases.append(dict(operation='save_then_reload',bank_fixture=bank,instructions=state.steps,
                          both_parts_identical=True,guards_preserved=True))
    cells=[]
    for key,bank,part in ((0,0,0),(1027,0,0),(0,0,1),(1027,0,1),
                          (111,1,0),(897,2,1),(1028,0,0),(65535,0,1),(0,0,2)):
        banks,current,state=execute(image,0x602CBA25,{'d0':key,'d1':bank,'a0':part},original,active)
        expected=struct.unpack_from('<I',original,4*(bank*2*WORDS+part*WORDS+key))[0] if key<WORDS else 0
        require(state.regs['d0']==expected and banks==original and current==active,
                'Native cell reader bounds/index behavior differs')
        cells.append(dict(key=key,bank_fixture=bank,part_fixture=part,value=hex(expected),
                          invalid_key_returns_zero=key>=WORDS,
                          aliases_next_bank=(key,bank,part)==(0,0,2)))
    return dict(passed=True,main_sha256=sha(image),bank_fixture_count=BANK_COUNT,stock_record_headers=headers,
        native_record_declarations=declarations,
        saved_payload_tail_words=36,active_payload_tail_words=4,tail_words_preserved=True,
        words_per_part=WORDS,bytes_per_bank=STRIDE,copy_cases=cases,cell_read_cases=cells,
        model_scope='Synthetic record payloads and global pointers; all copy, scalar read/write and CPU0 pointer conversion instructions execute natively.',
        limits=['Fixture sizes match natively parsed stock record declarations; whole Mode-store initialization and UI bank count remain unqualified.',
                'Part index 2 aliases the next bank; it is not extra storage.',
                'These copies do not validate setting values or publish effective capture parameters.',
                'No nonvolatile write, store checksum, reset, callbacks, migration or power-loss recovery proved.'],
        camera_accessed=False,firmware_exported=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,copy_cases=len(report['copy_cases']),cell_cases=len(report['cell_read_cases']),nonvolatile_write=False)))


if __name__=='__main__':main()
