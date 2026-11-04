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
    'scratch_layout': ROOT/'e120_lab/evidence/oem-scratch-layout.json',
    'task_query': ROOT/'e120_lab/evidence/oem-task-query.json',
    'message_contract': ROOT/'e120_lab/evidence/myset-message-contract.json',
    'logger': ROOT/'e120_lab/evidence/oem-logger.json',
    'message_integration': ROOT/'e120_lab/evidence/myset-message-integration.json',
    'processing_tables': ROOT/'e120_lab/evidence/oem-processing-tables-qualified.json',
    'converter': ROOT/'e120_lab/evidence/oem-converter-qualified.json',
}
CONTEXT = ROOT/'e120_lab/evidence/camera-test-context.json'
FRONT = ROOT/'e120_lab/evidence/oem-converter-front.json'
RESET = ROOT/'e120_lab/evidence/oem-converter-reset.json'
SCRATCH = ROOT/'e120_lab/evidence/oem-converter-scratch.json'
NATIVE_TASK = ROOT/'e120_lab/evidence/oem-converter-native-task.json'
STOCK_CONTROL = ROOT/'e120_lab/evidence/oem-stock-converter.json'
LOGGER_CONTROL = ROOT/'e120_lab/evidence/oem-converter-logger.json'
PROCESSING = ROOT/'e120_lab/evidence/oem-processing-tables.json'
PROCESSING_STOCK = ROOT/'e120_lab/evidence/oem-processing-stock.json'
LIVE_MESSAGE = ROOT/'e120_lab/evidence/myset-live-message.json'
PLACEMENT_FOLLOWUP = ROOT/'e120_lab/evidence/oem-placement-followup.json'
ROM_POINTER_ANCHOR = ROOT/'e120_lab/evidence/rom-pointer-anchor.json'
TEST_PLAN = ROOT/'e120_lab/E120-CAMERA-TEST-PLAN.md'
TEST_CONTEXT = ROOT/'e120_lab/evidence/camera-test-plan-context.json'
COMPLETION = ROOT/'e120_lab/evidence/oem-completion-context.json'
CONNECTED = ROOT/'e120_lab/evidence/oem-connected-recipes.json'
SNAPSHOT_JOIN = ROOT/'e120_lab/evidence/myset-snapshot-continuation.json'
DEFAULTS_JOIN = ROOT/'e120_lab/evidence/myset-object-defaults.json'
ISA_NOTE = ROOT/'e120_lab/evidence/isa-conversion-research.json'
DELIVERY_NOTE = ROOT/'e120_lab/evidence/e120-delivery-evidence.json'
COMPLETION_STOCK = ROOT/'e120_lab/evidence/oem-completion-stock.json'
STOCK_CONFIGURATION_LATEST = ROOT/'e120_lab/evidence/oem-stock-configuration.json'
MYSET_NATIVE_SLOTS = ROOT/'e120_lab/evidence/myset-native-slots.json'
RECIPE_METADATA_LATEST = ROOT/'e120_lab/evidence/oem-recipe-metadata.json'
MYSET_DIAGNOSTIC_LATEST = ROOT/'e120_lab/evidence/myset-diagnostic-join.json'
MYSET_REPEATED_EXPOSURE = ROOT/'e120_lab/evidence/myset-repeated-exposure.json'


def read_boundary(path):
    """Bind a completed diagnostic to its sources without declaring it passed."""
    report = json.loads(path.read_text())
    require(report.get('probe_completed') is True and report.get('passed') is not True,
            'Expected a bounded diagnostic, not a passed qualification')
    require(report.get('camera_accessed') is False and report.get('firmware_exported') is False,
            'Boundary evidence includes a device action or firmware export')
    require(bool(report.get('source_sha256')), 'Boundary evidence has no source identity')
    for relative, expected in report['source_sha256'].items():
        source = (ROOT/relative).resolve()
        require(source.is_relative_to(ROOT), 'Boundary source escapes repository')
        require(sha(source.read_bytes()) == expected, f'Boundary source changed: {relative}')
    return report


def read_static_pointer_anchor(path, stock_sha256):
    """Admit the original getter contract without promoting physical ownership."""
    report = json.loads(path.read_text())
    require(report.get('probe_completed') is True and report.get('passed') is True,
            'Expected a completed static pointer qualification')
    require(report.get('main_sha256') == stock_sha256,
            'Static pointer evidence targets a different main image')
    require(report.get('physical_space_proven') is False
            and report.get('camera_accessed') is False,
            'Static pointer evidence includes an ownership or device claim')
    require(report.get('classification') == 'cross_boundary_window_of_original_pointer_cells'
            and report.get('low_id') == 243
            and report.get('zero_based_index') == 242
            and report.get('cell') == '0x6003e33c'
            and report.get('cell_value') == '0x618093b8'
            and report.get('next_cell_value') == '0x61809430'
            and report.get('formula') == 'table + 4 * (id & 0xfff) - 4',
            'Static pointer contract changed')
    require(bool(report.get('source_sha256')), 'Static pointer evidence has no source identity')
    for relative, expected in report['source_sha256'].items():
        source = (ROOT/relative).resolve()
        require(source.is_relative_to(ROOT), 'Static pointer source escapes repository')
        require(sha(source.read_bytes()) == expected, f'Static pointer source changed: {relative}')
    return report


