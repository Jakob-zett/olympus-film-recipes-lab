"""E120 native per-job color/tone preset transport, offline only.

SPDX-License-Identifier: MIT
Own immutable witness tables, original packer/builders/writers. No menu IDs,
physical placement, user-settings storage, camera I/O or installable firmware.
"""
import argparse
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import (BASE, MAIN_SHA, ENGINE, SP,
    REQUEST, Region, call, memory, differences, select_descriptor)
from e120_lab import pipeline_probe as p
from e120_lab import qualification as ql
from e120_lab.initialization_probe import startup_data, DATA_RAM, lut_ranges
from e120_lab.profile_audit import source_extents
from e120_lab.runtime import E120State
from e120_lab.grain_source import until
from e120_lab.wb_shift import preprocess, expected as expected_wb

JOB_SOURCE = 5228
JOB_DESCRIPTOR = 13332
REQUEST_DESCRIPTOR = 960
SOURCE_CURRENT = 14648
SOURCE_USERS = 14668
ACQUIRE_START, ACQUIRE_STOP = 0x60498D90, 0x60498DA5
RELEASE_START, RELEASE_STOP = 0x60498DAB, 0x60498DBE
TABLE_BYTES = 3088  # Actual native LUT reads, including the 128-entry tails.
AXES = {'h': (12,18), 's': (14,20), 'l': (16,22)}
BASE_GAINS, THUMB_GAINS = (512,384,256,256), (384,512,256,256)


@dataclass(frozen=True)
class WitnessPreset:
    """Laboratory fields, not calibrated photographic units or Fuji recipes."""
    name: str
    edits: tuple = ()
    wb: tuple = (0,0)
    tone: tuple | None = None

    def validate(self):
        require(isinstance(self.name,str) and bool(self.name),'Preset name required')
        require(len(self.wb)==2 and all(type(x) is int and -7<=x<=7 for x in self.wb),
                'WB shifts must be integers in -7..7')
        seen=set()
        for record,axis,delta in self.edits:
            require(type(record) is int and 0<=record<11,'Only nonempty records 0..10')
            require(axis in AXES,'Unknown HSL field')
            require(type(delta) is int and delta in (-17,17),'Only reviewed witness deltas +/-17')
            require((record,axis) not in seen,'Duplicate HSL edit')
            seen.add((record,axis))
        if self.tone is not None:
            require(len(self.tone)==256 and all(type(x) is int and 0<=x<=1023 for x in self.tone),
                    'Tone curve requires 256 integer entries in 0..1023')
            require(all(a<=b for a,b in zip(self.tone,self.tone[1:])),
                    'Nonmonotonic witness curve is not admitted')
        return self


def copied_table(source, edits):
    require(len(source)==TABLE_BYTES,'Complete 3088-byte color table required')
    WitnessPreset('table-check',tuple(edits)).validate()
    out=bytearray(source)
    for record,axis,delta in edits:
        at=record*28+AXES[axis][0]
        value=struct.unpack_from('<h',out,at)[0]+delta
        require(-32768<=value<=32767,'HSL coefficient overflow')
        struct.pack_into('<h',out,at,value)
    require(out[336:]==source[336:],'HSL edit changed copied LUT data')
    return bytes(out)


def addresses(slot):
    require(type(slot) is int and 0<=slot<3,'Only three explicit emulator slots')
    base=0x1B100000+slot*0x10000
    return dict(descriptor=base,table=base+0x100,tone=base+0x1000,
                source=0x1B200000+slot*0x10000)


def input_job(image,preset,space,fmt):
    preset.validate()
    # Original WB excerpt computes main/thumbnail gains. Reuse the resulting
    # job, then set the ordinary mode/format before its native packer runs.
    job,_=preprocess(image,BASE_GAINS,THUMB_GAINS,*preset.wb)
    job=bytearray(job)
    fixture=p.job_fixture(3,space,fmt)
    job[14:16]=fixture[14:16]
    job[36:100]=fixture[36:100]
    job[36+5675]=space
    return bytes(job)


