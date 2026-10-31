"""Replay import/capture/processing using only the linked candidate code. MIT.

Fixture construction is retained from the earlier bounded probe. After that,
all old extension code is unmapped and only the candidate's linked code runs.
This is not full startup, physical media, or complete image rendering.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE
from e120_lab import complete_bundle as bundle, bank_import_connected as connected
from e120_lab import capture_recipe as capture, preset_publication as pub
from e120_lab import recipe_bank_native as bank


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
                  replay_kind='three_profiles' if three_profiles else 'file_import')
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
