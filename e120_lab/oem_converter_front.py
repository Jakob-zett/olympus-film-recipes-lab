"""Bound the complete native header and metadata converter on declared calibration inputs. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from e120_lab import oem_linked as link,oem_linked_boot as boot,oem_mode_recipe_probe as fixture
from e120_lab import job_lifecycle as life,native_marker_consumers as consumers,oem_mode_recipe as oem
from e120_lab import preset_cache as cache
from e120_lab import capture_handles,pipeline_probe
from e120_lab.initialization_probe import startup_data,DATA_RAM
from e120_lab.grain_cache import CACHE,native_key
from e120_lab.current_settings import invoke
from e120_lab.runtime import E120State
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED,ENGINE,STACK,Region
import penf_emulator

HEADER=0x604F26A1
CONVERTER=0x604F2866
ASSERT=0x600241D7


def drive(h,entry,mask,frame,registers,stops=()):
    s=h.s
    s.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
    s.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**registers)
    start=s.steps
    trace_models=[]
    for _ in range(30):
        result=s.run({CALLER+7,cache.TASK,ASSERT,life.MALLOC,life.FREE,*stops},limit=200000)
        pc=s.regs['pc']
        if result['status']!='breakpoint' or pc!=cache.TASK:
            break
        require(s.regs['mdr']==0x604F0526 and STACK<=s.regs['a0']<STACK+0x10000,
                'Unexpected task-ID query')
        s.write(s.regs['a0'],struct.pack('<H',7))
        s.skip_service('Explicit task ID7 for original diagnostic query; scheduler unmodeled',0)
        trace_models.append(dict(entry=hex(cache.TASK),return_pc='0x604f0526',task=7))
    else:
        raise ValueError('Diagnostic observation bound exhausted')
    return dict(entry=hex(entry),status=result['status'],pc=hex(s.regs['pc']),fault=result.get('fault'),
                steps=s.steps-start,returned=s.regs['pc']==CALLER+7,return_d0=s.regs['d0'],task_models=trace_models,
                boundary_registers={name:hex(s.regs[name]) for name in ('d0','d1','a0','a1','sp','mdr')})


def run(stock,output,context_type,extra_resource,full_fixture):
    _,blocks=select_e120(stock);image=blocks[0].payload
    built=link.build(image,output/'link',cache_force=True);modified=link.candidate(image,built)
    helpers,_=pipeline_probe.load_helpers(image)
    runtime,_=startup_data(image)
    s=E120State(modified,HEADER,0xF0,24,regions=[
        Region('helpers',pipeline_probe.HELPER_ADDRESS,helpers,'rx'),
        Region('runtime',DATA_RAM,runtime),Region('cpu0',0x8050,bytes(4))])
    h=SimpleNamespace(s=s,heap=life.Heap(life.JOB_BYTES+32,0xA5))
    prior_path=ROOT/'e120_lab/evidence/capture-handles.json'
    prior=json.loads(prior_path.read_text())
    require(prior['main_sha256']==sha(image),'Owner snapshot belongs to another main')
    owner=prior['allocated'][0]
    meta=owner['pointer'];context=fixture.cap.OUTER
    slots=bytearray(capture_handles.COUNT*capture_handles.STRIDE)
    start=owner['handle']*capture_handles.STRIDE
    struct.pack_into('<H',slots,start,owner['flags'])
    struct.pack_into('<I',slots,start+12,meta)
    struct.pack_into('<H',slots,start+16,owner['resource'])
    s.ram('declared_live_owner_rows',capture_handles.SLOTS,slots)
    s.ram('declared_metadata_input',meta,bytes([0xA5])*capture_handles.BLOCK_BYTES)
    s.ram('declared_context_input',context,bytes(288),aliases=False)
    s.ram('original_header_output',life.HEADER,bytes(32),aliases=False)
    s.ram('original_constructor_status',life.ERROR,bytes(2),aliases=False)
    s.ram('software_locks',0x8FF001B0,bytes([0xA5])*4,aliases=False)
    s.ram('uncontended_gate',0x8FE00006,bytes(1),aliases=False)
    invoke(s,0x604BC28A,0x80,4)
    s.regions.extend((
        Region('borrowed_texture_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
        Region('opaque_texture',CACHE+8,bytes([0xA5])*88,'w',True),
        Region('borrowed_texture_users',CACHE+96,struct.pack('<HBB',1,2,0xA5),'rw',True)))
    s.write(meta+18475,bytes((2,)))
    if full_fixture:
        h=fixture.Harness(image,output/'full_fixture')
        s=h.s
        detached={'oem_mode_bridge','fixed_consumers','job_alloc','fixed_recipe_0','fixed_recipe_1'}
        s.regions=[region for region in s.regions if region.name not in detached]
        s.write(BASE,modified)
        h.gs=h.oem_symbols=built['symbols']
        fixture.select(s,h.rec,1)
        owner=h.allocate()
        h.capture_original(owner,2)
        meta=owner['pointer']
    s.write(meta+19152,bytes(1))
    for offset in (*range(19161,19170),18476,18477):
        s.write(meta+offset,bytes(1))
    if extra_resource:
        s.write(meta+19163,bytes((1,)))
    s.write(context+68,struct.pack('<H',context_type))
    s.write(context+200,bytes((0 if context_type==0x1003 else 1,)))
    s.write(context+184,struct.pack('<2I',owner['handle'],meta))
    s.write(context+274,struct.pack('<H',256))
    s.write(meta+18452,struct.pack('<H',3))
    s.write(meta+18294,struct.pack('<4H',512,256,256,384))
    s.write(meta+18312,struct.pack('<9h',256,0,0,0,256,0,0,0,256))
    s.write(meta+4478,struct.pack('<4H',64,64,64,64))
    s.write(meta+4502,struct.pack('<4H',128,128,128,128))
    s.write(meta+3532,struct.pack('<2H',6,0xFFFA))
    s.write(meta+18522,bytes(2))
    s.write(meta+19185,bytes(1))
    accessor=drive(h,0x604860DD,0,0,{'d0':life.JOB})
    require(accessor['returned'] and s.regs['a0']==life.JOB+36,'Native parameter base differs')
    accessor['returned_pointer']=hex(s.regs['a0'])
    # These are declared scalar calibration witnesses. Unwritten allocation
    # bytes retain poison; no success result is supplied for other services.
    prepared=drive(h,HEADER,0xF0,24,{'a0':context,'a1':life.HEADER})
    require(prepared['returned'],'Header entry reached an unqualified boundary')
    header=s.read(life.HEADER,32)
    resource_key=native_key(image,int.from_bytes(header[16:18],'little'),
                            field2=header[21],field3=header[20],field5=header[30])
    s.write(CACHE,resource_key+bytes(2))
    require(header[8:12]==bytes.fromhex('01016800') and header[19]==1 and
            int.from_bytes(header[:4],'little')==0x604F3E0F,
            'Original header fields differ from inspected operands')
    h.heap=life.Heap(life.JOB_BYTES+32,0xA5)
    construction=life.invoke(s,h.heap,life.CREATE,0xF0,40,{'a0':life.HEADER,'a1':life.ERROR,'d0':0})
    if construction['status']!='breakpoint' or s.regs['pc']!=CALLER+7:
        report=dict(probe_completed=True,full_constructor_returned=False,full_converter_returned=False,
            reached_prepare=False,stock_sha256=sha(stock),main_sha256=sha(image),
            candidate_main_sha256=sha(modified),context_type=hex(context_type),
            extra_resource_flag=extra_resource,full_fixture=full_fixture,parameter_accessor=accessor,header_entry=prepared,
            header_bytes=header.hex(),constructor_boundary=dict(status=construction['status'],
                pc=hex(s.regs['pc']),fault=construction.get('fault'),tail_trace=construction.get('trace')),
            camera_accessed=False,firmware_exported=False,
            limits=['Header is generated by the complete original header-preparation entry.',
                    'Constructor stops at its first unqualified resource. No synthetic resource or return is supplied.',
                    'The complete converter entry is still pending for this input.'],
            source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                (Path(__file__),prior_path,ROOT/'e120_lab/oem_linked.py',ROOT/'e120_lab/oem_mode_recipe_probe.py',
                 *link.SOURCES[:-1],link.CACHE_ASM,penf_emulator.ENGINE)})
        (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        return report
    require(s.regs['d0']==life.JOB,'Original constructor failed')
    s.write(context+192,struct.pack('<I',life.JOB))
    worker_count=int.from_bytes(s.read(life.JOB+12182,2),'little')
    worker_bytes=s.read(life.JOB+11852,worker_count*12)
    converted=drive(h,CONVERTER,0xF0,76,{'a0':context},stops=(0x604F2DB5,0x604F7B09))
    fields={name:s.read(life.JOB+offset,size).hex() for name,offset,size in
            (('main_wb',4978,8),('thumbnail_wb',4986,8),('matrix',5010,18),('source_wb_shift',5704,2))}
    require(int.from_bytes(s.read(life.JOB+12176,4),'little')==fixture.route.KEY and
            s.read(life.JOB+11852,len(worker_bytes))==worker_bytes,
            'Front converter changed early constructor key or worker list')
    report=dict(probe_completed=True,stock_sha256=sha(stock),main_sha256=sha(image),
                candidate_main_sha256=sha(modified),context_type=hex(context_type),
                extra_resource_flag=extra_resource,full_fixture=full_fixture,parameter_accessor=accessor,
                header_entry=prepared,header_bytes=header.hex(),
                converter_entry=converted,job_fields_at_boundary=fields,key_and_worker_list_preserved=True,
                reached_prepare=converted['pc']=='0x604f2db5',full_converter_returned=converted['returned'],
                camera_accessed=False,firmware_exported=False,
                limits=[f'Context type {context_type:#x}, size-selector byte1, scene3, fixed-point scale256 and declared calibration vectors are lab inputs.',
                        'Optional metadata feature flags are declared off, except flag19163 when extra_resource_flag is true; feature-on resource paths remain unqualified.',
                        'Ready texture identity is a borrowed fixture; the opaque texture contents and cold texture creation are unqualified.',
                        'The remaining allocated metadata bytes retain original constructor writes or poison.',
                        'Task7 is modeled for the diagnostic-query function only. Heap services, assertions and other unknown reads stop this probe.'],
                source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                    (Path(__file__),prior_path,ROOT/'e120_lab/oem_linked.py',ROOT/'e120_lab/oem_mode_recipe_probe.py',
                     *link.SOURCES[:-1],link.CACHE_ASM,penf_emulator.ENGINE)})
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--context-type',type=lambda value:int(value,0),choices=(0x1003,0x1006),default=0x1003)
    parser.add_argument('--extra-resource',action='store_true')
    parser.add_argument('--full-fixture',action='store_true')
    args=parser.parse_args();require(not args.out.exists(),'Choose fresh output directory')
    engine=args.engine.resolve();proof=json.loads(args.manifest.read_text());digest=sha(engine.read_bytes())
    original=sha(ENGINE.read_bytes())
    require(engine!=ENGINE.resolve() and digest==proof['output_sha256'] and original==proof['stock_engine_sha256'],
            'Engine identity differs')
    with patch.object(penf_emulator,'ENGINE',engine):
        report=run(args.stock.read_bytes(),args.out,args.context_type,args.extra_resource,args.full_fixture)
    require(sha(ENGINE.read_bytes())==original and sha(engine.read_bytes())==digest,'Engine changed')
    print(json.dumps({key:report[key] for key in ('probe_completed','reached_prepare','full_converter_returned')}))


if __name__=='__main__':main()
