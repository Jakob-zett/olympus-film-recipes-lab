"""Measure a possible section-3 layout; literal scans do not prove ownership. MIT."""
import argparse,json,struct
from pathlib import Path
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE
from e120_lab import complete_bundle as prev,pipeline_probe as pipeline,preset_layout as layout
from e120_lab import oem_mode_recipe as oem,native_marker_consumers as consumers
from penf_code_space_audit import pointer_candidates,branch_candidates


def run(stock,route_report):
    _,blocks=select_e120(stock);image=blocks[0].payload;r=json.loads(route_report.read_text())
    require(r['passed'] and r['main_sha256']==sha(image) and r['stock_sha256']==sha(stock),'Unmatched source evidence')
    cursor=prev.EXTENSION;parts=[]
    for name,size in zip(('OEM bridge','consumers','allocation','definition A','definition B'),
                         (*r['module_bytes'],layout.SIZE,layout.SIZE),strict=True):
        cursor=(cursor+3)&~3;parts.append(dict(name=name,start=hex(cursor),bytes=size,end=hex(cursor+size)));cursor+=size
    end=(cursor+0xFFF)&~0xFFF;start=prev.EXTENSION
    require(end<=prev.NEXT and image[start-BASE:end-BASE]==bytes([255])*(end-start),'Section range is not original fill')
    require(image[0x6004203F-BASE:0x60042045-BASE]==b'\xfc\xcc'+struct.pack('<I',start) and
            image[prev.CTOR_APPEND-BASE:prev.CTOR_APPEND-BASE+4]==bytes([255])*4 and
            image[prev.CTOR_COUNT-BASE-2:prev.CTOR_COUNT-BASE+4]==b'\xfc\xce'+struct.pack('<I',44),
            'Original section/constructor metadata differs')
    sites=(0x60485CF5,oem.KEY_CONVERTER,oem.PREPARE_SITE,*[at for at,_,_ in consumers.SITES])
    require(all(prev.START<=site<start for site in sites),'A runtime hook escaped original section 3')
    old=ROOT/'e120_lab/evidence/complete-bundle-space-unbind.json';prior=json.loads(old.read_text())
    require(prior['stock_sha256']==sha(stock),'Prior literal classifications belong to another image')
    prior_by_key={(v['component'],v['offset'],v['value']):v for v in prior['rows']}
    flash=blocks[0].address+32+start-BASE;matches=[]
    for name,at in (('runtime',start),('uncached',start+0x40000000),('flash',flash),('flash_alias',flash+0x40000000)):
        for block in blocks:
            for hit in pointer_candidates(block.payload,at,at+end-start):
                ident=(hex(block.kind),hit['offset'],hit['value']);seen=prior_by_key.get(ident)
                matches.append(dict(component=ident[0],address_form=name,offset=hit['offset'],value=hit['value'],
                    prior_local_classification=seen['classification'] if seen else None,
                    previously_locally_explained=bool(seen and seen['resolved'])))
    area=[(start,end)];helper=image[pipeline.HELPER_SOURCE_OFFSET:pipeline.HELPER_SOURCE_OFFSET+pipeline.HELPER_SIZE]
    direct=branch_candidates(image,BASE,area)[0];relocated=branch_candidates(helper,pipeline.HELPER_ADDRESS,area)[0]
    return dict(measurement_complete=True,stock_sha256=sha(stock),main_sha256=sha(image),parts=parts,
        start=hex(start),measured_end=hex(cursor),proposed_loader_end=hex(end),next_section=hex(prev.NEXT),
        slack_before_constructor_wrapper=end-cursor,proposed_transfer_bytes=end-prev.START,
        all_seven_runtime_sites_in_original_section3=list(map(hex,sites)),literal_matches=matches,
        literal_count=len(matches),without_prior_local_explanation=sum(not v['previously_locally_explained'] for v in matches),
        raw_main_branches=direct,raw_relocated_helper_branches=relocated,
        constructor_append=hex(prev.CTOR_APPEND),original_constructor_count=11,
        new_constructor_registered=False,relinked=False,physical_space_proven=False,
        camera_accessed=False,firmware_exported=False,
        limits=['Measured lab code lengths, preliminary aligned order, no physical relink. Constructor wrapper is not included.',
                'All three original components scanned for little-endian words under four address mappings; raw matches are not proof of actual references.',
                'Prior matching classifications apply to local bytes only. Calculated references, ownership, cache/DMA and reload remain unqualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),old,ROOT/'tools/penf_code_space_audit.py')},
        native_route_report_sha256=sha(route_report.read_bytes()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('stock','route-report','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();require(not a.out.exists(),'Choose a fresh report path')
    r=run(a.stock.read_bytes(),a.route_report);a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x') as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ('proposed_loader_end','literal_count','without_prior_local_explanation','physical_space_proven')}))


if __name__=='__main__':main()