def descriptor_from_stock(image,runtime,request,stock_config,at):
    """Derive non-HSL inputs natively; do not fill live curve pointers with zero.

    The descriptor is an explicit model. Its original producer is not run.
    Only the 29 bytes read in the reviewed kind-0 consumer are supplied.
    """
    scratch=0x1B400000
    rr=call(image,0x604B8098,0xF0,28,
        {'a0':REQUEST,'a1':scratch,'d0':scratch+4,'d1':scratch+8},
        [Region('request',REQUEST,request),Region('rgb_curve_results',scratch,bytes(12),'rw',True)])
    pointers=struct.unpack('<3I',memory(rr,'rgb_curve_results'))
    require(len(set(pointers))==1,'One descriptor pointer cannot preserve three unequal RGB curves')
    cc=call(image,0x604B8B8E,0xF0,28,{'a0':REQUEST,'a1':scratch,'d0':scratch+2},
        [Region('request',REQUEST,request),Region('control_pair',scratch,bytes(4),'rw',True),
         Region('runtime',DATA_RAM,runtime)])
    curve=struct.unpack_from('<I',stock_config,0x20C+4656)[0]
    require(BASE<=curve<=BASE+len(image)-512,'Stock tone source outside pinned image')
    d=bytearray(29)
    struct.pack_into('<I',d,0,pointers[0])
    struct.pack_into('<I',d,8,at['tone'])
    struct.pack_into('<I',d,16,at['table'])
    d[24:28]=memory(cc,'control_pair')
    fmt=struct.unpack_from('<H',request,28)[0]
    require(fmt in (0x100,0x200),'Unreviewed source format')
    d[28]=(request[48]>>2)&1
    return bytes(d),image[curve-BASE:curve-BASE+512],dict(
        rgb_curve=hex(pointers[0]),stock_tone=hex(curve),raw_pair=list(struct.unpack('<2H',d[24:28])),
        source_format_bit=d[28],unused_bytes=[4,5,6,7,12,13,14,15,20,21,22,23])


def source_regions(at,count=0):
    # Narrow documented slices of an explicit owner fixture; no dummy full object.
    return [Region('source_current',at['source']+SOURCE_CURRENT,struct.pack('<I',at['descriptor'])),
            Region('source_users',at['source']+SOURCE_USERS,struct.pack('<H',count),'rw',True)]


def acquire(image,job,at):
    job=bytearray(job);struct.pack_into('<I',job,JOB_SOURCE,at['source'])
    before=bytes(job)
    s=E120State(image,ACQUIRE_START,0,0,{'a3':p.JOB},
                [Region('job',p.JOB,job,'rw',True),*source_regions(at)])
    until(s,{ACQUIRE_STOP})
    out=s.read(p.JOB,len(job));wanted=bytearray(before)
    struct.pack_into('<I',wanted,JOB_DESCRIPTOR,at['descriptor'])
    require(out==wanted and s.read(at['source']+SOURCE_USERS,2)==b'\x01\x00',
            'Native descriptor acquisition or reference count differs')
    require(s.regs['sp']==SP,'Acquisition excerpt did not restore its inner frame')
    return out


def release(image,job,at):
    s=E120State(image,RELEASE_START,0,0,{'a3':p.JOB,'a2':p.JOB+JOB_SOURCE,'d0':0},
                [Region('job',p.JOB,job,'rw',True),*source_regions(at,1)])
    until(s,{RELEASE_STOP})
    wanted=bytearray(job);struct.pack_into('<I',wanted,JOB_DESCRIPTOR,0)
    require(s.read(p.JOB,len(job))==wanted and s.read(at['source']+SOURCE_USERS,2)==bytes(2),
            'Native release failed to clear pointer and reference')
    require(s.regs['sp']==SP,'Release excerpt did not restore its inner frame')
    return dict(native_release=True,job_pointer_cleared=True,source_users=0,
                scope='Original release excerpt after configuration tests; no fake pixel completion')


