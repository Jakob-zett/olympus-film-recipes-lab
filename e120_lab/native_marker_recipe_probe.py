"""Connected native marker recipe consumer experiment; no pixels or export. MIT."""
import argparse
import copy
from dataclasses import replace
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,Region,ENGINE
from e120_lab import native_marker_capture as cap, native_marker_route as route
from e120_lab import native_marker_consumers as consumers, job_lifecycle as life
from e120_lab import job_owned_grain as grain, job_owned_preset as own
from e120_lab import preset_transport as pt, preset_layout as layout, preset_cache as cache
from e120_lab import pipeline_probe as pipeline
from e120_lab.initialization_probe import startup_data
from e120_lab.mode_capture import select
from e120_lab.current_settings import invoke
import penf_emulator


class Harness(route.Harness):
    def __init__(self,image,built,route_code,consumer_built,bindings,presets):
        super().__init__(image,built,route_code)
        self.s = self.state
        self.gs = consumer_built[1]
        self.s.write(BASE,consumers.candidate(image,route.candidate(image,cap.candidate(image,built)),self.gs))
        self.s.regions.append(Region('fixed_consumer_code',consumers.CODE,consumer_built[0],'rx'))
        self.s.regions = [r for r in self.s.regions if not r.name.startswith('route_definition_header_')]
        self.payloads = []
        for i,(binding,preset) in enumerate(zip(bindings,presets,strict=True)):
            at = (consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[i]
            extra,_ = layout.native_extra(image,binding['base_request'])
            payload = consumers.immutable_descriptor(at,binding['extras'][0].data,extra,
                binding['extras'][1].data,binding['tone'],preset.wb,(256,768)[i])
            self.s.regions.append(Region(f'fixed_recipe_{i}',at,payload,'rw',True))
        self.s.ram('native_generation_fixture',own.GENERATIONS,struct.pack('<3I',*own.GENERATION_SEED))
        self.call(self.gs['marker_generations_init'],0x20,8,{})
        for i,at in enumerate((consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)):
            payload = self.s.read(at,layout.SIZE)
            require([cap.word(self.s,at+n) for n in (4,12,20)] ==
                    [own.GENERATION_SEED[k]+i+1 for k in (1,2,0)],'Native descriptor IDs differ')
            self.payloads.append(payload)
        self.s.regions = [replace(r,permissions='r',capture=False) if r.name.startswith('fixed_recipe_')
                          else r for r in self.s.regions]
        self.processing = cache.CacheRun(self)

    def invoke(self,entry,mask,frame,registers):
        self.call(entry,mask,frame,registers)
        return self.s.regs['d0']

    excerpt = own.Harness.excerpt
    request = grain.Harness.request
    configure = grain.Harness.configure

    def prepare(self):return self.invoke(life.PREPARE,0xF0,100,{'d0':life.JOB})

    def construct_for(self,row):
        self.key(row,route.KEY)
        proof = self.construct_from_header(route.KEY)
        self.s.write(life.JOB+36,pipeline.job_fixture(3,0,0x200)[36:100])
        self.s.write(life.JOB+5704,struct.pack('<2b',6,-6))
        self.s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))
        return proof

    def convert_recipe(self,row,preset):
        s = self.s
        original_shift = s.read(life.JOB+5704,2)
        s.write(cap.OUTER+188,struct.pack('<2I',row['pointer'],life.JOB))
        s.write(SP+28,struct.pack('<I',cap.OUTER))
        s.write(SP+36,struct.pack('<I',cap.OUTER+192))
        s.regs = dict(SAVED,pc=0x604F2DAA,sp=SP,psw=0x800)
        self.drive(None,{0x604F2DBC})
        require(s.regs['d0'] == 0 and s.regs['sp'] == SP and
                all(s.regs[k] == v for k,v in SAVED.items()),'Recipe converter Prepare failed')
        require(s.read(life.JOB+5704,2) == original_shift,'WB adapter failed to restore source shift')
        wanted = pt.expected_wb(pt.BASE_GAINS,*preset.wb)
        thumb = pt.expected_wb(pt.THUMB_GAINS,*preset.wb)
        require(struct.unpack('<4H',s.read(life.JOB+12190,8)) == wanted and
                struct.unpack('<4H',s.read(life.JOB+12198,8)) == thumb,'Recipe WB gains differ')
        return dict(source_shift_preserved=original_shift.hex(),main=list(wanted),thumbnail=list(thumb))


