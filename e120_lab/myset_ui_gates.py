"""Bounded real-callsite bridges; no camera image is exported. MIT."""
import argparse
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA, CALLER, SP, SAVED, Region
from e120_lab.runtime import E120State
from e120_lab import complete_bundle as bundle, joint_adapter_bundle as joint
import penf_emulator

# Beyond all four existing capture gates (419 bytes); no overlap.
GATE_START, GATE_LIMIT = 0x603D7CC0, bundle.GATE_LIMIT
EARLY_SITE, EARLY_RET = 0x6071B125, 0x6071B12C
LATE_SITE, LATE_RET = 0x6077D3BC, 0x6077D3C1
BANK_SAVE_SITE,BANK_SAVE_RET,BANK_SAVE_CORE=0x6029EE71,0x6029EE78,0x602CB9E9
EARLY_CORE, LATE_CORE = 0x602991F1, 0x6077CD34
ASM = ROOT / 'e120_lab/asm/myset_ui_gates.s'


def assemble(out, symbols):
    out.mkdir(parents=True, exist_ok=False)
    t = bundle.build_tools
    defs = dict(native_section_ready=0x60041F97,
                early_adapter=symbols['myset_early_adapter'],
                late_adapter=symbols['myset_late_adapter'],
                restore_adapter=symbols['myset_restore_adapter'],return_history=joint.RETURN_HISTORY,
                bank_save_adapter=symbols['myset_bank_save_adapter'],original_bank_save=BANK_SAVE_CORE,
                original_early_core=EARLY_CORE, original_late_core=LATE_CORE,
                late_resume=LATE_RET, adapter_handoff=joint.EARLY_HANDOFF,
                runtime_storage=joint.RUNTIME, capture_registry=joint.REGISTRY)
    subprocess.run([str(t.AS), '-o', 'gates.o', str(ASM)], cwd=out, check=True, capture_output=True)
    subprocess.run([str(t.LD), f'-Ttext={GATE_START:#x}', '--entry=early_ui_gate',
                    *[f'--defsym={k}={v:#x}' for k,v in defs.items()],
                    '-o', 'gates.elf', 'gates.o'], cwd=out, check=True, capture_output=True)
    subprocess.run([str(t.OBJCOPY), '-O', 'binary', '--only-section=.text',
                    'gates.elf', 'gates.bin'], cwd=out, check=True, capture_output=True)
    code = (out/'gates.bin').read_bytes()
    require(GATE_START + len(code) <= GATE_LIMIT, 'UI gates exceed section-2 budget')
    return code, bundle.listing(out/'gates.elf')


def patch(image, candidate, gates, symbols, existing_gates_bytes):
    require(sha(image) == MAIN_SHA, 'Exact stock main required')
    require(bundle.GATE_START + existing_gates_bytes <= GATE_START, 'Existing gates overlap UI gates')
    require(image[EARLY_SITE-BASE:EARLY_RET-BASE] ==
            b'\xdd'+struct.pack('<i', EARLY_CORE-EARLY_SITE)+bytes((0xC0,16)), 'Unexpected early call')
    require(image[LATE_SITE-BASE:LATE_RET-BASE] ==
            b'\xcd'+struct.pack('<h', LATE_CORE-LATE_SITE)+bytes((0,8)), 'Unexpected late call')
    require(image[GATE_START-BASE:GATE_START-BASE+len(gates)] == b'\xff'*len(gates),
            'UI gate area is not original fill (physical ownership still unproved)')
    require(image[BANK_SAVE_SITE-BASE:BANK_SAVE_RET-BASE] ==
            b'\xdd'+struct.pack('<i',BANK_SAVE_CORE-BANK_SAVE_SITE)+bytes((0xC0,12)),
            'Unexpected bank-save call')
    out = bytearray(candidate)
    out[BANK_SAVE_SITE-BASE:BANK_SAVE_RET-BASE] = b'\xdd'+struct.pack('<i',symbols['bank_save_gate']-BANK_SAVE_SITE)+bytes((0xC0,12))
    out[EARLY_SITE-BASE:EARLY_RET-BASE] = b'\xdd'+struct.pack('<i', symbols['early_ui_gate']-EARLY_SITE)+bytes((0xC0,16))
    out[LATE_SITE-BASE:LATE_RET-BASE] = b'\xdc'+struct.pack('<i', symbols['late_ui_gate']-LATE_SITE)
    out[GATE_START-BASE:GATE_START-BASE+len(gates)] = gates
    require(len(out) == len(image), 'Patch changed image length')
    return bytes(out)


def state(image, site, ready, *, phase=0, key=53, action=2, runtime=0, selected=0):
    s = E120State(image, site, 0, 0)
    # Section3 deliberately absent; declared state is added only for ready probes.
    s.regions = [r for r in s.regions if r.name != 'main'] + [
        Region('before_section3', BASE, image[:bundle.START-BASE], 'rx'),
        Region('after_section3', joint.END, image[joint.END-BASE:], 'rx')]
    s.ram('section_ready', bundle.LOADED_FLAGS, bytes((ready,)))
    s.ram('original_write_inhibit', 0x61874628, b'\x01')
    s.ram('original_shortcut_inactive', 0x615E3C70, bytes(4))
    if ready & 4:
        s.ram('history_fixture',joint.RETURN_HISTORY,bytes(16))
        s.ram('handoff_fixture', joint.EARLY_HANDOFF, struct.pack('<4I', 0, key if phase else 0, phase, 0))
        s.ram('runtime_fixture', joint.RUNTIME, struct.pack('<8I', runtime,0,0,0,0,0,0,0))
        s.ram('registry_fixture', joint.REGISTRY, b'E2CR'+struct.pack('<3I',selected,0,0)+bytes(joint.REGISTRY_BYTES-16))
    s.write(SP+4, b'\xa5'*128)
    s.regs = dict(SAVED, pc=site, sp=SP, psw=0x80B, d0=key, d1=action,
                  a0=0x19F50000, a1=0x19F60000, mdr=0x12345678)
    return s


