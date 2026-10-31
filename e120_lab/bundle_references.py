"""Classify E120 bundle-space reference candidates without declaring RAM free.

SPDX-License-Identifier: MIT
JPEG syntax and bounded native instruction witnesses are checked. Unparsed
main/resource payloads explicitly remain unresolved, even when they look like
code for another processor or graphical data.
"""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import struct

from PIL import Image

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, CALLER, STACK, SP, SAVED, ENGINE, Region, execute
from e120_lab.runtime import E120State
from e120_lab import firmware_bundle as bundle
from tools.penf_code_space_reference_audit import containing_asset, jpeg_layout

BRANCHES = {0x609BFBAB:(0xC9,16,1),0x6108CCB7:(0xC8,17,4),
            0x6108ECEB:(0xC8,17,4),0x6108F00A:(0xC8,18,4),
            0x61092813:(0xC8,17,4),0x6109798E:(0xC8,17,4)}
WITNESS = 0x13572468
CMIO, CMIO_BYTES = 0x601ADE40, 103552
GIF, GIF_BYTES = 0x60F3B0EE, 12708


def regions_without_candidate(image):
    return [Region('main_before_candidate',BASE,image[:bundle.EXTENSION-BASE],'rx'),
            Region('main_after_candidate',bundle.END,image[bundle.END-BASE:],'rx')]


def short_sequence(image,start,end,registers,stack=None):
    regions=regions_without_candidate(image)
    if stack is not None:regions.append(Region('declared_stack',STACK,stack,'rw'))
    result=execute(regions,dict(SAVED,pc=start,sp=SP,psw=0x800,**registers),end,limit=20,timeout=120)
    require(result['status']=='returned' and result['registers']['pc']==end,
            f'Instruction witness did not reach its boundary: {result.get("fault")}')
    return result


def instruction_case(image,at):
    if at in BRANCHES:
        opcode,displacement,value=BRANCHES[at]
        expected=bytes((opcode,displacement,0x94,0x80,value))
        require(image[at-BASE:at-BASE+5]==expected,'Reviewed branch/moves encoding changed')
        pcs=[]
        for flags in (0x800,0x80F):
            result=execute(regions_without_candidate(image),dict(SAVED,pc=at,sp=SP,psw=flags),
                           0xFFFFFFFF,limit=1,timeout=120)
            require(result['status']=='instruction_limit' and
                    result['registers']['pc'] in (at+2,at+displacement),
                    'Relative branch used an unexpected target')
            pcs.append(hex(result['registers']['pc']))
        result=short_sequence(image,at+2,at+5,{'a1':WITNESS})
        require(result['registers']['a0']==WITNESS and result['registers']['d0']==value,
                'Following moves differ from their native decoding')
        return dict(classification='mn103_instruction_bytes',resolved=True,
            instruction_start=hex(at),encoding=expected.hex(),branch_destinations=pcs,
            moves_result={'a0':hex(WITNESS),'d0':value},candidate_page_unmapped=True,
            meaning='The apparent word spans relative-branch and register/immediate-move encodings.')
    if at==0x609617F5:
        start=at-1;expected=bytes.fromhex('5c082c6660')
        require(image[start-BASE:start-BASE+5]==expected,'Stack/immediate move encoding changed')
        stack=bytearray(65536);struct.pack_into('<I',stack,SP-STACK+8,WITNESS)
        result=short_sequence(image,start,start+5,{},stack)
        require(result['registers']['a0']==WITNESS and result['registers']['d0']==0x6066,
                'Stack/immediate witness differs')
        return dict(classification='mn103_instruction_bytes',resolved=True,
            instruction_start=hex(start),encoding=expected.hex(),candidate_page_unmapped=True,
            meaning='The apparent address crosses a stack displacement, opcode and 16-bit immediate; the immediate is 0x6066.')
    if at==0x609C2309:
        start=at-1;expected=bytes.fromhex('dfb010948001')
        require(image[start-BASE:start-BASE+6]==expected,'Return/moves encoding changed')
        state=E120State(image,start,0xB0,16)
        state.regions=[r for r in state.regions if r.name!='main']+regions_without_candidate(image)
        result=state.run({CALLER+7},limit=20)
        require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
                all(state.regs[k]==v for k,v in SAVED.items()),'Native return witness failed')
        result=short_sequence(image,start+3,start+6,{'a1':WITNESS})
        require(result['registers']['a0']==WITNESS and result['registers']['d0']==1,'Moves after return differ')
        return dict(classification='mn103_instruction_bytes',resolved=True,
            instruction_start=hex(start),encoding=expected.hex(),candidate_page_unmapped=True,
            meaning='The word spans the return save-mask/frame-size and subsequent move opcodes.')
    raise ValueError('No reviewed MN103 boundary for this byte match')


