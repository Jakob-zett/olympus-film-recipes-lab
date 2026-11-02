"""Run the same declared converter fixture with byte-exact stock code and original job size. MIT."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_task_probe as task
from e120_lab.lab import ROOT, require, sha, select_e120
from e120_lab.native_probe import BASE, CALLER, ENGINE
import penf_emulator


def run(stock, output):
    front = task.scratch.reset.front
    original_harness = front.fixture.Harness
    original_invoke = front.life.invoke
    original_heap = front.life.Heap
    instances, jobs = [], []

    class StockHeap(original_heap):
        def __init__(self, job_bytes, *args, **kwargs):
            require(job_bytes in (front.life.JOB_BYTES, front.life.JOB_BYTES+32),
                    'Unexpected stock-control heap request')
            super().__init__(front.life.JOB_BYTES, *args, **kwargs)

    class ObservedHarness(original_harness):
        def __init__(self, image, directory):
            super().__init__(image, directory)
            instances.append(self)

    def observed_invoke(state, heap, entry, mask, frame, registers):
        result = original_invoke(state, heap, entry, mask, frame, registers)
        if entry == front.life.CREATE:
            require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER+7,
                    'Stock constructor did not return')
            count = int.from_bytes(state.read(front.life.JOB+12182, 2), 'little')
            jobs.append(dict(key=state.read(front.life.JOB+12176, 4),
                             workers=state.read(front.life.JOB+11852, count*12)))
        return result

    def control_requirement(condition, message):
        # Only the two candidate-specific test expectations differ. Original
        # firmware instructions, return values and failure checks still run.
        if message == 'Original header fields differ from inspected operands':
            require(len(instances) == 1, 'Unexpected stock-control context count')
            header = instances[0].s.read(front.life.HEADER, 32)
            require(header[8:12] == bytes.fromhex('00000200') and header[19] == 1
                    and int.from_bytes(header[:4], 'little') == 0x604F3E0F,
                    'Stock header mode/size/callback differs')
        elif message == 'Front converter changed early constructor key or worker list':
            require(len(jobs) == 1 and jobs[0]['key'] == (2).to_bytes(4,'little'),
                    'Stock early constructor key differs')
            state = instances[0].s
            require(state.read(front.life.JOB+12176, 4) == jobs[0]['key']
                    and state.read(front.life.JOB+11852, len(jobs[0]['workers'])) == jobs[0]['workers'],
                    'Stock converter changed constructor key or worker list')
        else:
            require(condition, message)

    with patch.object(front.fixture, 'Harness', ObservedHarness), \
            patch.object(front.life, 'Heap', StockHeap), \
            patch.object(front.life, 'invoke', observed_invoke), \
            patch.object(front.link, 'candidate', lambda image,built:image), \
            patch.object(front, 'require', control_requirement):
        report = task.continuation(stock, output)
    require(report['candidate_main_sha256'] == report['main_sha256'],
            'Stock control accidentally used modified firmware')
    require(len(instances) == 1 and instances[0].heap.attempts[0]['bytes'] == front.life.JOB_BYTES,
            'Stock control changed original allocation size')
    report['byte_exact_stock_control'] = True
    report['original_job_bytes'] = front.life.JOB_BYTES
    report['stock_constructor_key'] = 2
    report['limits'].append('Stock control changes only laboratory expectations: exact original Main, original heap size, raw2 header key and independent worker-list preservation checks. The native converter/metadata inputs are otherwise shared.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock','out','engine','manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output directory')
    engine = args.engine.resolve()
    proof = json.loads(args.manifest.read_text())
    digest, original = sha(engine.read_bytes()), sha(ENGINE.read_bytes())
    require(engine != ENGINE.resolve() and digest == proof['output_sha256']
            and original == proof['stock_engine_sha256'], 'Engine identity differs')
    with patch.object(penf_emulator, 'ENGINE', engine):
        report = run(args.stock.read_bytes(), args.out)
    require(sha(engine.read_bytes()) == digest and sha(ENGINE.read_bytes()) == original, 'Engine changed')
    print(json.dumps({key:report[key] for key in
                      ('probe_completed','reached_prepare','full_converter_returned','byte_exact_stock_control')}))


if __name__ == '__main__':
    main()