def probe(stock, out):
    _, blocks = select_e120(stock); image = blocks[0].payload
    require(sha(image)==MAIN_SHA, 'Exact E120 1.4 main required')
    engine = Path(penf_emulator.ENGINE); engine_hash = sha(engine.read_bytes())
    report, candidate, art = joint.build_candidate(stock, out/'joint', return_artifacts=True)
    gates, symbols = assemble(out/'gates', art['symbols'])
    candidate = patch(image, candidate, gates, symbols, len(art['gates']))
    rows=[]; steps=0
    # Actual original inhibited early core and actual inactive restore dispatcher.
    # No logger, runtime, peripheral, or success-return stub is used here.
    for ready in (0,1,2,0xFB):
        for site,resume in ((EARLY_SITE,EARLY_RET),(LATE_SITE,LATE_RET)):
            before=state(image,site,ready); after=state(candidate,site,ready)
            for s in (before,after):
                r=s.run({resume},limit=2000)
                require(r['status']=='breakpoint' and s.regs['pc']==resume,
                        f'Fallback did not return: {r}')
            require(before.regs==after.regs, 'Fallback ABI/register mismatch')
            require(before.read(SP,64)==after.read(SP,64), 'Fallback damaged caller frame')
            require(after.read(0x615E3C70,4)==before.read(0x615E3C70,4), 'Shortcut flag changed')
            steps+=before.steps+after.steps
            rows.append(dict(site=hex(site),ready=ready,original_path_returned=True))
    # Also execute the unmodified wrapper prologue and RET to its real outer
    # caller (00/0: the wrapper itself allocates four bytes). This distinguishes its parent return slot from the consumed
    # inner CALL slot restored by the bridge.
    pair=[]
    for blob in (image,candidate):
        s=state(blob,LATE_SITE,0)
        s.write(CALLER,b'\xdd'+struct.pack('<i',0x6077D3B6-CALLER)+bytes((0,0)))
        s.ram('wrapper_object',0x19F50000,struct.pack('<2I',0,0x19F70000),aliases=False)
        s.regs['pc']=CALLER
        r=s.run({CALLER+7},limit=2000)
        require(r['status']=='breakpoint' and s.regs['pc']==CALLER+7 and s.regs['sp']==SP,
                'Outer wrapper did not return')
        pair.append(s);steps+=s.steps
    require(pair[0].regs==pair[1].regs and pair[0].read(SP-4,132)==pair[1].read(SP-4,132),
            'Outer wrapper ABI differs')
    rows.append(dict(site=hex(LATE_SITE),outer_wrapper_returned=True,all_registers_and_stack_equal=True))
    # Ready routes stop at actual linked entries, not a simulated success.
    for site,name,frame in ((EARLY_SITE,'myset_early_adapter',16),(LATE_SITE,'myset_late_adapter',64)):
        s=state(candidate,site,4,phase=2,key=54,action=1,runtime=7)
        target=art['symbols'][name]
        r=s.run({target},limit=2000)
        require(r['status']=='breakpoint' and s.regs['pc']==target and s.regs['sp']==SP-frame,
                f'Ready route ABI/target differs: {r}')
        require(s.regs['d0']==54 and s.regs['d1']==1 and s.regs['a0']==0x19F50000 and
                all(s.regs[k]==v for k,v in SAVED.items()), 'Ready route changed input/registers')
        rows.append(dict(site=hex(site),ready=4,actual_adapter_entry=hex(target),frame=frame))
        steps+=s.steps
    # Late clean/unbound fallback; pending/error and private active cases refuse.
    s=state(candidate,LATE_SITE,4)
    r=s.run({LATE_RET},limit=2000)
    require(r['status']=='breakpoint' and s.regs['d0']==0 and s.regs['sp']==SP,
            'Ready clean fallback failed')
    steps+=s.steps
    for phase,runtime,selected in ((1,7,0),(4,7,0),(0,7,0),(0,2,0x12340000)):
        s=state(candidate,LATE_SITE,4,phase=phase,runtime=runtime,selected=selected)
        r=s.run({LATE_RET,LATE_CORE},limit=2000)
        require(r['status']=='breakpoint' and s.regs['pc']==LATE_RET and
                s.regs['d0']==0x9EC2 and s.regs['sp']==SP, 'Conflict did not fail closed')
        steps+=s.steps
    require(sha(engine.read_bytes())==engine_hash,'Engine changed')
    result=dict(passed=True,rows=rows,native_instructions=steps,gate_bytes=len(gates),
                gate_start=hex(GATE_START),joint_candidate_sha256=report['candidate_main_sha256'],
                candidate_sha256=sha(candidate),gate_sha256=sha(gates),
                executing_engine_sha256=engine_hash,
                successful_original_myset=False,restore_integration=False,camera_accessed=False,
                firmware_exported=False,
                limits=['In-memory UI patches only; no physical placement, boot, live reload or camera test.',
                        'Ready routing proves entry/ABI only; pending handoff is an explicit fixture.',
                        'Fallback executes inhibited early core or inactive restore; successful normal apply remains unproved.',
                        'Active private return and late managed result semantics are not integrated.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),ASM,engine)},
                joint_source_sha256=report['source_sha256'])
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();require(not a.out.exists(),'Choose a new output directory')
    print(json.dumps(probe(a.stock.read_bytes(),a.out),indent=2))

if __name__=='__main__':main()
