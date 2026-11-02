"""Bound native 102-byte converter scratch rows, then one reset-path continuation. MIT."""
import argparse
import json
import struct
from pathlib import Path
from unittest.mock import patch

from e120_lab import oem_converter_reset as reset, pipeline_probe
from e120_lab.current_settings import invoke
from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, ENGINE, SAVED, SP, Region
from e120_lab.runtime import E120State
import penf_emulator

SCRATCH = 0x61892D40
STRIDE = 102
GETTER = 0x604FF073
CALCULATE = 0x604FEDFC
CLEAR = 0x47001D97
RETURN = 0x604FEE31
CONTEXT, META, PARAMETERS = 0x1BC20000, 0x1BC10000, 0x1BC00000
GUARD = bytes([0xA5])*16


def layout(image):
    helpers, _ = pipeline_probe.load_helpers(image)
    rows = []
    for context_value, selector in ((19, 0), (16, 1), (0, 2)):
        for channel in (0, 1):
            expected = SCRATCH + selector*204 + channel*STRIDE
            s = E120State(image, GETTER, 0, 0, regions=[
                Region('helpers', pipeline_probe.HELPER_ADDRESS, helpers, 'rx')])
            s.ram('context_input', CONTEXT, bytes(288), aliases=False)
            s.ram('metadata_input', META, bytes([0xA5])*18600, aliases=False)
            s.ram('parameter_output', PARAMETERS, bytes([0xA5])*64, aliases=False)
            s.ram('selected_scratch_row_with_guards', expected-16,
                  GUARD+bytes([0xA5])*STRIDE+GUARD, aliases=False)
            s.write(CONTEXT+24, struct.pack('<I', context_value))
            selected, _ = invoke(s, GETTER, 0, 0, {'a0':CONTEXT})
            require(selected == selector, 'Native context selector differs')
            s.write(META+6092, struct.pack('<H', 128))
            s.write(META+2384, bytes(2))
            s.write(META+18562, bytes(1))
            s.write(SP+16, struct.pack('<I', CONTEXT))
            s.regs = dict(SAVED, pc=CALCULATE, sp=SP, psw=0x800,
                          d2=channel, a2=PARAMETERS, a3=META)
            result = s.run({CLEAR}, limit=1000)
            require(result['status'] == 'breakpoint' and s.regs['pc'] == CLEAR
                    and s.regs['a0'] == expected and s.regs['d0'] == 0
                    and s.regs['d1'] == STRIDE and s.regs['mdr'] == RETURN,
                    'Original scratch address or clear arguments differ')
            result = s.run({RETURN}, limit=1000)
            require(result['status'] == 'breakpoint' and s.regs['pc'] == RETURN
                    and s.regs['sp'] == SP
                    and s.read(expected, STRIDE) == bytes(STRIDE)
                    and s.read(expected-16, 16) == GUARD
                    and s.read(expected+STRIDE, 16) == GUARD,
                    'Original clear changed guards, missed row bytes or changed stack')
            rows.append(dict(context_value=context_value, native_selector=selected,
                             channel=channel, address=hex(expected), bytes=STRIDE,
                             native_clear_returned=True, guards_unchanged=True))
    return dict(passed=True, main_sha256=sha(image), rows=rows,
                logical_extent=[hex(SCRATCH), hex(SCRATCH+612)],
                physical_ownership_proven=False,
                limits=['Six native address/clear cases, not a physical allocation or concurrency proof.',
                        'Channels 0/1 are declared inputs; the complete converter call at 0x604f2a7a supplies channel0.'])


def continuation(stock, output):
    original = reset.front.fixture.Harness
    original_drive = reset.front.drive
    instances = []
    address = SCRATCH+2*204  # Getter(default context+24=0) ->2, original caller ->channel0.

    class ScratchHarness(original):
        def __init__(self, image, directory):
            super().__init__(image, directory)
            require(self.s.read(reset.front.fixture.cap.OUTER+24, 4) == bytes(4),
                    'Full fixture context selector input changed')
            require(not any(r.address < address+STRIDE+16 and address-16 < r.address+len(r.data)
                            for r in self.s.regions), 'Scratch fixture overlaps existing state')
            self.s.ram('declared_converter_scratch_row', address-16,
                       GUARD+bytes([0xA5])*STRIDE+GUARD, aliases=False)
            instances.append(self)

    def bounded_drive(h, entry, mask, frame, registers, stops=()):
        start, event_start = h.s.steps, len(h.s.events)
        try:
            return original_drive(h, entry, mask, frame, registers, stops)
        except ValueError as error:
            # The old driver raises for task-ID callers outside its one
            # diagnostic model. Preserve that stop and its registers, with
            # no task result supplied and no execution beyond the boundary.
            require(str(error) == 'Unexpected task-ID query'
                    and entry == reset.front.CONVERTER
                    and h.s.regs['pc'] == reset.front.cache.TASK,
                    f'Unexpected continuation failure: {error}')
            return dict(entry=hex(entry), status='unmodeled_service',
                pc=hex(h.s.regs['pc']), fault=None, steps=h.s.steps-start,
                returned=False, return_d0=h.s.regs['d0'],
                task_models=[dict(entry=event['entry'], return_pc='0x604f0526', task=7)
                             for event in h.s.events[event_start:]
                             if event.get('kind') == 'model'
                             and event.get('entry') == hex(reset.front.cache.TASK)],
                boundary_registers={name:hex(h.s.regs[name]) for name in
                                    ('d0','d1','a0','a1','sp','mdr')})

    with patch.object(reset.front.fixture, 'Harness', ScratchHarness), \
            patch.object(reset.front, 'drive', bounded_drive):
        report = reset.run(stock, output)
    require(len(instances) == 1, 'Unexpected number of continuation contexts')
    s = instances[0].s
    require(s.read(address-16, 16) == GUARD and s.read(address+STRIDE, 16) == GUARD,
            'Full converter changed scratch guards')
    report['scratch_row_fixture'] = dict(address=hex(address), bytes=STRIDE,
        context_value=0, selector=2, channel=0, guards_unchanged=True,
        final_bytes=s.read(address, STRIDE).hex())
    report['limits'].append('Only selected row0 for native selector2 is mapped with guards; the physical global table and concurrent use remain unqualified.')
    report['source_sha256'][str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__).read_bytes())
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock', 'out', 'engine', 'manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--continue-converter', action='store_true')
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh output directory')
    engine = args.engine.resolve()
    proof = json.loads(args.manifest.read_text())
    digest, original = sha(engine.read_bytes()), sha(ENGINE.read_bytes())
    require(engine != ENGINE.resolve() and digest == proof['output_sha256']
            and original == proof['stock_engine_sha256'], 'Engine identity differs')
    stock = args.stock.read_bytes()
    _, blocks = select_e120(stock)
    with patch.object(penf_emulator, 'ENGINE', engine):
        report = layout(blocks[0].payload)
        report['stock_sha256'] = sha(stock)
        report['source_sha256'] = {str(Path(__file__).relative_to(ROOT)):sha(Path(__file__).read_bytes()),
                                  str(engine.relative_to(ROOT)):digest}
        args.out.mkdir(parents=True)
        (args.out/'layout.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'native_layout_cases':len(report['rows']), 'passed':report['passed']}), flush=True)
        if args.continue_converter:
            continued = continuation(stock, args.out/'converter')
            print(json.dumps({key:continued[key] for key in
                              ('probe_completed', 'reached_prepare', 'full_converter_returned')}))
    require(sha(engine.read_bytes()) == digest and sha(ENGINE.read_bytes()) == original,
            'Engine changed')


if __name__ == '__main__':
    main()
