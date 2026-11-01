"""Audit both linked-code ranges, four address forms and relocated helpers. MIT.

Classified byte matches are not a physical free-space or whole-program proof.
"""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import struct

from PIL import Image
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, SP, STACK, SAVED, Region, execute, ENGINE
from e120_lab import complete_bundle as bundle, pipeline_probe as pipeline
from penf_code_space_audit import pointer_candidates, branch_candidates
from tools.penf_code_space_reference_audit import containing_asset, jpeg_layout

PREVIOUS = ROOT/'e120_lab/evidence/bundle-references.json'
LINKED = ROOT/'e120_lab/evidence/complete-bundle-unbind.json'
SUBPROGRAM = ROOT/'e120_lab/evidence/subprogram-payload.json'
CALLS = {0x60442834:('cd3c66a018',0x60448E70,24),
         0x6026E488:('cd2c948010',0x602678B4,16),
         0x602A442B:('cd24948008',0x6029D84F,8)}


def regions_without(image, ranges):
    regions=[];cursor=BASE
    for lo,hi in sorted(ranges):
        regions.append(Region(f'original_{cursor:x}',cursor,image[cursor-BASE:lo-BASE],'rx'))
        cursor=hi
    regions.append(Region('original_after',cursor,image[cursor-BASE:],'rx'))
    return regions


def instruction_case(image, at, ranges):
    regions=regions_without(image,ranges)
    if at in CALLS:
        encoding,target,frame=CALLS[at]
        require(image[at-BASE:at-BASE+5]==bytes.fromhex(encoding),'Call witness changed')
        result=execute([*regions,Region('declared_stack',STACK,bytes(65536),'rw')],
                       dict(SAVED,pc=at,sp=SP,psw=0x800),0xffffffff,limit=1,timeout=120)
        require(result['status']=='instruction_limit' and result['registers']['pc']==target and
                result['registers']['sp']==SP-frame and result['registers']['mdr']==at+5,
                'Relative call witness differs')
        detail=dict(instruction_start=hex(at),encoding=encoding,target=hex(target),frame=frame)
    elif at==0x61091CC1:
        require(image[at-BASE:at-BASE+5]==bytes.fromhex('c823948004'),'Branch witness changed')
        destinations=[]
        for flags in (0x800,0x80F):
            result=execute(regions,dict(SAVED,pc=at,sp=SP,psw=flags),0xffffffff,limit=1,timeout=120)
            require(result['status']=='instruction_limit','Branch witness failed')
            destinations.append(result['registers']['pc'])
        require(set(destinations)=={at+2,at+0x23},'Branch destinations differ')
        result=execute(regions,dict(SAVED,pc=at+2,sp=SP,psw=0x800,a1=0x13572468),
                       at+5,limit=4,timeout=120)
        require(result['status']=='returned' and result['registers']['a0']==0x13572468 and
                result['registers']['d0']==4,'Moves following branch differ')
        detail=dict(instruction_start=hex(at),branch_destinations=list(map(hex,destinations)))
    else:
        data_address=0x19000000
        cases={
            0x604DC03B:(0x604DC03A,'fcdc31666060',{},dict(a0=0x60606631)),
            0x6067EED1:(0x6067EED1,'602c9440',dict(a0=data_address,d0=0x13572468),dict(d0=0x4094)),
            0x607C4962:(0x607C4961,'f0042c9440',dict(a0=data_address),dict(a1=0x13572468,d0=0x4094)),
            0x608E3598:(0x608E3597,'f0042c9440',dict(a0=data_address),dict(a1=0x13572468,d0=0x4094)),
            0x603FADFF:(0x603FADFF,'2128948001',dict(a1=SP),dict(a0=SP+40,a1=SP+40,d0=1))}
        if at not in cases:return None
        start,encoding,inputs,expected=cases[at];raw=bytes.fromhex(encoding)
        require(image[start-BASE:start-BASE+len(raw)]==raw,'Move witness changed')
        result=execute([*regions,Region('declared_word',data_address,struct.pack('<I',0x13572468),'rw')],
                       dict(SAVED,pc=start,sp=SP,psw=0x800,**inputs),start+len(raw),limit=10,timeout=120)
        require(result['status']=='returned' and all(result['registers'][k]==v for k,v in expected.items()),
                'Move witness differs')
        detail=dict(instruction_start=hex(start),encoding=encoding,
                    observed_registers={k:hex(v) for k,v in expected.items()})
    return dict(classification='mn103_instruction_bytes',resolved=True,
                evidence_kind='fresh_native_excerpt',both_candidate_ranges_unmapped=True,**detail)


