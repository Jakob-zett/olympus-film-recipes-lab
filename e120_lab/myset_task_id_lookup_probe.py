"""Join the qualified ROM task-ID writer to one exact cloned native wait. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import myset_journal_lookup_probe as lookup
from e120_lab import task_header_id as header
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.runtime import E120State


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    qualification_path = ROOT/'e120_lab/evidence/task-header-id.json'
    qualification = json.loads(qualification_path.read_text())
    for name, expected in qualification['source_sha256'].items():
        require(sha((ROOT/name).read_bytes()) == expected, f'Stale task-writer source: {name}')
    require(qualification['passed'] and not qualification['full_task_startup_proven'],
            'Task writer qualification scope changed')
    original = E120State.run
    joined = []

    def with_header(state, hooks, limit=200000):
        if ((state.regs.get('pc'), state.regs.get('d0'), state.regs.get('mdr')) ==
                (lookup.WAIT, 54, lookup.WAIT_RETURN)):
            require(not joined, 'More than one cloned wait entry')
            before = dict(state.regs)
            proof = header.initialize(state, image)
            require(state.regs == before and proof['caller_registers_preserved'] and
                    proof['stack_preserved'], 'Task writer changed the wait entry ABI')
            joined.append(proof)
        return original(state, hooks, limit)

    with patch.object(E120State, 'run', with_header):
        report = lookup.run(stock)
    require(len(joined) == 1 and report['original_snapshot_unchanged'],
            'Task writer did not join exactly one preserved clone')
    report['native_task_id_writer'] = joined[0]
    report['native_wait_only_instructions'] = report['wait_steps']-joined[0]['writer_native_instructions']
    report['extra_region_from_native_producer'] = dict(address='0x618022d0', bytes=2,
        name='task_header_id_output', value='0100', readable_only_after_native_write=True)
    report['full_task_startup_proven'] = False
    report['continuation'] = 'myset-task-id-lookup-v1'
    report['limits'] = [
        'The initial clone matches the captured native wait exactly; only then a qualified per-record writer adds task+16.',
        'Binder, ROM-input prefix, ADD28 and writer are declared excerpt composition, not a replay of the task constructor or scheduler.',
        'The extra two-byte region is produced by original code from original ROM record1, not a host-written ID.',
        'No semaphore object/count, acknowledgement, queue or reply result is supplied; CPU0/task fixtures remain laboratory inputs.',
    ]
    for path in (Path(__file__), qualification_path):
        report['source_sha256'][str(path.relative_to(ROOT))] = sha(path.read_bytes())
    report['source_sha256'].update(qualification['source_sha256'])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    result = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(passed=result['passed'], status=result['wait_result']['status'],
        pc=result['wait_registers']['pc'], fault=result['wait_result']['fault'],
        native_wait_only_instructions=result['native_wait_only_instructions'],
        original_snapshot_unchanged=result['original_snapshot_unchanged'])))


if __name__ == '__main__':
    main()
