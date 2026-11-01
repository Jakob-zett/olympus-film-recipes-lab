"""Exact producer-prefix ABI/footprint checks for the runtime-busy gate. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import SP,Region,ENGINE
from e120_lab import complete_bundle as bundle
from e120_lab.capture_handles import SLOTS


def run(stock,directory):
    _,blocks=select_e120(stock);original=blocks[0].payload
    linked=bundle.build(original,directory);modified=bundle.candidate(original,linked)
    rows=[]
    cases=[(state,0x80B,0,0) for state in (3,4,7,8,9)]
    cases += [(7,0x00B,0,0),(7,0x80B,0x44000000,104),(7,0x80B,0,0x9EC3)]
    for state,psw,payload,error in cases:
        stock_state=bundle.gate_state(original,0x60237CE2,4)
        actual=bundle.gate_state(modified,0x60237CE2,4)
        stock_state.regs['psw']=actual.regs['psw']=psw
        registry=bytearray(bundle.REGISTRY_BYTES);registry[:4]=b'E2CR'
        struct.pack_into('<4I',registry,32,0x19E00000,payload,7,error)
        slots=bytearray(29*20);struct.pack_into('<H',slots,20,4)
        struct.pack_into('<I',slots,20+12,0x19E00000)
        actual.regions.append(Region('linked_registry_helper',bundle.EXTENSION,linked[0],'rx'))
        actual.ram('declared_registry',bundle.REGISTRY,registry)
        actual.ram('declared_runtime_state',bundle.RUNTIME_STORAGE,struct.pack('<I',state))
        actual.ram('declared_native_slots',SLOTS,slots)
        a=stock_state.run({0x60237CE7},limit=100)
        b=actual.run({0x60237CE7},limit=1000)
        require(a['status']==b['status']=='breakpoint' and actual.regs==stock_state.regs,
                'Busy gate changed original prefix registers, PSW or MDR')
        require(actual.read(SP,44)==stock_state.read(SP,44) and
                actual.read(0x19E00000,20480)==stock_state.read(0x19E00000,20480) and
                actual.read(SLOTS,len(slots))==slots and
                actual.read(bundle.RUNTIME_STORAGE,4)==struct.pack('<I',state),
                'Busy gate changed caller/native metadata or runtime state')
        expected=bytearray(registry)
        if not payload and not error:struct.pack_into('<I',expected,32+12,0x9EC2)
        require(actual.read(bundle.REGISTRY,bundle.REGISTRY_BYTES)==expected,
                'Busy gate changed more than the fresh row error')
        rows.append(dict(state=state,input_psw=hex(psw),existing_payload=hex(payload),
                         previous_error=hex(error),result_error=hex(struct.unpack_from('<I',expected,44)[0]),
                         all_prefix_registers_equal=True,caller_frame_and_metadata_equal=True,
                         instructions=b['completed']))
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(linked[0]),gates_sha256=sha(linked[2]),
        cases=rows,camera_accessed=False,
        limits=['Declared live handle/registry row and exact producer prefix only; full capture interleaves are in preset_transaction.',
                'Existing payload pointer is deliberately unmapped to prove the gate does not dereference or overwrite a prior binding.',
                'IRQ preservation is checked for enabled and disabled inputs; inter-CPU coherence and actual camera scheduling are not modeled.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(bundle.__file__),bundle.GATE_ASM,ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    result=run(args.stock.read_bytes(),args.out/'build')
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(result['cases']))))


if __name__=='__main__':main()
