"""Native command22 completion-row producer for the existing image handle. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_processing_tables_probe as processing
from e120_lab.lab import ROOT,require,sha
from e120_lab.native_probe import BASE,ENGINE,SAVED,SP,Region
import penf_emulator

ENTRY,STOP,ROWS,GUARD=0x604ED4E2,0x604ED528,0x618929C8,b'\xd7'*16


def produce(h,owner):
    front=processing.logger.task.scratch.reset.front
    state=h.s;outer=front.fixture.cap.OUTER
    handle=owner['handle']
    require(1<=handle<front.capture_handles.COUNT,'Unqualified capture handle')
    row=ROWS+(handle-1)*8
    # These are declared command inputs. Pointer fields are written only by
    # the original receiver tail and original native handle lookup.
    state.write(outer+24,struct.pack('<I',22))
    state.write(outer+32,struct.pack('<I',handle))
    before=state.read(outer,288)
    require(not any(r.address<row+8 and row<r.address+len(r.data) for r in state.regions),
            'Completion row overlaps existing state')
    state.ram('native_capture_completion_row',row,b'\xa5'*8)
    for name,address in (('before',row-16),('after',row+8)):
        state.regions.extend((Region('completion_guard_'+name,address,GUARD,'w',True),
                              Region('completion_guard_'+name+'_alias',address+0x40000000,
                                     GUARD,'w',False,'completion_guard_'+name)))
    state.write(SP+12,struct.pack('<I',outer))
    state.regs=dict(SAVED,pc=ENTRY,sp=SP,psw=0x800)
    start=state.steps
    result=state.run({STOP},limit=10000)
    require(result['status']=='breakpoint' and state.regs['pc']==STOP
            and state.regs['sp']==SP,'Original completion producer stopped before its boundary')
    expected=bytearray(before)
    struct.pack_into('<2I',expected,0,row+4,row)
    struct.pack_into('<2I',expected,184,handle,owner['pointer'])
    expected[227]=1
    require(state.read(outer,288)==expected and state.read(row,8)==struct.pack('<2I',0,1),
            'Original completion producer changed another context field or used another row')
    require(state.read(row-16,16)==GUARD and state.read(row+8,16)==GUARD,
            'Completion producer crossed row guards')
    return dict(entry=hex(ENTRY),stop=hex(STOP),command=22,handle=handle,
                row=hex(row),metadata=hex(owner['pointer']),context_pointer_fields=[hex(row+4),hex(row)],
                context_active_flag=1,initial_row='0000000001000000',
                native_instructions=state.steps-start,only_expected_fields_changed=True,
                guards_unchanged=True,
                scope='Original receiver tail plus native metadata lookup on a real allocated handle. Command22 is declared; queue receipt and preceding payload construction remain unexecuted.')


def run(stock,output):
    front=processing.logger.task.scratch.reset.front
    original=front.fixture.Harness
    observations=[];instances=[]
    class CompletionHarness(original):
        def __init__(self,image,directory):
            super().__init__(image,directory);instances.append(self)
        def capture_original(self,owner,raw):
            super().capture_original(owner,raw)
            observations.append(produce(self,owner))
    with patch.object(front.fixture,'Harness',CompletionHarness):
        report=processing.run(stock,output)
    require(len(observations)==1 and len(instances)==1,'Unexpected completion producer count')
    state=instances[0].s;row=int(observations[0]['row'],16)
    require(state.read(row-16,16)==GUARD and state.read(row+8,16)==GUARD,
            'Converter crossed completion-row guards')
    report['native_completion_context']=observations[0]
    report['completion_row_after']=state.read(row,8).hex()
    report['limits'].append('OUTER+4 now points to the per-handle completion/status row produced by the original command22 receiver tail. It is not a request/parameter-buffer pointer. Other command types and the full queue receiver remain unqualified.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text())
    digest,original=sha(engine.read_bytes()),sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256']
            and original==proof['stock_engine_sha256'],'Engine identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):
        report=run(args.stock.read_bytes(),args.out)
    require(sha(engine.read_bytes())==digest and sha(ENGINE.read_bytes())==original,'Engine changed')
    print(json.dumps({key:report[key] for key in ('probe_completed','reached_prepare','full_converter_returned')}))


if __name__=='__main__':main()
