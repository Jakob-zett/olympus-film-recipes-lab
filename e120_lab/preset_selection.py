"""Native selected-source lifetime and automatic metadata-entry recipe capture. MIT.

The selection API is not a menu or persistent bank. Original producer excerpts
execute around the new entry hook; the full shutter/capture path remains open.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,SP,SAVED,Region,ENGINE
from e120_lab import image_job_bridge as bridge,capture_recipe as capture,capture_handles as handles
from e120_lab import preset_publication as pub,preset_transport as pt,preset_layout as layout
from e120_lab import preset_bind as build_tools,job_owned_preset as own,job_lifecycle as life
from e120_lab import mode_capture as mode,art_variant,pipeline_probe as p
from e120_lab.initialization_probe import startup_data

CODE,SETTINGS = 0x1C880000,0x1C8A0000
ASM = ROOT/'e120_lab/asm/preset_selection.s'
CODE_SHA = '99d1ef8e13ec06243e32c98775a705faa31b514424f420ef6201cbf23c112ca2'
SITES = ((0x6029C270,'selection_setter_hook',bytes.fromhex('878e1cf1e2')),
         (0x60237CE2,'selection_producer_hook',bytes.fromhex('4214431871')))


def build(image,directory):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    previous = bridge.build(image,directory/'previous')
    target = directory/'selection';target.mkdir()
    cap = previous[0]
    definitions = dict(capture_registry=capture.REGISTRY,
        validate_source=cap[0][2]['validate_source'],image_registry_entry=cap[2]['registry_entry'],
        image_recipe_bind=cap[2]['image_recipe_bind'],native_acquire=0x604831A1,native_release=0x604831AB,
        native_public_set=0x6029C270,native_public_get=0x6029C1EF,native_metadata_get=handles.GET,
        native_record_get=0x60076B84,native_setter_resume=0x6029C275,native_producer_resume=0x60237CE7)
    for command in ([str(build_tools.AS),'-o','selection.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={CODE:#x}','--entry=preset_select',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','selection.elf','selection.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','selection.elf','selection.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    listing = subprocess.check_output([str(build_tools.NM),'-n','selection.elf'],cwd=target,text=True)
    symbols = {r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split()) == 3}
    code = (target/'selection.bin').read_bytes()
    require(sha(code) == CODE_SHA,f'Unreviewed selection code: {len(code)} bytes, {sha(code)}')
    return previous,code,symbols


def candidate(image,built):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    previous,code,symbols = built
    require(sha(code) == CODE_SHA,'Unreviewed selection code')
    out = bytearray(bridge.candidate(image,previous))
    for at,name,expected in SITES:
        require(out[at-BASE:at-BASE+len(expected)] == expected,'Selection hook prefix differs or overlaps')
        require(CODE <= symbols[name] < CODE+len(code),'Selection entry escapes own code')
        out[at-BASE:at-BASE+5] = b'\xdc'+struct.pack('<i',symbols[name]-at)
    return bytes(out)


class Harness(bridge.Harness):
    def __init__(self,image,built):
        super().__init__(image,built[0])
        self.selection_symbols = built[2]
        self.s.write(BASE,candidate(image,built))
        self.s.regions.append(Region('selection_and_capture_code',CODE,built[1],'rx'))
        # Only the reviewed ordinary-branch byte is readable. The full settings
        # structure and omitted producer body are deliberately not invented.
        self.s.ram('ordinary_settings_guard',SETTINGS+1806,b'\x00',aliases=False)

    def selection(self):
        return struct.unpack('<3I',self.s.read(getattr(self,'registry',capture.REGISTRY)+4,12))

    def select_source(self,owner=pub.OWNER):
        self.call(self.selection_symbols['preset_select'],0xF0,64,{'a0':owner})
        return self.s.regs['d0']

    def capture_selected(self,row):
        s = self.s
        before = s.read(row['pointer'],handles.BLOCK_BYTES)
        s.write(handles.HANDLE_ARGUMENT,struct.pack('<I',row['handle']))
        s.regs = dict(SAVED,pc=0x60237CE2,sp=self.stack,psw=0x800,d0=0,a0=SETTINGS,a1=handles.HANDLE_ARGUMENT)
        self.drive(None,{0x60237CF1})
        require(s.regs['sp'] == self.stack and pub.word(s,self.stack+16) == row['pointer'],
                'Original producer entrance lost image metadata')
        s.regs['pc'] = mode.PRODUCER
        self.drive(None,{mode.PRODUCER_END})
        raw = s.read(row['pointer']+18475,1)[0]
        expected = bytearray(before);expected[18475] = raw
        require(s.regs['sp'] == self.stack and s.read(row['pointer'],handles.BLOCK_BYTES) == expected,
                'Selected capture changed undeclared metadata bytes')
        variant = art_variant.capture(self,row)
        return dict(handle=row['handle'],raw_mode=raw,variant=variant,
                    association=list(self.association(row['handle'])),explicit_bind_call=False)

    def stock_set(self,prop,value):
        self.call(0x6029C270,0xE0,16,{'d0':prop,'d1':value})
        require(self.s.regs['d0'] == prop,'Original public setter failed')


def run(stock,directory):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = build(image,directory)
    h = Harness(image,built);s = h.s
    print('Selection/capture hooks installed in shared native state.',flush=True)
    protected = {k:s.read(h.records[k][0],h.records[k][1]) for k in (0x9481,0x44C1)}
    require(h.select_source() == 0x9EC2 and pub.users(s) == 0 and h.selection() == (0,0,0),
            'An unpublished source was accepted')
    helpers,_ = p.load_helpers(image);runtime,_ = startup_data(image)
    presets = (pt.WitnessPreset('selected-A',((0,'s',17),),(-2,3)),
               pt.WitnessPreset('selected-B',((0,'s',-17),),(1,-1)))
    bindings = [pt.prepare(image,helpers,runtime,x,0,0x200,i) for i,x in enumerate(presets)]
    bindings[1]['tone'] = struct.pack('<256H',*(v+min(v,1023-v)//16
                         for v in struct.unpack('<256H',bindings[1]['tone'])))
    _,source_a = h.stage(bindings[0],presets[0],256)
    slot_a = pub.word(s,pub.OWNER+pt.SOURCE_CURRENT)
    wb = s.read(slot_a+136,1)
    s.write(slot_a+136,b'\x08')
    require(h.select_source() == 0x9EC2 and pub.users(s) == 0 and h.selection() == (0,0,0),
            'Invalid selection reached public mode changes or retained a source')
    s.write(slot_a+136,wb)
    s.write(pub.OWNER+pt.SOURCE_USERS,b'\xff\xff')
    require(h.select_source() == 0x9EC2 and pub.users(s) == 65535 and h.selection() == (0,0,0) and
            s.regs['psw'] & 0x800,'Selection overflowed a full source counter or lost IRQ state')
    s.write(pub.OWNER+pt.SOURCE_USERS,bytes(2))
    h.call(h.selection_symbols['preset_select'],0xF0,64,{'a0':pub.OWNER},psw=0)
    require(s.regs['d0'] == 0x9EC2 and pub.users(s) == 0 and h.selection() == (0,0,0),
            'IRQ-disabled selection attempted native mode changes')
    for k,data in protected.items():
        require(s.read(h.records[k][0],len(data)) == data,'Rejected selection changed Current mode/variant')
    require(h.select_source() == 0 and h.selection()[0] == pub.OWNER and
            h.selection()[2] == 104 and pub.users(s) == 1,'Selected source was not pinned with ART basis')
    print('Selected source pinned; original base and variant set.',flush=True)
    first = h.allocate()
    first_capture = h.capture_selected(first)
    a = h.association(first['handle'])[1]
    require(a and s.read(a,layout.SIZE) == capture.relocated(source_a,a) and pub.users(s) == 1,
            'Original producer entry did not capture selected recipe A')
    print('Original producer entry captured recipe A without an explicit bind call.',flush=True)
    h.construct_job(first)
    require(h.caller_prepare() == (0,1),'Selected A did not reach original Prepare')
    # The source pin is deliberately released before authoring/publishing B.
    require(h.select_source(0) == 0 and pub.users(s) == 0 and h.selection() == (0,0,0),
            'Selection clear leaked the pinned source')
    _,source_b = h.stage(bindings[1],presets[1],768)
    require(h.select_source() == 0 and pub.users(s) == 1,'Selection B failed')
    second = h.allocate();second_capture = h.capture_selected(second)
    b = h.association(second['handle'])[1]
    require(b != a and s.read(b,layout.SIZE) == capture.relocated(source_b,b) and
            s.read(a,layout.SIZE) == capture.relocated(source_a,a),'Selection B contaminated captured A')
    count = len(h.heap_events)
    h.capture_selected(first)
    require(h.association(first['handle'])[1] == a and len(h.heap_events) == count and
            s.read(a,layout.SIZE) == capture.relocated(source_a,a),'Repeated producer resampled selection')
    cycles = [bridge.check_processing(h,bindings[0],presets[0],256)]
    h.release(first)
    h.construct_job(second);require(h.caller_prepare() == (0,1),'Selected B preparation failed')
    cycles.append(bridge.check_processing(h,bindings[1],presets[1],768))
    h.release(second)
    print('Both automatically captured recipes reached native processing.',flush=True)
    failures = []
    for case in ('allocation_failure','invalid_source','unsupported_settings'):
        row = h.allocate()
        slot = h.selection()[1]
        saved = s.read(slot+136,1)
        if case == 'allocation_failure':h.fail_payload = True
        if case == 'invalid_source':s.write(slot+136,b'\x08')
        if case == 'unsupported_settings':s.write(SETTINGS+1806,b'\x01')
        observed = h.capture_selected(row)
        h.fail_payload = False;s.write(slot+136,saved);s.write(SETTINGS+1806,b'\x00')
        wanted = 0x9EC3 if case == 'allocation_failure' else 0x9EC2
        require(h.association(row['handle'])[1] == 0 and h.association(row['handle'])[3] == wanted and
                pub.users(s) == 1,'Capture failure was not latched or leaked a temporary source reference')
        h.construct_job(row)
        require(h.caller_prepare() == (wanted,0) and own.SNAPSHOT not in h.live,
                'Failed selected recipe silently fell back to stock processing')
        failures.append(dict(case=case,latched_error=hex(wanted),capture=observed,cleanup=h.cleanup_job()))
        h.release(row)
    # Selecting the same original base or changing its variant must disarm.
    for prop,value in ((111,12),(362,1)):
        require(h.select_source() == 0 and pub.users(s) == 1,'Re-arm failed')
        h.stock_set(prop,value)
        require(h.selection() == (0,0,0) and pub.users(s) == 0,'Stock edit retained private selection')
    legacy = h.allocate();legacy_capture = h.capture_selected(legacy)
    require(h.association(legacy['handle'])[1:] == (0,h.association(legacy['handle'])[2],0),
            'Unselected stock capture created a recipe or error')
    h.construct_job(legacy);require(h.caller_prepare() == (0,1),'Unselected stock preparation failed')
    h.cleanup_job();h.release(legacy)
    # Zero grain selects the ordinary basis through the original public setter.
    h.stage(bindings[0],presets[0],0)
    require(h.select_source() == 0 and h.selection()[2] == 3,'Zero-grain basis was not selected')
    plain = h.allocate();plain_capture = h.capture_selected(plain)
    require(plain_capture['raw_mode'] == 3 and h.construct_job(plain) == 3,'Ordinary capture basis differs')
    require(h.caller_prepare() == (0,1),'Ordinary selected recipe preparation failed')
    row,config,_ = h.configure(0,0,0)
    pt.check_color(bytes(524)+config,bindings[0]['raw'],presets[0].edits)
    require(row['tone'] == hex(own.SNAPSHOT+layout.TONE_OFFSET),'Ordinary recipe lost its own tone curve')
    h.cleanup_job();h.release(plain)
    require(h.select_source(0) == 0 and pub.users(s) == 0 and h.live == {pub.OWNER:pub.OWNER_SIZE},
            'Final selection/image/job ownership leaked')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        selection_code_bytes=len(built[1]),selection_code_sha256=sha(built[1]),native_instructions=s.steps,
        captures=[first_capture,second_capture],cycles=cycles,failure_cases=failures,
        stock_edits_disarm=True,unselected_capture=legacy_capture,ordinary_capture=plain_capture,
        direct_per_image_bind_calls=False,selected_source_pinned_between_captures=True,
        rejected_selections=['unpublished_source','invalid_wb','full_source_counter','irq_disabled'],
        rejected_selections_keep_mode_and_variant=True,
        camera_accessed=False,firmware_exported=False,extra_menu_entries=False,persistent_bank=False,
        limits=[
            'Selection is an explicit native API over a laboratory-authored source owner; no new menu or persistent user bank is implemented.',
            'The real producer entry hook plus separate mode/variant excerpts execute. The intervening producer body and all five full callers do not.',
            'Only settings byte +1806 equal to zero is admitted for a new selected capture; other contexts are latched as errors.',
            'Only public setter edits of properties 111 and 362 disarm. Myset/restore/raw-record paths and concurrent mode edits remain unqualified.',
            'The caller must retain the native image during metadata production. Same-core interrupt models and all prior heap/cache/pixel fixtures remain explicit.',
            'Selected capture errors are rejected at job preparation. The outer error logging/abort flow and full shutter path are not executed.',
            'No successful pixels/JPEG, physical code placement, boot/recovery or calibrated Fuji look is claimed.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in (
            Path(__file__),ASM,bridge.ASM,ROOT/'e120_lab/image_job_bridge.py',ROOT/'e120_lab/art_variant.py',
            capture.ASM,ROOT/'e120_lab/capture_recipe.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report = run(args.stock.read_bytes(),args.out/'build')
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,captures=len(report['captures']),failures=len(report['failure_cases']))))


if __name__ == '__main__':main()
