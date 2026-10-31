"""Replay import/capture/processing using only the linked candidate code. MIT.

Fixture construction is retained from the earlier bounded probe. After that,
all old extension code is unmapped and only the candidate's linked code runs.
This is not full startup, physical media, or complete image rendering.
"""
import argparse
from dataclasses import replace
import json
import struct
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE
from e120_lab import complete_bundle as bundle, bank_import_connected as connected
from e120_lab import capture_recipe as capture, preset_publication as pub
from e120_lab import recipe_bank_native as bank, preset_layout as layout, preset_transport as pt


class LinkedExtension:
    def install_linked(self, image, linked, expected_count):
        require(self.selection() == (0, 0, 0) and
                self.live == {pub.OWNER:pub.OWNER_SIZE, bank.DESTINATION:pub.OWNER_SIZE},
                'Relocation requires unused owner fixtures and no live image/job')
        modified = bundle.candidate(image, linked)
        removed = []
        regions = []
        for r in self.s.regions:
            if 'x' in r.permissions and 0x1B000000 <= r.address < 0x1D000000:
                removed.append(r.name)
                continue
            if r.name == 'owned_capture_registry':
                continue
            if r.name.startswith('main') and 'x' in r.permissions:
                require(BASE <= r.address and r.address+len(r.data) <= BASE+len(image),
                        'Unexpected original main fragment')
                r = replace(r, data=modified[r.address-BASE:r.address-BASE+len(r.data)])
            regions.append(r)
        self.s.regions = regions
        require(len(removed) == expected_count and not any('x' in r.permissions and
                0x1B000000 <= r.address < 0x1D000000 for r in regions),
                f'Unexpected legacy extension inventory: {removed}')
        self.removed_extensions = removed
        self.registry = bundle.REGISTRY
        self.s.ram('linked_registry', self.registry, bytes(bundle.REGISTRY_BYTES))
        self.s.ram('declared_loaded_flags', bundle.LOADED_FLAGS, b'\x04')
        self.symbols = self.bridge_symbols = self.selection_symbols = linked[1]
        self.bank_symbols = self.loader_symbols = self.gs = self.job_symbols = linked[1]
        self.allocation_hook = linked[1]['allocation_hook']
        if getattr(self, 'peer', None) is not None:
            self.peer.entry = linked[1]['bank_import']
        self.invoke('image_recipe_init', 0, 4)
        require(self.s.read(self.registry, bundle.REGISTRY_BYTES) ==
                b'E2CR'+bytes(bundle.REGISTRY_BYTES-4), 'Linked registry init differs')
        self.replay_start = self.s.steps

    def stage(self, binding, preset, gain):
        require(not preset.edits and preset.wb == (0,0) and preset.tone is None and gain == 0,
                'Native baseline only accepts neutral authoring input')
        request_address = 0x1C960000
        request = binding['base_request']
        self.s.ram('native_baseline_request', request_address, request, aliases=False)
        before = self.s.read(pub.OWNER, pub.OWNER_SIZE)
        failures = []
        for name, offset, value in (
            ('mode',10,b'\x05\x00'),('kind',16,b'\x03'),('format',28,b'\x02\x03'),
            ('color_space',1063,b'\x02'),('private_pointer',960,b'\x00\x00\x00\x43')):
            bad = bytearray(request);bad[offset:offset+len(value)] = value
            self.s.write(request_address,bad)
            self.call(self.symbols['preset_baseline'],0xF0,96,
                      {'a0':pub.OWNER,'a1':request_address,'d0':len(request)})
            require(self.s.regs['d0']==0x9EC2 and self.s.read(pub.OWNER,pub.OWNER_SIZE)==before,
                    f'Rejected baseline request changed owner: {name}')
            failures.append(name)
        self.s.write(request_address,request)
        self.call(self.symbols['preset_baseline'],0xF0,96,
                  {'a0':pub.OWNER,'a1':request_address,'d0':len(request)})
        require(self.s.regs['d0']==0, 'Native baseline selectors failed')
        slot=self.s.regs['a0']
        require(pub.word(self.s,pub.OWNER+pt.SOURCE_CURRENT)==slot and
                pub.word(self.s,pub.OWNER+pub.STAGE)==0, 'Native baseline not published')
        actual=self.s.read(slot,layout.SIZE)
        # Host-derived data is an independent oracle only; never written to the owner.
        extra,_=layout.native_extra(self.image,request)
        expected=layout.compile_payload(slot,binding['extras'][0].data,extra,
            binding['extras'][1].data,binding['tone'],(0,0),0)
        require(actual==expected, 'Native baseline differs from stock-derived oracle')
        require(self.s.read(request_address,len(request))==request, 'Baseline mutated the request')
        protected=self.s.read(pub.OWNER,pub.OWNER_SIZE)
        self.call(self.symbols['preset_baseline'],0xF0,96,
                  {'a0':pub.OWNER,'a1':request_address,'d0':len(request)})
        require(self.s.regs['d0']==0x9EC2 and self.s.read(pub.OWNER,pub.OWNER_SIZE)==protected,
                'Repeated baseline creation overwrote published data')
        self.baseline_evidence=dict(native_selectors=True,host_payload_written=False,
            payload_sha256=sha(actual),request_sha256=sha(request),invalid_requests=failures,
            existing_owner_preserved=True,stock_oracle_byte_equal=True)
        print('Native selectors constructed and published the complete baseline.',flush=True)
        return slot,actual

    def enter_metadata_hook(self):
        # Follow the real section-2 readiness gate; stop before the own hook.
        result = self.s.run({self.symbols['image_metadata_new_hook']}, limit=1000)
        require(result['status'] == 'breakpoint' and
                self.s.regs['pc'] == self.symbols['image_metadata_new_hook'],
                'Linked allocator did not pass the readiness gate')