def endpoint_case(image):
    state=E120State(image,0x6004200D,0,0,{'d0':3})
    state.regions=[r for r in state.regions if r.name!='main']+regions_without_candidate(image)
    result=state.run({CALLER+7},limit=100)
    require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and
            state.regs['d0']==bundle.EXTENSION,'Native original section endpoint differs')
    return dict(classification='original_section_endpoint',resolved=True,
                native_getter='0x6004200d',section=3,result=hex(state.regs['d0']),
                candidate_page_unmapped=True,meaning='Exclusive boundary used by the loader; intentionally changed by the bundle.')


def cmio_case(image,at):
    payload=image[CMIO-BASE:CMIO-BASE+CMIO_BYTES]
    require(len(payload)==CMIO_BYTES and payload[:4]==b'CMIO' and CMIO<=at<at+4<=CMIO+CMIO_BYTES,
            'Reference not inside the reviewed tuning block')
    state=E120State(image,0x6049E1F5,0x20,8,{'a0':0x19000000})
    result=state.run({0x6048387D},limit=100)
    require(result['status']=='breakpoint' and state.regs['pc']==0x6048387D and
            tuple(state.regs[k] for k in ('a0','a1','d0'))==(0x19000000,CMIO+0x40000000,CMIO_BYTES),
            'Native tuning-block transfer boundary differs')
    return dict(classification='cmio_payload_unresolved',resolved=False,
                block_start=hex(CMIO),block_bytes=CMIO_BYTES,block_sha256=sha(payload),
                offset_in_block=hex(at-CMIO),native_copy_boundary='0x6048387d',
                transfer_executed=False,field_semantics_known=False,
                meaning='Inside the bounded tuning data, not a main-CPU instruction. Its precise field interpretation remains open.')


def gif_spans(data):
    require(data[:6] in (b'GIF87a',b'GIF89a') and len(data)>=13,'Invalid GIF header')
    pos=13+(3*(1<<((data[10]&7)+1)) if data[10]&128 else 0)
    spans=[]
    while pos<len(data):
        marker=data[pos];pos+=1
        if marker==0x3B:return spans,pos
        if marker==0x21:
            require(pos<len(data),'Missing GIF extension label');pos+=1;record=False
        else:
            require(marker==0x2C and pos+9<=len(data),'Invalid GIF image descriptor')
            packed=data[pos+8];pos+=9
            if packed&128:pos+=3*(1<<((packed&7)+1))
            require(pos<len(data),'Missing GIF LZW code size');pos+=1;record=True
        while True:
            require(pos<len(data),'Truncated GIF subblock')
            size=data[pos];pos+=1
            if size==0:break
            require(pos+size<=len(data),'GIF subblock exceeds payload')
            if record:spans.append(dict(start=pos,end=pos+size))
            pos+=size
    raise ValueError('GIF trailer missing')


def gif_case(image,at):
    data=image[GIF-BASE:GIF-BASE+GIF_BYTES]
    spans,end=gif_spans(data);relative=at-GIF
    covering=[x for x in spans if x['start']<=relative and relative+4<=x['end']]
    require(len(covering)==1 and end==len(data),'Candidate not wholly inside the bounded GIF image data')
    with Image.open(io.BytesIO(data)) as picture:
        require(picture.format=='GIF','GIF parser/decoder disagree')
        dimensions=list(picture.size);frames=picture.n_frames
        for i in range(frames):picture.seek(i);picture.load()
    # Actual selector's constant size/pointer and store, before its next branch.
    result=execute([*regions_without_candidate(image),
                    Region('selected_web_asset',0xA1C49248,bytes(4),'rw',True)],
                   dict(SAVED,pc=0x60E2E2AD,sp=SP,psw=0x800),0x60E2E2BC,limit=10,timeout=120)
    require(result['status']=='returned' and result['registers']['d0']==GIF and
            result['registers']['d2']==GIF_BYTES,'Native GIF pointer/size selection differs')
    return dict(classification='gif_image_data',resolved=True,start=hex(GIF),bytes=GIF_BYTES,
                sha256=sha(data),dimensions=dimensions,frames=frames,fully_decoded=True,
                compressed_subblock=covering[0],offset_in_gif=relative,
                native_selector_excerpt=['0x60e2e2ad','0x60e2e2bc'],
                meaning='Compressed GIF image data inside the native pointer/length pair; no main-CPU pointer field.')


