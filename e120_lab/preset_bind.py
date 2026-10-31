"""E120 emulator-only machine-code binding of WB to a retained preset block.

SPDX-License-Identifier: MIT
Original acquire/caller branching is preserved. No installable image or camera
placement. The marked private descriptor and generated hook are lab contracts.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,SAVED,Region,differences
from e120_lab.runtime import E120State
from e120_lab import preset_publication as pub,preset_transport as pt,pipeline_probe as p
from e120_lab.initialization_probe import startup_data
from e120_lab.toolchain import REVISION,ARCHIVE_SHA

HOOK=0x1B800000
SITE,REJOIN=0x60498D9A,0x60498DA6
WB_START,WB_END=0x60486294,0x6048631D
CALLS=((0x604862D9,0x604BDE9D),(0x60486309,0x604BDE9D),(0x60486316,0x6047723E))
ASM=ROOT/'e120_lab/asm/preset_wb_bind.s'
AS=ROOT/'toolchains/mn103-preset-build/gas/as-new'
LD=ROOT/'toolchains/mn103-preset-build/ld/ld-new'
OBJCOPY=ROOT/'toolchains/mn103-disasm-build/binutils/objcopy'
NM=ROOT/'toolchains/mn103-disasm-build/binutils/nm-new'
CODE_SHA='6f77ff1b4822bc879ac7ada461ccbbb738df711e1779c45adc76083c314c0115'


def header(shifts):
    require(len(shifts)==2 and all(type(x) is int and -7<=x<=7 for x in shifts),
            'WB header requires two integers in -7..7')
    return struct.pack('<4sHHbbH',b'E1PR',1,12,*shifts,0)


def candidate(image):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    off=SITE-BASE
    require(image[off:off+7]==bytes.fromhex('dd07a4feff0004'),'Original acquire call differs')
    out=bytearray(image)
    struct.pack_into('<i',out,off+1,HOOK-SITE)
    require(out[:off+1]==image[:off+1] and out[off+5:]==image[off+5:],
            'Patch escaped one call displacement')
    # In particular preserve the short branch targeting 60498da5, which a
    # five-byte JMP over the following four-byte store would have corrupted.
    require(out[0x60498D98-BASE:off]==image[0x60498D98-BASE:off] and
            out[off+7:REJOIN-BASE]==image[off+7:REJOIN-BASE],'Null-source branch/tail changed')
    return bytes(out)


def assemble(image,directory):
    require(sha(image)==MAIN_SHA,'Build requires exact E120 main')
    proof=json.loads((ROOT/'toolchains/mn103-gnu-src/.penf-source.json').read_text())
    require(proof=={'revision':REVISION,'archive_sha256':ARCHIVE_SHA},'GNU source provenance differs')
    require(not directory.exists(),'Choose a new assembler output directory')
    for tool in (AS,LD,OBJCOPY,NM):require(tool.is_file(),f'Missing offline tool: {tool.name}')
    directory.mkdir(parents=True)
    (directory/'wb-caller.bin').write_bytes(image[WB_START-BASE:WB_END-BASE])
    commands=([str(AS),'-o','hook.o',str(ASM)],
        [str(LD),f'-Ttext={HOOK:#x}','--entry=hook_start','--defsym=native_acquire=0x604831a1','-o','hook.elf','hook.o'],
        [str(OBJCOPY),'-O','binary','--only-section=.text','hook.elf','hook-linked.bin'])
    for command in commands:subprocess.run(command,cwd=directory,check=True,capture_output=True,text=True)
    output=subprocess.check_output([str(NM),'-n','hook.elf'],cwd=directory,text=True)
    symbols={line.split()[2]:int(line.split()[0],16) for line in output.splitlines() if len(line.split())==3}
    code=bytearray((directory/'hook-linked.bin').read_bytes());start=symbols['wb_excerpt']-HOOK
    require(symbols['hook_start']==HOOK and symbols['hook_end']-HOOK==len(code)==450,'Hook extent changed')
    require(symbols['wb_excerpt_end']-symbols['wb_excerpt']==WB_END-WB_START and
            code[start:start+WB_END-WB_START]==image[WB_START-BASE:WB_END-BASE],
            'Copied native WB excerpt differs')
    relocated=[]
    for old,target in CALLS:
        at=start+old-WB_START
        require(code[at]==0xDD and old+struct.unpack_from('<i',code,at+1)[0]==target,'Original relative call differs')
        struct.pack_into('<i',code,at+1,target-(HOOK+at))
        relocated.append(dict(old_call=hex(old),new_call=hex(HOOK+at),target=hex(target)))
    require(code[0]==0xDD and HOOK+struct.unpack_from('<i',code,1)[0]==0x604831A1,
            'Hook does not begin with original acquisition')
    require(sha(code)==CODE_SHA,'Assembled/rebased hook differs from reviewed bytes')
    (directory/'hook.bin').write_bytes(code)
    return bytes(code),symbols,dict(code_bytes=len(code),code_sha256=sha(code),
        copied_native_extent=[hex(WB_START),hex(WB_END)],rebased_calls=relocated,
        symbols={name:hex(symbols[name]) for name in ('hook_start','first_wb_copied','wb_values_copied','wb_excerpt','hook_end')},
        tools_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in (AS,LD,OBJCOPY,NM)},
        gnu_source=proof,physical_placement_qualified=False)


class Harness(pub.Harness):
    def __init__(self,stock,helpers,runtime,code,symbols,*,patched=True,fill=0xA5):
        super().__init__(candidate(stock) if patched else stock,helpers,runtime,fill)
        self.stock=stock;self.symbols=symbols;self.patched=patched
        self.s.regions.append(Region('emulator_only_preset_hook',HOOK,code,'rx'))

    def stage_recipe(self,binding,preset):
        slot=self.stage(binding)
        self.s.write(slot+32,header(preset.wb))
        require(pub.word(self.s,pub.OWNER+pt.SOURCE_CURRENT)!=slot,'Marked active slot instead of staged slot')
        return slot

    def paused_publication(self):
        """Controlled interleave on a disjoint stack; not a simulated RTOS."""
        s=self.s;regs=dict(s.regs);caller=s.read(CALLER,7);before=s.read(pub.OWNER,pub.OWNER_SIZE)
        require(s.regs['pc']==self.symbols['first_wb_copied'],'Wrong interleave checkpoint')
        s.write(CALLER,b'\xdd'+struct.pack('<i',pub.PUBLISH-CALLER)+bytes((0xB0,20)))
        s.regs=dict(SAVED,pc=CALLER,sp=SP-0x4000,psw=0x800,
                    a0=pub.OWNER,a1=pub.OWNER+pub.STAGE,d0=1)
        r=s.run({pub.WAIT,CALLER+7},limit=50000)
        require(r['status']=='breakpoint' and s.regs['pc']==pub.WAIT and s.regs['d0']==1 and
                s.regs['mdr']==0x60483257 and s.regs['psw']&0x800,'Interleaved publisher did not wait')
        require(s.read(pub.OWNER,pub.OWNER_SIZE)==before,'Interleaved publication changed retained data')
        s.write(CALLER,caller);s.regs=regs
        self.events.append(dict(event='forced_interleave_after_first_wb_byte',
            native_publisher_waited=True,source_unchanged=True,disjoint_stack=True,rtos_delay_executed=False))

    def bind(self,index,*,fmt=0x200,alter=None,interleave=False):
        """No desired preset argument: actual WB comes only from machine code."""
        job_addr=pub.JOBS[index]
        original=pt.WitnessPreset('deliberately-different-input',wb=(6,-6))
        job=bytearray(pt.input_job(self.stock,original,0,fmt))
        struct.pack_into('<I',job,pt.JOB_SOURCE,pub.OWNER)
        if alter is not None:alter(job)
        before=bytes(job);count=pub.users(self.s)
        self.s.ram(f'bound_job{index}',job_addr,job,aliases=False)
        stops=(REJOIN,self.symbols['first_wb_copied']) if interleave else (REJOIN,)
        stop=self.invoke(pt.ACQUIRE_START,0,0,{'a0':job_addr,'a3':job_addr},stops=stops)
        if interleave:
            require(stop==self.symbols['first_wb_copied'],'Did not reach native WB split point')
            self.paused_publication()
            r=self.s.run({REJOIN},limit=50000)
            require(r['status']=='breakpoint' and self.s.regs['pc']==REJOIN,'Hook did not resume to original caller')
        require(self.s.regs['sp']==SP and self.s.regs['a0']==job_addr and self.s.regs['a3']==job_addr and
                self.s.regs['d2']==SAVED['d2'] and self.s.regs['d3']==SAVED['d3'],
                'Hook damaged live caller registers/stack')
        expected_count=count+int(struct.unpack_from('<I',before,pt.JOB_SOURCE)[0]!=0)
        require(pub.users(self.s)==expected_count,'Hook changed acquisition count')
        return before,self.s.read(job_addr,len(job)),dict(self.s.regs)

    def pack_bound(self,index):
        job_addr,request_addr=pub.JOBS[index],pub.REQUESTS[index]
        self.s.ram(f'request{index}',request_addr,bytes(p.REQUEST_SIZE),aliases=False)
        self.invoke(p.PACKER,0xF0,28,{'a0':job_addr,'a1':request_addr,'d0':0})
        self.invoke(0x6048EB0B,0,0,{'d3':job_addr,'a3':request_addr},stops=(0x6048EB1C,))
        self.invoke(0x60486E0B,0xA0,8,{'a0':job_addr})
        record=self.s.regs['a0'];require(record==job_addr+14044,'Unexpected operation record')
        self.invoke(0x60486E63,0,0,{'a0':record,'a3':request_addr,'d3':record},stops=(0x60486E7D,))
        return self.s.read(request_addr,p.REQUEST_SIZE)

    def release_retained(self,index):
        # A recognized invalid recipe may have cleared its override pointer;
        # the original wrapper still releases through job+5228 in that case.
        count=pub.users(self.s);require(count>0,'No acquired owner to release')
        job_addr=pub.JOBS[index];before=self.s.read(job_addr,0x3A40)
        self.invoke(pt.RELEASE_START,0,0,{'a3':job_addr,'a2':job_addr+pt.JOB_SOURCE,'d0':0},stops=(pt.RELEASE_STOP,))
        expected=bytearray(before);struct.pack_into('<I',expected,pt.JOB_DESCRIPTOR,0)
        require(self.s.read(job_addr,0x3A40)==expected and pub.users(self.s)==count-1,'Release footprint/count differs')


def expected_bound(before,slot,shifts=None):
    expected=bytearray(before);struct.pack_into('<I',expected,pt.JOB_DESCRIPTOR,slot)
    if shifts is not None:
        struct.pack_into('<2b',expected,5704,*shifts)
        for source,destination in ((4978,12190),(4986,12198)):
            base=struct.unpack_from('<4H',before,source)
            struct.pack_into('<4H',expected,destination,*pt.expected_wb(base,*shifts))
    return bytes(expected)


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    code,symbols,build=assemble(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    presets=(pt.WitnessPreset('bound-A',((0,'s',17),(1,'l',-17)),(-2,3)),
             pt.WitnessPreset('bound-B',((0,'s',-17),(1,'l',17)),(1,-1)))
    bindings=[pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    # Deliberately different private tone as well as HSL/WB in each block.
    for i,b in enumerate(bindings):
        tone=tuple(v+min(v,1023-v)*(i+1)//32 for v in struct.unpack('<256H',b['tone']))
        pt.WitnessPreset('tone',tone=tone).validate()
        b['tone']=struct.pack('<256H',*tone)
    scenarios=[]
    for fmt in (0x100,0x200):
        h=Harness(image,helpers,runtime,code,symbols)
        slot_a=h.stage_recipe(bindings[0],presets[0]);h.publish()
        slot_b=h.stage_recipe(bindings[1],presets[1])
        before,actual,regs=h.bind(0,fmt=fmt,interleave=True)
        require(actual==expected_bound(before,slot_a,presets[0].wb),'A hook write escaped WB/binding fields')
        q_a=h.pack_bound(0);a=h.configure(0,bindings[0],presets[0])
        require(q_a[988:1004]==actual[12190:12206] and pub.word(h.s,pub.OWNER+pt.SOURCE_CURRENT)==slot_a,
                'Request WB or source changed during pending switch')
        h.publish(expect_wait=True)
        require(h.configure(0,bindings[0],presets[0])==a,'Pending B changed retained A configuration')
        h.release_retained(0);h.publish()
        before_b,actual_b,_=h.bind(1,fmt=fmt)
        require(actual_b==expected_bound(before_b,slot_b,presets[1].wb),'B hook write escaped WB/binding fields')
        q_b=h.pack_bound(1);b=h.configure(1,bindings[1],presets[1])
        require(q_a[988:1004]!=q_b[988:1004] and a!=b,'Different complete presets did not produce different configuration')
        for index,slot,binding in ((0,slot_a,bindings[0]),(1,slot_b,bindings[1])):
            require(h.s.read(slot+3360,512)==binding['tone'],'Bound tone bytes changed')
        h.release_retained(1)
        scenarios.append(dict(format=hex(fmt),original_input_wb=[6,-6],preset_A_wb=list(presets[0].wb),
            preset_B_wb=list(presets[1].wb),both_vectors_match_original_arithmetic=True,
            caller_registers_restored=True,events=h.events,all_references_released=pub.users(h.s)==0))
        print(json.dumps(dict(joined_preset_scenario_passed=True,format=hex(fmt))),flush=True)
    # Edges and boundaries in the same published block, always with no outstanding
    # reference during test perturbation; no live active-preset editor is claimed.
    h=Harness(image,helpers,runtime,code,symbols)
    slot=h.stage_recipe(bindings[0],presets[0]);h.publish();valid=[]
    for shifts in ((-7,7),(7,-7),(0,0),(-1,-1),(1,1)):
        h.s.write(slot+32,header(shifts))
        before,actual,_=h.bind(0)
        require(actual==expected_bound(before,slot,shifts),'WB edge witness mismatch')
        h.release_retained(0);valid.append(dict(shifts=list(shifts),both_vectors_exact=True))
    # Negative inputs must select ordinary processing without partial private WB.
    invalid=[]
    mutations=(('version',lambda s:s.__setitem__(4,2),None),
        ('header_length',lambda s:s.__setitem__(6,11),None),
        ('reserved',lambda s:s.__setitem__(10,1),None),
        ('rb_outside',lambda s:s.__setitem__(8,8),None),
        ('gm_outside',lambda s:s.__setitem__(9,248),None),
        ('art_group',None,lambda j:j.__setitem__(12,1)),
        ('wrong_mode',None,lambda j:struct.pack_into('<H',j,14,2)),
        ('other_format',None,lambda j:struct.pack_into('<H',j,44,0x304)),
        ('art_modifier',None,lambda j:j.__setitem__(5718,1)),
        ('zero_gain',None,lambda j:struct.pack_into('<H',j,4978,0)),
        ('small_gain',None,lambda j:struct.pack_into('<H',j,4982,15)),
        ('large_gain',None,lambda j:struct.pack_into('<H',j,4986,4096)))
    for name,alter_header,alter_job in mutations:
        hh=bytearray(header(presets[0].wb))
        if alter_header:alter_header(hh)
        h.s.write(slot+32,hh)
        before,actual,_=h.bind(0,alter=alter_job)
        require(actual==expected_bound(before,0),'Invalid private input partially applied')
        h.release_retained(0)
        invalid.append(dict(case=name,private_override_cleared=True,original_wb_unchanged=True,reference_released=True))
    # The original unmarked and null-source behavior must survive the new call
    # target. Compare native original and patched executions, including GPRs.
    controls=[]
    for name in ('unmarked_native_slot','null_source','external_legacy_descriptor'):
        results=[]
        for patched in (False,True):
            c=Harness(image,helpers,runtime,code,symbols,patched=patched)
            slot=c.stage(bindings[0]);c.publish()
            alter=None
            if name=='null_source':alter=lambda j:struct.pack_into('<I',j,pt.JOB_SOURCE,0)
            if name=='external_legacy_descriptor':
                # Intentionally only 29 bytes: a wrong +32 probe must fault.
                external=0x1C300000
                c.s.regions.append(Region('short_legacy_descriptor',external,bytes(29)))
                c.s.write(pub.OWNER+pt.SOURCE_CURRENT,struct.pack('<I',external))
            before,actual,regs=c.bind(0,alter=alter)
            results.append((actual,c.s.read(pub.OWNER,pub.OWNER_SIZE),regs))
        require(results[0][:2]==results[1][:2],'Unmarked/null/legacy behavior changed')
        regdiff={k:[v,results[1][2].get(k)] for k,v in results[0][2].items() if v!=results[1][2].get(k)}
        require(not regdiff,f'Bypass changed return registers: {regdiff}')
        controls.append(dict(case=name,whole_job_owner_and_registers_equal=True))
    # Header validation must not enable an in-place update while referenced.
    paths=(Path(__file__),ASM,ROOT/'e120_lab/toolchain.py',ROOT/'e120_lab/preset_publication.py',
        ROOT/'e120_lab/preset_transport.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
        ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/wb_shift.py',ROOT/'e120_lab/initialization_probe.py',
        ROOT/'e120_lab/qualification.py',ROOT/'e120_lab/profile_audit.py',ROOT/'e120_lab/grain_source.py',
        ROOT/'tools/penf_boot_emulator.py',ENGINE)
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),build=build,
        patch_site=hex(SITE),changed_main_offsets=differences(image,candidate(image)),
        joined_scenarios=scenarios,wb_edge_cases=valid,rejected_private_inputs=invalid,unchanged_controls=controls,
        camera_accessed=False,firmware_exported=False,camera_pixels_executed=False,
        limits=['450-byte executable exists only in a mapped emulator region; camera placement and full loader integration unqualified.',
            'Only one original processing wrapper is patched. Other acquisition callsites, preview, RAW and capture coverage remain open.',
            'Header layout is an owned private prototype format, not discovered free stock metadata or permanent preset storage.',
            'AWB/preset base gains are synthetic. Only relative WB shifts are bound; Kelvin selection and physical calibration are not implemented.',
            'Recognized invalid inputs clear the private override and retain the input WB; no user-facing error UI yet.',
            'Interleave executes native publication on a separate test stack and stops before delay. No real RTOS or cross-CPU proof.',
            'The native source acquisition must retain the block until the existing release; in-place edits of active slots remain forbidden.',
            'No grain joined to this private payload yet, no menu entry, nonvolatile save, full sensor/ISP JPEG or recovery test.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in paths})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--build-dir',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir.resolve());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,hook_bytes=450,joined_scenarios=2,rejected_inputs=12,bypass_controls=3)))


if __name__=='__main__':main()