class LinkedHarness(LinkedExtension, connected.Harness):
    def __init__(self, image, previous, initial, linked):
        super().__init__(image, previous, initial)
        self.install_linked(image, linked, 9)


class LinkedBankHarness(LinkedExtension, bank.Harness):
    def __init__(self, image, previous, initial, linked):
        super().__init__(image, previous, initial)
        self.install_linked(image, linked, 8)


def run(stock, directory, *, three_profiles=False):
    _, blocks = select_e120(stock)
    linked = bundle.build(blocks[0].payload, directory/'linked')
    instances = []
    def factory(image, previous, initial):
        h = (LinkedBankHarness if three_profiles else LinkedHarness)(image, previous, initial, linked)
        instances.append(h)
        return h
    runner = bank.run if three_profiles else connected.run
    result = runner(stock, directory/'fixtures', harness_factory=factory)
    h = instances[0]
    result.update(linked_code_sha256=sha(linked[0]), gates_sha256=sha(linked[2]),
                  removed_legacy_extensions=h.removed_extensions,
                  linked_replay_instructions=h.s.steps-h.replay_start,
                  linked_registry=hex(bundle.REGISTRY), full_boot_replayed=False,
                  replay_kind='three_profiles' if three_profiles else 'file_import',
                  native_baseline=h.baseline_evidence)
    result['limits'].append('Owner/cache/record/heap and file fixtures are preconstructed. '
        'The linked registry is initialized separately; boot registration is qualified by complete_bundle. '
        'No legacy extension remains executable during this replay.')
    result['source_sha256'].update({str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
        (Path(__file__), Path(bundle.__file__), Path(connected.__file__), Path(bank.__file__), Path(capture.__file__), ENGINE)})
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--three-profiles', action='store_true',
                        help='Exercise all three bank recipes through their processing and cleanup paths')
    args=parser.parse_args()
    require(not args.out.exists(), 'Choose a new output directory')
    args.out.mkdir(parents=True)
    report=run(args.stock.read_bytes(), args.out, three_profiles=args.three_profiles)
    (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=True, linked_replay_instructions=report['linked_replay_instructions'])))


if __name__ == '__main__':main()