def prepare(image,helpers,runtime,preset,space,fmt,slot):
    at=addresses(slot);job=input_job(image,preset,space,fmt)
    base_request,base_job=p.pack(image,helpers,job)
    base=p.configure(image,base_request,0xFFFFFFFF,base_job,initialized_runtime=runtime)
    p.returned(base)
    _,table=select_descriptor(image,base_request)
    descriptor,tone,provenance=descriptor_from_stock(image,runtime,base_request,memory(base,'configuration'),at)
    raw=image[table-BASE:table-BASE+TABLE_BYTES]
    require(len(raw)==TABLE_BYTES and raw[11*28:12*28]==bytes(28),'Unexpected source geometry')
    private=copied_table(raw,preset.edits)
    if preset.tone is not None:tone=struct.pack('<256H',*preset.tone)
    extras=[Region('private_descriptor',at['descriptor'],descriptor),
            Region('private_color',at['table'],private),Region('private_tone',at['tone'],tone)]
    bound=acquire(image,job,at)
    request,owned=p.pack(image,helpers,bound)
    require(struct.unpack_from('<I',request,REQUEST_DESCRIPTOR)[0]==at['descriptor'],
            'Native packer lost per-job descriptor')
    require(request[:REQUEST_DESCRIPTOR]==base_request[:REQUEST_DESCRIPTOR] and
            request[REQUEST_DESCRIPTOR+4:]==base_request[REQUEST_DESCRIPTOR+4:],
            'Descriptor acquisition changed other request fields')
    require(struct.unpack_from('<4H',request,988)==expected_wb(BASE_GAINS,*preset.wb) and
            struct.unpack_from('<4H',request,996)==expected_wb(THUMB_GAINS,*preset.wb),'WB transport mismatch')
    return dict(at=at,request=request,job=owned,extras=extras,raw=raw,tone=tone,base=base,
                base_request=base_request,base_job=base_job,provenance=provenance,source_table=table)


def configured(image,runtime,binding,previous=None,flags=0xFFFFFFFF,extras=None):
    result=p.configure(image,binding['request'],flags,binding['job'],previous=previous,
        initialized_runtime=runtime,extra_regions=binding['extras'] if extras is None else extras)
    p.returned(result)
    require(memory(result,'job')==binding['job'],'Configuration changed source job')
    return memory(result,'configuration'),result


def normalize_pointers(config,binding):
    """Compare data values after translating only this model's table addresses."""
    out=bytearray(config)
    require([(r['source'],r['bytes']) for r in lut_ranges(config)]==
            source_extents(binding['at']['table']),'Private LUT pointer extent differs')
    for i,(source,_) in enumerate(source_extents(binding['source_table'])):
        at=0x20C+5172+4*i
        struct.pack_into('<I',out,at,source)
    struct.pack_into('<I',out,0x20C+4656,int(binding['provenance']['stock_tone'],16))
    return bytes(out)


def uploaded(image,binding,config,result,bank,warm=False):
    return ql.upload(image,binding['request'],config,memory(result,'context'),binding['job'],bank,warm,
                     extra_regions=binding['extras'])


