"""Build the missing 3x56 processing tables from native records, then continue. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_logger_probe as logger
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,ENGINE,SAVED,SP,Region
import penf_emulator

TABLE, SIZE, INIT, GETTER = 0xA1C18188, 368, 0x60219E67, 0x60218E26
QUERY = 0x60076B5A
PROGRAM, POINTERS = 0x1BF00000, 0x1BF10000
GUARD = b'\xd7'*16


def inputs(state,image):
    pairs = [struct.unpack_from('<28H',image,0x602FD2F2-BASE+bank*56) for bank in range(3)]
    keys = sorted({key for bank in pairs for key in bank}|{0xCD82,0x8042,0x8052,0x8062})
    program = bytearray()
    for index,key in enumerate(keys):
        program += b'\xfc\xcc'+struct.pack('<I',key)
        at = PROGRAM+len(program)
        program += b'\xdd'+struct.pack('<i',QUERY-at)+bytes((0,4))
        program += b'\xfc\x80'+struct.pack('<I',POINTERS+index*4)
    state.regions.append(Region('native_record_query_program',PROGRAM,bytes(program),'rx'))
    state.ram('native_record_query_pointers',POINTERS,bytes([0xA5])*(len(keys)*4),aliases=False)
    state.regs = dict(SAVED,pc=PROGRAM,sp=SP,psw=0x800)
    result = state.run({PROGRAM+len(program)},limit=200000)
    require(result['status']=='breakpoint' and state.regs['pc']==PROGRAM+len(program)
            and state.regs['sp']==SP and all(state.regs[k]==v for k,v in SAVED.items()),
            f'Native source-record queries stopped: {result.get("fault")}')
    pointers = struct.unpack('<'+'I'*len(keys),state.read(POINTERS,len(keys)*4))
    records = {key:state.read(pointer,8) for key,pointer in zip(keys,pointers)}
    require(all(all(value<0x8000 for value in struct.unpack('<4H',records[key]))
                for key in keys if key!=0x8062),
            'Record values exceed the positive Q8 arithmetic case')
    return pairs,records,dict(zip(keys,pointers))


def initialize(state,image):
    pairs,records,pointers = inputs(state,image)
    values = {key:struct.unpack('<4H',data) for key,data in records.items()}
    expected = []
    for bank in pairs:
        row = []
        for first,second in zip(bank[::2],bank[1::2]):
            row.extend(((a*b)>>8)&0xFFFF for a,b in zip(values[first],values[second]))
        row[-4:] = [((a*b)>>8)&0xFFFF for a,b in zip(row[-4:],values[0xCD82])]
        expected.extend(row)
    for index in range(4):
        selected = values[0x8062][index]
        selected = 3 if selected>=14 else selected
        expected.extend((values[0x8042][index],values[0x8052][index],
                         expected[selected*4+2],expected[selected*4+3]))
    require(len(expected)==SIZE//2,'Unexpected processing-table extent')
    state.ram('native_processing_tables',TABLE,bytes([0xA5])*SIZE)
    # Writable guards expose stores. Reads from unknown adjacent state remain
    # forbidden, including the neighboring globals at 0xa1c18180.
    for name,address in (('before',TABLE-16),('after',TABLE+SIZE)):
        cached=address-0x40000000
        state.regions.extend((Region('processing_guard_'+name,cached,GUARD,'w',True),
                              Region('processing_guard_'+name+'_alias',address,GUARD,'w',False,
                                     'processing_guard_'+name)))
    _,steps = invoke(state,INIT,0xF0,32,{})
    actual = state.read(TABLE,SIZE)
    require(actual==struct.pack('<'+'H'*len(expected),*expected),
            'Native processing-table output differs from record-derived Q8 oracle')
    require(state.read(TABLE-16,16)==GUARD and state.read(TABLE+SIZE,16)==GUARD,
            'Native processing initializer crossed its bounds')
    require(all(state.read(pointer,8)==records[key] for key,pointer in pointers.items()),
            'Processing initializer changed a source record')
    selectors=[]
    for selection,bank in ((0,0),(1,0),(2,1),(3,2)):
        invoke(state,GETTER,0,0,{'d0':selection})
        require(state.regs['a0']==TABLE+bank*112,'Native table selector differs')
        selectors.append(dict(input=selection,bank=bank,address=hex(state.regs['a0'])))
    return dict(passed=True,initializer=hex(INIT),bytes=SIZE,native_instructions=steps,
                table_count=3,halfwords_per_table=56,extra_halfwords=16,
                record_count=len(records),source_records={hex(k):v.hex() for k,v in records.items()},
                output_sha256=sha(actual),oracle_matches=True,source_records_unchanged=True,
                guards_unchanged=True,native_selectors=selectors,
                scope='Positive Q8 arithmetic on initialized laboratory records with firmware defaults. No live calibration, hardware ownership or camera startup is inferred.')


def run(stock,output):
    front=logger.task.scratch.reset.front
    original=front.fixture.Harness
    initialization=[]

    class ProcessingHarness(original):
        def __init__(self,image,directory):
            super().__init__(image,directory)
            logger.initialize(self.s,image)
            initialization.append(initialize(self.s,image))

    with patch.object(front.fixture,'Harness',ProcessingHarness):
        report=logger.continuation(stock,output)
    require(len(initialization)==1,'Unexpected processing-table producer count')
    report['processing_table_initialization']=initialization[0]
    report['limits'].append('The original 368-byte processing-table initializer executes on firmware-default laboratory records; neighboring unreadable guards do not supply missing state. Other capture/calibration inputs remain unqualified.')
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
