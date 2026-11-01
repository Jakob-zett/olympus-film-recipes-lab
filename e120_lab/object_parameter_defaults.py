"""Original ROM-default copy and three-halfword fallback for unregistered objects. MIT."""
import argparse
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,SP,SAVED,CALLER,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab.current_settings import invoke

ROM,DEFAULTS=0x6019AC88,0xA1BFFDCC
COPY_START,COPY_END=0x6014D8C7,0x6014D90B
DERIVE,GET=0x60147284,0x60147B6B
PARAMETERS,MIRROR,STATUS=0x6182D70C,0xA1BFFDB8,0xA1BFFDB4


def initialize(state,image,fill=0xA5):
    state.ram('native_fixed_object_defaults',DEFAULTS,bytes([fill])*640)
    state.regs=dict(SAVED,pc=COPY_START,sp=SP,psw=0x800)
    start=state.steps;r=state.run({COPY_END},limit=5000)
    require(r['status']=='breakpoint' and state.regs['pc']==COPY_END and
            state.read(DEFAULTS,640)==image[ROM-BASE:ROM-BASE+640],
            'Original fixed-default copies differ')
    copied=state.steps-start
    state.ram('native_derived_parameter_triple',PARAMETERS,bytes([fill])*6)
    state.ram('native_derived_parameter_mirror',MIRROR,bytes([fill])*6)
    state.ram('native_parameter_status_byte',0x6182D725,bytes((fill,)))
    state.ram('native_parameter_status_word',0x6182D728,bytes([fill])*4)
    _,derived=invoke(state,DERIVE,0x20,8)
    expected=struct.pack('<3H',512,512,512)
    require(state.read(PARAMETERS,6)==expected and state.read(MIRROR,6)==expected and
            state.read(0x6182D725,1)==b'\0' and state.read(0x6182D728,4)==bytes(4),
            'Original derived parameter defaults differ')
    return dict(copy_excerpt=[hex(COPY_START),hex(COPY_END)],rom=hex(ROM),destination=hex(DEFAULTS),
        copied_bytes=640,defaults_sha256=sha(state.read(DEFAULTS,640)),derive=hex(DERIVE),
        parameters=hex(PARAMETERS),halfwords=[512,512,512],fill=fill,
        native_instructions=copied+derived,
        scope='Original default-copy prefix and derived fields only; later live-object initialization, registration and physical parameters are not supplied.')


def fixture(image):
    windows=((COPY_START,COPY_END),(0x6014D986,0x6014D9B0),(DERIVE,0x601472DB),
             (GET,0x60147BE3),(0x6014D92A,0x6014D958),(0x6014646B,0x6014648F),
             (ROM,ROM+640))
    state=E120State(b'',DERIVE,0x20,8,regions=[
        Region(f'original_parameter_window_{a:x}',a,image[a-BASE:b-BASE],'rx') for a,b in windows])
    state.regions=[r for r in state.regions if r.name!='main']
    return state


def run(stock):
    _,blocks=select_e120(stock);image=blocks[0].payload;cases=[]
    for fill in (0xA5,0x5A):
        state=fixture(image);proof=initialize(state,image,fill)
        state.ram('native_unregistered_object_status',STATUS,bytes((fill,))*4)
        invoke(state,0x60146478,0x80,4)
        require(state.read(STATUS,4)==bytes(4),'Original status reset differs')
        _,steps=invoke(state,GET,0x20,8)
        require(state.regs['a0']==PARAMETERS and state.read(PARAMETERS,6)==struct.pack('<3H',512,512,512),
                'Unregistered getter did not return original fallback parameters')
        proof['getter_instructions']=steps;cases.append(proof)
    # Registering the first slot without its live object must not silently use
    # ROM defaults. The original code must attempt the missing live pointer.
    state.write(STATUS,b'\x01\0\0\0')
    state.write(CALLER,b'\xdd'+struct.pack('<i',GET-CALLER)+bytes((0x20,8)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800)
    r=state.run({CALLER+7},limit=1000)
    require(r['status']=='memory_fault' and r['fault']['address']==0xA1C0004C,
            'Registered object without live data was silently accepted')
    return dict(passed=True,stock_sha256=sha(stock),cases=cases,
        registered_without_pointer_control=r['fault'],camera_accessed=False,
        actual_attached_object_known=False,
        limits=['The fallback halfwords come from ROM and original code, not chosen optical/exposure values.',
                'The unregistered software scenario matches the existing bounded fixture; it does not describe the user camera attachment state.',
                'A registered object requires its actual object data; the counterexample refuses to hide this dependency.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
            (Path(__file__),ROOT/'e120_lab/current_settings.py',ROOT/'e120_lab/runtime.py',
             ROOT/'e120_lab/native_probe.py',ROOT/'tools/penf_boot_emulator.py',ENGINE)})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();require(not args.out.exists(),'Choose new report')
    report=run(args.stock.read_bytes());args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,default_cases=2,registered_missing_pointer_rejected=True)))


if __name__=='__main__':main()