def check_color(config,source,edits):
    wanted=copied_table(source,edits)
    for record in range(12):
        for axis,(src,dst) in AXES.items():
            require(config[0x20C+676+24*record+dst:0x20C+678+24*record+dst]==
                    wanted[28*record+src:28*record+src+2],f'Native HSL mismatch {record}/{axis}')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(sha(image)==MAIN_SHA,'Exact E120 1.4 required')
    helpers,_=p.load_helpers(image);runtime,_=startup_data(image)
    # Witnesses deliberately avoid photographic names. Three independent blocks,
    # each carries all 33 nonempty H/S/L coefficients and its own WB shift pair.
    presets=[WitnessPreset(f'witness-{i+1}',tuple((r,a,17 if (r+n+i)%2 else -17)
                for r in range(11) for n,a in enumerate(AXES)),wb)
             for i,wb in enumerate(((-2,3),(1,-1),(0,0)))]
    rows=[];banks=[];releases=[];base_bindings={}
    for space,fmt in product((0,1),(0x100,0x200)):
        neutral=prepare(image,helpers,runtime,WitnessPreset('neutral'),space,fmt,0)
        nc,nr=configured(image,runtime,neutral)
        base_bindings[space,fmt]=neutral
        # Explicit route has a stock six-axis vector difference. Preserve/report
        # it; do not label a zero-edit override identical to ordinary rendering.
        route_delta=differences(memory(neutral['base'],'configuration'),normalize_pointers(nc,neutral))
        require(set(route_delta)<=set(range(0x20C+108,0x20C+132)),
                f'Unexpected neutral custom-route differential: {route_delta}')
        for slot,preset in enumerate(presets):
            control=prepare(image,helpers,runtime,WitnessPreset('control',wb=preset.wb),space,fmt,slot)
            cc,rr=configured(image,runtime,control)
            # A monotonic midtone perturbation of the stock curve is a transport
            # witness only. It is not a Classic Chrome curve or calibration.
            original=struct.unpack('<256H',control['tone'])
            curve=tuple(v+(min(v,1023-v)*(slot+1))//32 for v in original)
            preset=WitnessPreset(preset.name,preset.edits,preset.wb,curve).validate()
            # Paired executions share the exact acquired/packed request. Only
            # the model-supplied immutable payload differs, never its pointers.
            binding=dict(control)
            binding['tone']=struct.pack('<256H',*preset.tone)
            binding['extras']=[control['extras'][0],
                Region('private_color',control['at']['table'],copied_table(control['raw'],preset.edits)),
                Region('private_tone',control['at']['tone'],binding['tone'])]
            custom,cr=configured(image,runtime,binding)
            check_color(custom,binding['raw'],preset.edits)
            # Compare against neutral custom route with identical WB to separate
            # HSL/tone changes from gain-derived configuration.
            expected=bytearray(cc)
            for record,axis,delta in preset.edits:
                pos=0x20C+676+record*24+AXES[axis][1]
                struct.pack_into('<h',expected,pos,struct.unpack_from('<h',cc,pos)[0]+delta)
            require(custom==expected,'Color/tone preset changed other configuration bytes')
            require(memory(cr,'context')==memory(rr,'context'),'Preset changed configuration context')
            require(custom[0x20C+4656:0x20C+4660]==struct.pack('<I',binding['at']['tone']),
                    'Private tone curve was replaced')
            for bank in (0,1):
                old=uploaded(image,control,cc,rr,bank)
                new=uploaded(image,binding,custom,cr,bank)
                require(new['coeff'][728:1020]==custom[0x20C+676:0x20C+968],
                        'Private HSL not copied to selected bank')
                # HSL LUT data remains byte-identical. Only tone LUT transfers
                # may differ between these paired requests.
                delta=differences(old['lut'],new['lut'])
                require(delta,'Private tone witness did not reach LUT writer')
                require(new['lut'][:1024]==struct.pack('<256I',*preset.tone),
                        'Native tone upload differs from all 256 private entries')
                require(old['lut'][1024:]==new['lut'][1024:],
                        'Tone edit or isolated HSL records changed other LUT transfers')
                banks.append(dict(preset=preset.name,space=space,format=hex(fmt),bank=bank,
                    changed_lut_offsets=delta,coefficient_copy_exact=True,
                    all_256_tone_entries_exact=True,other_lut_bytes_unchanged=True))
            releases.append(release(image,binding['job'],binding['at']))
            rows.append(dict(preset=preset.name,space=space,format=hex(fmt),wb=list(preset.wb),
                source_table=hex(binding['source_table']),native_descriptor_provenance=binding['provenance'],
                coefficients=33,private_color_sha256=sha(binding['extras'][1].data),
                private_tone_sha256=sha(binding['tone']),source_lut_bytes_unchanged=True,
                stock_vs_neutral_route_offsets=route_delta,changed_configuration_offsets=differences(cc,custom)))
        print(json.dumps(dict(verified_presets=3,space=space,format=hex(fmt))),flush=True)
    # Actual shared-config reuse across independent private tables and stock.
    sequence=[];previous=bytes(8192)
    for slot in (0,1,None,2,0,None):
        if slot is None:
            b=base_bindings[0,0x200]
            r=p.configure(image,b['base_request'],0xFFFFFFFF,b['base_job'],previous=previous,initialized_runtime=runtime)
            p.returned(r);actual=memory(r,'configuration')
            require(actual==memory(b['base'],'configuration'),'Private data leaked into stock mode')
        else:
            b=prepare(image,helpers,runtime,presets[slot],0,0x200,slot)
            actual,r=configured(image,runtime,b,previous)
            clean,_=configured(image,runtime,b)
            require(actual==clean,'Stale values survived profile change')
        previous=actual
        sequence.append(dict(slot=slot,exact_clean_result=True))
    # Missing resources and disabled update bit are evidence, not filled-in RAM.
    b=base_bindings[0,0x200];negative=[]
    for name,extras in (('missing_descriptor',b['extras'][1:]),
                        ('missing_color_table',[b['extras'][0],b['extras'][2]])):
        r=p.configure(image,b['request'],0xFFFFFFFF,b['job'],initialized_runtime=runtime,extra_regions=extras)
        require(r['status']=='memory_fault',f'Missing resource did not stop: {name}')
        negative.append(dict(case=name,fault=r['fault']))
    enabled,rr=configured(image,runtime,b)
    disabled,dr=configured(image,runtime,b,flags=0xEFFFFFFF)
    require(disabled[0x20C+676:0x20C+968]==bytes(292),'Missing custom dirty bit unexpectedly updates HSL')
    return dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),native_configuration_cases=rows,
        native_bank_cases=banks,native_release_cases=releases,reused_configuration=sequence,
        negative_controls=negative,custom_dirty_bit='0x10000000',
        descriptor_transport={'source_current_offset':SOURCE_CURRENT,'source_reference_count_offset':SOURCE_USERS,
            'job_source_offset':JOB_SOURCE,'job_descriptor_offset':JOB_DESCRIPTOR,
            'request_descriptor_offset':REQUEST_DESCRIPTOR,'color_pointer_offset':16,'tone_pointer_offset':8},
        camera_accessed=False,firmware_exported=False,new_menu_profiles=False,pixels_validated=False,
        limits=['Three emulator witness blocks, no persistent preset slots or user-facing profile selector.',
            'Stock code executes; binding inputs, immutable table allocations and source owner are explicit lab fixtures.',
            'No whole capture, scheduler/interrupt/ISP completion, real memory allocation or safe code/data placement.',
            'Descriptor construction copies natively selected stock inputs but does not execute its real producer.',
            'Custom route changes a stock six-axis vector even with identical HSL/tone; neutral override is not stock visual equivalence.',
            'Original WB computation uses synthetic base gains; no AWB/preset Kelvin or sensor calibration.',
            'All native bank checks use explicit cold-cache/dirty conditions; real selection must qualify cache invalidation.',
            'Custom HSL coefficients bypass stock gain interpolation. No photographic ranges, color names or Fuji match.',
            'Grain is not joined to these preset blocks yet. No claim that all controls are available.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
            (Path(__file__),ROOT/'e120_lab/pipeline_probe.py',ROOT/'e120_lab/qualification.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/wb_shift.py',
             ROOT/'e120_lab/grain_source.py',ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/profile_audit.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose a new report path')
    report=run(args.stock.read_bytes());args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,configurations=len(report['native_configuration_cases']),
        bank_cases=len(report['native_bank_cases']),new_menu_profiles=False)))


if __name__=='__main__':main()
