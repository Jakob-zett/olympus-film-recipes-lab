"""Registered E120 ART variant -> original metadata producer -> job key. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,ENGINE
from e120_lab.capture_handles import Harness,BLOCK_BYTES
from e120_lab import mode_capture as mode,current_settings as current

PROPERTY,RECORD = 362,0x44C1
PRODUCER,END = 0x60237770,0x60237783


def edit(h,value):
    require(value in (0,1,2) and type(value) is int,'Only reviewed variant choices 0, 1, 2')
    s = h.state
    pointer,size,_ = h.records[RECORD]
    before = s.read(pointer,size)
    h.call(0x6029C270,0xE0,16,{'d0':PROPERTY,'d1':value})
    require(s.regs['d0'] == PROPERTY,'ART variant setter result differs')
    h.call(0x6029C1EF,0xF0,20,{'d0':PROPERTY})
    public = s.regs['d0']
    h.call(current.GET,0,4,{'d0':PROPERTY})
    raw = s.regs['d0']
    require(public == raw == value,'ART variant readback differs')
    after = s.read(pointer,size)
    return dict(requested=value,public_readback=public,current_raw=raw,
                record_before=before.hex(),record_after=after.hex(),
                changed_record_byte_indices=[i for i,(a,b) in enumerate(zip(before,after)) if a != b])


def capture(h,row):
    s = h.state
    before = s.read(row['pointer'],BLOCK_BYTES)
    h.call(current.GET,0,4,{'d0':PROPERTY})
    value = s.regs['d0']
    require(value in (0,1,2),'Capture input outside reviewed ART choices')
    s.regs = dict(SAVED,pc=PRODUCER,sp=getattr(h,'stack',SP),psw=0x800,d2=row['pointer'])
    result = s.run({END},limit=50000)
    expected = bytearray(before);expected[19170] = value
    require(result['status'] == 'breakpoint' and s.regs['pc'] == END and s.regs['sp'] == getattr(h,'stack',SP) and
            s.read(row['pointer'],BLOCK_BYTES) == expected,'ART producer did not change exactly its metadata byte')
    return dict(captured_variant=value,only_metadata_byte_19170_changed=True)


def key(h,row):
    s = h.state
    s.write(mode.CONTEXT+188,struct.pack('<I',row['pointer']))
    before = s.read(row['pointer'],BLOCK_BYTES)
    h.call(mode.CONVERTER,0xF0,28,{'a0':mode.CONTEXT,'a1':mode.KEY})
    require(s.read(row['pointer'],BLOCK_BYTES) == before,'Key converter changed metadata')
    data = s.read(mode.KEY,4)
    value = data[0]<<24 | data[1]<<16 | int.from_bytes(data[2:4],'little')
    return value,data.hex()


def run(stock):
    _,blocks = select_e120(stock);image = blocks[0].payload
    require(struct.unpack_from('<HH',image,0x603AA9E0-BASE+4*PROPERTY) == (RECORD,0),
            'Variant property-to-record mapping differs')
    h = Harness(image);s = h.state
    row = h.allocate();h.capture_mode(row,12,104)
    s.write(row['pointer']+18452,struct.pack('<H',3))
    rows=[]
    for value in (0,1,2):
        before = s.read(row['pointer'],BLOCK_BYTES)
        edited = edit(h,value)
        require(s.read(row['pointer'],BLOCK_BYTES) == before,'Current edit changed old image metadata')
        captured = capture(h,row);logical,header = key(h,row)
        require(logical == (0x01020068 if value == 2 else 0x01010068),'Captured variant selected another key')
        rows.append(dict(edit=edited,capture=captured,key=hex(logical),header=header))
        print(json.dumps(dict(variant=value,key=hex(logical),passed=True)),flush=True)
    old = s.read(row['pointer'],BLOCK_BYTES);old_key = key(h,row)
    edit(h,1)
    require(s.read(row['pointer'],BLOCK_BYTES) == old and key(h,row) == old_key,
            'Changing Current retroactively changed captured variant II')
    capture(h,row)
    require(key(h,row)[0] == 0x01010068,'Fresh capture did not adopt explicit variant I')
    h.release(row)
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        property=PROPERTY,record=hex(RECORD),record_index=0,producer=[hex(PRODUCER),hex(END)],cases=rows,
        current_change_keeps_old_metadata=True,fresh_capture_adopts_variant=True,explicit_variant_i_value=1,
        native_instructions=s.steps,camera_accessed=False,firmware_exported=False,
        limits=['Public setter/getter, the bounded variant producer and full key converter execute; no GUI interaction or complete capture trigger is claimed.',
                'Only existing public mode 12/raw mode 104 with scene code 3 and the declared context is qualified.',
                'Values 0 and 1 both select variant I here; 2 selects variant II, which the current private job bridge deliberately rejects.',
                'Other record indices, ART modes, saved banks, Mysets and all other metadata writers are not qualified by this probe.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
            Path(__file__),ROOT/'e120_lab/capture_handles.py',ROOT/'e120_lab/mode_capture.py',
            ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':main()
