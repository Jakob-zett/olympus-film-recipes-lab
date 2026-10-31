"""Automatic owned-preset capture at an E120 metadata-converter Prepare call.

SPDX-License-Identifier: MIT
Tests the actual caller excerpt and complete native context cleanup. Metadata,
ready texture cache and pixel descriptors retain the declared lab fixtures.
"""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess

from e120_lab.lab import ROOT, require, sha, select_e120
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, ENGINE, Region
from e120_lab import job_owned_grain as grain, job_owned_preset as own, job_lifecycle as life
from e120_lab import preset_transport as pt, preset_publication as pub, preset_bind as build_tools
from e120_lab import pipeline_probe as p, preset_cache as cache
from e120_lab.initialization_probe import startup_data
from e120_lab.grain_cache import CACHE

HOOK = 0x1BF00000
SITE = 0x604F2DB5
ASM = ROOT/'e120_lab/asm/preset_auto_prepare.s'
CODE_SHA = 'e5c2f07cef2f4117f0da5899d8f7668e3fda234d6b174973ff2004c8fc50f6fc'
OUTER = 0x1D060000
CREATE_CONVERT = ((0x604ED8F2,0x604ED905),(0x604F32DB,0x604F32EE),
                  (0x604F8EE4,0x604F8EF7),(0x604FDD06,0x604FDD19),
                  (0x604FDEEB,0x604FDF01),(0x604FDFA4,0x604FDFB6),
                  (0x604FF3F8,0x604FF40B))


def target(image, address):
    at=address-BASE
    op=image[at]
    require(op in (0xDD,0xCD),'Expected a native direct call')
    return address+struct.unpack_from('<i' if op==0xDD else '<h',image,at+1)[0]


def callsite_audit(image):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    sites=[]
    for op,fmt,length in ((b'\xdd','<i',7),(b'\xcd','<h',5)):
        for match in re.finditer(re.escape(op),image):
            at=match.start()
            if at+length<=len(image) and BASE+at+struct.unpack_from(fmt,image,at+1)[0]==0x604F2866:
                sites.append(BASE+at)
    require(sorted(sites)==sorted(x[1] for x in CREATE_CONVERT),'Converter direct-reference set changed')
    rows=[]
    for create,convert in CREATE_CONVERT:
        require(target(image,create)==life.CREATE and target(image,convert)==0x604F2866,
                'Constructor/converter call target changed')
        rows.append(dict(create=hex(create),convert=hex(convert),
                         bytes_between_calls=image[create-BASE:convert-BASE+7].hex()))
    require(target(image,SITE)==life.PREPARE,'Converter Prepare target changed')
    return dict(constructor_converter_pairs=rows,converter='0x604f2866',prepare_call=hex(SITE),
        cleanup_source_first='0x604f3236',cleanup_job_second='0x604f326d',
        scope='Pinned direct-call inventory and reviewed disassembly; not execution of all seven full callers or exclusion of indirect aliases')