def resource_case(block, offset):
    asset,path=containing_asset(block,offset)
    raw=block.payload[asset['start']:asset['end']]
    result=dict(resource_path=path,asset_start=hex(asset['start']),asset_bytes=len(raw),asset_sha256=sha(raw))
    prefix=next((i for i in (0,64) if raw[i:i+3]==b'\xff\xd8\xff'),None)
    if prefix is None:
        return dict(result,classification='opaque_resource_payload',resolved=False)
    data=raw[prefix:];layout=jpeg_layout(data);relative=offset-asset['start']-prefix
    spans=[span for span in layout['scans'] if span['start']<=relative and relative+4<=span['end']]
    require(len(spans)==1,'Candidate overlaps JPEG metadata or scan boundary')
    with Image.open(io.BytesIO(data)) as photo:
        require(photo.format=='JPEG','JPEG format mismatch');photo.load()
        dimensions=list(photo.size)
    return dict(result,classification='jpeg_entropy',resolved=True,dimensions=dimensions,
                offset_in_jpeg=relative,entropy_span=spans[0],fully_decoded=True)


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    previous=json.loads(PREVIOUS.read_text());linked=json.loads(LINKED.read_text())
    subprogram=json.loads(SUBPROGRAM.read_text())
    require(all(r['main_sha256']==sha(image) and r['stock_sha256']==sha(stock) for r in (previous,linked)),
            'Evidence belongs to another firmware')
    require(subprogram['stock_sha256']==sha(stock) and subprogram['main_sha256']==sha(image)
            and subprogram['passed'] and not subprogram['free_space_proven'],
            'Embedded-payload evidence does not match its declared scope/firmware')
    payload_rows={(r['offset'],r['little_endian_candidate']):r for r in subprogram['rows']}
    require(linked['code_sha256']==bundle.CODE_SHA and linked['gates_sha256']==bundle.GATES_SHA,
            'Linked placement report does not describe the current module')
    prior={(r['component'],r['offset'],r['value']):r for r in previous['rows']}
    areas=(('gates',bundle.GATE_START,bundle.GATE_START+linked['gates_bytes']),
           ('extension',bundle.EXTENSION,bundle.END))
    ranges=[(lo,hi) for _,lo,hi in areas];rows=[]
    for area,lo,hi in areas:
        flash=blocks[0].address+32+lo-BASE
        for alias,start in (('runtime',lo),('uncached',lo+0x40000000),
                            ('flash',flash),('flash_alias',flash+0x40000000)):
            for block in blocks:
                for hit in pointer_candidates(block.payload,start,start+hi-lo):
                    row=dict(area=area,alias=alias,component=hex(block.kind),**hit)
                    offset=int(hit['offset'],16)
                    require(struct.unpack_from('<I',block.payload,offset)[0]==int(hit['value'],16),'Scan mismatch')
                    old=prior.get((hex(block.kind),hit['offset'],hit['value']))
                    embedded=payload_rows.get((hit['offset'],hit['value'])) if block.kind==0x100 else None
                    if embedded is not None:
                        require(not embedded['placement_reference_resolved'],
                                'Local decoder evidence must not approve placement')
                        row.update(classification='bounded_embedded_program_payload',resolved=False,
                                   evidence_kind='same_firmware_bounded_payload_and_decoder',
                                   payload_provenance=subprogram['payload_provenance'],
                                   local_decoding=embedded)
                    elif block.kind==0x106:
                        row.update(resource_case(block,offset))
                    elif old is not None:
                        row.update(classification=old['classification'],resolved=old['resolved'],
                                   evidence_kind='prior_same_firmware_local_classification',
                                   prior_evidence=old)
                    elif block.kind==0x100:
                        local=instruction_case(image,BASE+offset,ranges)
                        row.update(local or dict(classification='opaque_main_payload',resolved=False,
                            surrounding_bytes=block.payload[offset-16:offset+20].hex()))
                    else:
                        row.update(classification='unclassified_component_payload',resolved=False)
                    rows.append(row)
    main_branches=branch_candidates(image,BASE,ranges)
    helpers=image[pipeline.HELPER_SOURCE_OFFSET:pipeline.HELPER_SOURCE_OFFSET+pipeline.HELPER_SIZE]
    helper_branches=branch_candidates(helpers,pipeline.HELPER_ADDRESS,ranges)
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        areas=[dict(name=n,start=hex(lo),end_exclusive=hex(hi)) for n,lo,hi in areas],rows=rows,
        classification_counts=dict(Counter(r['classification'] for r in rows)),
        resolved_count=sum(r['resolved'] for r in rows),unresolved=[r for r in rows if not r['resolved']],
        relative_main_candidates=main_branches,relative_relocated_helper_candidates=helper_branches,
        unused_memory_proven=False,physical_placement_approved=False,camera_accessed=False,
        limits=['Every alignment, all three decoded components and four address forms are scanned.',
                'Relative transfer scans cover Main and the relocated helper; matches are not inferred executable automatically.',
                'Prior local classifications retain their original scope and are tied to identical firmware and the recorded evidence hash.',
                'Embedded-program provenance and local H8 decoding narrow three Main matches but leave their placement-reference status unresolved.',
                'Unclassified payloads, computed accesses, DMA, cache/MPU permissions, later writes and reload lifetime remain open.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),PREVIOUS,LINKED,SUBPROGRAM,Path(bundle.__file__),ROOT/'tools/penf_code_space_audit.py',
             ROOT/'tools/penf_code_space_reference_audit.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report')
    result=run(args.stock.read_bytes())
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,candidates=len(result['rows']),resolved=result['resolved_count'],
                         unresolved=len(result['unresolved']))))


if __name__=='__main__':main()
