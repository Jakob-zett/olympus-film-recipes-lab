"""Original Take-state reset excerpt and native query-10 bit semantics. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,CALLER,SP,SAVED,Region,ENGINE,execute,memory
from e120_lab.runtime import E120State

FLAGS=0x61844144
RESET_START,RESET_END=0x601C78D0,0x601C790D
QUERY=0x6021ECBB


def reset_flags(image):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    result=execute([
        Region('native_reset_excerpt',RESET_START,image[RESET_START-BASE:RESET_END-BASE],'rx'),
        Region('reset_counters_and_flags',FLAGS-8,b'\xa5'*12,'rw',True),
        Region('reset_small_fields',0x61844279,b'\xa5'*9,'rw',True)],
        {'pc':RESET_START},RESET_END,limit=100)
    require(result['status']=='returned' and memory(result,'reset_counters_and_flags')==bytes(12) and
            memory(result,'reset_small_fields')==bytes(9),'Original reset excerpt differs')
    flags=memory(result,'reset_counters_and_flags')[-4:]
    return flags,dict(native_excerpt=[hex(RESET_START),hex(RESET_END)],
        native_instructions=result['completed'],flags_word=struct.unpack('<I',flags)[0],
        preceding_initialization_and_later_writes_executed=False,
        scope='Exact reset stores only; not a measured idle/ready state or full Take subsystem startup.')


def attach_reset_flags(state,image):
    flags,proof=reset_flags(image)
    # Deliberately expose only the observed four-byte field, read-only. Other
    # Take globals and state mutations must fault rather than inherit zeroes.
    require(not any(r.address<FLAGS+4 and FLAGS<r.address+len(r.data) for r in state.regions),
            'Take flags overlap an existing fixture')
    state.regions.append(Region('declared_post_reset_take_flags',FLAGS,flags,'r'))
    return proof


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    flags,proof=reset_flags(image)
    require(struct.unpack_from('<I',image,0x602FF57C-BASE+9*4)[0]==0x6021ED2A,
            'Query 10 dispatcher changed')
    rows=[]
    for value,wanted in ((0,0),(8,1),(0xFFFFFFF7,0),(0xFFFFFFFF,1)):
        s=E120State(image,QUERY,0x80,16,{'d0':10},[
            Region('declared_flags',FLAGS,struct.pack('<I',value),'r')])
        result=s.run({CALLER+7},limit=100)
        require(result['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP and
                s.regs['d0']==wanted and all(s.regs[k]==v for k,v in SAVED.items()) and
                s.read(FLAGS,4)==struct.pack('<I',value),'Native Take query-10 result differs')
        rows.append(dict(flags=hex(value),query=10,result=wanted,instructions=s.steps))
    return dict(passed=True,stock_sha256=sha(stock),reset=proof,query_cases=rows,
        camera_accessed=False,real_camera_state_known=False,
        limits=['Zero is derived from the original reset stores, not selected to force recall success.',
                'The later live value and meaning of this flag in an operating camera remain unqualified.',
                'Only query 10 and four explicit flag patterns are executed; other query IDs or Take fields are not supplied.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    result=run(args.stock.read_bytes());args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,queries=len(result['query_cases']))))


if __name__=='__main__':main()
