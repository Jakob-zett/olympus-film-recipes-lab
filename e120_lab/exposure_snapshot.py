"""Original four-byte exposure input copy and six-byte result copy. MIT.

The optional initial state is the declared effect of the verified startup
clear request, not a measurement or fabricated completed calculation.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke
from e120_lab.pipeline_probe import load_helpers

STATE,INPUT=0x618A9E44,0x618A9E4A
WRITE,READ=0x605A9C3B,0x605A9C4E
SPEC,SPEC_SIZE=0x618A1D18,36
SPEC_FLAG,SPEC_WRITE,SPEC_READ=0x6058AAB8,0x6058AAC1,0x6058AAD7
BUFFER=0x1F600000


def initialize(state,image):
    from e120_lab.pool_startup import prove
    proof=prove(image);start=int(proof['requested_start'],16)
    require(start<=STATE<INPUT+4<=start+proof['bulk_bytes'],
            'Exposure snapshot escaped the proven bulk-clear request')
    require(start<=SPEC<SPEC+SPEC_SIZE<=start+proof['bulk_bytes'],
            'Processing snapshot escaped the proven bulk-clear request')
    state.ram('declared_exposure_snapshot_post_clear',STATE,bytes(10))
    state.ram('declared_processing_snapshot_post_clear',SPEC,bytes(SPEC_SIZE))
    return dict(clear_request=proof,modeled_start=hex(STATE),modeled_bytes=10,
        input=hex(INPUT),input_bytes=4,result_bytes=6,
        processing_spec=hex(SPEC),processing_spec_bytes=SPEC_SIZE,
        scope='Only declared successful startup-clear effect for these exact 10-byte and 36-byte areas. No writer invocation or live exposure state is inferred.')


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload
    helpers,_=load_helpers(image)
    state=E120State(b'',WRITE,0x20,8,regions=[
        Region('original_snapshot_copy_wrappers',WRITE,image[WRITE-BASE:0x605A9C69-BASE],'rx'),
        Region('original_processing_snapshot_wrappers',SPEC_FLAG,image[SPEC_FLAG-BASE:0x6058AAED-BASE],'rx'),
        Region('original_relocated_helpers',0x47001000,helpers,'rx'),
        Region('copy_buffers',BUFFER,b'\xa5'*96,'rw',True)])
    state.regions=[r for r in state.regions if r.name!='main']
    state.ram('snapshot_copy_test_state',STATE,b'\xa5'*10)
    writes=[]
    for payload in (bytes(4),bytes.fromhex('3412017f'),bytes.fromhex('ffff00ff')):
        state.write(BUFFER,payload+b'\x5a'*4)
        before=state.read(STATE,10)
        _,steps=invoke(state,WRITE,0x20,8,{'a0':BUFFER})
        require(state.read(STATE,10)==before[:6]+payload and state.read(BUFFER,8)==payload+b'\x5a'*4,
                'Native snapshot setter copied the wrong extent or mutated input')
        writes.append(dict(input_hex=payload.hex(),instructions=steps))
    state.write(STATE,bytes.fromhex('102030405060')+b'\x9b'*4)
    state.write(BUFFER,b'\xa5'*32)
    _,steps=invoke(state,READ,0,4,{'a0':BUFFER+4})
    require(state.read(BUFFER,32)==b'\xa5'*4+bytes.fromhex('102030405060')+b'\xa5'*22 and
            state.read(STATE,10)==bytes.fromhex('102030405060')+b'\x9b'*4,
            'Native result copy changed its source or destination guards')
    state.ram('processing_snapshot_copy_test',SPEC,b'\xa5'*SPEC_SIZE)
    spec_cases=[]
    for payload in (bytes(SPEC_SIZE),bytes(range(SPEC_SIZE))):
        state.write(BUFFER,payload+b'\x5a'*4)
        _,write_steps=invoke(state,SPEC_WRITE,0,0,{'a0':BUFFER})
        require(state.read(SPEC,SPEC_SIZE)==payload and state.read(BUFFER,SPEC_SIZE+4)==payload+b'\x5a'*4,
                'Native 36-byte setter copied the wrong extent')
        state.write(BUFFER+40,b'\xa5'*44)
        _,read_steps=invoke(state,SPEC_READ,0,0,{'a0':BUFFER+44})
        require(state.read(BUFFER+40,44)==b'\xa5'*4+payload+b'\xa5'*4 and
                state.read(SPEC,SPEC_SIZE)==payload,'Native 36-byte getter changed guards or source')
        for flag in (0,1,255):
            _,flag_steps=invoke(state,SPEC_FLAG,0,0,{'d0':flag})
            require(state.read(SPEC,SPEC_SIZE)==bytes((flag,))+payload[1:],
                    'Native flag setter changed other processing fields')
        spec_cases.append(dict(payload_sha256=sha(payload),write_instructions=write_steps,
                               read_instructions=read_steps,flag_values=[0,1,255]))
    # A new fixture tests clear eligibility without using the arbitrary copy
    # inputs above as a claimed original-camera state.
    cleared=E120State(image,WRITE,0x20,8)
    proof=initialize(cleared,image)
    require(cleared.read(STATE,10)==bytes(10) and cleared.read(SPEC,SPEC_SIZE)==bytes(SPEC_SIZE),
            'Declared clear scenario is inconsistent')
    return dict(passed=True,stock_sha256=sha(stock),writes=writes,read_bytes=6,
        read_instructions=steps,processing_snapshot_cases=spec_cases,initialization=proof,camera_accessed=False,
        limits=['Raw copy extents are proved; the meaning of arbitrary input patterns is not asserted.',
                'The inactive zero input used by the composed probe is an explicit startup-clear model, not a live camera measurement.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/pool_startup.py',ROOT/'e120_lab/pipeline_probe.py',
             ROOT/'e120_lab/runtime.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,writes=3,read_bytes=6,processing_snapshot_cases=2)))


if __name__=='__main__':main()
