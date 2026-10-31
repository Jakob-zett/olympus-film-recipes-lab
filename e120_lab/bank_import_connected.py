"""Original file requests -> checked bank -> native selection/capture in one state. MIT."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,ENGINE
from e120_lab import bank_import as loader,file_access as fs,recipe_bank as bank
from e120_lab import recipe_bank_native as native,preset_publication as pub,preset_transport as pt
from e120_lab import preset_layout as layout,capture_recipe as capture,pipeline_probe as p
from e120_lab import job_lifecycle as life,job_owned_preset as own
from e120_lab.initialization_probe import startup_data


class Harness(native.Harness):
    def __init__(self,image,built,initial_bank):
        self.peer = None
        super().__init__(image,built[0],initial_bank)
        peer = loader.ImportPeer(image,built,initial_bank,'valid')
        for region in peer.s.regions:
            if region.name in ('caller','stack','return_trampoline'):continue
            overlaps = [r for r in self.s.regions if r.address < region.address+len(region.data) and
                        region.address < r.address+len(r.data)]
            if overlaps:
                require(region.name.startswith(('native_','constant_')) or region.name == 'cpu_zero',
                        f'File fixture overlaps existing data: {region.name}')
                require(self.s.read(region.address,len(region.data)) == region.data,
                        f'Existing file/code fixture differs: {region.name}')
                continue
            if region.address == loader.REQUEST:
                region = replace(region,data=struct.pack('<7I',fs.PATH,fs.BUFFER,bank.SIZE,0,2,pub.OWNER,native.DESTINATION))
            self.s.regions.append(region)
        peer.s = self.s
        self.peer = peer
        self.loader_symbols = built[2]

    def drive(self,entry,stops=()):
        if self.peer is None:return super().drive(entry,stops)
        services = {fs.TASK,fs.ALLOC,fs.FREE,fs.TRANSPORT,fs.DIAGNOSTIC}
        for _ in range(100):
            pc = super().drive(entry,set(stops)|services)
            if pc in stops or pc == CALLER+7:return pc
            require(pc in services,'Unknown combined file boundary')
            self.peer.service()
        raise ValueError('Combined file service bound')

    def load_choose(self,identifier,data,scenario='valid'):
        require(self.peer.word(loader.REQUEST+12) == 0,'Previous file close unresolved')
        self.peer.data = data;self.peer.scenario = scenario;self.peer.failed_transport = False
        self.s.write(loader.REQUEST+16,struct.pack('<I',identifier))
        self.call(self.loader_symbols['bank_import_select'],0xF0,64,{'a0':loader.REQUEST})
        return self.s.regs['d0']


def run(stock,directory,*,harness_factory=Harness):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=loader.build(image,directory)
    original,initial=loader.examples()
    h=harness_factory(image,built,initial);s=h.s
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    neutral=pt.WitnessPreset('import baseline',(),(0,0))
    baseline=preset=pt.prepare(image,helpers,runtime,neutral,0,0x200,0)
    _,template=h.stage(baseline,neutral,0)
    require(h.choose(1)[0] == 0,'Initial bank selection failed')
    deltas=[0]*33;deltas[1]=-17
    recipes=list(original)
    recipes[1]=bank.Recipe(2,'Imported B',(1,-1),768,tuple(deltas),original[1].tone)
    incoming=bank.encode(recipes,12)
    require(h.load_choose(2,incoming) == 0 and h.peer.word(loader.REQUEST+12) == 0,
            'Connected file import did not select a valid definition')
    selected=h.selection()
    require(selected[0] == native.DESTINATION and s.read(selected[1],layout.SIZE) ==
            native.expected_payload(template,recipes[1],selected[1]),'Imported bytes did not drive native selection')
    require(s.read(fs.BUFFER,bank.SIZE) == incoming,'Parser did not use the file-read staging buffer')
    row=h.allocate();h.capture_selected(row);h.construct_job(row)
    require(h.caller_prepare() == (0,1) and struct.unpack('<4H',s.read(life.JOB+12190,8)) ==
            pt.expected_wb(pt.BASE_GAINS,*recipes[1].wb),'Imported definition did not reach native Prepare')
    config_row,config,_=h.configure(0,0,0)
    pt.check_color(bytes(524)+config,baseline['raw'],((0,'s',-17),))
    require(s.read(own.SNAPSHOT+layout.TONE_OFFSET,512) == struct.pack('<256H',*recipes[1].tone),
            'Imported tone was not retained by the job')
    h.cleanup_job();h.release(row)
    print('File-read bytes selected and captured by native firmware path.',flush=True)
    invalid=bytearray(incoming);invalid[200]^=1
    failures=[]
    for name,data in (('missing',None),('bad_crc',bytes(invalid)),('short_read',incoming),
                      ('grows_during_read',incoming),('close_transport_failure',incoming)):
        before_selection=h.selection();before_owner=s.read(native.DESTINATION,pub.OWNER_SIZE)
        status=h.load_choose(1,data,name)
        require(status == 0x9EC2 and h.selection() == before_selection and
                s.read(native.DESTINATION,pub.OWNER_SIZE) == before_owner,
                f'Import failure {name} changed active definition')
        failures.append(dict(case=name,status=hex(status),active_selection_unchanged=True,
                             unresolved_close_token=hex(h.peer.word(loader.REQUEST+12))))
    require(h.peer.word(loader.REQUEST+12) == fs.HANDLE and not h.peer.packet_live,
            'Unresolved close evidence or packet cleanup differs')
    # Do not retry an ambiguous physical close. The operation remains explicitly
    # owned by its request; clearing selection is independent of file cleanup.
    require(h.select_source(0) == 0 and h.live == {pub.OWNER:pub.OWNER_SIZE,native.DESTINATION:pub.OWNER_SIZE},
            'Connected import leaked recipe/job allocations')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        imported_revision=12,selected_private_id=2,staging_bytes_used_directly=True,
        imported_bank_sha256=sha(incoming),native_instructions=s.steps,first_color_stage=config_row,
        failures=failures,file_requests=h.peer.events,file_routing=h.peer.route_events,
        unresolved_close_retained=True,camera_accessed=False,physical_storage_accessed=False,
        limits=['Original wrappers/router, bank validation, materialization, selection, capture and first color stage share one emulator state.',
                'Media open/data and synchronous message delivery remain models; C: is a declared test path, not a qualified physical SD mapping.',
                'The final close-transport failure intentionally retains an unresolved token. Physical ambiguous completion/recovery remains open and no blind retry is provided.',
                'The full capture trigger, menu, startup/reload event, camera writes, full image output and physical placement/recovery remain unimplemented or unqualified.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
            Path(__file__),loader.ASM,ROOT/'e120_lab/bank_import.py',ROOT/'e120_lab/file_access.py',
            native.ASM,ROOT/'e120_lab/recipe_bank_native.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,private_id=2,failures=len(report['failures']))))


if __name__ == '__main__':main()
