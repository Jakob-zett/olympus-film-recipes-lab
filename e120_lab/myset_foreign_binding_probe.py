"""Admit one native foreign-config binding, leaving its live inbox unknown. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import myset_task_id_lookup_probe as task_lookup
from e120_lab import foreign_cpu_startup as foreign
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.runtime import E120State


def run(stock):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    qualification_path = ROOT/'e120_lab/evidence/foreign-cpu-startup.json'
    qualification = json.loads(qualification_path.read_text())
    require(qualification['passed'] and not qualification['live_peer_lifecycle_proven'],
            'Foreign startup scope changed')
    for name, expected in qualification['source_sha256'].items():
        require(sha((ROOT/name).read_bytes()) == expected, f'Stale foreign source: {name}')
    original = E120State.run
    bindings = []

    def with_binding(state, hooks, limit=200000):
        if ((state.regs.get('pc'), state.regs.get('d0'), state.regs.get('mdr')) ==
                (0x60069606, 54, 0x602CA79A)):
            require(not bindings, 'More than one cloned wait')
            bindings.append(foreign.initialize_binding(state, image, cpu=1))
        return original(state, hooks, limit)

    with patch.object(E120State, 'run', with_binding):
        report = task_lookup.run(stock)
    require(len(bindings) == 1 and report['original_snapshot_unchanged'],
            'Foreign binding changed the original state')
    report['native_foreign_binding'] = bindings[0]
    report['continuation'] = 'myset-foreign-binding-v1'
    report['live_inbox_contents_supplied'] = False
    report['live_peer_lifecycle_proven'] = False
    report['limits'] = [
        'The clone first matches the complete captured wait, then receives the qualified task-ID output and one native CPU1 binding.',
        'The config pointer comes from the guarded CPU1 startup excerpt, not the CPU0 binder or an inferred address stride.',
        'Only four binding bytes are transferred. Neither conditional startup-FF inbox data nor a live peer state is supplied.',
        'Common CPU initialization, gate admission, scheduler, semaphore count, reply and queue delivery remain unqualified.',
    ]
    report['source_sha256'].update(qualification['source_sha256'])
    for path in (Path(__file__), qualification_path):
        report['source_sha256'][str(path.relative_to(ROOT))] = sha(path.read_bytes())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output path')
    report = run(args.stock.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(status=report['wait_result']['status'], pc=report['wait_registers']['pc'],
                         fault=report['wait_result']['fault'], original_preserved=report['original_snapshot_unchanged'],
                         live_inbox_contents_supplied=False)))


if __name__ == '__main__':
    main()
