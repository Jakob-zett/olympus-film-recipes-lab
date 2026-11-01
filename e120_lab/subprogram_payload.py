"""Bounded embedded-program provenance and H8 byte-pattern inspection. MIT.

Does not resolve physical placement, execute the secondary processor or send
the program to hardware. Decoder output alone is not a free-space proof.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State

BLOB=0x60042B00
SIZE=0x17CC0
ALIAS=0xA0042B00
START,STOP=0x6007E351,0x6007E3CE
WRAPPER=ROOT/'e120_lab/h8_window.c'
GNU=ROOT/'toolchains/mn103-gnu-src'
BUILD=ROOT/'toolchains/mn103-disasm-build'


def build_decoder(directory):
    binary=directory/'h8-window'
    command=['/usr/bin/cc','-O1',f'-I{BUILD}/opcodes',f'-I{BUILD}/bfd',
             f'-I{GNU}/include',f'-I{GNU}/opcodes',str(WRAPPER),
             str(GNU/'opcodes/h8300-dis.c'),str(BUILD/'libiberty/libiberty.a'),'-o',str(binary)]
    subprocess.run(command,check=True,capture_output=True,text=True)
    return binary,command


def provenance(image):
    payload=image[BLOB-BASE:BLOB-BASE+SIZE]
    state=E120State(b'',START,0,0,regions=[
        Region('original_load_selector_checksum',START,image[START-BASE:STOP-BASE],'rx'),
        Region('original_address_normalizer',0x6007F686,image[0x6007F686-BASE:0x6007F6CA-BASE],'rx'),
        Region('declared_subprogram_alias',ALIAS,payload,'r')])
    state.regions=[r for r in state.regions if r.name!='main']
    state.regs=dict(SAVED,pc=START,sp=SP,psw=0x800,d0=0)
    result=state.run({STOP},limit=1000000)
    require(result['status']=='breakpoint' and state.regs['pc']==STOP,
            f'Embedded payload prefix failed: {result.get("fault")}')
    checksum=sum(row[0] for row in struct.iter_unpack('>I',payload))&0xFFFFFFFF
    require((state.regs['a2'],state.regs['a3'])==(ALIAS,SIZE) and
            state.read(SP+12,4)==bytes(4) and
            struct.unpack('<I',state.read(SP+8,4))[0]==checksum,
            'Original payload selection or big-endian checksum differs')
    return dict(selector=0,entry=hex(START),stop_before=hex(STOP),source=hex(BLOB),
                source_alias=hex(ALIAS),bytes=SIZE,sha256=sha(payload),checksum=hex(checksum),
                native_instructions=state.steps,both_candidate_ranges_unmapped=True,
                transfer_executed=False,hardware_accessed=False)


def decode(binary,address,raw):
    output=subprocess.check_output([str(binary),hex(address),raw.hex()],text=True)
    rows=[]
    for line in output.splitlines():
        fields=line.split('\t')
        require(len(fields)>=3,'Malformed disassembler output')
        rows.append(dict(address=int(fields[0],16),bytes=int(fields[1]),assembly=' '.join(fields[2:])))
    require(sum(row['bytes'] for row in rows)==len(raw),'Decoder did not cover the exact window')
    return rows


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    proof=provenance(image)
    binary,command=build_decoder(directory)
    negative=[]
    for origin,data in (('','00'),('0','0'),('0','gg'),('0x1000000','0000'),('0xffffff','0000')):
        result=subprocess.run([str(binary),origin,data],capture_output=True,text=True)
        require(result.returncode==2 and not result.stdout,'Malformed decoder input was accepted')
        negative.append(dict(origin=origin,hex=data,rejected=True))
    rows=[]
    for offset,begin,end,value in ((0x23961,0x23960,0x23966,0x40941480),
                                    (0x2CF9A,0x2CF98,0x2CFA0,0x806B6C13),
                                    (0x31096,0x31094,0x3109C,0x806B6C13)):
        require(struct.unpack_from('<I',image,offset)[0]==value and
                BLOB-BASE<=begin<end<=BLOB-BASE+SIZE,'Candidate moved outside the selected payload')
        raw=image[begin:end]
        instructions=decode(binary,BASE+begin-BLOB,raw)
        require(len(instructions)==2 and instructions[0]['bytes']==4 and
                instructions[0]['assembly'].startswith('mov.w') and
                instructions[1]['assembly'].startswith('bra' if offset==0x23961 else 'mov.w'),
                'H8 window no longer has the reviewed instruction pattern')
        rows.append(dict(offset=hex(offset),little_endian_candidate=hex(value),
            window_start=hex(begin),window_hex=raw.hex(),decoded_h8s_instructions=instructions,
            candidate_crosses_decoded_instruction_boundary=True,
            placement_reference_resolved=False,
            limitation='Bounded payload and local decoder evidence only; full secondary-CPU control flow and all consumers remain unqualified.'))
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),payload_provenance=proof,
        rows=rows,decoder_input_controls=negative,decoder_sha256=sha(binary.read_bytes()),build_command=command,
        decoder='GNU print_insn_h8300s; not a measured physical CPU model',
        free_space_proven=False,camera_accessed=False,
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),WRAPPER,GNU/'opcodes/h8300-dis.c',GNU/'include/opcode/h8300.h',
             BUILD/'opcodes/config.h',BUILD/'bfd/bfd.h',BUILD/'libiberty/libiberty.a',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,byte_patterns=len(report['rows']),placement_approved=False)))


if __name__=='__main__':main()
