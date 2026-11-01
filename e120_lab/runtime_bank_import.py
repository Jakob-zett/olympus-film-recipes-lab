"""Read-only file requests -> runtime-owned bank -> selection/capture/processing. MIT."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,BASE,ENGINE
from e120_lab import complete_bundle as bundle,preset_runtime as managed
from e120_lab import bank_import as loader,file_access as fs,recipe_bank as bank
from e120_lab import recipe_bank_native as native,preset_publication as pub,preset_transport as pt
from e120_lab import preset_layout as layout,pipeline_probe as pipeline,image_job_bridge as bridge
from e120_lab.initialization_probe import startup_data


class Harness(managed.Harness):
    def __init__(self,image,previous,data,linked):
        self.peer=None
        super().__init__(image,previous[0],data,linked)
        # Fixture construction used the original broad map. Runtime/import
        # operations below must work with only the loaded prefix plus exact
        # additional file regions declared by FilePeer.
        regions=[]
        for r in self.s.regions:
            if r.name.startswith('main') and 'x' in r.permissions:
                if r.address>=bundle.END:continue
                r=replace(r,data=r.data[:min(len(r.data),bundle.END-r.address)])
            regions.append(r)
        self.s.regions=regions
        peer=loader.ImportPeer(image,previous,data,'valid')
        additional=[]
        for r in peer.s.regions:
            if r.name in ('caller','stack','return_trampoline','native_bank_validator','read_only_bank_import'):continue
            overlaps=[old for old in self.s.regions if old.address<r.address+len(r.data) and r.address<old.address+len(old.data)]
            if overlaps:
                require(r.name.startswith(('native_','constant_')) or r.name=='cpu_zero',
                        f'Unexpected file fixture overlap: {r.name}')
                require(self.s.read(r.address,len(r.data))==r.data,f'File fixture differs: {r.name}')
                continue
            self.s.regions.append(r)
            additional.append(dict(name=r.name,address=hex(r.address),bytes=len(r.data),permissions=r.permissions))
        require(not any('x' in r.permissions and 0x1B000000<=r.address<0x1D000000 for r in self.s.regions),
                'Legacy extension remains executable')
        peer.s=self.s;peer.entry=self.symbols['bank_import'];self.peer=peer
        self.additional_file_regions=additional
        self.test_reentry=False;self.reentry_checked=False
        self.operation_start=self.s.steps

    def drive(self,entry,stops=()):
        if self.peer is None:return super().drive(entry,stops)
        services={fs.TASK,fs.ALLOC,fs.FREE,fs.TRANSPORT,fs.DIAGNOSTIC}
        for _ in range(100):
            pc=super().drive(entry,set(stops)|services)
            if pc in stops or pc==CALLER+7:return pc
            require(pc in services,'Unknown runtime file boundary')
            if pc==fs.TRANSPORT and self.test_reentry:
                self.test_reentry=False
                registers,caller,stack=dict(self.s.regs),self.s.read(CALLER,7),self.stack
                root=self.root();self.stack-=0x5000
                try:
                    require(root[0]==6 and self.runtime('stop')==0x9EC2 and
                            self.choose_owned(1)==0x9EC2 and self.root()==root,
                            'File-import reentry changed the protected runtime')
                    self.reentry_checked=True
                finally:
                    self.stack=stack;self.s.write(CALLER,caller);self.s.regs=registers
            self.peer.service()
        raise ValueError('Runtime import exceeded file-service bound')

    def import_bank(self,data,scenario='valid'):
        self.peer.data=data;self.peer.scenario=scenario;self.peer.failed_transport=False
        return self.runtime('import_bank',{'a0':loader.REQUEST})


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    linked=bundle.build(image,directory/'linked');previous=loader.build(image,directory/'fixtures')
    original,initial=loader.examples()
    edits=[0]*33;edits[1]=-17
    recipes=list(original);recipes[1]=bank.Recipe(2,'Owned file B',(1,-1),768,tuple(edits),original[1].tone)
    incoming=bank.encode(recipes,23)
    helpers,_=pipeline.load_helpers(image);runtime,_=startup_data(image)
    neutral=pt.WitnessPreset('runtime file baseline')
    baseline=pt.prepare(image,helpers,runtime,neutral,0,0x200,0)
    h=Harness(image,previous,initial,linked);s=h.s
    require(h.start(baseline['base_request'])==0,'Runtime did not start')
    template=s.read(pub.word(s,pub.OWNER+pt.SOURCE_CURRENT),layout.SIZE)
    owners={p:s.read(p,pub.OWNER_SIZE) for p in managed.OWNERS}
    bad=bytearray(incoming);bad[200]^=1
    failures=[]
    for name,data in (('missing',None),('bad_crc',bytes(bad)),('short_read',incoming),('grows_during_read',incoming)):
        status=h.import_bank(data,name)
        require(status==0x9EC2 and h.root()[0]==2 and h.root()[3]==0 and
                h.selection()==(0,0,0) and h.peer.word(loader.REQUEST+12)==0 and not h.peer.packet_live and
                all(s.read(p,pub.OWNER_SIZE)==v for p,v in owners.items()),
                f'File failure changed runtime state: {name}')
        failures.append(dict(case=name,status=hex(status),owners_preserved=True))
    h.fail_bank=True
    try:
        status=h.import_bank(incoming)
        require(status==0x9EC3 and h.root()[3]==0 and h.peer.word(loader.REQUEST+12)==0 and
                s.read(fs.HANDLE,2)==bytes(2) and managed.BANK_STORAGE not in h.live,
                'Private bank allocation failure retained a file or allocation')
    finally:h.fail_bank=False
    failures.append(dict(case='bank_allocation_after_clean_close',status=hex(status),file_closed=True))
    print('Read/validation/allocation failures preserve runtime and close completed files.',flush=True)
    h.test_reentry=True
    require(h.import_bank(incoming)==0 and h.reentry_checked and h.root()[3]==managed.BANK_STORAGE and
            s.read(managed.BANK_STORAGE,bank.SIZE)==incoming and h.peer.word(loader.REQUEST+12)==0 and
            s.read(fs.HANDLE,2)==bytes(2) and not h.peer.packet_live,
            'Native import did not publish its own exact bank copy')
    requests=len(h.peer.events)
    require(h.import_bank(initial)==0x9EC2 and len(h.peer.events)==requests and
            s.read(managed.BANK_STORAGE,bank.SIZE)==incoming,'Second import replaced the immutable bank or performed I/O')
    # Remove the caller's staging region entirely, then select using only the
    # private bank. No host transfers data between importer and manager.
    s.regions=[r for r in s.regions if r.address!=fs.BUFFER]
    require(h.choose_owned(2)==0,'Owned selection accessed released staging data')
    chosen=h.selection()[1]
    require(s.read(chosen,layout.SIZE)==native.expected_payload(template,recipes[1],chosen),
            'Imported definition did not reach selected source')
    row=h.allocate();h.capture_selected(row)
    require(h.runtime('stop')==0 and all(p not in h.live for p in (*managed.OWNERS,managed.BANK_STORAGE)),
            'Stop retained bank/source ownership')
    h.construct_job(row);require(h.caller_prepare()==(0,1),'Imported capture did not reach original Prepare')
    witness=pt.WitnessPreset(recipes[1].name,((0,'s',-17),),recipes[1].wb,recipes[1].tone)
    processing=bridge.check_processing(h,dict(baseline,tone=struct.pack('<256H',*recipes[1].tone)),witness,recipes[1].grain)
    h.release(row);require(not h.live,'Successful import/capture cycle leaked runtime allocations')
    print('File -> owned bank -> capture -> all three stages passed with staging/bank/owners removed.',flush=True)
    # The known ambiguous-close path is retained in caller-owned request memory.
    s.ram('restored_caller_staging',fs.BUFFER,b'\xa5'*4096,aliases=False)
    require(h.start(baseline['base_request'])==0,'Runtime restart failed')
    require(h.import_bank(incoming,'close_transport_failure')==0x9EC2 and
            h.peer.word(loader.REQUEST+12)==fs.HANDLE and h.root()[3]==0,
            'Unresolved close was lost or published as a usable bank')
    requests=len(h.peer.events)
    require(h.import_bank(incoming)==0x9EC2 and len(h.peer.events)==requests and
            h.peer.word(loader.REQUEST+12)==fs.HANDLE,'Unresolved caller request allowed another file operation')
    require(h.runtime('stop')==0 and not h.live and h.peer.word(loader.REQUEST+12)==fs.HANDLE,
            'Stopping runtime discarded the caller close token or leaked owned memory')
    return dict(passed=True,stock_sha256=sha(stock),code_sha256=sha(linked[0]),
        native_instructions=s.steps-h.operation_start,imported_revision=23,selected_id=2,
        no_host_copy_between_import_and_install=True,staging_unmapped_before_selection=True,
        bank_and_owners_unmapped_before_processing=True,processing=processing,failures=failures,
        reentrant_stop_and_choice_rejected=True,second_import_rejected_before_io=True,
        unresolved_close_token_retained_in_caller=True,final_owned_allocations=0,
        file_requests=h.peer.events,file_routing=h.peer.route_events,
        runtime_main_ceiling=hex(bundle.END),additional_file_regions=h.additional_file_regions,
        camera_accessed=False,physical_storage_accessed=False,automatic_camera_event=False,
        limits=['Original file wrappers/router, import validation and managed installation execute in one state. File contents/open and RTOS delivery remain explicit models.',
                'The C: test path is not a qualified physical SD mapping. No camera file or mounted image is accessed.',
                'The final close failure intentionally leaves an unresolved caller-owned token/handle; physical completion/recovery is not guessed or retried blindly.',
                'Caller request/staging lifetime must outlast unresolved I/O. Runtime stop owns neither those buffers nor their close token.',
                'Only the main prefix remains mapped during tested runtime/import operations, plus explicit file regions; fixture construction used the earlier broad map.',
                'No automatic startup/Myset event, durable write, successful JPEG, physical placement or recovery is qualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),Path(managed.__file__),Path(loader.__file__),Path(fs.__file__),
             Path(bundle.__file__),ROOT/'e120_lab/asm/preset_runtime.s',loader.ASM,ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new output directory');args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out)
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,native_instructions=report['native_instructions'])))


if __name__=='__main__':main()