def build(image,directory):
    previous=grain.build(image,directory/'previous')
    target_dir=directory/'auto';target_dir.mkdir(parents=True)
    definitions={k:previous[2][k] for k in ('snapshot_take','snapshot_apply_wb','snapshot_drop')}
    definitions['original_prepare']=life.PREPARE
    for command in ([str(build_tools.AS),'-o','auto.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={HOOK:#x}','--entry=auto_prepare',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','auto.elf','auto.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','auto.elf','auto.bin']):
        subprocess.run(command,cwd=target_dir,check=True,capture_output=True,text=True)
    code=(target_dir/'auto.bin').read_bytes()
    require(sha(code)==CODE_SHA,f'Unreviewed auto-prepare code: {len(code)} bytes, {sha(code)}')
    return previous,code


def candidate(image,built):
    require(sha(image)==MAIN_SHA,'Exact original E120 main required')
    require(image[SITE-BASE:SITE-BASE+7]==bytes.fromhex('dd2f33f9fff064'),'Prepare caller bytes changed')
    previous,_=built
    out=bytearray(grain.candidate(image,previous[2],previous[4]))
    struct.pack_into('<i',out,SITE-BASE+1,HOOK-SITE)
    return bytes(out)


class RecreateHeap(own.SnapshotHeap):
    def handle(self,state):
        if state.regs['pc']==life.MALLOC and state.regs['mdr'] in (life.HOOK+7,0x60476CC1):
            pointer,size=((life.JOB,life.JOB_BYTES+32) if state.regs['mdr']==life.HOOK+7
                          else (life.COMPANION,life.COMPANION_BYTES))
            require(state.regs['d0']==size and pointer not in self.live,'Invalid constructor reuse allocation')
            state.ram(f'recreated_heap_{pointer:x}',pointer,b'\xa5'*size,aliases=False)
            self.live[pointer]=size
            self.events.append(dict(operation='malloc',requested=size,mapped=size,pointer=hex(pointer)))
            state.skip_service('Explicit constructor heap reuse after native free',0)
            state.regs['a0']=pointer
        else:
            super().handle(state)


class Harness(grain.Harness):
    def __init__(self,image,helpers,runtime,built):
        previous,code=built
        super().__init__(image,helpers,runtime,previous)
        self.heap=RecreateHeap(self.heap,previous[2])
        self.s.write(BASE,candidate(image,built))
        self.s.regions.append(Region('automatic_prepare_code',HOOK,code,'rx'))
        self.s.ram('outer_image_context',OUTER,bytes(256),aliases=False)
        self.set_context()

    def set_context(self):
        self.s.write(OUTER,bytes(256))
        self.s.write(OUTER+192,struct.pack('<2I',life.JOB,pub.OWNER))

    def caller_prepare(self):
        # The preceding converter has populated job parameters in this fixture.
        # Execute its real load/status stores and intercepted native call.
        self.s.write(SP+28,struct.pack('<I',OUTER))
        self.s.write(SP+36,struct.pack('<I',OUTER+192))
        self.s.regs=dict(SAVED,pc=0x604F2DAA,sp=SP,psw=0x800)
        original=set(self.heap.stops)
        self.heap.stops.update((0x604F2DBC,life.PREPARE))
        entered=0
        try:
            for _ in range(4):
                r=self.heap.run(self.s)
                require(r['status']=='breakpoint',f'Automatic Prepare failed: {r.get("fault")}')
                if self.s.regs['pc']==0x604F2DBC:break
                require(self.s.regs['pc']==life.PREPARE,'Unexpected original Prepare boundary')
                entered+=1
                step=self.s.run(set(),limit=1)
                require(step['status']=='instruction_limit','Cannot advance original Prepare entry')
            else:raise ValueError('Prepare observation limit')
            require(self.s.regs['sp']==SP and all(self.s.regs[k]==v for k,v in SAVED.items()),
                    'Automatic call did not preserve the native caller ABI')
            require(self.s.read(OUTER+227,1)==b'\x01','Native caller context store missing')
            return self.s.regs['d0'],entered
        finally:
            self.heap.stops=original

    def run_failure(self):
        self.s.write(life.JOB+44,struct.pack('<H',0x200))
        require(self.prepare()==0,'Internal Prepare failed')
        # Original synchronous worker load + Run call, stopping at its error
        # branch. No unconditional Finish: this worker skips it on 0x9ec3.
        self.s.regs=dict(SAVED,pc=0x604F27E4,sp=SP,psw=0x800,a2=OUTER)
        original=set(self.heap.stops);self.heap.stops.add(0x604F27F6)
        try:r=self.heap.run(self.s)
        finally:self.heap.stops=original
        require(r['status']=='breakpoint' and self.s.regs['pc']==0x604F27F6 and
                self.s.regs['d0']==0x9EC3 and self.s.regs['sp']==SP,
                f'Native synchronous worker did not return the buffer failure: {r.get("fault")}')
        return dict(run_result='0x9ec3',native_worker_excerpt=['0x604f27e4','0x604f27f6'],
                    original_allocator_executed=True,successful_pixels_modeled=False,finish_called=False)

    def cleanup(self):
        before=len(self.heap.freed)
        self.invoke(0x604F322C,0x30,28,{'a0':OUTER})
        order=self.heap.freed[before:]
        expected=[pub.OWNER,life.COMPANION]
        if own.SNAPSHOT in order:expected.append(own.SNAPSHOT)
        expected.append(life.JOB)
        require(order==expected and not self.heap.live and pub.word(self.s,OUTER+196)==0,
                'Native context cleanup did not free source before job/snapshot')
        require(struct.unpack('<H',self.s.read(CACHE+96,2))[0]==1,'Grain cache reference leaked')
        return dict(native_cleanup='0x604f322c',free_order=list(map(hex,order)),
                    source_unmapped_before_snapshot_drop=True,heap_empty=True,grain_reference_restored=True)

    def recreate(self):
        require(not self.heap.live,'Cannot recreate over live objects')
        self.invoke(life.CREATE,0xF0,40,{'a0':life.HEADER,'a1':life.ERROR,'d0':0})
        require(self.s.regs['d0']==life.JOB,'Recreated native job differs')
        self.invoke(pub.CREATE,0xB0,16,{'a0':pub.INPUT})
        require(self.s.regs['d0']==pub.OWNER,'Recreated native source owner differs')
        # Same declared post-converter input fixture as the first constructor.
        self.s.write(life.JOB+pt.JOB_SOURCE,struct.pack('<I',pub.OWNER))
        self.s.write(life.JOB+36,p.job_fixture(3,0,0x200)[36:100])
        self.s.write(life.JOB+36+4942,struct.pack('<4H',*pt.BASE_GAINS))
        self.s.write(life.JOB+36+4950,struct.pack('<4H',*pt.THUMB_GAINS))
        self.s.write(life.JOB+5704,struct.pack('<2b',6,-6))
        self.s.write(life.JOB+36+4974,struct.pack('<9h',256,0,0,0,256,0,0,0,256))
        self.set_context()


def exercise(h,bindings,presets):
    image=h.image
    cycles=[]
    for index in range(2):
        if index:h.recreate()
        h.stage(bindings[index],presets[index],grain=(256,768)[index]);h.publish()
        require(h.caller_prepare()==(0,1),'Automatic binding did not reach original Prepare once')
        require(pub.word(h.s,life.JOB+14888)==own.TAIL_MAGIC and pub.users(h.s)==0,
                'Automatic caller failed to own/unpin the recipe')
        wanted=pt.expected_wb(pt.BASE_GAINS,*presets[index].wb)
        require(struct.unpack('<4H',h.s.read(life.JOB+12190,8))==wanted,'Automatic WB values differ')
        captured=h.s.read(own.SNAPSHOT,own.SNAPSHOT_BYTES)
        count=h.heap.snapshot_allocations
        if index==0:
            h.stage(bindings[1],presets[1],grain=768);h.publish()
        require(h.prepare()==0 and h.prepare()==0 and h.heap.snapshot_allocations==count and
                h.s.read(own.SNAPSHOT,own.SNAPSHOT_BYTES)==captured,
                'Internal Prepare resampled the selected recipe')
        require(struct.unpack('<4H',h.s.read(life.JOB+12190,8))==wanted,'Internal Prepare changed captured WB')
        stages=[]
        for kind,stage in ((0,0),(3,0x100),(3,0x101)):
            row,config,_=h.configure(kind,stage,index)
            require(row['mono']==0,'Automatic owned stage retained monochrome')
            if kind==0:pt.check_color(bytes(524)+config,bindings[index]['raw'],presets[index].edits)
            if stage==0x100:require(row['source1']==[(256,768)[index],0,0],'Automatic grain used wrong recipe')
            if stage==0x101:
                require(row['tone']==hex(own.SNAPSHOT+3360) and h.s.read(own.SNAPSHOT+3360,512)==bindings[index]['tone'],
                        'Automatic final tone came from a different recipe')
            stages.append(row)
        failed=h.run_failure()
        cleanup=h.cleanup()
        cycles.append(dict(preset=presets[index].name,wb_gains=list(wanted),
            snapshot_sha256=sha(captured),tone_sha256=sha(bindings[index]['tone']),
            explicit_take_apply_drop_calls=False,internal_prepare_kept_recipe=True,
            stages=stages,run_failure=failed,cleanup=cleanup))
        print(json.dumps(dict(automatic_cycle=index,passed=True)),flush=True)
    failures=[]
    for name in ('allocation_failure','unsupported_parameter_mode'):
        h.recreate();h.stage(bindings[0],presets[0]);h.publish()
        if name=='allocation_failure':h.heap.fail_snapshot=True
        else:h.s.write(life.JOB+5716,b'\x01')
        before=h.s.read(life.JOB+5704,2)
        status,entered=h.caller_prepare()
        require(status==(0x9EC3 if name=='allocation_failure' else 0x9EC2) and entered==0,
                'Rejected auto-bind entered original Prepare or returned wrong error')
        require(h.s.read(life.JOB+5704,2)==before and pub.users(h.s)==0 and own.SNAPSHOT not in h.heap.live,
                'Rejected auto-bind left WB changes or live ownership')
        failures.append(dict(case=name,status=hex(status),original_prepare_not_entered=True,cleanup=h.cleanup()))
        h.heap.fail_snapshot=False
    # No private source: intercepted and original call sites must produce
    # identical full jobs, not merely identical return codes.
    legacy=[]
    for patched in (True,False):
        h.recreate()
        if not patched:h.s.write(SITE,image[SITE-BASE:SITE-BASE+7])
        require(h.caller_prepare()==(0,1),'Legacy preparation failed')
        legacy.append(h.s.read(life.JOB,life.JOB_BYTES+32))
        h.cleanup()
    require(legacy[0]==legacy[1],'Automatic hook changed unmarked job data')
    return dict(cycles=cycles,failure_cases=failures,legacy_job_byte_identical=True,
                recreated_in_same_state_and_addresses=True)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    audit=callsite_audit(image);built=build(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    presets=(pt.WitnessPreset('auto-A',((0,'s',17),),(-2,3)),
             pt.WitnessPreset('auto-B',((0,'s',-17),),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    bindings[1]['tone']=struct.pack('<256H',*(v+min(v,1023-v)//16
                             for v in struct.unpack('<256H',bindings[1]['tone'])))
    h=Harness(image,helpers,runtime,built)
    results=exercise(h,bindings,presets)
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),callsite_audit=audit,
        auto_code_bytes=len(built[1]),auto_code_sha256=sha(built[1]),**results,
        camera_accessed=False,firmware_exported=False,pixels_executed=False,
        limits=['Only the converter Prepare call at 0x604f2db5 is patched. The seven full constructor/converter clients are statically identified, not fully executed.',
                'Actual native caller excerpts start after metadata has been supplied as a fixture. GUI selection, native recipe producer and metadata capture are not implemented.',
                'Internal Prepare calls keep the same owned recipe. This is job-lifetime binding, not a claim that all camera photos use this path.',
                'Original context cleanup executes completely and frees source before job. Its job field remains an original dangling value after free; a new constructor is required before reuse.',
                'Run executes only through a real allocation failure. Error logging after its caller boundary, successful ISP processing, cold texture generation and camera code placement are not qualified.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (
            Path(__file__),ASM,ROOT/'e120_lab/job_owned_grain.py',grain.ASM,
            ROOT/'e120_lab/job_owned_preset.py',own.ASM,ROOT/'e120_lab/preset_layout.py',
            ROOT/'e120_lab/job_lifecycle.py',ROOT/'e120_lab/preset_cache.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,automatic_cycles=len(report['cycles']),pixels_executed=False)))


if __name__=='__main__':main()
