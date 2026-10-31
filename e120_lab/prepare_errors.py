"""Preserve an original Prepare error across native owned-snapshot cleanup. MIT.

Prepare return codes are explicit boundary fixtures; this does not execute
Prepare or imply successful pixels. Take/apply/drop and wrapper instructions run.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import preset_cycle as cycle,job_owned_preset as own,job_lifecycle as life
from e120_lab import firmware_bundle as bundle,image_job_bridge as bridge,preset_bind as build_tools
from e120_lab import preset_layout as layout

OLD_AUTO_SHA = 'e5c2f07cef2f4117f0da5899d8f7668e3fda234d6b174973ff2004c8fc50f6fc'
OLD_BUNDLE_SHA = '26cdf90e6178de896698708d091bfb91ff8078d8f1829d5afb9a8075e05d52b2'


def symbols(path):
    listing = subprocess.check_output([str(build_tools.NM),'-n',str(path)],text=True)
    return {r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split()) == 3}


def previous_code(code,base,syms,wanted):
    """Reconstruct the exact previous faulty code, not an arbitrary mutation."""
    out = bytearray(code)
    for name,opcode in (('auto_error_save',0x42),('auto_error_reload',0x58)):
        at = syms[name]-base
        require(out[at:at+2] == bytes((opcode,8)),'Reviewed error-frame instruction differs')
        out[at+1] = 0
    require(sha(out) == wanted,'Negative control does not reproduce the exact earlier artifact')
    return bytes(out)


def fixture():
    job = bytearray(life.JOB_BYTES+32)
    body = bytearray(layout.SIZE)
    struct.pack_into('<I',job,12176,3)
    struct.pack_into('<I',job,13332,own.SNAPSHOT)
    struct.pack_into('<II',job,14888,own.TAIL_MAGIC,own.SNAPSHOT)
    struct.pack_into('<2b',job,5704,6,-6)
    struct.pack_into('<2b',job,14904,6,-6)
    body[128:140] = layout.header((-2,3))
    body[140:152] = layout.grain_header(0)
    return bytes(job),bytes(body)


def execute_case(image,versions,kind,error,*,negative=False):
    job,body = fixture()
    standalone,combined,outer = versions
    own_code,auto_code,auto_symbols = standalone
    combined_code,combined_symbols = combined
    bridge_code,bridge_symbols = outer
    regions = [Region('preowned_job',life.JOB,job,'rw',True),
               Region('read_only_owned_payload',own.SNAPSHOT,body,'r')]
    if kind == 'bundle':
        main = bundle.candidate(image,combined_code,combined_symbols)
        chosen = previous_code(combined_code,bundle.EXTENSION,combined_symbols,OLD_BUNDLE_SHA) if negative else combined_code
        main = bytearray(main)
        start = bundle.EXTENSION-0x60021020
        main[start:start+len(chosen)] = chosen
        main = bytes(main)
        entry = combined_symbols['auto_prepare']
        error_reload = combined_symbols['auto_error_reload']
    else:
        main = image
        chosen = previous_code(auto_code,cycle.HOOK,auto_symbols,OLD_AUTO_SHA) if negative else auto_code
        regions += [Region('owned_cleanup_code',own.HOOK,own_code,'rx'),
                    Region('auto_prepare_code',cycle.HOOK,chosen,'rx')]
        entry = cycle.HOOK
        error_reload = auto_symbols['auto_error_reload']
        if kind == 'image_caller':
            regions.append(Region('image_bridge_code',bridge.CODE,bridge_code,'rx'))
            main = bytearray(image)
            struct.pack_into('<i',main,cycle.SITE-0x60021020+1,
                             bridge_symbols['image_auto_prepare']-cycle.SITE)
            main = bytes(main)
    s = E120State(main,entry,0xF0,100,{'d0':life.JOB,'psw':0x800},regions)
    stop = CALLER+7
    if kind == 'image_caller':
        context = bytearray(288)
        struct.pack_into('<I',context,192,life.JOB)
        s.ram('original_outer_context',cycle.OUTER,context,aliases=False)
        s.write(SP+28,struct.pack('<I',cycle.OUTER))
        s.write(SP+36,struct.pack('<I',cycle.OUTER+192))
        s.regs = dict(SAVED,pc=0x604F2DAA,sp=SP,psw=0x800)
        stop = 0x604F2DBC
    prepared = freed = 0
    returns = []
    for _ in range(8):
        result = s.run({stop,life.PREPARE,life.FREE},limit=10000)
        require(result['status'] == 'breakpoint',f'Error wrapper stopped: {result.get("fault")}')
        if s.regs['pc'] == stop:break
        if s.regs['pc'] == life.PREPARE:
            require(s.regs['d0'] == life.JOB and prepared == 0,'Unexpected Prepare boundary')
            require(s.read(life.JOB+5704,2) == struct.pack('<2b',-2,3),'WB was not applied before Prepare')
            prepared += 1
            s.skip_service('Explicit Prepare return-boundary fixture; function not executed',error)
        else:
            require(s.regs['a0'] == own.SNAPSHOT and freed == 0 and prepared == 1,
                    'Wrong or repeated cleanup free')
            require(s.read(own.SNAPSHOT,len(body)) == body,'Wrapper mutated immutable recipe')
            returns.append(hex(s.regs['mdr']));freed += 1
            s.skip_service('Exact owned-payload free with immediate unmap',0)
            s.regions = [r for r in s.regions if r.address != own.SNAPSHOT]
    else:raise ValueError('Error wrapper event limit')
    expected = error_reload if negative and error else error
    require(prepared == 1 and s.regs['d0'] == expected and s.regs['sp'] == SP and
            all(s.regs[k] == v for k,v in SAVED.items()),'Error code or caller ABI was not preserved')
    if error:
        require(freed == 1 and s.read(life.JOB+14888,32) == bytes(32) and
                s.read(life.JOB+13332,4) == bytes(4) and
                s.read(life.JOB+5704,2) == struct.pack('<2b',6,-6),
                'Failed Prepare left ownership or WB changes')
    else:
        require(freed == 0 and s.read(life.JOB+14888,8) == struct.pack('<II',own.TAIL_MAGIC,own.SNAPSHOT) and
                s.read(own.SNAPSHOT,len(body)) == body,'Zero-return branch dropped or changed the recipe')
    return dict(path=kind,negative_control=negative,modeled_prepare_result=hex(error),
                observed_result=hex(s.regs['d0']),cleanup_free_count=freed,free_return_pcs=returns,
                prepare_function_executed=False,native_wrapper_and_drop_executed=True,
                caller_abi_preserved=True,error_wb_restored=bool(error),
                error_tail_and_binding_cleared=bool(error),native_instructions=s.steps)


def run(stock,directory):
    _,blocks = select_e120(stock);image = blocks[0].payload
    image_built = bridge.build(image,directory/'image')
    captured,processing,bridge_code,bridge_symbols = image_built
    previous,auto_code = processing
    auto_syms = symbols(directory/'image/processing/auto/auto.elf')
    combined_code,combined_syms = bundle.build(image,directory/'bundle')
    versions = ((previous[1],auto_code,auto_syms),(combined_code,combined_syms),(bridge_code,bridge_symbols))
    old_auto = previous_code(auto_code,cycle.HOOK,auto_syms,OLD_AUTO_SHA)
    old_bundle = previous_code(combined_code,bundle.EXTENSION,combined_syms,OLD_BUNDLE_SHA)
    changes = dict(standalone=[i for i,(a,b) in enumerate(zip(old_auto,auto_code)) if a != b],
                   bundle=[i for i,(a,b) in enumerate(zip(old_bundle,combined_code)) if a != b])
    require(len(changes['standalone']) == len(changes['bundle']) == 2,'Fix changed unrelated code bytes')
    rows = []
    for kind in ('standalone','bundle','image_caller'):
        for result in (0,0x9EC4,0x9EC6,0xFFFF):
            rows.append(execute_case(image,versions,kind,result))
        rows.append(execute_case(image,versions,kind,0x9EC4,negative=True))
        print(json.dumps(dict(path=kind,cases=5,passed=True)),flush=True)
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),cases=rows,
        changed_code_offsets=changes,auto_code_sha256=sha(auto_code),bundle_code_sha256=sha(combined_code),
        old_auto_sha256=sha(old_auto),old_bundle_sha256=sha(old_bundle),
        camera_accessed=False,firmware_exported=False,physical_loader_executed=False,
        limits=[
            'Every case begins with a minimal pre-owned job/payload fixture. It does not construct or capture a photo.',
            'Original Prepare is intercepted at entry with a declared return value. This qualifies error propagation/cleanup, not an actual Prepare failure cause or image output.',
            'Cleanup and WB restoration execute the real snapshot adapter; freeing its payload is an exact bounded host model.',
            'The bundled case executes the linked addresses from an in-memory candidate; actual storage loading, physical placement and recovery remain open.',
            'Success with modeled result zero verifies only the non-cleanup branch. Earlier full native positive processing evidence has its own separate scope.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (
            Path(__file__),cycle.ASM,own.ASM,bridge.ASM,ROOT/'e120_lab/preset_cycle.py',
            ROOT/'e120_lab/firmware_bundle.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report = run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=len(report['cases']),changed_bytes=2)))


if __name__ == '__main__':main()
