"""Native validation/materialization/selection of three separate bank definitions. MIT.

The bank is read from a local lab file into declared emulator memory. No camera
filesystem, flash, menu registration or durable camera write is implemented.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import MAIN_SHA,CALLER,SP,SAVED,ENGINE,Region
from e120_lab.runtime import E120State
from e120_lab import recipe_bank as bank,preset_selection as selection,image_job_bridge as bridge
from e120_lab import capture_recipe as capture,preset_publication as pub,preset_transport as pt
from e120_lab import preset_layout as layout,job_lifecycle as life,job_owned_preset as own
from e120_lab import preset_bind as build_tools,pipeline_probe as p
from e120_lab.initialization_probe import startup_data

CODE,BANK,REQUEST,DESTINATION = 0x1C8C0000,0x1C900000,0x1C901000,0x1C040000
ASM = ROOT/'e120_lab/asm/recipe_bank.s'
CODE_SHA = '7b9c3bd695815f33d893ae85ff96dd134373e1f3cccf8468d9ced07be2fca34c'


def build(image,directory):
    require(sha(image) == MAIN_SHA,'Exact original E120 main required')
    previous = selection.build(image,directory/'previous')
    target = directory/'bank';target.mkdir()
    definitions = dict(validate_source=previous[0][0][0][2]['validate_source'],
        native_acquire=0x604831A1,native_release=0x604831AB,native_select=pub.SELECT,native_publish=pub.PUBLISH,
        preset_clear=previous[2]['preset_clear'],preset_select=previous[2]['preset_select'],
        capture_registry=capture.REGISTRY,native_write_inhibit=0x61874628)
    for command in ([str(build_tools.AS),'-o','bank.o',str(ASM)],
        [str(build_tools.LD),f'-Ttext={CODE:#x}','--entry=bank_select',
         *[f'--defsym={k}={v:#x}' for k,v in definitions.items()],'-o','bank.elf','bank.o'],
        [str(build_tools.OBJCOPY),'-O','binary','--only-section=.text','bank.elf','bank.bin']):
        subprocess.run(command,cwd=target,check=True,capture_output=True,text=True)
    listing = subprocess.check_output([str(build_tools.NM),'-n','bank.elf'],cwd=target,text=True)
    symbols = {r.split()[2]:int(r.split()[0],16) for r in listing.splitlines() if len(r.split()) == 3}
    code = (target/'bank.bin').read_bytes()
    require(sha(code) == CODE_SHA,f'Unreviewed native bank code: {len(code)} bytes, {sha(code)}')
    return previous,code,symbols


def validate_native(code,symbols,data,*,address=BANK):
    # Self-contained own validator: no vendor main or external services are
    # mapped, so it cannot conceal a dependency on an unvalidated template.
    s = E120State(b'',symbols['bank_validate'],0xF0,80,{'a0':address,'d0':len(data),'psw':0x800},[
        Region('bank_validator',CODE,code,'rx'),Region('bank_input',address,data,'r')])
    s.regions = [r for r in s.regions if r.name != 'main']
    result = s.run({CALLER+7},limit=500000)
    require(result['status'] == 'breakpoint' and s.regs['pc'] == CALLER+7 and s.regs['sp'] == SP and
            all(s.regs[k] == v for k,v in SAVED.items()),f'Bank validation ABI/fault: {result.get("fault")}')
    return s.regs['d0'],s.steps


class DestinationHeap(bridge.ProcessingHeap):
    def __init__(self,previous): self.__dict__.update(previous.__dict__)

    def __call__(self):
        h,s = self.h,self.h.s
        if getattr(h,'creating_destination',False) and s.regs['pc'] == life.MALLOC:
            require(s.regs['mdr'] == 0x60482F1E and s.regs['d0'] == pub.OWNER_SIZE and DESTINATION not in h.live,
                    'Unexpected destination-owner constructor allocation')
            s.ram('native_bank_destination_owner',DESTINATION,b'\xa5'*pub.OWNER_SIZE,aliases=False)
            h.live[DESTINATION] = pub.OWNER_SIZE
            h.heap_events.append(dict(operation='malloc',requested=pub.OWNER_SIZE,pointer=hex(DESTINATION),
                                     caller_return=hex(s.regs['mdr']),modeled=True))
            s.skip_service('Exact destination SourceOwner allocation model',0);s.regs['a0'] = DESTINATION
        else: super().__call__()


class Harness(selection.Harness):
    def __init__(self,image,built,data):
        super().__init__(image,built[0])
        self.bank_symbols = built[2]
        self.s.regions.append(Region('native_bank_code',CODE,built[1],'rx'))
        self.s.ram('lab_bank_file_buffer',BANK,data,aliases=False)
        self.s.ram('trusted_bank_request',REQUEST,bytes(20),aliases=False)
        self.heap = DestinationHeap(self.heap)
        self.creating_destination = True
        try:self.call(pub.CREATE,0xB0,16,{'a0':pub.INPUT})
        finally:self.creating_destination = False
        require(self.s.regs['d0'] == DESTINATION,'Native destination owner constructor failed')

    def choose(self,identifier,*,template=pub.OWNER,destination=DESTINATION):
        self.s.write(REQUEST,struct.pack('<5I',BANK,bank.SIZE,identifier,template,destination))
        self.call(self.bank_symbols['bank_select'],0xF0,96,{'a0':REQUEST})
        return self.s.regs['d0'],self.s.regs['a0']


def expected_payload(template,recipe,slot):
    out = bytearray(capture.relocated(template,slot))
    struct.pack_into('<2b',out,136,*recipe.wb);struct.pack_into('<H',out,148,recipe.grain)
    for index,delta in enumerate(recipe.hsl):
        record,axis = divmod(index,3)
        at = layout.TABLE_OFFSET+record*28+12+axis*2
        value = struct.unpack_from('<h',out,at)[0]+delta
        require(-32768 <= value <= 32767,'Test baseline coefficient overflows')
        struct.pack_into('<h',out,at,value)
    out[layout.TONE_OFFSET:layout.TONE_OFFSET+512] = struct.pack('<256H',*recipe.tone)
    return bytes(out)


def invalid_banks(good):
    cases = [('truncated',good[:-1]),('appended',good+b'\0')]
    mutations = [('magic',0,b'BAD!'),('version',4,b'\x02\x00'),('count',6,b'\x02\x00'),
        ('record_size',8,struct.pack('<I',641)),('total_size',12,struct.pack('<I',1980)),
        ('revision',16,bytes(4)),('flags',20,b'\x01'),('firmware',24,bytes(4)),('header_reserved',60,b'\x01'),
        ('duplicate_id',64+640,struct.pack('<I',1)),('name',68,b'\xff'),
        ('empty_name',68,b'\x00'),('name_unterminated',68,b'X'*32),('name_padding',68+20,b'X'),
        ('duplicate_name',64+640+4,good[68:100]),('name_edge_space',68,b' '),
        ('wb',64+36,b'\x08'),('grain',64+38,struct.pack('<H',1025)),
        ('hsl',64+40,struct.pack('<h',18)),('tone_range',64+112,struct.pack('<H',1024)),
        ('tone_order',64+112,struct.pack('<HH',100,0)),('short_reserved',64+106,b'\x01'),
        ('reserved',64+624,b'\x01')]
    for name,offset,value in mutations:
        data = bytearray(good);data[offset:offset+len(value)] = value
        struct.pack_into('<I',data,bank.CRC_OFFSET,bank.checksum(data))
        cases.append((name,bytes(data)))
    data = bytearray(good);data[-1] ^= 1;cases.append(('crc',bytes(data)))
    return cases


def run(stock,directory,*,harness_factory=Harness):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = build(image,directory/'build')
    helpers,_ = p.load_helpers(image);runtime,_ = startup_data(image)
    neutral = pt.WitnessPreset('stock-derived baseline',(),(0,0))
    baseline = pt.prepare(image,helpers,runtime,neutral,0,0x200,0)
    tone_a = struct.unpack('<256H',baseline['tone'])
    tone_b = tuple(v+min(v,1023-v)//16 for v in tone_a)
    tone_c = tuple(i*1023//255 for i in range(256))
    deltas = [[0]*33 for _ in range(3)]
    deltas[0][1] = 17;deltas[1][1] = -17;deltas[2][5] = 17
    recipes = (bank.Recipe(1,'Test A',(-2,3),256,tuple(deltas[0]),tone_a),
               bank.Recipe(2,'Test B',(1,-1),768,tuple(deltas[1]),tone_b),
               bank.Recipe(3,'Test C',(0,0),0,tuple(deltas[2]),tone_c))
    data = bank.encode(recipes,7)
    path = directory/'three-profiles.lab-bank';path.write_bytes(data)
    data = path.read_bytes()
    require(bank.decode(data) == (recipes,7),'Saved local bank failed roundtrip')
    require(validate_native(built[1],built[2],data)[0] == 0,'Native validator rejected compiler bank')
    rejected = []
    for name,bad in invalid_banks(data):
        status,steps = validate_native(built[1],built[2],bad)
        require(status == 0x9EC2,f'Native validator accepted {name}')
        rejected.append(dict(case=name,status=hex(status),instructions=steps))
    require(validate_native(built[1],built[2],data,address=BANK+1)[0] == 0x9EC2,'Unaligned bank accepted')
    print('Native bank validation and malformed-input cases passed.',flush=True)
    h = harness_factory(image,built,data);s = h.s
    _,template = h.stage(baseline,neutral,0)
    baseline_owner = s.read(pub.OWNER,pub.OWNER_SIZE)
    captures = []
    for recipe in recipes:
        status,slot = h.choose(recipe.identifier)
        require(status == 0 and slot == h.selection()[1] and h.selection()[0] == DESTINATION,
                'Native bank ID did not publish/select the materialized definition')
        require(s.read(slot,layout.SIZE) == expected_payload(template,recipe,slot),
                'Native materialization differs beyond admitted recipe fields')
        require(s.read(pub.OWNER,pub.OWNER_SIZE) == baseline_owner,'Materialization changed the baseline owner')
        row = h.allocate();captured = h.capture_selected(row)
        body = h.association(row['handle'])[1]
        require(s.read(body,layout.SIZE) == expected_payload(template,recipe,body),'Captured bank recipe differs')
        captures.append(dict(recipe_id=recipe.identifier,name=recipe.name,slot=hex(slot),row=row,body=body,capture=captured))
        print(json.dumps(dict(private_recipe_id=recipe.identifier,native_selected=True)),flush=True)
    # All definitions remain independently represented even though publication
    # reuses its temporary slots and the selected source is now recipe 3.
    processed = []
    for recipe,entry in zip(recipes,captures):
        row = entry['row']
        h.construct_job(row);require(h.caller_prepare() == (0,1),'Bank image did not reach native Prepare')
        edits = tuple((i//3,('h','s','l')[i%3],delta) for i,delta in enumerate(recipe.hsl) if delta)
        witness = pt.WitnessPreset(recipe.name,edits,recipe.wb,recipe.tone)
        binding = dict(baseline,tone=struct.pack('<256H',*recipe.tone))
        if recipe.grain:
            result = bridge.check_processing(h,binding,witness,recipe.grain)
        else:
            require(struct.unpack('<4H',s.read(life.JOB+12190,8)) == pt.expected_wb(pt.BASE_GAINS,*recipe.wb),
                    'Ordinary bank WB differs')
            result,config,_ = h.configure(0,0,0)
            pt.check_color(bytes(524)+config,baseline['raw'],edits)
            require(s.read(own.SNAPSHOT+layout.TONE_OFFSET,512) == binding['tone'],'Ordinary bank tone differs')
            result = dict(stage=result,cleanup=h.cleanup_job())
        processed.append(dict(recipe_id=recipe.identifier,result=result))
        h.release(row)
    # Reject data before touching either owner or currently selected state.
    before_selection = h.selection();before_destination = s.read(DESTINATION,pub.OWNER_SIZE)
    for name,bad in invalid_banks(data):
        if len(bad) != bank.SIZE:continue
        s.write(BANK,bad)
        status,_ = h.choose(1)
        require(status == 0x9EC2 and h.selection() == before_selection and
                s.read(DESTINATION,pub.OWNER_SIZE) == before_destination and
                s.read(pub.OWNER,pub.OWNER_SIZE) == baseline_owner,f'Rejected bank {name} changed live state')
    s.write(BANK,data)
    for identifier in (0,4,0xFFFFFFFF):
        require(h.choose(identifier)[0] == 0x9EC2 and h.selection() == before_selection and
                s.read(DESTINATION,pub.OWNER_SIZE) == before_destination,'Invalid private ID changed selection')
    bad = bytearray(data);bad[-1] ^= 1;s.write(BANK,bad)
    require(h.choose(1,template=0x43000000,destination=0x44000000)[0] == 0x9EC2,
            'Malformed bank accessed unvalidated owner pointers')
    s.write(BANK,data)
    require(h.choose(1,template=DESTINATION,destination=DESTINATION)[0] == 0x9EC2,
            'Destination owner accepted as its own baseline')
    template_slot = pub.word(s,pub.OWNER+pt.SOURCE_CURRENT)
    coefficient = template_slot+layout.TABLE_OFFSET+14
    saved_coefficient = s.read(coefficient,2)
    s.write(coefficient,struct.pack('<h',32767))
    require(h.choose(1)[0] == 0x9EC2 and h.selection() == before_selection and
            s.read(DESTINATION,pub.OWNER_SIZE) == before_destination and pub.users(s) == 0,
            'Coefficient overflow changed selection/destination or retained baseline lease')
    s.write(coefficient,saved_coefficient)
    stage_word = DESTINATION+pub.STAGE
    s.write(stage_word,struct.pack('<I',DESTINATION+1640))
    busy = s.read(DESTINATION,pub.OWNER_SIZE)
    require(h.choose(1)[0] == 0x9EC2 and h.selection() == before_selection and
            s.read(DESTINATION,pub.OWNER_SIZE) == busy,'Pending destination stage was overwritten')
    s.write(stage_word,bytes(4))
    require(h.select_source(0) == 0 and pub.users(s) == 0 and
            pub.word(s,DESTINATION+pt.SOURCE_USERS) & 0xFFFF == 0,'Final bank source reference leaked')
    require(h.live == {pub.OWNER:pub.OWNER_SIZE,DESTINATION:pub.OWNER_SIZE},'Bank image/job allocation leaked')
    return dict(passed=True,main_sha256=sha(image),stock_sha256=sha(stock),
        bank_bytes=len(data),bank_sha256=sha(data),bank_revision=7,private_ids=[r.identifier for r in recipes],
        code_bytes=len(built[1]),code_sha256=sha(built[1]),native_instructions=s.steps,
        malformed_cases=rejected,captures=captures,processing=processed,
        baseline_unchanged=True,invalid_banks_and_ids_keep_selection=True,
        invalid_bank_rejected_before_owner_access=True,coefficient_overflow_rejected_before_destination_write=True,
        pending_stage_and_same_owner_rejected=True,
        local_file_roundtrip=True,camera_filesystem_used=False,camera_accessed=False,firmware_exported=False,
        limits=[
            'The file is a local lab format, not an Olympus settings file, SD import feature or update container. Camera loading and durable writes remain unimplemented.',
            'The caller supplies an immutable bank buffer and valid separate baseline/output SourceOwners. These pointers are never read from the bank file.',
            'The stock-derived neutral baseline is constructed through the existing laboratory authoring path; boot-time baseline creation remains open.',
            'Only the bounded v2 controls are encoded: HSL witness deltas -17/0/17, WB offsets, monotonic 10-bit tone and grain gain. These are not calibrated Fuji looks or all requested controls.',
            'Source owners and processing allocation/cache/pixel fixtures retain their declared models. No successful JPEG, menu registration, physical placement or recovery is established.',
            'Invalid inputs preserve existing selection; failures of the later original mode-setting transaction and physical storage replacement require separate qualification.'],
        source_sha256={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in (
            Path(__file__),ASM,ROOT/'e120_lab/recipe_bank.py',selection.ASM,ROOT/'e120_lab/preset_selection.py',
            bridge.ASM,ROOT/'e120_lab/image_job_bridge.py',ROOT/'e120_lab/pipeline_probe.py',
            ROOT/'e120_lab/initialization_probe.py',ROOT/'e120_lab/runtime.py',ENGINE)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args();require(not args.out.exists(),'Choose a new output directory')
    args.out.mkdir(parents=True)
    report = run(args.stock.read_bytes(),args.out)
    with (args.out/'report.json').open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,profiles=3,bank_bytes=report['bank_bytes'])))


if __name__ == '__main__':main()
