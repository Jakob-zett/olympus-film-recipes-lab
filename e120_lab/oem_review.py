"""Bind the current OEM recipe candidate to its native evidence and release gaps. MIT."""
import argparse
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from e120_lab.build_package import read_evidence
from e120_lab.lab import ROOT, container, require, select_e120, sha
from e120_lab import oem_linked as link, preset_bind as build_tools
import penf_emulator

REPORTS = {
    'runtime': ROOT/'e120_lab/evidence/oem-cache.json',
    'settings': ROOT/'e120_lab/evidence/oem-mode-recipes.json',
    'space': ROOT/'e120_lab/evidence/oem-space-review.json',
    'preflight': ROOT/'e120_lab/evidence/oem-cache-preflight.json',
}
CONTEXT = ROOT/'e120_lab/evidence/camera-test-context.json'


def build(output, stock):
    reports = {name: read_evidence(path) for name, path in REPORTS.items()}
    context = json.loads(CONTEXT.read_text())
    runtime, settings, space = (reports[name] for name in ('runtime','settings','space'))
    preflight = reports['preflight']
    require(len({report['stock_sha256'] for report in reports.values()}) == 1,
            'Reports describe different stock packages')
    require(runtime['package']['restored_full_container_sha256'] == runtime['stock_sha256'],
            'Full-container restoration differs')
    require(preflight['candidate_main_sha256'] == runtime['candidate_main_sha256'] and
            preflight['candidate_full_container_sha256'] == runtime['package']['candidate_full_container_sha256'] and
            preflight['candidate_validation']['mode'] == 2 and preflight['candidate_validation']['result'] == 0 and
            preflight['stale_checksum_control']['result'] == 0x3211 and
            not preflight['candidate_validation']['writes'] and not preflight['stale_checksum_control']['writes'],
            'Native package acceptance or checksum rejection is missing')
    require(len(runtime['cold_start']['constructor_order']) == 11
            and len(runtime['relocated_recipe_cases']) == 3
            and runtime['first_job_recipe_active'] and runtime['definitions_immutable'],
            'Runtime qualification is incomplete')
    require(runtime['private_to_original_same_companion']['byte_equal']
            and not runtime['generation_hooks_installed'], 'Original cache return or initialization scope differs')
    require(settings['new_setting_cells'] == 0 and len(settings['bank_saves']) == 2,
            'Different mode-selection architecture')
    require(space['reviewed_count'] == 23 and space['resolved_count'] == 3,
            'Unexpected space-review scope')
    require(not output.exists(), 'Choose a fresh review directory')
    require(sha(stock) == runtime['stock_sha256'], 'Review input has changed')
    _, blocks = select_e120(stock)
    engine = ROOT/'generated/mulqu-engine/penf-mn103-corrected'
    require(sha(engine.read_bytes()) == runtime['engine_override']['actual'], 'Review engine has changed')
    with tempfile.TemporaryDirectory(prefix='oem-review-',dir=ROOT/'generated') as temporary:
        with patch.object(penf_emulator,'ENGINE',engine):
            rebuilt = link.build(blocks[0].payload, Path(temporary)/'link', cache_force=True)
            candidate = link.candidate(blocks[0].payload,rebuilt)
        package = container.reconstruct((container.replace_payload(blocks[0],candidate), *blocks[1:]))
        require(sha(candidate) == runtime['candidate_main_sha256'] and
                sha(package) == runtime['package']['candidate_full_container_sha256'] and
                rebuilt['code_sha256'] == runtime['linked_code_sha256'], 'Independent rebuild differs')
    evidence_files = {name+'.json': path.read_bytes() for name, path in REPORTS.items()}
    source_hashes = {str(Path(__file__).relative_to(ROOT)): sha(Path(__file__).read_bytes())}
    source_hashes[str(CONTEXT.relative_to(ROOT))] = sha(CONTEXT.read_bytes())
    for report in reports.values():
        source_hashes.update(report['source_sha256'])
    for tool in (build_tools.AS,build_tools.LD,build_tools.OBJCOPY,build_tools.NM):
        source_hashes[str(tool.relative_to(ROOT))] = sha(tool.read_bytes())
    manifest = {
        'format': 'E120 OEM recipe review 1',
        'camera_test_context':context,
        'independent_rebuild_verified':True,
        'candidate_main_sha256': runtime['candidate_main_sha256'],
        'candidate_full_container_sha256': runtime['package']['candidate_full_container_sha256'],
        'original_full_container_sha256': runtime['stock_sha256'],
        'package': runtime['package'],
        'linked_code': {'bytes':runtime['linked_code_bytes'],'sha256':runtime['linked_code_sha256']},
        'payload_bases':runtime['payload_bases'],
        'payload_sha256':runtime['payload_sha256'],
        'evidence_sha256': {name:sha(data) for name,data in evidence_files.items()},
        'source_sha256':source_hashes,
        'verified_scope': [
            'Original loader callback with exact modeled NAND bytes and original constructor list',
            'Recipe active at the first tested job, with fixed immutable definitions',
            'Repeated full grain configuration and return to a fresh original configuration in the same companion',
            'Native original settings save plus composed RAM recall and captured image isolation',
            'Relocated A/B color, tone, WB and grain configuration with inactive fallback',
            'Three-component container checksums, complete diff and exact stock restoration',
            'Stock E120 validation-only acceptance and rejection of stale checksum with no storage requests',
        ],
        'open_requirements': [
            {'id':'capture_entry','requirement':'Qualify the complete acquisition workflow reaching the tested mode and format cases.'},
            {'id':'myset_ui','requirement':'Complete the original Myset/button or dial recall through exposure and callbacks.'},
            {'id':'parameter_converter','requirement':'Qualify the converter before 0x604f2d2a and its effect on the early job choice.'},
            {'id':'input_coverage','requirement':'Qualify the fixed definition tables against the real capture formats, color spaces and calibration inputs.'},
            {'id':'placement','requirement':'Establish physical lifetime, cache visibility and ownership of the extended section.',
             'unresolved_local_literals':space['reviewed_count']-space['resolved_count']},
            {'id':'camera_version','requirement':'Body is confirmed at 1.2. Establish a verified stock 1.4 baseline or qualify a separate 1.2 port.'},
            {'id':'mode_choice','requirement':'Choose donor modes and check their use in Myset4. Donor effects apply outside Myset too.'},
            {'id':'recovery','requirement':'Establish the reachable update/recovery path and document the remaining failed-boot risk.'},
            {'id':'image_test','requirement':'Observe the complete on-camera processing and tune the photographic look against controlled images.'},
        ],
        'camera_test_release': 'pending',
        'camera_accessed':False,
        'camera_update_performed':False,
    }
    readme = (
        '# E120 Rezept-Review\n\n'
        'Der Teststand verbindet zwei feste Rezeptdefinitionen mit original gespeicherten Bildmodus-Werten. '
        'Farbe, Tonkurve, Weißabgleich und Körnung erreichen ihre nativen Konfigurationsverbraucher. '
        'Die vier JSON-Dateien enthalten die geprüften Grenzen und Eingangsannahmen.\n\n'
        'Die aktuelle Variante verwendet feste Definitionen und berechnet die unterstützten Grainy-Film-'
        'Konfigurationen für jede Anfrage vollständig neu. Das erste getestete Rezeptbild ist damit bereits '
        'aktiv. Die Auswirkung dieser Neuberechnung auf Geschwindigkeit und die vollständige reale Aufnahme '
        'stehen noch zur Prüfung an.\n\n'
        'Die Spender-Modi sind vorläufig. Ihr Look gilt auch bei direkter Auswahl. '
        'Eine identische Spender-Wahl in Myset4 würde dessen Bildwirkung mit ändern.\n\n'
        'manifest.json bindet den vollständigen Kandidaten an Dateihashes, alle geänderten Main-Spannen '
        'und die verwendeten Quellstände. Die offenen Voraussetzungen für einen Kameratest stehen unter '
        'open_requirements. Der Teststand verwendet technische Testwerte. Die fotografische Abstimmung folgt '
        'nach einem freigegebenen Aufnahmeversuch.\n\n'
        'Reproduktion aus dem Projektverzeichnis:\n\n'
        '```sh\n'
        'PYTHONPATH=. python3 -m e120_lab.oem_cache_probe \\\n'
        '  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \\\n'
        '  --out generated/fresh-oem-runtime \\\n'
        '  --engine generated/mulqu-engine/penf-mn103-corrected \\\n'
        '  --manifest generated/mulqu-engine/manifest.json\n'
        '```\n'
    ).encode()
    output.mkdir(parents=True)
    for name, data in {**evidence_files, 'README.md':readme}.items():
        (output/name).write_bytes(data)
    manifest['files_sha256'] = {**manifest['evidence_sha256'], 'README.md':sha(readme)}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    all_files = {**manifest['files_sha256'], 'manifest.json':sha((output/'manifest.json').read_bytes())}
    (output/'SHA256SUMS.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in all_files.items()))
    require(all(sha((output/name).read_bytes()) == digest for name,digest in all_files.items()),
            'Review file readback differs')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--stock',type=Path,required=True)
    args = parser.parse_args()
    report = build(args.out,args.stock.read_bytes())
    print(json.dumps({'candidate':report['candidate_main_sha256'],
                      'open_requirements':len(report['open_requirements']), 'review':str(args.out)}))


if __name__ == '__main__':
    main()