def run(stock,bundle_report):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(bundle_report['main_sha256']==sha(image) and bundle_report['stock_sha256']==sha(stock),
            'Reference inventory is from another firmware')
    inventory=bundle.reference_inventory(blocks)
    require(inventory==bundle_report['reference_inventory'],'Reference inventory is stale or incomplete')
    by_kind={hex(b.kind):b for b in blocks}
    rows=[];jpegs={}
    for hit in inventory['literal_candidates']:
        block=by_kind[hit['component']];offset=int(hit['offset'],16)
        require(struct.unpack_from('<I',block.payload,offset)[0]==int(hit['value'],16),
                'Recorded word differs from the actual source bytes')
        row=dict(hit)
        if block.kind==0x100:
            at=BASE+offset;row['runtime_site']=hex(at)
            if at==bundle.END_OPERAND:row.update(endpoint_case(image))
            elif at in BRANCHES or at in (0x609617F5,0x609C2309):row.update(instruction_case(image,at))
            elif CMIO<=at<CMIO+CMIO_BYTES:row.update(cmio_case(image,at))
            elif GIF<=at<GIF+GIF_BYTES:row.update(gif_case(image,at))
            else:
                row.update(classification='opaque_main_payload',resolved=False,
                           surrounding_bytes=image[offset-16:offset+20].hex(),
                           meaning='No qualified main-CPU instruction boundary or fully interpreted payload format.')
        else:
            asset,path=containing_asset(block,offset)
            raw=block.payload[asset['start']:asset['end']]
            row.update(resource_path=path,asset_start=hex(asset['start']),asset_bytes=len(raw),asset_sha256=sha(raw))
            prefix=next((n for n in (0,64) if raw[n:n+3]==b'\xff\xd8\xff'),None)
            if prefix is None:
                row.update(classification='opaque_resource_payload',resolved=False,
                    offset_in_asset=hex(offset-asset['start']),
                    meaning='Inside a bounded resource leaf rather than its directory pointer fields; payload semantics remain open.')
            else:
                key=f'{block.kind:x}:{asset["start"]+prefix:x}'
                if key not in jpegs:
                    data=raw[prefix:];layout=jpeg_layout(data)
                    with Image.open(io.BytesIO(data)) as photo:
                        require(photo.format=='JPEG','JPEG parser disagrees with decoder')
                        photo.load()
                        dimensions=list(photo.size)
                    jpegs[key]=dict(dimensions=dimensions,bytes_through_eoi=layout['end'],
                        sha256=sha(data[:layout['end']]),scans=layout['scans'],fully_decoded=True)
                relative=offset-asset['start']-prefix
                spans=[x for x in jpegs[key]['scans'] if x['start']<=relative and relative+4<=x['end']]
                require(len(spans)==1,'Candidate is not wholly within JPEG entropy data')
                row.update(classification='jpeg_entropy',resolved=True,jpeg=key,
                    offset_in_jpeg=relative,entropy_span=spans[0],
                    meaning='Four compressed image bytes, not a pointer field in JPEG syntax.')
        rows.append(row)
    counts=Counter(x['classification'] for x in rows)
    require(len(rows)==26 and counts['original_section_endpoint']==1 and
            counts['mn103_instruction_bytes']==8 and counts['jpeg_entropy']==9 and counts['gif_image_data']==1,
            'Reviewed classification counts changed')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        classification_counts=dict(counts),rows=rows,jpegs=jpegs,
        resolved_candidates=sum(x['resolved'] for x in rows),
        unresolved_candidates=[x for x in rows if not x['resolved']],
        relative_candidates=inventory['relative_candidates'],
        physical_placement_approved=False,unused_memory_proven=False,
        camera_accessed=False,firmware_exported=False,
        limits=['Classifies the existing byte-scan candidates. It is not a whole-program proof against computed references, DMA or later writes.',
                'Seven candidates in opaque or incompletely interpreted payloads remain unresolved. A plausible alternative disassembly or image visualization is not used as clearance.',
                'Native instruction witnesses start at reviewed local boundaries with declared register/stack inputs; they do not execute full application paths.',
                'JPEG entropy classification concerns file syntax and a complete host decode, not the camera resource-loader implementation.',
                'No loader completion, physical boot, MPU/cache maintenance, recovery, menu or persistence is qualified.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (
            Path(__file__),ROOT/'e120_lab/firmware_bundle.py',ROOT/'e120_lab/runtime.py',
            ROOT/'tools/penf_code_space_audit.py',ROOT/'tools/penf_code_space_reference_audit.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--bundle-report',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    raw=args.bundle_report.read_bytes()
    report=run(args.stock.read_bytes(),json.loads(raw))
    report['bundle_report_sha256']=sha(raw)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,counts=report['classification_counts'],
                         unresolved=len(report['unresolved_candidates']),unused_memory_proven=False)))


if __name__=='__main__':main()
