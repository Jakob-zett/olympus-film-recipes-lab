"""Audit actual outer E120 route selection and correct a too-late grain hook.

SPDX-License-Identifier: MIT
No full capture claim: native dispatcher continues only to a real allocation
request. Preset acquisition before classification remains an explicit fixture.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,ENGINE,CALLER,SP,Region,differences
from e120_lab import preset_grain_bind as grain,preset_bind as wb,preset_transport as pt,preset_publication as pub,pipeline_probe as p
from e120_lab.initialization_probe import startup_data

OUTER=0x6048699F
HOOK=0x1BA00000
ASM=ROOT/'e120_lab/asm/preset_outer_route.s'
WATCH={0x60498DC3,0x6049A6AA,0x6048815F,0x604892EE,0x604831A1,wb.SITE}
WB_CAPTURE,WB_CAPTURE_STOP=0x6049A214,0x6049A21F
CODE_SHA='17678d0fcfb391327f91338ea6e156720ddba45e21c79d3b4a0457b2a66aac31'


def assemble(image,directory):
    require(not directory.exists(),'Choose a new build path');directory.mkdir(parents=True)
    wbcode,wbs,code,gs,prior=grain.assemble(image,directory/'previous')
    target=directory/'outer';target.mkdir()
    for command in ([str(wb.AS),'-o','outer.o',str(ASM)],
        [str(wb.LD),f'-Ttext={HOOK:#x}','--entry=outer_route',
         f'--defsym=retained_preset={gs["lookup_job"]:#x}','--defsym=outer_resume=0x604869a5',
         '-o','outer.elf','outer.o'],
        [str(wb.OBJCOPY),'-O','binary','--only-section=.text','outer.elf','outer.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    outer=(target/'outer.bin').read_bytes()
    require(sha(outer)==CODE_SHA,'Unreviewed earlier-route code')
    return wbcode,wbs,code,gs,outer,dict(previous=prior,outer_bytes=len(outer),outer_sha256=sha(outer))


def candidate(image,gs):
    require(sha(image)==MAIN_SHA,'Requires exact original E120 1.4')
    require(image[OUTER-BASE:OUTER-BASE+6]==bytes.fromhex('929b53f84716'),'Outer prefix differs')
    out=bytearray(grain.candidate(image,gs))
    # The actual ordinary list uses 6049a1d1, not the special 60498d8a path.
    require(image[WB_CAPTURE-BASE:WB_CAPTURE-BASE+7]==bytes.fromhex('dd8d8ffeff0004'),
            'Ordinary acquisition call differs')
    out[wb.SITE-BASE:wb.SITE-BASE+7]=image[wb.SITE-BASE:wb.SITE-BASE+7]
    struct.pack_into('<i',out,WB_CAPTURE-BASE+1,wb.HOOK-WB_CAPTURE)
    # Retire the old inner-list interception. Keeping it would hide the actual
    # classification mistake and add a redundant second lookup.
    out[0x604892EE-BASE:0x604892F6-BASE]=image[0x604892EE-BASE:0x604892F6-BASE]
    out[OUTER-BASE:OUTER-BASE+6]=b'\xdc'+struct.pack('<i',HOOK-OUTER)+b'\xcb'
    return bytes(out)


def trace_outer(h):
    job=pub.JOBS[0];s=h.s;events=[]
    pc=h.invoke(OUTER,0xB0,16,{'a0':job},stops=WATCH)
    for _ in range(16):
        events.append(dict(pc=hex(pc),held=hex(pub.word(s,job+pt.JOB_DESCRIPTOR)),references=pub.users(s)))
        if pc==CALLER+7:break
        step=s.run(set(),limit=1)
        require(step['status']=='instruction_limit','Could not advance native trace checkpoint')
        r=s.run(WATCH|{CALLER+7},limit=50000)
        require(r['status']=='breakpoint',f'Native outer caller stopped: {r.get("fault")}')
        pc=s.regs['pc']
    else:raise ValueError('Outer trace bound exceeded')
    h.returned(r if len(events)>1 else {'status':'breakpoint'})
    count=struct.unpack('<H',s.read(job+12182,2))[0]
    require(0<count<=16,'Unreviewed final list count')
    entries=[list(struct.unpack('<3I',s.read(job+11852+12*i,12))) for i in range(count)]
    return dict(events=events,count=count,entries=[[hex(v) for v in row] for row in entries],
                key=hex(pub.word(s,job+12176)),held=hex(pub.word(s,job+pt.JOB_DESCRIPTOR)),references=pub.users(s))


def prepare_job(h,preset,bound,key=3,tail=True,format_bits=0):
    if bound:h.bind(0,alter=grain.matrix_fixture)
    else:
        job=bytearray(pt.input_job(h.stock,pt.WitnessPreset('original',wb=(6,-6)),0,0x200))
        struct.pack_into('<I',job,pt.JOB_SOURCE,pub.OWNER);grain.matrix_fixture(job)
        h.s.ram('unbound_job',pub.JOBS[0],job,aliases=False)
    # Header/format are explicitly supplied constructor-input scenarios.
    h.s.write(pub.JOBS[0]+12,bytes((key>>24,(key>>16)&255,key&255,(key>>8)&255)))
    h.s.write(pub.JOBS[0]+20,struct.pack('<H',format_bits))
    h.s.write(pub.JOBS[0]+23,bytes((0 if tail else 1,)))
    h.invoke(0x60485E1D,0,0,{'a2':pub.JOBS[0]+4,'a3':pub.JOBS[0]},stops=(0x60485E39,))


def dispatch_to_boundary(h):
    s=h.s;job=pub.JOBS[0]
    # Native dispatcher preconditions: the complete prepare function is not
    # represented as executed. Start index/error/token fields are explicit.
    for offset in (12180,12184,12186):s.write(job+offset,bytes(2))
    stops={0x60488920,0x6048C10A,0x604826C0,0x60486C9B}
    pc=h.invoke(0x604863FE,0xF0,32,{'d0':job,'d1':65535},stops=stops)
    events=[]
    for _ in range(8):
        events.append(dict(pc=hex(pc),stage_index=struct.unpack('<H',s.read(job+12180,2))[0],
                           held=hex(pub.word(s,job+pt.JOB_DESCRIPTOR)),references=pub.users(s)))
        if pc in (0x604826C0,0x60486C9B,CALLER+7):break
        step=s.run(set(),limit=1);require(step['status']=='instruction_limit','Could not advance dispatcher checkpoint')
        r=s.run(stops|{CALLER+7},limit=50000)
        require(r['status']=='breakpoint',f'Native dispatcher stopped: {r.get("fault")}')
        pc=s.regs['pc']
    require(pc==0x604826C0,'Did not reach original intermediate-image allocation request')
    descriptor=s.regs['a1']
    shape=struct.unpack('<6H',s.read(descriptor+8,12))
    require(s.regs['a0']==job and shape[0]==0x302,'Wrong native allocation owner/format')
    require(s.regs['d0']==shape[1]*shape[3]*2 and s.regs['d1']==0x1010,'Allocation extent/tag differs')
    return dict(events=events,stopped_before_allocator=True,requested_bytes=s.regs['d0'],
        format=hex(shape[0]),dimensions_and_stride=list(shape[1:]),tag=hex(s.regs['d1']),
        acquisition_during_dispatch=False,pixel_job_completed=False)


def ordinary_binding(h,preset,expected_wb,output_selector=1):
    """Actual unbound ordinary classifier -> dispatcher -> second-stage acquire."""
    require(output_selector in (0,1),'Only audited output-selector scenarios')
    h.invoke(0x604810E3,0,0,{'d0':output_selector,'d1':0})
    dimension_pointer=h.s.regs['a0']
    require(bool(dimension_pointer)==bool(output_selector),'Native dimension-selector boundary differs')
    dimensions=list(struct.unpack('<3H',h.s.read(dimension_pointer,6))) if dimension_pointer else None
    prepare_job(h,preset,False,tail=output_selector!=1)
    selection=trace_outer(h)
    require(selection['key']=='0x3','Unbound ordinary input was rerouted without ownership')
    s=h.s;job=pub.JOBS[0]
    for offset in (12180,12184,12186):s.write(job+offset,bytes(2))
    stops={0x6049A171,0x6049A1D1,0x604831A1,wb.SITE,WB_CAPTURE_STOP}
    pc=h.invoke(0x604863FE,0xF0,32,{'d0':job,'d1':65535},stops=stops)
    trace=[]
    for _ in range(12):
        trace.append(dict(pc=hex(pc),held=hex(pub.word(s,job+pt.JOB_DESCRIPTOR)),references=pub.users(s)))
        if pc==WB_CAPTURE_STOP:break
        require(pc!=CALLER+7,'Ordinary dispatcher returned before acquisition')
        step=s.run(set(),limit=1);require(step['status']=='instruction_limit','Ordinary trace did not advance')
        r=s.run(stops|{CALLER+7},limit=50000)
        require(r['status']=='breakpoint',f'Ordinary acquisition trace failed: {r.get("fault")}')
        pc=s.regs['pc']
    require(pc==WB_CAPTURE_STOP and pub.users(s)==1,'Ordinary stage did not retain exactly one reference')
    require(all(e['pc']!=hex(wb.SITE) for e in trace),'Old special-path hook was reached unexpectedly')
    shifts=struct.unpack('<2b',s.read(job+5704,2));gains=struct.unpack('<4H',s.read(job+12190,8))
    require(shifts==expected_wb and gains==pt.expected_wb(pt.BASE_GAINS,*expected_wb),
            'Ordinary native entry did not produce expected WB')
    result=dict(trace=trace,shifts=list(shifts),main_gains=list(gains),native_binding=True,
                job_byte_23=output_selector,native_dimensions=dimensions,
                invalid_zero_dimension_selector=output_selector==0,
                old_special_hook_not_reached=True,request_list=selection['entries'])
    # Continue the same caller/stack. Missing pixel buffers may cause a real
    # native error, or reach a real service boundary; do not fabricate success.
    token=0x60482C79
    r=s.run({CALLER+7,0x60486C9B,0x604826C0,token},limit=100000)
    injected=None
    if r['status']=='breakpoint' and s.regs['pc']==token:
        injected=dict(service=hex(token),caller_return=hex(s.regs['mdr']),result=0,
                      meaning='Explicit token-reservation failure, not successful processing')
        s.skip_service('Injected operation-token reservation failure',0)
        r=s.run({CALLER+7,0x60486C9B,0x604826C0},limit=100000)
    result['continuation']=dict(status=r['status'],pc=hex(s.regs['pc']),
        fault=r.get('fault'),reference_count=pub.users(s),held=hex(pub.word(s,job+pt.JOB_DESCRIPTOR)),
        failure_injection=injected)
    if r['status']=='breakpoint' and s.regs['pc']==CALLER+7:
        h.returned(r)
        require(s.regs['d0']!=0,'No successful image processing should be inferred from absent buffers')
        require(pub.users(s)==0 and pub.word(s,job+pt.JOB_DESCRIPTOR)==0,'Native error path leaked preset ownership')
        result['continuation'].update(native_error_code=hex(s.regs['d0']),native_release_and_clear=True)
    return result


def run(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    wbcode,wbs,code,gs,outer,build=assemble(image,directory)
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    preset=pt.WitnessPreset('order-witness',((0,'s',17),(1,'l',-17)),(-2,3))
    binding=pt.prepare(image,helpers,runtime,preset,0,0x200,0)
    def harness(version,amount):
        h=grain.Harness(image,helpers,runtime,wbcode,wbs,code,gs)
        h.s.regions.append(Region('outer_route_extension',HOOK,outer,'rx'))
        if version=='corrected':h.s.write(BASE,candidate(image,gs))
        elif version=='stock':h.s.write(BASE,image)
        slot=h.stage_grain(binding,preset,amount);h.publish()
        return h,slot
    findings=[]
    for bound in (False,True):
        h,_=harness('previous',512);prepare_job(h,preset,bound)
        result=trace_outer(h)
        require([e['pc'] for e in result['events']]==['0x60498dc3','0x6049a6aa',hex(CALLER+7)] and
                result['key']=='0x3','Expected previous candidate to miss ordinary-mode branch')
        require(result['entries']==[['0x6049a171','0x0','0x0'],['0x6049a1d1','0x0','0x0'],
                                    ['0x60487fde','0x0','0x0']],'Ordinary outer list differs')
        findings.append(dict(preset_prebound=bound,**result))
    # Stock constructor explicitly clears the later per-stage descriptor field.
    h,_=harness('stock',512);prepare_job(h,preset,False)
    job=pub.JOBS[0];h.s.write(job+pt.JOB_DESCRIPTOR,struct.pack('<I',0x12345678))
    h.invoke(0x60485D95,0,0,{'a3':job,'d0':0},stops=(0x60485DA1,))
    require(pub.word(h.s,job+pt.JOB_DESCRIPTOR)==0 and pub.users(h.s)==0,'Constructor clear differs')
    constructor=dict(excerpt=['0x60485d95','0x60485da1'],bound_field_cleared=True,reference_not_acquired=True)
    fixed=[];boundaries=[];controls=[]
    for tail in (False,True):
        h,slot=harness('corrected',512);prepare_job(h,preset,True,tail=tail)
        before=h.s.read(pub.OWNER,pub.OWNER_SIZE);result=trace_outer(h)
        require([e['pc'] for e in result['events']]==['0x6048815f','0x604892ee',hex(CALLER+7)],'Earlier correction selected wrong branch')
        wanted=[['0x60488920','0x0','0x0'],['0x6048c10a','0x6048c091','0x0'],['0x6048c483','0x0','0x0']]
        if tail:wanted.append(['0x60487fde','0x0','0x0'])
        require(result['entries']==wanted and result['key']=='0x1010068','Corrected complete list differs')
        require(h.s.read(pub.OWNER,pub.OWNER_SIZE)==before,'Router changed preset ownership/data')
        fixed.append(dict(append_tail=tail,**result))
        boundaries.append(dispatch_to_boundary(h))
    print(json.dumps(dict(previous_candidate_misses_outer_branch=True,corrected_outer_cases=len(fixed))),flush=True)
    ordinary=[]
    for output_selector in (0,1):
        for version,wanted in (('previous',(6,-6)),('corrected',preset.wb)):
            h,_=harness(version,512)
            ordinary.append(dict(candidate=version,**ordinary_binding(h,preset,wanted,output_selector)))
    print(json.dumps(dict(ordinary_wb_path_verified=True)),flush=True)
    # Never compensate for missing ownership by borrowing Current implicitly.
    for bound,amount,key,fmt in ((False,512,3,0),(True,0,3,0),(False,512,2,0),
                                  (False,512,5,0),(False,512,0x01010068,0),(False,512,0x01020068,0),
                                  (True,512,3,0x10),(True,512,3,0x1000)):
        paired=[]
        for version in ('stock','corrected'):
            h,_=harness(version,amount);prepare_job(h,preset,bound,key=key,format_bits=fmt)
            result=trace_outer(h);paired.append(h.s.read(pub.JOBS[0],0x3A40))
        # The stock harness uses the original acquisition at its tested interior
        # entry, so the same original WB fixture is copied into both jobs here.
        # Compare selection output only; WB was independently qualified earlier.
        ranges=((11852,12190),(12,24),(13332,13336))
        require(all(paired[0][a:b]==paired[1][a:b] for a,b in ranges),'Outer guard altered stock selection')
        controls.append(dict(prebound=bound,raw_gain=amount,key=hex(key),format_bits=hex(fmt),selection_unchanged=True))
    # Locate the exact original ownership wrappers and dispatch call contracts.
    audit={
        'constructor_clear':0x60485D9D,'constructor_classifier_call':0x60486043,
        'ordinary_selector_call':0x60486A4B,'art_selector_call':0x60486A3A,
        'normal_stage_acquire':0x6049A214,'normal_stage_release':0x6049A24C,
        'old_wb_acquire_hook':wb.SITE,'iteration_call':0x60486478}
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),build=build,
        previous_candidate_failure_witnesses=findings,constructor=constructor,
        corrected_outer_cases=fixed,native_dispatch_boundaries=boundaries,guard_controls=controls,
        ordinary_native_binding=ordinary,wb_hook_relocated_from=hex(wb.SITE),wb_hook_relocated_to=hex(WB_CAPTURE),
        original_addresses={k:hex(v) for k,v in audit.items()},
        camera_accessed=False,firmware_exported=False,full_capture_qualified=False,
        blocking_integration_findings=[
            'The previous inner hook is bypassed by ordinary group-0 mode 3, even with a retained preset.',
            'The native constructor clears job+13332 before classification; the previous patched acquisition is a later special subpath, not a proved whole-job capture boundary.',
            'The earlier correction routes correctly only if a preset was already retained. It deliberately does nothing for an unbound job.',
            'The corrected WB hook runs in the real ordinary list, but this per-stage acquisition still occurs after the grain-versus-normal classification.',
            'A real acquisition/snapshot before classification, matching whole-job release on success/error/cancellation, and interplay with later per-stage acquire/clear wrappers remain unresolved.'],
        limits=['Explicit input job/owner and source dimensions, not a camera boot or actual sensor-frame capture.',
            'The trace executes complete outer classification and native list iteration; preparation fields before iteration are explicit test preconditions.',
            'Execution stops before the real intermediate allocation function; no allocation success, texture production, ISP completion or JPEG is fabricated.',
            'The ordinary-path continuation injects only a failed operation-token reservation (0) at its native boundary; resulting error cleanup is distinguished from real RTOS execution.',
            'The constructor clear excerpt is a separate native witness, not execution of the complete constructor.',
            'Current mask excludes nonzero format bits. Their real camera meanings and broader support remain unqualified.',
            'Router code lives only in emulator memory; no qualified placement, menu/storage, physical test or recovery.'],
        source_sha256={str(x.relative_to(ROOT)):sha(x.read_bytes()) for x in
            (Path(__file__),ASM,ROOT/'e120_lab/preset_grain_bind.py',ROOT/'e120_lab/asm/preset_grain_bind.s',
             ROOT/'e120_lab/preset_bind.py',ROOT/'e120_lab/preset_publication.py',ROOT/'e120_lab/preset_transport.py',
             ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',
             ROOT/'e120_lab/initialization_probe.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--build-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes(),args.build_dir.resolve());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,outer_cases=2,allocation_boundaries=2,complete_capture=False)))


if __name__=='__main__':main()