def build(output, stock):
    reports = {name: read_evidence(path) for name, path in REPORTS.items()}
    context = json.loads(CONTEXT.read_text())
    runtime, settings, space = (reports[name] for name in ('runtime','settings','space'))
    preflight = reports['preflight']
    front = read_boundary(FRONT)
    reset = read_boundary(RESET)
    scratch = read_boundary(SCRATCH)
    native_task, stock_control = read_boundary(NATIVE_TASK), read_boundary(STOCK_CONTROL)
    logger_control = read_boundary(LOGGER_CONTROL)
    processing, processing_stock = read_boundary(PROCESSING), read_boundary(PROCESSING_STOCK)
    live_message, placement_followup = read_boundary(LIVE_MESSAGE), read_boundary(PLACEMENT_FOLLOWUP)
    completion,connected = read_boundary(COMPLETION),read_boundary(CONNECTED)
    completion_stock=read_boundary(COMPLETION_STOCK)
    pointer_anchor = read_static_pointer_anchor(ROM_POINTER_ANCHOR, runtime['main_sha256'])
    stock_configuration = read_boundary(STOCK_CONFIGURATION_LATEST)
    myset_native_slots = read_boundary(MYSET_NATIVE_SLOTS)
    recipe_metadata = read_boundary(RECIPE_METADATA_LATEST)
    myset_diagnostic = read_boundary(MYSET_DIAGNOSTIC_LATEST)
    myset_repeated = read_boundary(MYSET_REPEATED_EXPOSURE)
    require(stock_configuration['stock_sha256'] == runtime['stock_sha256']
            and stock_configuration['main_sha256'] == runtime['main_sha256']
            and stock_configuration['candidate_main_sha256'] == runtime['main_sha256']
            and stock_configuration['reached_prepare']
            and stock_configuration['full_converter_returned']
            and stock_configuration['byte_exact_stock_control']
            and stock_configuration['stock_configuration']['returned'] is False
            and stock_configuration['stock_configuration']['boundary']['pc'] == '0x60134383'
            and 'instruction_fault' in stock_configuration['stock_configuration']['boundary']['error']
            and stock_configuration['stock_configuration']['stock_main_bytes_preserved']
            and stock_configuration['engine_identity']['sha256'] ==
                '815c43ccf5a68cbccb3445eb439a3267e57ec7cd8e9eb5f97efe0f26edcd47be'
            and stock_configuration['key_and_worker_list_preserved'],
            'Latest stock configuration boundary changed')
    require(myset_native_slots['stock_sha256'] == runtime['stock_sha256']
            and myset_native_slots['main_sha256'] == runtime['main_sha256']
            and myset_native_slots['injected']
            and not myset_native_slots['queue_delivered']
            and not myset_native_slots['full_myset_returned']
            and not myset_native_slots['core_returned']
            and myset_native_slots['stop_pc'] == '0x6059cfaf'
            and myset_native_slots['fault']['address'] == 0x618A407C
            and myset_native_slots['experiments'] == 2
            and myset_native_slots['max_experiments'] == 2
            and len(myset_native_slots['exposure_output_copies']) == 3
            and len(myset_native_slots['source_sha256']) == 16,
            'Latest Myset native-slot boundary changed')
    require(recipe_metadata['stock_sha256'] == runtime['stock_sha256']
            and recipe_metadata['main_sha256'] == runtime['main_sha256']
            and recipe_metadata['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and recipe_metadata['passed'] is False
            and len(recipe_metadata['cases']) == 2
            and len(recipe_metadata['native_control_captures']) == 2
            and all(all(value == 0 for value in capture['current_u32'].values())
                    and capture['only_expected_metadata_fields_written']
                    for capture in recipe_metadata['native_control_captures'])
            and all(case['full_converter']['full_converter_returned']
                    and case['stage_boundary']['kind'] == 0
                    and case['stage_boundary']['pc'] == '0x60134383'
                    and not case['stages']
                    for case in recipe_metadata['cases'])
            and recipe_metadata['engine_identity']['sha256'] ==
                '815c43ccf5a68cbccb3445eb439a3267e57ec7cd8e9eb5f97efe0f26edcd47be'
            and len(recipe_metadata['source_sha256']) == 22,
            'Latest recipe metadata boundary changed')
    require(myset_diagnostic['stock_sha256'] == runtime['stock_sha256']
            and myset_diagnostic['main_sha256'] == runtime['main_sha256']
            and myset_diagnostic['passed'] is False
            and myset_diagnostic['injected']
            and myset_diagnostic['diagnostic_reset_proven']
            and myset_diagnostic['diagnostic_flags_expected'] == '0000'
            and myset_diagnostic['diagnostic_branch_enabled'] is False
            and len(myset_diagnostic['exposure_output_copies']) == 3
            and myset_diagnostic['stop_pc'] == '0x605b3285'
            and myset_diagnostic['fault'] is None
            and myset_diagnostic['exposure_semaphore_held'] is None
            and myset_diagnostic['record_lock_held'] is None
            and not myset_diagnostic['queue_delivered']
            and not myset_diagnostic['core_returned']
            and not myset_diagnostic['full_myset_returned']
            and myset_diagnostic['experiments'] == 1
            and len(myset_diagnostic['source_sha256']) == 18,
            'Latest Myset diagnostic boundary changed')
    require(myset_repeated['stock_sha256'] == runtime['stock_sha256']
            and myset_repeated['main_sha256'] == runtime['main_sha256']
            and myset_repeated['passed'] is False
            and myset_repeated['injected']
            and myset_repeated['stop_pc'] == '0x602ca76e'
            and myset_repeated['fault']['access'] == 'write'
            and myset_repeated['fault']['address'] == 0x618717FA
            and myset_repeated['exposure_semaphore_held'] is None
            and myset_repeated['record_lock_held'] is None
            and not myset_repeated['queue_delivered']
            and not myset_repeated['core_returned']
            and not myset_repeated['full_myset_returned']
            and len(myset_repeated['repeated_exposure']['visits']) == 5
            and myset_repeated['repeated_exposure']['subsequent_visits_admitted'] == 4
            and myset_repeated['repeated_exposure']['packet_injections'] == 1
            and len(myset_repeated['exposure_output_copies']) == 15
            and len(myset_repeated['source_sha256']) == 19,
            'Repeated Myset exposure boundary changed')
    require(completion_stock['byte_exact_stock_control'] and completion_stock['full_converter_returned']
            and completion_stock['candidate_main_sha256']==runtime['main_sha256']
            and completion_stock['stock_wb_control']['main_gains']==[640,376,256,256]
            and completion_stock['stock_wb_control']['source_unchanged'],
            'Complete stock/WB control differs')
    snapshot_join,defaults_join = read_boundary(SNAPSHOT_JOIN),read_boundary(DEFAULTS_JOIN)
    require(completion['full_converter_returned'] and completion['converter_entry']['return_d0']==0
            and completion['native_completion_context']['command']==22
            and completion['native_completion_context']['only_expected_fields_changed'],
            'Original completion/control-row producer qualification differs')
    require(len(connected['cases'])==2 and connected['passed'] is False
            and all(row['full_converter']['full_converter_returned'] and row['source_wb_restored']
                    and row['stage_boundary']['pc']=='0x60134383' and not row['stages']
                    for row in connected['cases']), 'Connected A/B configuration boundary changed')
    require(not snapshot_join['core_returned'] and snapshot_join['stop_pc']=='0x6058c958'
            and snapshot_join['fault']['address']==0x6182D710
            and snapshot_join['exposure_semaphore_held']==0x605B32BA,
            'Snapshot continuation boundary changed')
    require(not defaults_join['core_returned'] and defaults_join['stop_pc']=='0x605a2079'
            and defaults_join['fault']['address']==0x618A8028
            and defaults_join['registration_status']['mapped']
            and defaults_join['registration_status']['before']=='00000000'
            and defaults_join['registration_status']['after']=='00000000'
            and defaults_join['exposure_semaphore_held']==0x605B32BA,
            'Unregistered-default continuation boundary changed')
    research={}
    for name,path in (('isa',ISA_NOTE),('delivery',DELIVERY_NOTE)):
        note=json.loads(path.read_text())
        for relative,digest in note['source_sha256'].items():
            source=(ROOT/relative).resolve()
            require(source.is_relative_to(ROOT) and sha(source.read_bytes())==digest,
                    f'Research source changed: {relative}')
        research[name]=note
    test_context=json.loads(TEST_CONTEXT.read_text())
    for relative,digest in test_context['source_sha256'].items():
        source=(ROOT/relative).resolve()
        require(source.is_relative_to(ROOT) and sha(source.read_bytes())==digest,
                f'Test plan source changed: {relative}')
    require(test_context['candidate_main_sha256']==runtime['candidate_main_sha256']
            and not test_context['candidate_delivery_path_proven'], 'Test-plan candidate scope differs')
    for diagnostic in (processing,processing_stock):
        result=diagnostic['converter_entry']
        require(diagnostic['reached_prepare'] and not diagnostic['full_converter_returned']
                and diagnostic['prepare_entries_observed'][0]['pc']=='0x604f2db5'
                and result['pc']=='0x604f3e2a' and result['fault']['address']==0
                and result['boundary_registers']['mdr']=='0x60477251'
                and diagnostic['processing_table_initialization']['oracle_matches'],
                'Processing-table comparison boundary changed')
    require(processing['candidate_main_sha256']==runtime['candidate_main_sha256']
            and processing_stock['candidate_main_sha256']==runtime['main_sha256']
            and processing_stock['byte_exact_stock_control'], 'Processing stock control differs')
    require(live_message['core_entry']=='0x602991f1' and live_message['injected']
            and not live_message['core_returned'] and not live_message['full_myset_returned']
            and live_message['current_raw']==2 and live_message['active_raw']==0
            and live_message['stop_pc']=='0x47001cbc'
            and live_message['fault']['address']==0x618A9E4A
            and live_message['exposure_semaphore_held']==0x605B32BA,
            'Live Myset boundary changed')
    require(len(placement_followup['main_hits'])==7
            and not any(row['resolved'] for row in placement_followup['main_hits'])
            and not placement_followup['physical_space_proven'], 'Unproved placement hits were promoted')
    logger_result = logger_control['converter_entry']
    require(logger_control['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and logger_result['status'] == 'memory_fault' and logger_result['pc'] == '0x604f7ad2'
            and logger_result['fault']['address'] == 0xA1C18188
            and logger_result['fault']['access'] == 'read' and logger_result['fault']['size'] == 2
            and logger_control['reached_prepare'] is False
            and logger_control['full_converter_returned'] is False
            and len(logger_result['native_diagnostics']) == 1
            and logger_result['native_diagnostics'][0]['saved_registers_preserved']
            and logger_result['native_diagnostics'][0]['original_status_d2'] == 4,
            'Native logger continuation changed; review needs updating')
    require(front['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and front['stock_sha256'] == runtime['stock_sha256']
            and front['parameter_accessor']['returned_pointer'] == '0x1d000024'
            and front['header_entry']['returned'] is True,
            'Converter diagnostic input or native parameter base differs')
    require(front['full_converter_returned'] is False and front['reached_prepare'] is False,
            'Converter scope changed; review requirements need updating')
    require(front['converter_entry']['status'] == 'instruction_fault'
            and front['converter_entry']['pc'] == '0x6013424a'
            and front['full_fixture'] is True and front['extra_resource_flag'] is False,
            'Converter boundary changed; review description needs updating')
    require(reset['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and reset['stock_sha256'] == runtime['stock_sha256']
            and reset['native_metadata_reset_fragment'] == dict(
                entry='0x60236357', stop='0x6023635c', metadata='0xbdb753c0',
                offset=18598, before='a5a5', after='0000')
            and reset['converter_entry']['status'] == 'memory_fault'
            and reset['converter_entry']['pc'] == '0x47001df2'
            and reset['converter_entry']['fault']['address'] == 0x61892ED8
            and reset['reached_prepare'] is False and reset['full_converter_returned'] is False,
            'Reset control boundary changed; review description needs updating')
    require(scratch['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and scratch['stock_sha256'] == runtime['stock_sha256']
            and scratch['scratch_row_fixture']['address'] == '0x61892ed8'
            and scratch['scratch_row_fixture']['bytes'] == 102
            and scratch['scratch_row_fixture']['guards_unchanged'] is True
            and scratch['converter_entry']['status'] == 'unmodeled_service'
            and scratch['converter_entry']['pc'] == '0x60031be2'
            and scratch['converter_entry']['boundary_registers']['mdr'] == '0x60509b6c'
            and scratch['reached_prepare'] is False and scratch['full_converter_returned'] is False,
            'Scratch continuation changed; review description needs updating')
    for report in (native_task, stock_control):
        result = report['converter_entry']
        require(result['pc'] == '0x600241d7' and result['status'] == 'breakpoint'
                and result['return_d0'] == 0x08010004
                and result['boundary_registers']['mdr'] == '0x6050af83'
                and len(result['native_task_queries']) == 6 and result['task_models'] == []
                and all(query['result'] == 0 and query['identifier'] == 7
                        for query in result['native_task_queries'])
                and report['reached_prepare'] is False and report['full_converter_returned'] is False,
                'Native-task diagnostic boundary changed; review needs updating')
    require(native_task['candidate_main_sha256'] == runtime['candidate_main_sha256']
            and stock_control['candidate_main_sha256'] == runtime['main_sha256']
            and stock_control['byte_exact_stock_control'] is True
            and stock_control['original_job_bytes'] == 14888
            and stock_control['stock_constructor_key'] == 2,
            'Native-task comparison is missing its byte-exact stock control')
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
    require(space['reviewed_count'] == 23 and space['resolved_count'] == 4
            and space['classification_counts']['instruction_overlap'] == 1,
            'Unexpected space-review scope')
    scratch_layout = reports['scratch_layout']
    require(len(scratch_layout['rows']) == 6 and
            scratch_layout['logical_extent'] == ['0x61892d40', '0x61892fa4'] and
            all(row['native_clear_returned'] and row['guards_unchanged']
                for row in scratch_layout['rows']), 'Scratch address/clear coverage differs')
    require([row['result'] for row in reports['task_query']['cases']] ==
            ['0x0','0xffffffe7','0xffffffe7'], 'Native query error controls differ')
    message = reports['message_contract']
    require(len(message['cases']) == 6 and not message['queue_delivered']
            and not message['full_myset_returned'] and not message['getter_executed']
            and all(row['malloc_requested_bytes'] == 40 and row['allocation_guards_unchanged']
                    and row['only_packet_bytes_36_37_changed'] and row['queue_envelope_checked']
                    and row['handler_prefix']['prefix_reached'] for row in message['cases']),
            'Local message contract scope or checks differ')
    require(len(reports['logger']['muted_cases']) == 3
            and reports['logger']['unmuted_control']['pc'] == '0x600230c9',
            'Native diagnostic controls differ')
    integration = reports['message_integration']
    require(len(integration['cases']) == 2 and integration['getter_executed']
            and not integration['queue_delivered'] and not integration['full_myset_returned']
            and all(row['getter']['returned'] and row['getter']['abi_preserved']
                    and row['live_exposure_lock_not_entered']
                    and row['handler_prefix_pc'] == '0x605aeec6' for row in integration['cases']),
            'Local exposure/getter contract scope differs')
    tables=reports['processing_tables']
    require(tables['bytes']==368 and tables['record_count']==69 and tables['oracle_matches']
            and tables['guards_unchanged'] and tables['source_records_unchanged']
            and len(tables['native_selectors'])==4, 'Native processing-table qualification differs')
    require(len(reports['converter']['cases'])==2
            and [row['raw_mode'] for row in reports['converter']['cases']]==[2,4]
            and all(row['source_wb_restored'] for row in reports['converter']['cases']),
            'Complete converter/WB qualification differs')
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
    evidence_files['converter-boundary.json'] = FRONT.read_bytes()
    evidence_files['converter-reset-boundary.json'] = RESET.read_bytes()
    evidence_files['converter-scratch-boundary.json'] = SCRATCH.read_bytes()
    evidence_files['converter-native-task-boundary.json'] = NATIVE_TASK.read_bytes()
    evidence_files['stock-converter-boundary.json'] = STOCK_CONTROL.read_bytes()
    evidence_files['converter-logger-boundary.json'] = LOGGER_CONTROL.read_bytes()
    evidence_files['converter-processing-boundary.json'] = PROCESSING.read_bytes()
    evidence_files['stock-processing-boundary.json'] = PROCESSING_STOCK.read_bytes()
    evidence_files['live-myset-boundary.json'] = LIVE_MESSAGE.read_bytes()
    evidence_files['placement-followup.json'] = PLACEMENT_FOLLOWUP.read_bytes()
    evidence_files['rom-pointer-anchor.json'] = ROM_POINTER_ANCHOR.read_bytes()
    evidence_files['stock-configuration-latest.json'] = STOCK_CONFIGURATION_LATEST.read_bytes()
    evidence_files['myset-native-slots-latest.json'] = MYSET_NATIVE_SLOTS.read_bytes()
    evidence_files['recipe-metadata-latest.json'] = RECIPE_METADATA_LATEST.read_bytes()
    evidence_files['myset-diagnostic-latest.json'] = MYSET_DIAGNOSTIC_LATEST.read_bytes()
    evidence_files['myset-repeated-exposure.json'] = MYSET_REPEATED_EXPOSURE.read_bytes()
    evidence_files['camera-test-context.json'] = TEST_CONTEXT.read_bytes()
    evidence_files['CAMERA-TEST-PLAN.md'] = TEST_PLAN.read_bytes()
    for name,path in (('completion-converter.json',COMPLETION),('connected-config-boundary.json',CONNECTED),
                      ('snapshot-ui-boundary.json',SNAPSHOT_JOIN),('defaults-ui-boundary.json',DEFAULTS_JOIN),
                      ('isa-research.json',ISA_NOTE),('delivery-research.json',DELIVERY_NOTE),
                      ('completion-stock-control.json',COMPLETION_STOCK)):
        evidence_files[name]=path.read_bytes()
    source_hashes = {str(Path(__file__).relative_to(ROOT)): sha(Path(__file__).read_bytes())}
    source_hashes[str(CONTEXT.relative_to(ROOT))] = sha(CONTEXT.read_bytes())
    for report in reports.values():
        source_hashes.update(report['source_sha256'])
    source_hashes.update(front['source_sha256'])
    source_hashes.update(reset['source_sha256'])
    source_hashes.update(scratch['source_sha256'])
    source_hashes.update(native_task['source_sha256'])
    source_hashes.update(stock_control['source_sha256'])
    source_hashes.update(logger_control['source_sha256'])
    for diagnostic in (processing,processing_stock,live_message,placement_followup):
        source_hashes.update(diagnostic['source_sha256'])
    source_hashes.update(pointer_anchor['source_sha256'])
    source_hashes.update(stock_configuration['source_sha256'])
    source_hashes.update(myset_native_slots['source_sha256'])
    source_hashes.update(recipe_metadata['source_sha256'])
    source_hashes.update(myset_diagnostic['source_sha256'])
    source_hashes.update(myset_repeated['source_sha256'])
    source_hashes.update(test_context['source_sha256'])
    source_hashes[str(TEST_CONTEXT.relative_to(ROOT))]=sha(TEST_CONTEXT.read_bytes())
    for diagnostic in (completion,completion_stock,connected,snapshot_join,defaults_join,*research.values()):
        source_hashes.update(diagnostic['source_sha256'])
    for tool in (build_tools.AS,build_tools.LD,build_tools.OBJCOPY,build_tools.NM):
        source_hashes[str(tool.relative_to(ROOT))] = sha(tool.read_bytes())
    manifest = {
        'format': 'E120 OEM recipe review 8',
        'camera_test_context':context,
        'independent_rebuild_verified':True,
        'candidate_main_sha256': runtime['candidate_main_sha256'],
        'candidate_full_container_sha256': runtime['package']['candidate_full_container_sha256'],
        'original_full_container_sha256': runtime['stock_sha256'],
        'package': runtime['package'],
        'linked_code': {'bytes':runtime['linked_code_bytes'],'sha256':runtime['linked_code_sha256']},
        'payload_bases':runtime['payload_bases'],
        'payload_sha256':runtime['payload_sha256'],
        'static_pointer_anchor': {
            'target': pointer_anchor['target'],
            'low_id': pointer_anchor['low_id'],
            'zero_based_index': pointer_anchor['zero_based_index'],
            'cell': pointer_anchor['cell'],
            'cell_value': pointer_anchor['cell_value'],
            'next_cell_value': pointer_anchor['next_cell_value'],
            'formula': pointer_anchor['formula'],
            'ownership_proven': False,
            'physical_space_proven': False,
        },
        'latest_stock_configuration': {
            'full_converter_returned': True,
            'reached_prepare': True,
            'kind0_configuration_returned': False,
            'boundary_pc': '0x60134383',
            'stock_main_unchanged': stock_configuration['key_and_worker_list_preserved'],
            'engine_sha256': stock_configuration['engine_identity']['sha256'],
            'scope': 'Exact stock converter/WB control reaches Prepare; same-job kind0 configuration stops at the unsupported native boundary.',
        },
        'latest_myset_native_slots': {
            'experiments': 2,
            'output_copies': 3,
            'queue_delivered': False,
            'core_returned': False,
            'boundary_pc': '0x6059cfaf',
            'fault_address': '0x618a407c',
            'scope': 'Native slot join and injected exposure-prefix path only; no Myset success or queue acknowledgement.',
        },
        'latest_recipe_metadata': {
            'controls': 8,
            'current_values': 'all zero in two default-record captures',
            'converter_returns': 2,
            'kind0_boundary_pc': '0x60134383',
            'scope': 'Native metadata producer controls and A/B converter returns; kind0 configuration remains bounded at the same native fault.',
        },
        'latest_myset_diagnostic': {
            'diagnostic_reset': True,
            'diagnostic_flags': '0000',
            'output_copies': 3,
            'boundary_pc': '0x605b3285',
            'queue_delivered': False,
            'locks_released': True,
            'repeated_exposure_continuation_pending': True,
            'scope': 'One bounded native exposure continuation after diagnostic reset; no fault, queue acknowledgement, Core return, or full Myset success.',
        },
        'latest_myset_repeated_exposure': {
            'visits': 5,
            'subsequent_visits': 4,
            'packet_injections': 1,
            'output_copies': 15,
            'driver_boundary_pc': '0x602ca76e',
            'fault_access': 'write',
            'fault_address': '0x618717fa',
            'locks_released': True,
            'queue_delivered': False,
            'core_returned': False,
            'scope': 'Repeated native exposure entry and single-step admission only; native driver memory fault remains the terminal boundary.',
        },
        'evidence_sha256': {name:sha(data) for name,data in evidence_files.items()},
        'source_sha256':source_hashes,
        'converter_diagnostic': {
            'qualification_passed':False,
            'reached_prepare':front['reached_prepare'],
            'full_converter_returned':front['full_converter_returned'],
            'boundary':front['converter_entry'],
            'limits':front['limits'],
        },
        'converter_reset_diagnostic': {
            'qualification_passed':False,
            'native_metadata_reset_fragment':reset['native_metadata_reset_fragment'],
            'reached_prepare':reset['reached_prepare'],
            'full_converter_returned':reset['full_converter_returned'],
            'boundary':reset['converter_entry'],
            'limits':reset['limits'],
        },
        'converter_scratch_diagnostic': {
            'qualification_passed':False,
            'scratch_row_fixture':scratch['scratch_row_fixture'],
            'reached_prepare':scratch['reached_prepare'],
            'full_converter_returned':scratch['full_converter_returned'],
            'boundary':scratch['converter_entry'],
            'limits':scratch['limits'],
        },
        'converter_native_task_comparison': {
            'qualification_passed':False,
            'same_diagnostic_code_and_return':True,
            'candidate_boundary':native_task['converter_entry'],
            'stock_boundary':stock_control['converter_entry'],
            'declared_task':native_task['declared_native_task'],
            'stock_original_job_bytes':stock_control['original_job_bytes'],
            'scope':'The same nonfatal diagnostic boundary on shared declared metadata; neither converter reaches Prepare. This is not complete stock/candidate equivalence.',
        },
        'converter_logger_diagnostic': {
            'qualification_passed':False,
            'boundary':logger_result,
            'diagnostic_control':logger_control['diagnostic_control'],
            'scope':'Original muted logger returns; original status4 remains preserved. The converter stops at missing runtime halfword0xa1c18188 before Prepare.',
        },
        'processing_table_comparison':{
            'qualification_passed':False,'reached_prepare':True,
            'candidate_boundary':processing['converter_entry'],
            'stock_boundary':processing_stock['converter_entry'],
            'producer':tables,
            'scope':'Original producer matches an independent Q8 oracle for69 records. Both job routes reach Prepare, then stop at the same callback read through missing OUTER+4. Full converter returns remain unproven.'},
        'live_myset_diagnostic':live_message,
        'test_plan':{'source':str(TEST_PLAN.relative_to(ROOT)),'sha256':sha(TEST_PLAN.read_bytes()),
                     'candidate_delivery_path_proven':False,'physical_recovery_proven':False},
        'completion_context_qualification':completion['native_completion_context'],
        'complete_stock_wb_control':completion_stock['stock_wb_control'],
        'connected_configuration_scope':{'full_converter_and_wb_cases':reports['converter']['cases'],
            'configuration_complete':False,'boundary':'0x60134383',
            'scope':'Both command22 A/B converters return with verified WB and restored source shifts. The subsequent same-job native color configuration stops at an unsupported opcode; no JPEG or full connected pipeline is proved.'},
        'myset_latest_boundary':{'pc':defaults_join['stop_pc'],'fault':defaults_join['fault'],
            'current_raw':defaults_join['current_raw'],'active_raw':defaults_join['active_raw'],
            'held26':defaults_join['exposure_semaphore_held'],'core_returned':False,
            'registration_preserved':defaults_join['registration_status']},
        'verified_scope': [
            'Original loader callback with exact modeled NAND bytes and original constructor list',
            'Recipe active at the first tested job, with fixed immutable definitions',
            'Repeated full grain configuration and return to a fresh original configuration in the same companion',
            'Native original settings save plus composed RAM recall and captured image isolation',
            'Relocated A/B color, tone, WB and grain configuration with inactive fallback',
            'Three-component container checksums, complete diff and exact stock restoration',
            'Stock E120 validation-only acceptance and rejection of stale checksum with no storage requests',
            'Six native scratch selector/address/102-byte-clear cases with unchanged guards',
            'Native task-ID query on one declared CPU0 context plus two rejected-context controls',
            'Six sender-envelope/packet/handler-prefix message contracts; queue delivery remains unexecuted',
            'Native muted logger ABI and unmuted formatter-boundary controls',
            'Two original sender packets through exposure initialization, handler prefix and native getter return; no live exposure lock or Myset core',
            'Original368-byte processing-table producer, record-derived Q8 oracle and four native selectors',
            'Original command22 per-handle control-row producer and complete A/B converter/Prepare returns with verified WB shifts',
            'Static original getter/configuration contract for pointer ID243 and cell 0x6003e33c; ownership and physical space remain unproved',
            'Canonical stock configuration control reaches Prepare and preserves stock Main/worker state before the kind0 boundary at 0x60134383',
            'Two-experiment native Myset slot join reaches the actual forward boundary 0x6059cfaf/read 0x618a407c with three returned output copies; queue and core return remain absent',
            'Two native recipe metadata captures use eight Current controls at zero on default records; both A/B converters return before the kind0 boundary at 0x60134383',
            'One diagnostic-reset Myset continuation returns three native output copies with both locks released and stops at driver boundary 0x605b3285; five-visit repeated exposure then reaches driver fault 0x602ca76e/write 0x618717fa',
        ],
        'open_requirements': [
            {'id':'capture_entry','requirement':'Qualify the complete acquisition workflow reaching the tested mode and format cases.'},
            {'id':'myset_ui','requirement':'Complete the original Myset/button or dial recall through exposure and callbacks. After the qualified diagnostic reset and five-visit repeated exposure admission, the native driver faults at 0x602ca76e while writing 0x618717fa. Queue delivery, Core/full return, and hardware RPC remain unqualified.',
             'numeric_boundary':{'stop_pc':'0x602ca76e','fault_address':'0x618717fa','fault_access':'write','visits':5,'subsequent_visits':4,'packet_injections':1,'output_copies':15},
             'diagnostic_reset_qualified':True,'queue_delivered':False,'full_myset_returned':False,
             'repeated_native_exposure_bounded':True,'rpc_contract_pending':True},
            {'id':'parameter_converter','requirement':'Extend complete command22 A/B converter qualification to actual capture command types and full upstream payload/queue construction. OUTER+4 is now proved as a native per-handle control/status-row pointer, not a request buffer.'},
            {'id':'processing_backend','requirement':'Qualify the numeric opcode/ABI needed by same-job kind0 configuration at60134383. Base MN10300 and AM33-2 decoders disagree; exact E120 semantics/FPU-or-UDF handling remain unproved. No guessed numeric result may replace it.'},
            {'id':'input_coverage','requirement':'Qualify the fixed definition tables against the real capture formats, color spaces and calibration inputs.'},
            {'id':'placement','requirement':'Establish physical lifetime, cache visibility and ownership of the extended section.',
             'unresolved_local_literals':18,
             'remaining_breakdown':{'main':6,'resource':11,'component':1},
             'static_pointer_anchor_resolved':1,
             'ownership_proven':False},
            {'id':'camera_version','requirement':'Body is confirmed at 1.2. Establish a verified stock 1.4 baseline or qualify a separate 1.2 port.'},
            {'id':'mode_choice','requirement':'Choose donor modes and check their use in Myset4. Donor effects apply outside Myset too.'},
            {'id':'recovery','requirement':'Establish the reachable update/recovery path and document the remaining failed-boot risk.'},
            {'id':'candidate_delivery','requirement':'Establish an E120-specific procedure for delivering this modified local package. Official stock update support does not establish custom-file transport, same-version reinstall or SD-trigger compatibility.'},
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
        'Die bestandenen Teilnachweise, getrennten Grenzberichte und der Kamera-Testplan '
        'enthalten die geprüften Grenzen und Eingangsannahmen.\n\n'
        'Der korrigierte Ausschnitttest verwendet den nativen Parameterzeiger Job +36. '
        'Die Nullsetzung betrifft Job +5740; das WB-Quellfeld bei Job +5704 bleibt erhalten. '
        'Die frühere Aussage einer WB-Nullsetzung entstand durch die falsche Basis im Test. '
        'Speicherweg und Verbraucher wurden mit der richtigen Basis erneut erfolgreich geprüft.\n\n'
        'Der vollständige Konverter erreicht mit diesen teilweise vergifteten Metadaten einen '
        'nicht unterstützten Prozessorbefehl bei 0x6013424a. Er erreicht Prepare nicht. '
        'converter-boundary.json ist ein abgeschlossener Diagnoseversuch, kein bestandener '
        'Gesamtablauf und kein Nachweis eines Firmwarefehlers.\n\n'
        'Die zusätzliche Kontrolle führt den originalen Reset von Metadaten +18598 aus. '
        'Damit entfällt der unbekannte Befehl auf diesem deaktivierten Pfad. Native WB-Basiswerte '
        'und Matrix werden erzeugt; der nächste Stopp liegt beim Scratch-Schreibzugriff auf '
        '0x61892ed8. Auch diese Kontrolle erreicht Prepare nicht. Ihr Bericht steht in '
        'converter-reset-boundary.json.\n\n'
        'Sechs originale Adress-/Löschproben bestätigen drei Auswahlbereiche mit je zwei '
        '102-Byte-Zeilen. Die Fortsetzung mit genau der ausgewählten Zeile lässt die '
        'Randmarkierungen unverändert und stoppt bei einer noch unqualifizierten Task-ID-'
        'Abfrage aus 0x60509b6c. Es wird kein Ergebnis für diesen Aufrufer geliefert. '
        'Auch diese Probe erreicht Prepare nicht. Ihre physische Speicherzuordnung und '
        'Nebenläufigkeit bleiben offen.\n\n'
        'Die Task-ID-Abfrage führt jetzt Originalcode auf deklarierten CPU0-Eingängen aus. '
        'Zwei unzulässige Kontexte werden mit unverändertem Ausgabeziel abgewiesen. '
        'Sowohl der Kandidat als auch bytegenaue Originalfirmware mit ursprünglicher Jobgröße '
        'erreichen danach den gleichen nichtfatalen Diagnoseaufruf 0x08010004. Das belegt die '
        'gemeinsame Grenze dieses Laboreingangs, keine vollständige Gleichheit und keinen '
        'fertigen Konverterlauf.\n\n'
        'Der zusätzliche Myset-Nachrichtentest prüft sechs deklarierte Quellfälle: '
        'Originalsender, 40-Byte-Paket mit Randmarkierungen, 16-Byte-Envelope für Queue101/Typ0x400 '
        'und originaler Empfängerprefix. Queue-Zustellung, vollständiger Handler und Myset-Rückkehr '
        'wurden dabei nicht ausgeführt.\n\n'
        'Drei native Logger-Rückkehrproben und die unmuted Gegenprobe sind geprüft. '
        'Die Konverter-Fortsetzung führt den bekannten Diagnoseaufruf nativ aus und erhält '
        'dessen ursprünglichen Status4. Sie stoppt anschließend beim noch fehlenden '
        'Laufzeit-Halfword0xa1c18188 vor Prepare. Die Diagnoseunterdrückung ist ein expliziter '
        'Laborzustand und kein behaupteter Kamera-Startdefault.\n\n'
        'Zwei Senderpakete sind außerdem an den initialisierten Belichtungszustand angeschlossen. '
        'Der ursprüngliche Getter kehrt jeweils mit erhaltenem ABI zurück. Eine laufende '
        'Belichtungssperre und der vollständige Myset-Core wurden dabei nicht betreten.\n\n'
        'Der nächste verbundene Lauf betritt den ursprünglichen UI-Core und die Belichtung '
        'mit dem erzeugten Paket. Semaphore26 bleibt am nächsten fehlenden Snapshot-Lesezugriff '
        '618a9e4a gehalten. Current enthält Rohmodus2, ACTIVE Rohmodus0; der Core kehrt nicht zurück.\n\n'
        'Die kanonische Stock-Kontrolle erreicht inzwischen Prepare und den vollständigen '
        'Konverter, hält Main-/Worker-Bytes unverändert und stoppt erst bei der anschließenden '
        'kind0-Konfiguration bei60134383. Das ist eine Stock-Kontrolle, kein vollständiger '
        'Konfigurations- oder Aufnahmeerfolg.\n\n'
        'Der neueste native Myset-Slot-Anschluss ist auf zwei Experimente begrenzt. Drei '
        'native Ausgabekopien kehren zurück; die injizierte Expositionsfortsetzung stoppt '
        'am tatsächlichen Vorwärtsrand 6059cfaf beim Lesen 618a407c. Queue-Zustellung, '
        'Core-Rückkehr und Myset-Erfolg bleiben ausdrücklich unbewiesen.\n\n'
        'Die anschließende Diagnosekontrolle setzt den nativen Flag-Zustand auf 0000 zurück '
        'und initialisiert den Take-Marker. Eine begrenzte native Fortsetzung liefert erneut '
        'drei Ausgabekopien, gibt beide Sperren frei und erreicht den Driver-Rand 605b3285 '
        'ohne Fault. Queue-Zustellung, Core-Rückkehr und vollständiger Myset-Erfolg bleiben '
        'offen. Die wiederholte native Expositionsprobe lässt fünf Besuche desselben '
        'Treibereinstiegs zu (vier nachfolgende Einzelschritte, eine Paket-Injektion) und '
        'liefert 15 originale Ausgabekopien. Beide Sperren bleiben frei; der nächste echte '
        'Rand ist ein nativer Schreibfehler bei 602ca76e auf 618717fa. Eine erfolgreiche '
        'RPC-/Queue-Fortsetzung und die vollständige Myset-Rückkehr sind nicht qualifiziert.\n\n'
        'Zwei native Metadatenaufnahmen schreiben die acht geprüften Current-Steuerwerte '
        'bei Default-Records sämtlich als0. Beide A/B-Konverter kehren vollständig zurück, '
        'bevor die anschließende kind0-Konfiguration bei60134383 stoppt. Das qualifiziert '
        'die Producer- und Konvertergrenze, nicht den vollständigen Aufnahmeweg.\n\n'
        'Der originale Verarbeitungstabellen-Erzeuger berechnet368 Bytes aus69 Records. '
        'Ergebnis und Randmarkierungen bestehen eine unabhängige Q8-Prüfung. Damit erreichen '
        'Originalfirmware und Kandidat erstmals die echte Prepare-Aufrufstelle. Beide stoppen '
        'danach im gleichen Callback durch einen fehlenden Kontextzeiger OUTER+4. '
        'Der vollständige Aufnahme-/Konverterablauf bleibt offen.\n\n'
        'Der Kamera-Testplan trennt Vorabbedingungen, spätere Hardwarebeobachtungen und '
        'fotografische Abstimmung. Ein E120-Ladeweg für das modifizierte lokale Paket ist '
        'weiterhin nicht belegt; normale Herstellerupdates allein ersetzen diesen Nachweis nicht.\n\n'
        'Der originale Command22-Empfängertail erzeugt jetzt OUTER+4 aus einem tatsächlich '
        'allozierten Aufnahme-Handle. Das Feld zeigt auf einen 8-Byte-Kontroll-/Statusdatensatz; '
        'die frühere Request-Puffer-Deutung war nicht belegt. Beide A/B-Konverter und Prepare '
        'kehren mit0 zurück. Rezept-WB-Gains und Wiederherstellung der Quell-Shifts bestehen.\n\n'
        'Die anschließende gemeinsame Konfiguration auf denselben Jobs stoppt für A und B '
        'bei60134383. Eine alternative AM33-2-Disassembly nennt FADD; tatsächliche E120-'
        'Semantik und numerisches ABI sind damit nicht bewiesen. Es wird weder ein '
        'Konvertierungsergebnis noch ein NOP eingesetzt. Die vollständige gekoppelte '
        'Verarbeitung und Pixelwirkung bleiben offen.\n\n'
        'Die UI-Fortsetzung nutzt zusätzlich die zuvor qualifizierte Snapshot-Clear-Wirkung '
        'und den originalen Default-Erzeuger für den bereits unregistrierten Softwarefall. '
        'Die Registrierung bleibt0. Der nächste echte Read liegt bei618a8028, Semaphore26 '
        'bleibt gehalten und der Core kehrt nicht zurück.\n\n'
        'Die aktuelle Variante verwendet feste Definitionen und berechnet die unterstützten Grainy-Film-'
        'Konfigurationen für jede Anfrage vollständig neu. Das erste getestete Rezeptbild ist damit bereits '
        'aktiv. Die Auswirkung dieser Neuberechnung auf Geschwindigkeit und die vollständige reale Aufnahme '
        'stehen noch zur Prüfung an.\n\n'
        'Die Spender-Modi sind vorläufig. Ihr Look gilt auch bei direkter Auswahl. '
        'Eine identische Spender-Wahl in Myset4 würde dessen Bildwirkung mit ändern.\n\n'
        'manifest.json bindet den vollständigen Kandidaten an Dateihashes, alle geänderten Main-Spannen '
        'und die verwendeten Quellstände. Die offenen Voraussetzungen für einen Kameratest stehen unter '
        'open_requirements. Der statische Original-Getter ist für Kennung243 und die Zelle 0x6003e33c '
        'gebunden; daraus folgt weder Eigentum noch physischer Freiraum. Es bleiben 18 lokale '
        'Platzierungsreferenzen offen (6 Main, 11 Ressourcen, 1 Component-101). Der Teststand verwendet technische Testwerte. Die fotografische Abstimmung folgt '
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
    # Keep the delivered README current and compact; detailed chronology remains in the evidence files.
    readme = (
        '# E120 Rezept-Review\n\n'
        'Dieser Review ist ein unveröffentlichtes Laborartefakt. Es gab keinen Kamera- oder '
        'USB/SD-Zugriff, keinen Flash- und keinen Hardwaretest. Der Kandidat bleibt an die '
        'unveränderte Identität der geprüften Main-/Containerdaten gebunden. Er enthält zwei '
        'feste technische Rezeptdefinitionen, keine abgestimmten Fuji-Looks.\n\n'
        'Die A/B-Konverter erreichen mit WB-Quellshift-Wiederherstellung vollständig Prepare. '
        'Vier isolierte native Gruppen für Farbe, Ton, Weißabgleich und Körnung sind geprüft. '
        'Die gekoppelte kind0-Konfiguration stoppt bei 0x60134383. Die kanonische Stock-Kontrolle '
        'und die nativen Metadaten-Controls bestätigen Konverter-/Producer-Grenzen, aber keinen '
        'vollständigen Aufnahmeweg oder Pixeloutput.\n\n'
        'Der neueste Myset-Pfad besucht den Treibereinstieg fünfmal, mit vier nachfolgenden '
        'Einzelschritten, einer Paket-Injektion und 15 nativen Ausgabekopien. Beide Sperren sind '
        'frei. Die native Grenze ist ein Schreibfehler bei 0x602ca76e auf 0x618717fa; Queue, '
        'Core-Rückkehr und vollständiger Myset-Erfolg sind nicht belegt.\n\n'
        '18 Platzierungsreferenzen bleiben offen: 6 Main, 11 Ressourcen und 1 Component-101. '
        'Keine physische Eigentums- oder Freiraumbehauptung folgt aus den statischen Ankern. Der '
        'Körper ist auf Firmware 1.2 bestätigt, die Laborbasis ist E120 1.4. Delivery, Recovery '
        'und ein sicherer Rückweg bleiben offen; historische E120-Modifikationspräzedenz und '
        'SD-Muster ersetzen keinen E120-spezifischen Nachweis.\n\n'
        'Das Manifest bewahrt die historischen Boundary-Reports und ihre Source-Hashes. Review-'
        'Reproduktion:\n\n'
        '```sh\n'
        'PYTHONPATH=. python3 -m e120_lab.oem_review \\\n'
        '  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \\\n'
        '  --out generated/E120-OEM-Review-fb6b2320ee2e-parallel-final\n'
        '```\n\n'
        'Die unabhängige native Laufzeitprüfung ist in den gebundenen Evidence-Reports und '
        'ihren Source-Hashes dokumentiert; sie wird nicht durch diesen Review erneut ausgeführt.\n'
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
