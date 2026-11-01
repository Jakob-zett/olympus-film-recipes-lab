"""Execute the real patched early callsite in the combined preset image. MIT.

The original inhibit rejection is real. No successful original recall,
peripheral completion, or active restore is fabricated.
"""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, SAVED, Region, ENGINE
import penf_emulator
from e120_lab import complete_bundle as bundle, joint_adapter_bundle as joint
from e120_lab import myset_ui_gates as ui, preset_runtime as managed
from e120_lab import recipe_bank_native as native, recipe_bank, preset_publication as pub
from e120_lab import preset_layout as layout


class Harness(managed.Harness):
    def __init__(self, image, previous, baseline, artifacts, candidate):
        super().__init__(image, previous, artifacts['bank'], baseline)
        require(not self.live and self.selection()==(0,0,0), 'Relocation needs idle fixtures')
        regions=[]
        for r in self.s.regions:
            if r.name.startswith(('linked_registry','preset_runtime_storage')):continue
            if r.name.startswith('main') and 'x' in r.permissions:continue
            require(not BASE<=r.address<BASE+len(image),'Unexpected region in Main')
            regions.append(r)
        self.s.regions=[Region('joint_candidate_main',BASE,candidate,'rx'),*regions]
        self.registry=joint.REGISTRY
        for name,address,size in (('joint_registry',joint.REGISTRY,bundle.REGISTRY_BYTES),
                                  ('joint_runtime',joint.RUNTIME,bundle.RUNTIME_BYTES),
                                  ('joint_handoff',joint.EARLY_HANDOFF,16),
                                  ('joint_history',joint.RETURN_HISTORY,16),
                                  ('joint_return_busy',joint.RETURN_BUSY,4)):
            self.s.ram(name,address,bytes(size))
        symbols=artifacts['symbols']
        self.symbols=self.bridge_symbols=self.selection_symbols=symbols
        self.bank_symbols=self.loader_symbols=self.gs=self.job_symbols=symbols
        self.allocation_hook=symbols['allocation_hook']
        self.invoke('image_recipe_init',0,4)
        self.s.regions=[r for r in self.s.regions if r.address not in (native.BANK,managed.REQUEST)]
        self.start_steps=self.s.steps

    def root(self):return struct.unpack('<8I',self.s.read(joint.RUNTIME,32))


def probe(stock,out):
    _,blocks=select_e120(stock);image=blocks[0].payload
    engine=Path(penf_emulator.ENGINE);digest=sha(engine.read_bytes())
    built,candidate,art=joint.build_candidate(stock,out/'joint',return_artifacts=True)
    gates,gate_symbols=ui.assemble(out/'ui-gates',art['symbols'])
    candidate=ui.patch(image,candidate,gates,gate_symbols,len(art['gates']))
    baseline=bundle.build(image,out/'baseline-fixtures')
    previous=native.build(image,out/'fixtures')
    h=Harness(image,previous,baseline,art,candidate);s=h.s
    s.ram('callsite_object',0x19F50000,b'\xa5'*32,aliases=False)
    s.write(0x61874628,b'\x01')
    # Start at the genuine replacement CALL instruction, with the surrounding
    # UI delivery intentionally outside this fixture. No lab adapter entry is
    # invoked directly and no host-created recipe is installed.
    s.regs=dict(SAVED,pc=ui.EARLY_SITE,sp=h.stack,psw=0x800,
                d0=53,d1=0,a0=0x19F50000,a1=0,mdr=0)
    h.drive(None,{ui.EARLY_CORE})
    require(s.regs['pc']==ui.EARLY_CORE and s.regs['sp']==h.stack-52 and
            h.root()[0]==7 and h.root()[6]==1, 'Patched UI call did not prepare private recipe1')
    require(struct.unpack('<4I',s.read(joint.RETURN_HISTORY,16))==(0,1,0,0),
            'Prior unbound state was not saved before original mutation')
    require(struct.unpack('<3I',s.read(joint.EARLY_HANDOFF,12))==(1,53,1),
            'Early handoff was not running')
    require(h.selection()==(0,0,0),'Prepared recipe was published before original completion')
    stage=pub.word(s,native.DESTINATION+pub.STAGE)
    template=s.read(pub.word(s,pub.OWNER+14648),layout.SIZE)
    recipe=recipe_bank.decode(art['bank'])[0][0]
    require(stage!=0 and s.read(stage,layout.SIZE)==native.expected_payload(template,recipe,stage),
            'Joint staged color/tone/WB/grain payload differs from bank')
    require(recipe.wb!=(0,0) and any(recipe.hsl) and recipe.grain>0,
            'Combined probe silently neutralized its witness')
    staged_sha=sha(s.read(stage,layout.SIZE))
    h.drive(None,{ui.EARLY_RET})
    require(s.regs['pc']==ui.EARLY_RET and s.regs['d0']==1 and s.regs['sp']==h.stack and
            all(s.regs[k]==v for k,v in SAVED.items()), 'Original rejection/cancel ABI differs')
    require(h.root()[0]==2 and h.selection()==(0,0,0) and
            s.read(joint.RETURN_HISTORY,16)==bytes(16) and
            s.read(joint.EARLY_HANDOFF,12)==bytes(12) and
            pub.word(s,native.DESTINATION+pub.STAGE)==0,
            'Combined rejection retained new history or staging')
    require(h.runtime('stop')==0 and not h.live,'Joint teardown leaked owners or bank')
    require(sha(engine.read_bytes())==digest,'Engine changed')
    report=dict(passed=True,actual_patched_callsite=hex(ui.EARLY_SITE),
                actual_original_core=hex(ui.EARLY_CORE),original_inhibit_status=1,
                lazy_native_start=True,native_history_before_original=True,
                staged_all_four_controls=True,staged_payload_sha256=staged_sha,
                native_cancel=True,new_history_removed=True,final_owned_allocations=0,
                candidate_main_sha256=sha(candidate),native_instructions=s.steps-h.start_steps,
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                               (Path(__file__),Path(ui.__file__),ui.ASM,Path(managed.__file__),
                                ROOT/'e120_lab/complete_bundle_functional.py',
                                ROOT/'e120_lab/recipe_bank_native.py',engine)},
                joint_source_sha256=built['source_sha256'],
                successful_original_recall=False,active_restore=False,camera_accessed=False,
                firmware_exported=False,limits=[
                    'Explicit entry at the callsite; full UI event delivery is not executed.',
                    'Heap, cache, record-service and serialized CPU0 fixtures remain.',
                    'Native inhibit rejection only; no successful original apply/restore or image effect.',
                    'Initialization supplies declared zeros; full boot and physical placement remain unproved.'])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--engine',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    require(not a.out.exists(),'Choose a new output directory')
    engine=a.engine.resolve();m=json.loads(a.manifest.read_text())
    require(sha(engine.read_bytes())==m['output_sha256'] and sha(ENGINE.read_bytes())==m['stock_engine_sha256'],
            'Unqualified engine')
    with patch.object(penf_emulator,'ENGINE',engine):report=probe(a.stock.read_bytes(),a.out)
    print(json.dumps({k:report[k] for k in ('passed','native_instructions','final_owned_allocations')}))

if __name__=='__main__':main()
