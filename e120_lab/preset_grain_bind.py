"""Preset-owned E120 grain routing, mixer and final tone in bounded native tests.

SPDX-License-Identifier: MIT
The native job list, packers and callbacks run; image-stage buffers are explicit
fixtures. No sensor/ISP job is completed or firmware package exported.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region,differences
from e120_lab import preset_bind as wb,preset_publication as pub,preset_transport as pt,pipeline_probe as p
from e120_lab.initialization_probe import startup_data
from e120_lab.control_surface import ICM_BUILDER,ICM_OFFSET,ICM_BANKS
from e120_lab.grain_variants import FINAL_CALLBACK
from e120_lab.qualification import LUT_BANKS,LOCKS

HOOK=0x1B900000
ASM=ROOT/'e120_lab/asm/preset_grain_bind.s'
ENTRIES=((0x604892EE,8,'route_hook','430c93cd14f77010'),
         (p.CONFIGURE,7,'config_hook','9252f006f84110'),
         (ICM_BUILDER,7,'mixer_hook','93f8030824a817'))
DEFINITIONS={'native_route_first':0x60488A05,'native_route_resume':0x604892F6,
             'native_config_resume':0x604B5015,'native_mixer_resume':0x604ACC3E}
KIND3_PACKER=0x604873CA
TEXTURE=0x1C400000
LINEAR=tuple(i*1023//255 for i in range(256))
CODE_SHA='fe09a2419f1d5aa785d0310ea6c92ae91b2d13231b6f7d1638ee9f7cd50a96a6'


def grain_header(amount):
    require(type(amount) is int and 0<=amount<=1024,'Raw grain gain must be an integer in 0..1024')
    return struct.pack('<4s4H',b'E1GR',1,12,amount,0)


def assemble(image,directory):
    require(sha(image)==MAIN_SHA,'Exact E120 main required')
    require(not directory.exists(),'Choose a new build directory');directory.mkdir(parents=True)
    wbcode,wbsymbols,wbreport=wb.assemble(image,directory/'wb')
    directory=(directory/'grain');directory.mkdir()
    commands=([str(wb.AS),'-o','grain.o',str(ASM)],
        [str(wb.LD),f'-Ttext={HOOK:#x}','--entry=route_hook',
         *[f'--defsym={name}={at:#x}' for name,at in DEFINITIONS.items()],'-o','grain.elf','grain.o'],
        [str(wb.OBJCOPY),'-O','binary','--only-section=.text','grain.elf','grain.bin'])
    for command in commands:subprocess.run(command,cwd=directory,check=True,capture_output=True,text=True)
    output=subprocess.check_output([str(wb.NM),'-n','grain.elf'],cwd=directory,text=True)
    symbols={r.split()[2]:int(r.split()[0],16) for r in output.splitlines() if len(r.split())==3}
    code=(directory/'grain.bin').read_bytes()
    require(symbols['grain_code_end']-HOOK==len(code),'Code/data extent mismatch')
    require(struct.unpack_from('<256H',code,symbols['linear_tone']-HOOK)==LINEAR,'Linear table differs')
    require(sha(code)==CODE_SHA,'Unreviewed native grain extension bytes')
    return wbcode,wbsymbols,code,symbols,dict(wb=wbreport,grain_code_bytes=len(code),grain_code_sha256=sha(code),
        symbols={k:hex(symbols[k]) for k in ('route_hook','config_hook','mixer_hook','lookup_job','lookup_context','linear_tone','grain_code_end')},
        physical_placement_qualified=False)


def candidate(image,symbols):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    out=bytearray(wb.candidate(image))
    for address,length,symbol,expected in ENTRIES:
        require(image[address-BASE:address-BASE+length]==bytes.fromhex(expected),'Original function prefix differs')
        target=symbols[symbol]
        require(type(target) is int and HOOK<=target<HOOK+4096,'Hook target outside reviewed emulator extent')
        out[address-BASE:address-BASE+length]=b'\xdc'+struct.pack('<i',target-address)+b'\xcb'*(length-5)
    return bytes(out)


class Harness(wb.Harness):
    def __init__(self,image,helpers,runtime,wbcode,wbsymbols,code,symbols,*,patched=True):
        super().__init__(image,helpers,runtime,wbcode,wbsymbols,patched=True)
        self.gs=symbols
        self.s.write(BASE,candidate(image,symbols) if patched else wb.candidate(image))
        self.s.regions.append(Region('emulator_grain_extension',HOOK,code,'rx'))
        self.bank_regions=False
        self.color_bank_regions=False

    def stage_grain(self,binding,preset,amount):
        slot=self.stage_recipe(binding,preset)
        self.s.write(slot+44,grain_header(amount))
        return slot

    def route(self,index):
        job=pub.JOBS[index]
        self.invoke(0x60485E1D,0,0,{'a2':job+4,'a3':job},stops=(0x60485E39,))
        before=self.s.read(job,0x3A40)
        self.invoke(0x604892EE,0xF0,36,{'a0':job})
        count=struct.unpack('<H',self.s.read(job+12182,2))[0]
        entries=[struct.unpack('<3I',self.s.read(job+11852+12*i,12)) for i in range(count)]
        return before,dict(count=count,entries=[list(map(hex,e)) for e in entries],
                           key=hex(pub.word(self.s,job+12176)),raw_header=self.s.read(job+12,4).hex())

    def request(self,index,kind,fmt,stage,record_index=0):
        """Native packer/link/callback; stage descriptors model intermediate buffers."""
        job,req=pub.JOBS[index],pub.REQUESTS[index]
        self.s.ram(f'request{index}',req,bytes(1116 if kind==0 else 624),aliases=False)
        self.s.write(job+44,struct.pack('<H',fmt)) # Explicit intermediate-format fixture.
        self.invoke(p.PACKER if kind==0 else KIND3_PACKER,0xF0,28,{'a0':job,'a1':req,'d0':0})
        self.invoke(0x6048EB0B,0,0,{'d3':job,'a3':req},stops=(0x6048EB1C,))
        # Controlled occupancy forces the native allocator to exercise each of
        # its sixteen operation slots. Pixel/task lifetimes are not fabricated.
        for i in range(16):
            self.s.write(job+14044+52*i,struct.pack('<I',job if i<record_index else 0))
        self.invoke(0x60486E0B,0xA0,8,{'a0':job})
        record=self.s.regs['a0'];require(record==job+14044+52*record_index,'Operation slot differs')
        self.invoke(0x60486E63,0,0,{'a0':record,'a3':req,'d3':record},stops=(0x60486E7D,))
        if stage==0x100:
            texture=bytearray(96)
            struct.pack_into('<I',texture,8,0x40000000) # No pixel memory is mapped.
            struct.pack_into('<7H',texture,16,0x304,1536,1536,1536,1536,1536,1536)
            self.s.ram('texture_descriptor_fixture',TEXTURE,texture,aliases=False)
            self.s.write(job+13700,struct.pack('<I',TEXTURE))
            self.s.write(job+13696,bytes(4))
            self.invoke(0x6048C091,0,0,{'a0':job,'a1':req})
        elif stage==0x101:
            # Last list entry has no further callback. Native callback sets stage.
            self.s.write(job+12180,struct.pack('<H',2))
            self.invoke(FINAL_CALLBACK,0,0,{'a0':job,'a1':req})
        else:require(stage==0,'Only reviewed stages')
        require(struct.unpack('<H',self.s.read(req+12,2))[0]==stage,'Native callback stage differs')
        return self.s.read(req,1116 if kind==0 else 624)

    def configuration(self,index,*,reverse_order=False):
        job,req=pub.JOBS[index],pub.REQUESTS[index]
        q=self.s.read(req,20)
        key=(q[8]<<24)|(q[9]<<16)|struct.unpack_from('<H',q,10)[0]
        c=bytearray(192);struct.pack_into('<3I',c,4,req,pub.CONFIG,pub.CONFIG+0x20C)
        struct.pack_into('<I',c,20,req+20);struct.pack_into('<I',c,48,key);struct.pack_into('<I',c,56,0xFFFFFFFF)
        self.s.write(pub.CONTEXT,c);self.s.write(pub.CONFIG,bytes(8192))
        before=self.s.read(job,0x3A40)
        operations=((p.CONFIGURE,0x20,8),(ICM_BUILDER,0xF0,20)) if reverse_order else ((ICM_BUILDER,0xF0,20),(p.CONFIGURE,0x20,8))
        for entry,mask,frame in operations:self.invoke(entry,mask,frame,{'a0':pub.CONTEXT})
        require(self.s.read(job,0x3A40)==before,'Configuration modified retained job')
        return self.s.read(pub.CONFIG,8192)

    def upload_mixer(self,index,bank):
        if not self.bank_regions:
            for n,at in enumerate(ICM_BANKS):self.s.ram(f'icm_bank{n}',at,b'\xa5'*256,aliases=False)
            self.bank_regions=True
        for at in ICM_BANKS:self.s.write(at,b'\xa5'*256)
        self.s.write(pub.CONFIG,struct.pack('<I',(0x200,0x400000)[bank]))
        self.invoke(p.BANK_DISPATCH,0xF0,24,{'a0':pub.CONTEXT})
        require(self.s.read(ICM_BANKS[1-bank],256)==b'\xa5'*256,'Other mixer bank changed')
        block=self.s.read(pub.CONFIG+ICM_OFFSET,164);expected=bytearray(b'\xa5'*256)
        expected[12:16]=block[:4];expected[56:216]=block[4:]
        require(self.s.read(ICM_BANKS[bank],256)==expected,'Mixer bank copy differs')
        return dict(bank=bank,exact_copy=True)

    def upload_tone(self,bank):
        if not self.color_bank_regions:
            for n,at in enumerate(p.BANKS):self.s.ram(f'yc_bank{n}',at,b'\xa5'*0x500,aliases=False)
            for n,at in enumerate(LUT_BANKS):self.s.ram(f'lut_bank{n}',at,b'\xa5'*0x2800,aliases=False)
            self.s.ram('cold_lut_cache',0xA1C2162C,bytes(8))
            self.color_bank_regions=True
        for at in p.BANKS:self.s.write(at,b'\xa5'*0x500)
        for at in LUT_BANKS:self.s.write(at,b'\xa5'*0x2800)
        self.s.write(0xA1C2162C,bytes(8))
        self.s.write(pub.CONFIG,struct.pack('<I',(8,0x10000)[bank]))
        self.s.write(pub.CONTEXT+189,bytes((bank,)))
        self.s.write(pub.CONTEXT+52,struct.pack('<I',0x12345678))
        self.s.write(pub.CONTEXT+100,b'\xff'*4)
        tone_pointer=pub.word(self.s,pub.CONFIG+0x20C+4656)
        values=struct.unpack('<256H',self.s.read(tone_pointer,512))
        self.s.write(CALLER,b'\xdd'+struct.pack('<i',p.BANK_DISPATCH-CALLER)+bytes((0xF0,24)))
        self.s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,a0=pub.CONTEXT)
        services=[]
        for _ in range(8):
            r=self.s.run(set(LOCKS)|{CALLER+7},limit=50000)
            require(r['status']=='breakpoint',f'LUT writer failed: {r.get("fault")}')
            if self.s.regs['pc']==CALLER+7:break
            services.append(LOCKS[self.s.regs['pc']]);self.s.skip_service(services[-1])
        self.returned(r)
        require(self.s.read(LUT_BANKS[bank],1024)==struct.pack('<256I',*values),'Tone LUT entries differ')
        require(self.s.read(LUT_BANKS[1-bank],0x2800)==b'\xa5'*0x2800 and
                self.s.read(p.BANKS[1-bank],0x500)==b'\xa5'*0x500,'Unselected tone/color bank changed')
        return dict(bank=bank,source=hex(tone_pointer),all_256_entries_exact=True,modeled_services=services)


def view(config):
    return dict(tint=hex(struct.unpack_from('<I',config,0x20C+76)[0]),
        tone=hex(struct.unpack_from('<I',config,0x20C+4656)[0]),
        source0=list(struct.unpack_from('<3h',config,ICM_OFFSET+68)),
        source1=list(struct.unpack_from('<3h',config,ICM_OFFSET+112)))


def matrix_fixture(job):
    struct.pack_into('<9h',job,36+4974,256,0,0,0,256,0,0,0,256)


def stock_configuration(h,image,index):
    h.s.write(BASE,wb.candidate(image))
    try:return h.configuration(index)
    finally:h.s.write(BASE,candidate(image,h.gs))


def expected_config(original,kind,stage,slot,symbols,amount):
    out=bytearray(original)
    struct.pack_into('<I',out,0x20C+76,0)
    struct.pack_into('<I',out,0x20C+4656,slot+3360 if kind==3 and stage==0x101 else symbols['linear_tone'])
    if stage==0x100:
        struct.pack_into('<II',out,ICM_OFFSET+68,0x04000400,1024)
        struct.pack_into('<I',out,ICM_OFFSET+112,amount)
    return bytes(out)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    wbcode,wbsymbols,code,symbols,build=assemble(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    preset=pt.WitnessPreset('grain-owned-A',((0,'s',17),(1,'l',-17)),(-2,3))
    binding=pt.prepare(image,helpers,runtime,preset,0,0x200,0)
    h=Harness(image,helpers,runtime,wbcode,wbsymbols,code,symbols)
    slot=h.stage_grain(binding,preset,512);h.publish()
    before,actual,_=h.bind(0,alter=matrix_fixture)
    require(actual==wb.expected_bound(before,slot,preset.wb),'WB bind did not precede grain route correctly')
    _,routing=h.route(0)
    require(routing['entries']==[['0x60488920','0x0','0x0'],['0x6048c10a','0x6048c091','0x0'],
                                 ['0x6048c483','0x0','0x0']],'Preset did not select native three-stage grain list')
    rows=[];uploads=[];tone_uploads=[]
    for kind,fmt,stage in ((0,0x100,0),(0,0x200,0),(3,0x302,0x100),(3,0x302,0x101)):
        q=h.request(0,kind,fmt,stage)
        baseline=stock_configuration(h,image,0)
        config=h.configuration(0);v=view(config)
        require(config==expected_config(baseline,kind,stage,slot,symbols,512),'Preset change escaped reviewed fields')
        require(v['tint']=='0x0','Private image stage still forces monochrome')
        if kind==0:
            require(v['tone']==hex(symbols['linear_tone']),'Early private curve was not deferred')
            pt.check_color(config,binding['raw'],preset.edits)
            require(q[988:1004]==actual[12190:12206],'Grain routing changed resolved WB')
        elif stage==0x100:
            require(v['source0']==[1024,1024,1024] and v['source1']==[512,0,0],'Wrong color/noise gains')
            require(v['tone']==hex(symbols['linear_tone']),'Mixing stage applied an additional tone curve')
            for bank in (0,1):uploads.append(h.upload_mixer(0,bank))
        else:require(v['tone']==hex(slot+3360),'Final stage did not select private tone')
        alternate=h.configuration(0,reverse_order=True)
        require(alternate==config,'Mixer/configuration ordering changed result')
        for bank in (0,1):tone_uploads.append(dict(kind=kind,stage=hex(stage),**h.upload_tone(bank)))
        rows.append(dict(kind=kind,format=hex(fmt),stage=hex(stage),**v))
    h.release_retained(0)
    print(json.dumps(dict(native_stages_passed=len(rows),native_grain_jobs=routing['count'])),flush=True)

    amounts=[];mixer_blocks={};operation_slots=[]
    for amount in (0,1,255,256,512,1023,1024):
        slot=h.stage_grain(binding,preset,amount);h.publish()
        h.bind(0,alter=matrix_fixture);_,selection=h.route(0)
        require(selection['count']==(1 if amount==0 else 3) and selection['key']==('0x3' if amount==0 else '0x1010068'),
                'Zero/nonzero preset routing differs')
        if amount==0:
            h.request(0,0,0x200,0)
            config=h.configuration(0)
            require(view(config)['tone']==hex(slot+3360),'Grain-off route lost original preset tone')
        else:
            h.request(0,3,0x302,0x100)
            baseline=stock_configuration(h,image,0);config=h.configuration(0)
            require(config==expected_config(baseline,3,0x100,slot,symbols,amount),'Amount changed unrelated fields')
            require(view(config)['source1']==[amount,0,0],'Wrong per-preset noise-source gain')
            mixer_blocks[str(amount)]=config[ICM_OFFSET:ICM_OFFSET+164].hex()
        amounts.append(dict(raw_gain=amount,native_job_count=selection['count'],native_key=selection['key'],configuration=view(config)))
        h.release_retained(0)

    # Exercise all native operation-record slots, not just record zero.
    slot=h.stage_grain(binding,preset,512);h.publish();h.bind(0,alter=matrix_fixture);h.route(0)
    for position in range(16):
        h.request(0,3,0x302,0x100,position);config=h.configuration(0)
        require(view(config)['source1']==[512,0,0] and view(config)['source0']==[1024]*3,
                'A valid nonzero operation slot lost the retained preset')
        operation_slots.append(dict(index=position,retained_preset_resolved=True))

    # A newly staged preset must not replace the grain amount of a retained job.
    next_slot=h.stage_grain(binding,preset,256);h.publish(expect_wait=True)
    h.request(0,3,0x302,0x100);old=h.configuration(0)
    require(view(old)['source1']==[512,0,0],'Pending preset changed retained grain gain')
    h.request(0,3,0x302,0x101);old_final=h.configuration(0)
    require(view(old_final)['tone']==hex(slot+3360),'Pending preset changed final tone')
    h.release_retained(0);h.publish();h.bind(1,alter=matrix_fixture);h.route(1)
    h.request(1,3,0x302,0x100);new=h.configuration(1)
    require(view(new)['source1']==[256,0,0],'New job did not acquire new grain amount')
    switch=dict(old_raw_gain=512,new_raw_gain=256,old_slot=hex(slot),new_slot=hex(next_slot),
                old_final_tone_retained=True,publication_waited=True)
    h.release_retained(1)
    print(json.dumps(dict(raw_gain_cases=len(amounts),operation_slots=len(operation_slots))),flush=True)

    # A paired original/patched configuration check for protected texture paths,
    # legacy Grainy Film, malformed private metadata and broken ownership links.
    guards=[]
    slot=h.stage_grain(binding,preset,512);h.publish();h.bind(0,alter=matrix_fixture);h.route(0)
    for name,fmt,stage,mutation in (
        ('unmarked_grain',0x302,0x100,lambda s:s.write(slot+44,bytes(4))),
        ('version',0x302,0x100,lambda s:s.write(slot+48,struct.pack('<H',2))),
        ('length',0x302,0x100,lambda s:s.write(slot+50,struct.pack('<H',10))),
        ('gain_overflow',0x302,0x100,lambda s:s.write(slot+52,struct.pack('<H',1025))),
        ('reserved',0x302,0x100,lambda s:s.write(slot+54,b'\x01\x00')),
        ('no_reference',0x302,0x100,lambda s:s.write(pub.OWNER+pt.SOURCE_USERS,bytes(2))),
        ('no_bound_preset',0x302,0x100,lambda s:s.write(pub.JOBS[0]+pt.JOB_DESCRIPTOR,bytes(4))),
        ('no_operation',0x302,0x100,lambda s:s.write(pub.REQUESTS[0]+4,bytes(4))),
        ('wrong_callback',0x302,0x100,lambda s:s.write(pub.REQUESTS[0],bytes(4))),
        ('wrong_backlink',0x302,0x100,lambda s:s.write(pub.JOBS[0]+14044+8,bytes(4))),
        ('tone_override',0x302,0x101,lambda s:s.write(pub.REQUESTS[0]+576,struct.pack('<H',0x101))),
        ('texture_mono',0x304,0x100,None),
        ('texture_final',0x304,0x101,None),
        ('texture_prepare',0x3A4,0xF002,None)):
        # Invalid-data perturbations are isolated test controls, not active-edit behavior.
        h.s.write(slot+44,grain_header(512));h.s.write(pub.OWNER+pt.SOURCE_USERS,b'\x01\x00')
        h.s.write(pub.JOBS[0]+pt.JOB_DESCRIPTOR,struct.pack('<I',slot))
        h.request(0,3,fmt,0 if stage==0xF002 else stage)
        if stage==0xF002:h.s.write(pub.REQUESTS[0]+12,struct.pack('<H',stage))
        if mutation:mutation(h.s)
        baseline=stock_configuration(h,image,0);actual_guard=h.configuration(0)
        require(actual_guard==baseline,f'Guard failed: {name}')
        guards.append(dict(case=name,whole_configuration_unchanged=True))
    h.s.write(pub.OWNER+pt.SOURCE_USERS,b'\x01\x00');h.s.write(pub.JOBS[0]+pt.JOB_DESCRIPTOR,struct.pack('<I',slot))
    h.release_retained(0)

    # Existing unmarked normal/mono and Grainy Film keys preserve their list and
    # configuration. No global selector entries are redirected.
    legacy=[]
    for key in (2,3,5,0x01010068,0x01020068):
        legacy_h=Harness(image,helpers,runtime,wbcode,wbsymbols,code,symbols)
        legacy_slot=legacy_h.stage_recipe(binding,preset);legacy_h.publish()
        legacy_h.bind(0,alter=matrix_fixture)
        legacy_h.s.write(pub.JOBS[0]+12,bytes((key>>24,(key>>16)&255,key&255,(key>>8)&255)))
        before_job=legacy_h.s.read(pub.JOBS[0],0x3A40)
        legacy_h.s.write(BASE,wb.candidate(image));legacy_h.route(0)
        stock_job=legacy_h.s.read(pub.JOBS[0],0x3A40)
        legacy_h.s.write(pub.JOBS[0],before_job);legacy_h.s.write(BASE,candidate(image,symbols));legacy_h.route(0)
        require(legacy_h.s.read(pub.JOBS[0],0x3A40)==stock_job,'Legacy job list changed')
        # Use ordinary stock source parameters for the legacy rendering control.
        legacy_h.s.write(pub.JOBS[0]+pt.JOB_DESCRIPTOR,bytes(4))
        cases=((0,0x200,0),) if key in (2,3,5) else ((0,0x200,0),(3,0x302,0x100),(3,0x302,0x101))
        for kind,fmt,stage in cases:
            legacy_h.request(0,kind,fmt,stage)
            old=stock_configuration(legacy_h,image,0);same=legacy_h.configuration(0)
            require(old==same,'Legacy rendering configuration changed')
            legacy.append(dict(key=hex(key),kind=kind,stage=hex(stage),unchanged=True))
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),build=build,
        changed_main_offsets=differences(image,candidate(image,symbols)),routing=routing,
        stages=rows,mixer_bank_checks=uploads,tone_bank_checks=tone_uploads,raw_gain_cases=amounts,mixer_blocks=mixer_blocks,
        operation_slots=operation_slots,preset_switch=switch,guard_controls=guards,legacy_controls=legacy,
        camera_accessed=False,firmware_exported=False,
        sensor_or_isp_pixels_executed=False,full_capture_qualified=False,
        limits=['Executable/data extension lives only in emulator RAM; no physical placement or update package.',
            'Order is explicitly composed: retained preset and WB first, then native list selection. The actual outer caller ordering is not qualified.',
            'Native packers, source-descriptor copy, operation allocation/linking and callbacks execute; intermediate image/texture descriptors are explicit fixtures with unmapped pixels.',
            'Tone bank checks force cold/dirty cache state and reuse the previously reviewed two resource-lock models. Real cache invalidation remains open.',
            'No sensor frame, ISP image completion, DMA or JPEG is produced. Resource reservation/lifetime from earlier probes is not yet a single executed capture.',
            'Raw gain scales the noise-source coefficient, not measured photographic Weak/Strong or calibrated grain size.',
            'Early and intermediate tone pointers use a defined linear table; physical perceptual neutrality and all other tone stages remain unmeasured.',
            'The original user modes are preserved in listed controls; all ART/preview/RAW paths and cross-CPU scheduling remain unqualified.',
            'No menu/profile storage, complete producer, cache integration or recovery qualification.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (Path(__file__),ASM,
            ROOT/'e120_lab/preset_bind.py',ROOT/'e120_lab/preset_publication.py',ROOT/'e120_lab/preset_transport.py',
            ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',
            ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/wb_shift.py',ROOT/'e120_lab/control_surface.py',
            ROOT/'e120_lab/grain_variants.py',ROOT/'e120_lab/qualification.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir.resolve());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,grain_code_bytes=report['build']['grain_code_bytes'])))


if __name__=='__main__':main()
