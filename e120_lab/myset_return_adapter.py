"""Native private Myset return-history adapter proof (lab only).

The three entries call the real relocated runtime APIs.  The original camera
Myset/UI dispatcher is deliberately not patched or emulated here.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from unittest.mock import patch
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import Region
from e120_lab import expanded_bundle as expanded,complete_bundle as bundle,embedded_start as startup
from e120_lab import recipe_bank_native as native,preset_layout as layout
import penf_emulator

ENTRY=0x1D930000
HISTORY=0x1D940000
BUSY=0x1D941000
ASM=ROOT/'e120_lab/asm/myset_return_adapter.s'
PUBLIC_GET=0x6029C1EF
PUBLIC_SET=0x6029C270

def build(directory,symbols):
    directory.mkdir(parents=True)
    defs=dict(return_history=HISTORY,return_busy=BUSY,return_registry=expanded.REGISTRY,
              return_runtime=expanded.RUNTIME,native_public_get=PUBLIC_GET,
              preset_runtime_prepare_owned=symbols['preset_runtime_prepare_owned'],
              preset_runtime_finish=symbols['preset_runtime_finish'])
    subprocess.run([str(bundle.build_tools.AS),'-o','return.o',str(ASM)],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.LD),f'-Ttext={ENTRY:#x}','--entry=myset_return_save_previous',
                    *[f'--defsym={k}={v:#x}' for k,v in defs.items()],'-o','return.elf','return.o'],cwd=directory,check=True,capture_output=True,text=True)
    subprocess.run([str(bundle.build_tools.OBJCOPY),'-O','binary','--only-section=.text','return.elf','return.bin'],cwd=directory,check=True,capture_output=True,text=True)
    return (directory/'return.bin').read_bytes(),bundle.listing(directory/'return.elf')

def probe(stock,directory):
    _,blocks=select_e120(stock);image=blocks[0].payload
    report,candidate,artifacts=expanded.build_candidate(stock,directory/'bundle',startup=True,return_artifacts=True)
    previous=native.build(image,directory/'fixtures')
    h=startup.Harness(image,previous,artifacts,candidate);s=h.s
    code,symbols=build(directory/'adapter',artifacts['symbols'])
    s.regions.append(Region('return_adapter_lab_code',ENTRY,code,'rx'))
    s.ram('return_history',HISTORY,bytes(16),aliases=False)
    s.ram('return_busy',BUSY,bytes(16),aliases=False)
    def call(name,arg=None,psw=0x800):
        regs={} if arg is None else {'d0':arg}
        h.call(symbols[name],0xF0,32,regs,psw=psw)
        return s.regs['d0']
    def stock_set(prop,value):
        h.call(PUBLIC_SET,0xE0,16,{'d0':prop,'d1':value})
        require(s.regs['d0']==prop,'Native public setter failed')
    def history():return struct.unpack('<4I',s.read(HISTORY,16))
    s.write(BUSY,struct.pack('<I',1))
    require(call('myset_return_save_previous')==0x9EC2 and struct.unpack('<I',s.read(BUSY,4))[0]==1,'Busy admission cleared a foreign lock')
    s.write(BUSY,bytes(16))
    for cpu,psw in ((1,0x800),(2,0x800),(0,0)):
        s.write(0x8050,struct.pack('<I',cpu));before=(s.read(HISTORY,16),s.read(BUSY,16),h.root())
        require(call('myset_return_save_previous',psw=psw)==0x9EC2 and
                (s.read(HISTORY,16),s.read(BUSY,16),h.root())==before,'Invalid context changed history or busy state')
    s.write(0x8050,bytes(4))
    require(h.embedded()==0 and h.choose_owned(1)==0,'Could not establish native private A')
    # A previous private slot can remain in the destination after native
    # unbinding; the registry state, not that stale Current pointer, defines ID0.
    h.call(h.symbols['preset_select'],0xF0,64,{'a0':0})
    require(s.regs['d0']==0 and call('myset_return_save_previous')==0 and history()==(0,1,0,0),'Previously-used unbound save failed')
    unbound_prepare=call('myset_return_prepare_return')
    require(unbound_prepare==0 and h.root()[0]==7 and h.root()[6]==0,f'Native unbound prepare failed: {unbound_prepare:#x} root={h.root()} history={history()}')
    stock_set(41,0)
    require(call('myset_return_finish_return',0)==0 and h.root()[0]==2 and history()==(0,0,0,0),'Unbound native finish failed')
    require(call('myset_return_prepare_return')==0x9EC2,'No-history prepare was admitted')
    require(h.runtime('stop')==0,'Unbound cleanup failed')
    # Actual A -> B -> return A: history is taken from the selected owner/slot.
    require(h.embedded()==0 and h.choose_owned(1)==0,'Could not select private A')
    row=h.allocate();h.capture_selected(row);body=h.association(row['handle'])[1];captured=s.read(body,layout.SIZE)
    require(call('myset_return_save_previous')==0 and history()==(1,1,0,0),'Bound A history was not captured')
    require(h.choose_owned(2)==0,'Could not select private B')
    second=h.allocate();h.capture_selected(second);body_b=h.association(second['handle'])[1]
    captured_b=s.read(body_b,layout.SIZE)
    require(call('myset_return_prepare_return')==0 and h.root()[0]==7 and h.root()[6]==1 and history()==(1,2,0,0),'Return prepare did not enter native pending state')
    stock_set(41,0)
    require(call('myset_return_finish_return',1)==0 and h.root()[0]==2 and history()==(0,0,0,0),'Return finish did not publish A')
    require(h.selection()[0]==native.DESTINATION and h.root()[5]==1,'Native return did not restore private A')
    require(s.read(body,layout.SIZE)==captured and s.read(body_b,layout.SIZE)==captured_b,
            'Captured A/B recipe changed across return')
    # Mismatched ID, wrong bank, no history, and repeated-save protections.
    require(call('myset_return_save_previous')==0 and call('myset_return_save_previous')==0x9EC2 and history()[1]==1,'Repeated save overwrote valid history')
    require(call('myset_return_prepare_return')==0 and history()[1]==2,'Second return prepare did not enter pending state')
    require(call('myset_return_prepare_return')==0x9EC2 and history()[1]==2,'Repeated prepare replaced pending history')
    require(call('myset_return_finish_return',2)==0x9EC2 and h.root()[0]==7 and history()[1]==2,'Mismatched finish ID changed pending state')
    stock_set(41,5)
    require(call('myset_return_finish_return',1)==0x9EC2 and h.root()[0]==7 and history()[1]==2,'Wrong-bank finish lost pending state')
    stock_set(41,0)
    require(call('myset_return_finish_return',1)==0 and history()==(0,0,0,0),'Retry finish failed')
    require(h.runtime('stop')==0 and s.read(body,layout.SIZE)==captured and
            s.read(body_b,layout.SIZE)==captured_b,'Runtime stop changed captured A/B')
    h.release(row);h.release(second)
    require(not h.live,'Return adapter lifecycle leaked allocations')
    return dict(passed=True,stock_sha256=sha(stock),entry=hex(ENTRY),history=hex(HISTORY),busy=hex(BUSY),adapter_bytes=len(code),adapter_sha256=sha(code),
                native_runtime_apis_executed=True,cases=['unbound_return_id0','A_to_B_to_return_A','repeated_save','wrong_bank_rejection','mismatched_finish_id','retry_after_wrong_bank'],
                cpu_irq_guard_checked=True,captured_A_B_preserved_after_return_and_stop=True,
                final_owned_allocations=0,native_instructions=s.steps-h.start_steps,camera_hook_installed=False,camera_accessed=False,
                limits=['Serialized CPU0 with interrupts enabled only; no RTOS/inter-CPU proof.',
                        'Stock Current[41]=0 writes are an explicit fixture for original restore; complete camera settings restore is not claimed.',
                        'No camera UI wiring, persistent history, physical placement, JPEG, or firmware export.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),ASM,Path(startup.__file__),Path(expanded.__file__),ROOT/'e120_lab/preset_runtime.py',ROOT/'e120_lab/asm/preset_runtime.s',ROOT/'tools/penf_boot_emulator.py',native.ENGINE)})

def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();require(not a.out.exists(),'Choose a new output')
    engine=a.engine.resolve();manifest=json.loads(a.manifest.read_text());digest=sha(engine.read_bytes());require(digest==manifest['output_sha256'] and sha(native.ENGINE.read_bytes())==manifest['stock_engine_sha256'],'Unqualified engine')
    a.out.mkdir(parents=True)
    with patch.object(penf_emulator,'ENGINE',engine):r=probe(a.stock.read_bytes(),a.out)
    require(sha(engine.read_bytes())==digest,'Engine changed during probe')
    r['source_sha256'].pop(str(native.ENGINE.relative_to(ROOT)),None);r['source_sha256'][str(engine.relative_to(ROOT))]=digest
    (a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(r['cases']),native_instructions=r['native_instructions'])))

if __name__=='__main__':main()
