"""V2 owned presets inside the original E120 Grainy Film job lifecycle.

SPDX-License-Identifier: MIT
Native construction/classification/Prepare and abort/Destroy are retained.
Intermediate image descriptors and a ready texture cache are explicit fixtures;
no successful pixel job or firmware installation is simulated.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, ENGINE, CALLER, Region
from e120_lab import job_owned_preset as own, job_lifecycle as life, preset_bind as build_tools
from e120_lab import preset_transport as pt, preset_publication as pub, pipeline_probe as p
from e120_lab import preset_cache as cache
from e120_lab.initialization_probe import startup_data
from e120_lab.control_surface import ICM_BUILDER, ICM_OFFSET
from e120_lab.grain_cache import CACHE
from e120_lab.grain_variants import FINAL_CALLBACK

HOOK = 0x1BE00000
ASM = ROOT/'e120_lab/asm/job_owned_grain.s'
KEY = 0x01010068
KIND3_PACKER = 0x604873CA
CODE_SHA = '00479583d39be97648a810911bddaec3af67127913b8c93067ee371e10f3b90a'
SITES = ((p.CONFIGURE, 'config_hook', bytes.fromhex('9252f006f84110')),
         (ICM_BUILDER, 'mixer_hook', bytes.fromhex('93f8030824a817')))


def build(image, directory):
    allocation, snapshot, owned_symbols = own.build(image, directory/'owned')
    target = directory/'grain'; target.mkdir(parents=True)
    definitions = {'owned_snapshot_get':owned_symbols['snapshot_get'],
                   'native_config_resume':0x604B5015, 'native_mixer_resume':0x604ACC3E}
    for command in ([str(build_tools.AS), '-o', 'grain.o', str(ASM)],
        [str(build_tools.LD), f'-Ttext={HOOK:#x}', '--entry=config_hook',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()], '-o', 'grain.elf', 'grain.o'],
        [str(build_tools.OBJCOPY), '-O', 'binary', '--only-section=.text', 'grain.elf', 'grain.bin']):
        subprocess.run(command, cwd=target, check=True, capture_output=True, text=True)
    listing = subprocess.check_output([str(build_tools.NM), '-n', 'grain.elf'], cwd=target, text=True)
    symbols = {row.split()[2]:int(row.split()[0],16) for row in listing.splitlines() if len(row.split())==3}
    code = (target/'grain.bin').read_bytes()
    require(symbols['grain_code_end']-HOOK == len(code) and sha(code)==CODE_SHA,
            f'Unreviewed owned-grain code: {len(code)} bytes, {sha(code)}')
    return allocation, snapshot, owned_symbols, code, symbols


def candidate(image, owned_symbols, symbols):
    require(sha(image)==MAIN_SHA, 'Exact original E120 main required')
    out = bytearray(own.candidate(image, owned_symbols))
    for at,name,expected in SITES:
        require(image[at-BASE:at-BASE+len(expected)]==expected, 'Original grain hook site differs')
        require(HOOK<=symbols[name]<HOOK+4096, 'Owned-grain hook outside reviewed extent')
        out[at-BASE:at-BASE+len(expected)] = b'\xdc'+struct.pack('<i',symbols[name]-at)+b'\xcb'*(len(expected)-5)
    return bytes(out)


class Harness(own.Harness):
    def __init__(self,image,helpers,runtime,built):
        allocation, snapshot, owned_symbols, code, symbols = built
        super().__init__(image,helpers,runtime,allocation,snapshot,owned_symbols,key=KEY)
        self.gs = symbols
        self.s.write(BASE,candidate(image,owned_symbols,symbols))
        self.s.regions.append(Region('owned_grain_code',HOOK,code,'rx'))
        require(pub.word(self.s,life.JOB+12176)==KEY and
                pub.word(self.s,life.JOB+16)==0x80000, 'Actual ART constructor state differs')
        require(struct.unpack('<H',self.s.read(CACHE+96,2))[0]==2,
                'Original constructor did not hold the ready grain cache')
        self.processing = cache.CacheRun(self)

    def request(self,kind,stage):
        require((kind,stage) in ((0,0),(3,0x100),(3,0x101)), 'Unreviewed grain stage')
        # Each diagnostic stage starts from a complete original Prepare; no
        # pixel job is asserted complete between these explicit boundaries.
        require(self.prepare()==0, 'Full ART Prepare failed')
        self.s.write(life.JOB+44,struct.pack('<H',0x200 if kind==0 else 0x302))
        self.invoke(p.PACKER if kind==0 else KIND3_PACKER,0xF0,28,
                    {'a0':life.JOB,'a1':cache.REQUEST,'d0':0})
        self.excerpt(0x6048EB0B,0x6048EB1C,{'d3':life.JOB,'a3':cache.REQUEST})
        self.invoke(0x60486E0B,0xA0,8,{'a0':life.JOB})
        record = self.s.regs['a0']
        require(record==life.JOB+14044, 'First original operation slot not available')
        self.excerpt(0x60486E63,0x60486E7D,{'a0':record,'a3':cache.REQUEST,'d3':record})
        if stage==0x100:
            # Geometry-only ready-cache scenario, with UNMAPPED pixel memory.
            # The real constructor already acquired this cache entry. The
            # cold builder and actual texture pixels are not claimed here.
            descriptor = bytearray(88)
            struct.pack_into('<I',descriptor,0,0x42000000)
            struct.pack_into('<7H',descriptor,8,0x304,1536,1536,1536,1536,1536,1536)
            self.s.regions = [replace(r,data=bytes(descriptor),permissions='r')
                              if r.address==CACHE+8 else r for r in self.s.regions]
            self.invoke(0x6048C091,0,0,{'a0':life.JOB,'a1':cache.REQUEST})
        elif stage==0x101:
            self.s.write(life.JOB+12180,struct.pack('<H',2))
            self.invoke(FINAL_CALLBACK,0,0,{'a0':life.JOB,'a1':cache.REQUEST})
        require(struct.unpack('<H',self.s.read(cache.REQUEST+12,2))[0]==stage,
                'Original stage callback differs')
        source=self.s.read(cache.REQUEST+20,56)
        target=struct.pack('<I',0x41000000)+source[4:]
        self.s.write(cache.REQUEST+(532 if kind==0 else 276),target)
        return self.s.read(cache.REQUEST,1116 if kind==0 else 624)

    def configure(self,kind,stage,bank=0,*,patched=True):
        self.request(kind,stage)
        s=self.s
        if not patched:
            for at,_,original in SITES:s.write(at,original)
        try:
            s.write(cache.CTX,bytes(192))
            require(self.processing.invoke(cache.BIND,0xF0,36,{'a0':cache.CTX,'a1':cache.REQUEST})==0,
                    'Native grain context bind failed')
            config=pub.word(s,cache.CTX+12)
            pool=pub.word(s,cache.CTX+8)
            self.processing.invoke(ICM_BUILDER,0xF0,20,{'a0':cache.CTX})
            self.processing.invoke(p.CONFIGURE,0x20,8,{'a0':cache.CTX})
            native_config=s.read(config,5212)
            mixer=s.read(pool+ICM_OFFSET,164)
            s.write(cache.CTX+189,bytes((bank,)))
            other_coeff=s.read(p.BANKS[1-bank],0x500)
            other_lut=s.read(cache.LUT_BANKS[1-bank],0x2800)
            self.processing.invoke(cache.COEFFICIENT_WRITER,0xF0,24,
                                   {'a0':p.BANKS[bank],'a1':config})
            self.processing.invoke(cache.LUT_WRITER,0xF0,36,
                                   {'a0':cache.LUT_BANKS[bank],'a1':cache.CTX})
            tone=pub.word(s,config+4656)
            require(s.read(cache.LUT_BANKS[bank],1024)==struct.pack('<256I',*struct.unpack('<256H',s.read(tone,512))),
                    'Native grain tone writer differs')
            require(s.read(p.BANKS[1-bank],0x500)==other_coeff and
                    s.read(cache.LUT_BANKS[1-bank],0x2800)==other_lut, 'Unselected bank changed')
            self.processing.invoke(cache.RELEASE,0x20,8,{'a0':cache.CTX})
            print(json.dumps(dict(grain_stage=hex(stage),kind=kind,patched=patched,tone=hex(tone))),flush=True)
            return dict(kind=kind,stage=hex(stage),bank=bank,tone=hex(tone),
                mono=struct.unpack_from('<I',native_config,76)[0],
                source0=list(struct.unpack_from('<3h',mixer,68)),
                source1=list(struct.unpack_from('<3h',mixer,112)),
                color_sha256=sha(native_config),mixer_sha256=sha(mixer),
                selected_tone_written=True,other_bank_unchanged=True),native_config,mixer
        finally:
            for at,name,original in SITES:
                s.write(at,b'\xdc'+struct.pack('<i',self.gs[name]-at)+b'\xcb'*(len(original)-5))

    def abort_run(self):
        # Restore the original source-format fixture before full native Run.
        self.s.write(life.JOB+44,struct.pack('<H',0x200))
        require(self.prepare()==0,'Pre-abort Prepare failed')
        self.heap.stops.add(0x604826C0)
        result=life.invoke(self.s,self.heap,0x604863FE,0xF0,32,{'d0':life.JOB,'d1':65535})
        require(result['status']=='breakpoint' and self.s.regs['pc']==0x604826C0,
                f'Original ART Run did not request its intermediate buffer: {result.get("fault")}')
        requested=self.s.regs['d0'];tag=self.s.regs['d1']
        self.heap.stops.remove(0x604826C0)
        # Execute the original allocator too. The constructor input's absent
        # client callback cannot provide a pixel buffer; no success is faked.
        result=self.heap.run(self.s);life.completed(self.s,result)
        status=self.s.regs['d0']
        require(status>=0x9E00 and status==struct.unpack('<H',self.s.read(life.JOB+12184,2))[0],
                'Run did not return its native recorded error')
        self.invoke(0x60486682,0xB0,16,{'d0':life.JOB})
        self.destroy()
        require(struct.unpack('<H',self.s.read(CACHE+96,2))[0]==1 and
                own.SNAPSHOT not in self.heap.live and pub.users(self.s)==0,
                'Original ART destructor leaked cache/snapshot ownership')
        return dict(requested_bytes=requested,tag=hex(tag),run_result=hex(status),
                    original_allocator_executed=True,pixel_success_modeled=False,
                    original_finish_and_destroy_executed=True,shared_cache_references_restored=True,
                    owned_copy_freed=True)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=build(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    presets=(pt.WitnessPreset('grain-A',((0,'s',17),),(-2,3)),
             pt.WitnessPreset('grain-B',((0,'s',-17),),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    h=Harness(image,helpers,runtime,built)
    h.stage(bindings[0],presets[0],grain=256);h.publish()
    require(h.take()==(0,own.SNAPSHOT) and h.apply()==0,'ART snapshot/WB binding failed')
    saved=h.s.read(own.SNAPSHOT,own.SNAPSHOT_BYTES)
    h.stage(bindings[1],presets[1],grain=768);h.publish()
    rows=[]
    for kind,stage in ((0,0),(3,0x100),(3,0x101)):
        row,config,mixer=h.configure(kind,stage)
        require(row['mono']==0,'Owned grain stage retained monochrome conversion')
        expected_tone=own.SNAPSHOT+3360 if stage==0x101 else h.gs['linear_tone']
        require(row['tone']==hex(expected_tone),'Grain stage selected wrong owned tone')
        if kind==0:pt.check_color(bytes(524)+config,bindings[0]['raw'],presets[0].edits)
        if stage==0x100:require(row['source0']==[1024]*3 and row['source1']==[256,0,0], 'Mixer lost A gain or chroma')
        require(h.s.read(own.SNAPSHOT,own.SNAPSHOT_BYTES)==saved and pub.users(h.s)==0,
                'Global B publication changed owned A')
        rows.append(row)
    h.drop();require(h.take()==(0,own.SNAPSHOT) and h.apply()==0,'Next explicit cycle failed')
    for kind,stage in ((0,0),(3,0x100),(3,0x101)):
        row,config,mixer=h.configure(kind,stage,1)
        if kind==0:pt.check_color(bytes(524)+config,bindings[1]['raw'],presets[1].edits)
        if stage==0x100:require(row['source0']==[1024]*3 and row['source1']==[768,0,0], 'Mixer retained A gain')
        rows.append(row)
    lifecycle=h.abort_run()
    print(json.dumps(dict(owned_grain_stages_passed=len(rows),abort=lifecycle)),flush=True)
    # Original ART behavior must remain byte-identical without an owned recipe.
    plain=Harness(image,helpers,runtime,built)
    controls=[]
    for kind,stage in ((0,0),(3,0x100),(3,0x101)):
        a,ac,am=plain.configure(kind,stage)
        b,bc,bm=plain.configure(kind,stage,patched=False)
        require(ac==bc and am==bm,'Unowned ART changed under grain extension')
        controls.append(dict(kind=kind,stage=hex(stage),configuration_and_mixer_unchanged=True))
    plain.abort_run()
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        grain_code_bytes=len(built[3]),grain_code_sha256=sha(built[3]),stages=rows,
        unowned_controls=controls,lifecycle=lifecycle,private_layout_version=2,
        camera_accessed=False,firmware_exported=False,pixels_executed=False,
        limits=['The original Grainy Film constructor/list is used. No automatic ordinary-to-ART reroute or menu selection is implemented.',
                'A ready grain-cache entry and intermediate descriptors are explicit scenarios with unmapped pixels; cold texture generation/ISP completion remains open.',
                'Snapshot take/apply/drop are still explicit processing-cycle boundaries; global selection is not yet wired to camera capture.',
                'Heap and processing context ID/task fixtures are inherited; host code addresses are not camera placement.',
                'Each configuration stage is a separate diagnostic boundary, not a successful full image run. Native Run is qualified only through its allocation failure/abort path.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (
            Path(__file__),ASM,ROOT/'e120_lab/job_owned_preset.py',own.ASM,
            ROOT/'e120_lab/preset_layout.py',ROOT/'e120_lab/preset_cache.py',
            ROOT/'e120_lab/job_lifecycle.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,stages=len(report['stages']),pixels_executed=False)))


if __name__=='__main__':main()