def run(stock,out):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = cap.build(image,out/'capture_build')
    route_code = route.build(image,out/'route_build',built[3])
    consumer_built = consumers.build(image,out/'consumer_build')
    helpers,_ = pipeline.load_helpers(image);runtime,_ = startup_data(image)
    presets = (pt.WitnessPreset('marker-A',((2,'s',17),(4,'l',-17)),(-2,3)),
               pt.WitnessPreset('marker-B',((2,'s',-17),(4,'l',17)),(1,-1)))
    bindings = [pt.prepare(image,helpers,runtime,preset,0,0x200,i) for i,preset in enumerate(presets)]
    for i,binding in enumerate(bindings):
        original = struct.unpack('<256H',binding['tone'])
        tone = tuple(v+min(v,1023-v)//(32 if i == 0 else 16) for v in original)
        pt.WitnessPreset('curve-admission',tone=tone).validate()
        binding['tone'] = struct.pack('<256H',*tone)
    h = Harness(image,built,route_code,consumer_built,bindings,presets)
    select(h.s,h.rec,2)
    h.publish(cap.A);a = h.allocate();h.capture(a)
    h.publish(cap.B);b = h.allocate();h.capture(b)
    constructor = h.construct_for(a)
    stages = []
    # Same actual job/companion reused: IDs and final curves must change without
    # relying on a new zeroed cache. Return to older captured A at the end.
    for label,row,index in (('A',a,0),('A-repeat',a,0),('B',b,1),('A-return',a,0)):
        wb = h.convert_recipe(row,presets[index])
        for kind,stage in ((0,0),(3,0x100),(3,0x101)):
            result,color,mixer = h.configure(kind,stage,bank=index)
            if kind == 0:
                descriptor = cap.word(h.s,cache.REQUEST+960)
                require(descriptor == (consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[index],
                        'Native packer/request descriptor belongs to another recipe')
                require(cap.word(h.s,life.JOB+13332) == 0,'Recipe captured original owner lease field')
                for record,axis,_ in presets[index].edits:
                    src,dst = pt.AXES[axis]
                    require(color[676+24*record+dst:678+24*record+dst] ==
                            h.payloads[index][256+28*record+src:258+28*record+src],
                            'HSL recipe field did not reach native color consumer')
            if (kind,stage) == (3,0x100):
                require(result['source0'] == [1024,1024,1024] and result['source1'][0] == (256,768)[index],
                        'Native color-grain coefficients differ')
            if stage == 0x101:
                require(result['tone'] == hex((consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[index]+3360),
                        'Final tone belongs to another image')
            require(h.s.read(life.JOB+5704,2) == bytes((6,250)),'Repeated Prepare changed source WB')
            stages.append(dict(sequence=label,wb=wb,**result))
        require(all(h.s.read(at,layout.SIZE) == data for at,data in
                    zip((consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B),h.payloads,strict=True)),
                'Immutable definition was modified')
    # Harder retained-cache control: final-stage B/B/A directly, without a
    # kind0 pass between them, all into the SAME bank previously containing A.
    for label,row,index in (('final-B-direct',b,1),('final-B-repeat',b,1),('final-A-return',a,0)):
        wb = h.convert_recipe(row,presets[index])
        result,_,_ = h.configure(3,0x101,bank=0)
        require(result['tone'] == hex((consumers.DESCRIPTOR_A,consumers.DESCRIPTOR_B)[index]+3360),
                'Retained final-stage tone pointer is stale')
        stages.append(dict(sequence=label,wb=wb,**result))
    h.destroy()
    # Original ordinary-mode neutral control with ALL consumer hooks removed
    # in its paired state, not merely the two grain overrides.
    neutral = h.allocate()
    h.s.write(cap.WRITE_INHIBIT,b'\x01');h.capture(neutral)
    h.s.write(cap.WRITE_INHIBIT,b'\x00')
    h.key(neutral,3);h.construct_from_header(3)
    h.s.write(life.JOB+36,pipeline.job_fixture(3,0,0x200)[36:100])
    h.s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))
    h.convert_recipe(neutral,pt.WitnessPreset('original-neutral',wb=(-2,3)))
    control=copy.deepcopy(h)
    for at,_,original in consumers.SITES:control.s.write(at,original)
    _,native_color,native_mixer=control.configure(0,0)
    _,neutral_color,neutral_mixer=h.configure(0,0)
    require(native_color == neutral_color and native_mixer == neutral_mixer and
            h.s.read(cache.REQUEST,1116) == control.s.read(cache.REQUEST,1116) and
            h.s.read(life.JOB+12190,16) == control.s.read(life.JOB+12190,16),
            'Neutral marker changed original ordinary request/color/mixer/WB')
    h.destroy();h.release(a);h.release(b);h.release(neutral)
    require(int.from_bytes(h.s.read(route.CACHE+96,2),'little') == 1,'Texture reference leaked')
    sources = [Path(__file__),consumers.ASM,route.ASM,cap.ASM,grain.ASM,penf_emulator.ENGINE,
        *[ROOT/f'e120_lab/{name}.py' for name in ('native_marker_consumers','native_marker_route',
          'native_marker_capture','native_marker_commit','preset_transport','preset_layout','preset_cache',
          'job_owned_grain','job_lifecycle')]]
    report = dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        consumer_code_bytes=len(consumer_built[0]),consumer_code_sha256=sha(consumer_built[0]),
        constructor=constructor,stages=stages,immutable_definition_bytes=layout.SIZE*2,
        extra_recipe_heap_allocations=0,native_generation_ids=True,source_lease_field_untouched=True,
        old_image_after_new_selection=True,same_job_A_repeat_B_A_tested=True,
        direct_final_stage_same_bank_B_B_A_tested=True,
        neutral_ordinary_request_color_mixer_wb_equal_stock=True,
        cold_texture_built=False,pixels_rendered=False,camera_accessed=False,firmware_exported=False,
        limits=['Connected native marker commit/capture/early key/CREATE/Prepare and individual request/configuration stages.',
                'Full capture trigger, parameter converter and successful sequential ISP processing remain unexecuted.',
                'Warm texture identity and geometry are explicit fixtures; pixel pointers are unmapped.',
                'Descriptor tables derive from pinned native ordinary selectors at fixed space0/format0x200; broader input formats remain unqualified.',
                'Two definitions are immutable after explicit native tag initialization; no startup hook, editor or nonvolatile persistence.',
                'Existing narrowly checked RTOS/context-ID/heap models remain; no physical concurrency, code placement or recovery proof.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--engine',type=Path);p.add_argument('--manifest',type=Path)
    a=p.parse_args();require(not a.out.exists(),'Choose a new output path')
    require(bool(a.engine) == bool(a.manifest),'Supply engine and manifest together')
    if a.engine:
        proof=json.loads(a.manifest.read_text());engine=a.engine.resolve()
        digest=sha(engine.read_bytes());original=sha(ENGINE.read_bytes())
        require(engine != ENGINE.resolve() and digest == proof['output_sha256'] and
                original == proof['stock_engine_sha256'] and proof['default_engine_unchanged'],
                'Corrected engine identity/provenance differs')
        with patch.object(penf_emulator,'ENGINE',engine):r=run(a.stock.read_bytes(),a.out)
        require(sha(ENGINE.read_bytes()) == original and sha(engine.read_bytes()) == digest,
                'An engine changed during probe')
        r['engine_override']=dict(path=str(engine),sha256=digest,default_sha256=original,
                                  manifest_sha256=sha(a.manifest.read_bytes()),default_unchanged=True)
        (a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
    else:r=run(a.stock.read_bytes(),a.out)
    print(json.dumps(dict(passed=r['passed'],stages=len(r['stages']),consumer_code_bytes=r['consumer_code_bytes'])))


if __name__=='__main__':main()
