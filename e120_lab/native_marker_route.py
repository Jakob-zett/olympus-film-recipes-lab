"""Native captured-marker grain selection before original E120 job CREATE. MIT.

Warm texture identity is explicit. Neither a cold texture build nor a full
metadata parameter conversion, pixel success or loadable firmware is claimed.
"""
import argparse
import copy
import json
import struct
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,Region,ENGINE
from e120_lab import native_marker_capture as capture, job_lifecycle as life
from e120_lab import preset_bind as tc, preset_publication as pub, preset_layout as layout
from e120_lab.current_settings import invoke
from e120_lab.mode_capture import select
from e120_lab.grain_cache import CACHE,native_key

CODE = 0x1B900000
KEY_CONVERTER = 0x604F777C
ASM = ROOT/'e120_lab/asm/native_marker_route.s'
KEY = 0x01010068


def build(image,directory,capture_symbols):
    require(sha(image) == MAIN_SHA,'Exact E120 1.4 required')
    directory.mkdir(parents=True,exist_ok=False)
    defs = dict(marker_find=capture_symbols['marker_find'],recipe_a=pub.SLOTS[0],
                recipe_b=pub.SLOTS[1],native_key_resume=KEY_CONVERTER+6)
    commands = ([str(tc.AS),'-o','route.o',str(ASM)],
        [str(tc.LD),f'-Ttext={CODE:#x}','--entry=marker_key_hook',
         *[f'--defsym={k}={v:#x}' for k,v in defs.items()],'-o','route.elf','route.o'],
        [str(tc.OBJCOPY),'-O','binary','--only-section=.text','route.elf','route.bin'])
    for command in commands:
        subprocess.run(command,cwd=directory,check=True,capture_output=True,text=True)
    code = (directory/'route.bin').read_bytes()
    return code


def candidate(image,prior_image):
    require(sha(image) == MAIN_SHA,'Exact E120 1.4 required')
    require(image[KEY_CONVERTER-BASE:KEY_CONVERTER-BASE+6] == bytes.fromhex('4304fa00bc00'),
            'Original key converter prefix differs')
    out = bytearray(prior_image)
    out[KEY_CONVERTER-BASE:KEY_CONVERTER-BASE+6] = b'\xdc'+struct.pack('<i',CODE-KEY_CONVERTER)+b'\xcb'
    return bytes(out)


class Harness(capture.Harness):
    def __init__(self,image,built,code):
        super().__init__(image,built)
        s = self.state
        s.write(BASE,candidate(image,capture.candidate(image,built)))
        s.regions.append(Region('early_marker_key_code',CODE,code,'rx'))
        # Deliberately narrow header fixtures: these are NOT complete recipes.
        for n,gain in enumerate((256,768)):
            s.regions.append(Region(f'route_definition_header_{n}',pub.SLOTS[n]+140,layout.grain_header(gain)))
        self.warm_regions = (
            Region('route_ready_texture_identity',CACHE,native_key(image,0)+bytes(2),'rw',True),
            Region('route_texture_unreadable',CACHE+8,bytes([0xA5])*88,'w',True),
            Region('route_texture_reference',CACHE+96,struct.pack('<HBB',1,2,0xA5),'rw',True))
        s.regions.extend(self.warm_regions)

    def key(self,row,wanted):
        s = self.state
        s.write(capture.OUTER+188,struct.pack('<I',row['pointer']))
        s.write(row['pointer']+18452,struct.pack('<H',3))
        s.write(life.HEADER,life.input_header(3))
        metadata = s.read(row['pointer'],capture.handles.BLOCK_BYTES)
        original = copy.deepcopy(s)
        original.write(KEY_CONVERTER,self.image[KEY_CONVERTER-BASE:KEY_CONVERTER-BASE+6])
        invoke(original,KEY_CONVERTER,0xF0,28,{'a0':capture.OUTER,'a1':life.HEADER+8})
        invoke(s,KEY_CONVERTER,0xF0,28,{'a0':capture.OUTER,'a1':life.HEADER+8})
        require(s.regs == original.regs,'Key adapter changed original return registers')
        raw = s.read(life.HEADER+8,4)
        actual = raw[0]<<24 | raw[1]<<16 | int.from_bytes(raw[2:],'little')
        require(actual == wanted,f'Captured marker selected {actual:#x}, expected {wanted:#x}; '
                f'marker={self.marker(row):#x}, stock={original.read(life.HEADER+8,4).hex()}')
        require(s.read(row['pointer'],len(metadata)) == metadata,'Key adapter changed native metadata')
        expected = bytearray(original.read(life.HEADER,32));expected[8:12] = raw
        require(s.read(life.HEADER,32) == expected,'Key adapter escaped four output bytes')
        return dict(marker=hex(self.marker(row)),key=hex(actual),
                    stock_key_bytes=original.read(life.HEADER+8,4).hex(),
                    changed_key_bytes=raw.hex(),original_return_registers_equal=True)

    def construct_from_header(self,wanted):
        require(self.heap is None or not self.heap.live,'Original job still alive')
        self.heap = life.Heap(life.JOB_BYTES+32,0xA5)
        self.call(life.CREATE,0xF0,40,dict(d0=0,a0=life.HEADER,a1=life.ERROR))
        s = self.state
        require(s.regs['d0'] == life.JOB and capture.word(s,life.JOB+12176) == wanted,
                'Native constructor did not consume routed header')
        count = int.from_bytes(s.read(life.JOB+12182,2),'little')
        entries = [hex(capture.word(s,life.JOB+11852+i*12)) for i in range(count)]
        cache_users = int.from_bytes(s.read(CACHE+96,2),'little')
        require(cache_users == (2 if wanted == KEY else 1),'Original texture reference differs')
        require(s.read(life.JOB+life.JOB_BYTES,32) == bytes(32),'Constructor extension not zero')
        s.write(life.JOB+36+4942,struct.pack('<4H',512,384,256,256))
        s.write(life.JOB+36+4950,struct.pack('<4H',384,512,256,256))
        s.write(life.JOB+5704,struct.pack('<2b',-2,3))
        return dict(key=hex(wanted),native_list=entries,texture_references=cache_users)


def run(stock,out):
    _,blocks = select_e120(stock);image = blocks[0].payload
    built = capture.build(image,out/'capture_build')
    code = build(image,out/'route_build',built[3])
    h = Harness(image,built,code);s = h.state
    select(s,h.rec,2)
    h.publish(capture.A);first = h.allocate();h.capture(first)
    h.publish(capture.B);second = h.allocate();h.capture(second)
    neutral = h.allocate()
    # Even a neutral image needs real native mode metadata before conversion.
    # An uncaptured allocator payload contains poison, not a normal key3.
    s.write(capture.WRITE_INHIBIT,b'\x01');h.capture(neutral)
    s.write(capture.WRITE_INHIBIT,b'\x00')
    rows = []
    for row,wanted in ((first,KEY),(second,KEY),(neutral,3)):
        proof = h.key(row,wanted)
        print(json.dumps(dict(captured_marker=proof['marker'],construction_key=proof['key'])),flush=True)
        constructor = h.construct_from_header(wanted)
        h.convert(row,h.marker(row) or capture.NEUTRAL)
        require(capture.word(s,life.JOB+12176) == wanted,'Prepare changed constructed routing')
        h.destroy()
        require(int.from_bytes(s.read(CACHE+96,2),'little') == 1,'Texture reference leaked')
        rows.append(dict(selection=proof,constructor=constructor,original_prepare_and_destroy=True))
    require(rows[0]['constructor']['native_list'] == rows[1]['constructor']['native_list'] and
            rows[0]['constructor']['native_list'] != rows[2]['constructor']['native_list'],
            'Grain/ordinary constructor lists were not distinguished')
    # Header fault/zero-gain controls retain the original four-byte key.
    header_before = s.read(pub.SLOTS[0]+140,12)
    controls = []
    for gain in (0,1025):
        header = bytearray(header_before);struct.pack_into('<H',header,8,gain)
        s.write(pub.SLOTS[0]+140,header)
        controls.append(dict(gain=gain,key=h.key(first,3)))
    s.write(pub.SLOTS[0]+140,header_before)
    # An existing nonordinary native key remains unchanged, even with marker A.
    before = s.read(first['pointer']+18475,1)
    s.write(first['pointer']+18475,b'\x05')
    other = h.key(first,5)
    s.write(first['pointer']+18475,before)
    for row in (first,second,neutral):h.release(row)
    require(s.read(capture.ROWS,116) == bytes(116),'Final sidecar not cleared')
    sources = [Path(__file__),ASM,ENGINE,*[ROOT/f'e120_lab/{name}.py' for name in
        ('native_marker_capture','native_marker_commit','job_lifecycle','grain_cache','preset_layout')],
        capture.ASM,capture.commit.ASM,life.ASM]
    result = dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),
        code_bytes=len(code),code_sha256=sha(code),cases=rows,zero_and_invalid_gain_controls=controls,
        existing_other_mode_preserved=other,old_image_uses_captured_not_latest_marker=True,
        source_headers_only=True,render_consumers_connected=False,camera_accessed=False,firmware_exported=False,
        limits=['Header converter, constructor, Prepare and destructor execute natively in the connected capture lab.',
                'Warm texture identity/refcount is explicit; geometry/texture bytes are unreadable and no cold build or pixels are supplied.',
                'Two definition headers only, not full recipes; A/B have gains256/768, marker3 is unsupported by this route.',
                'Only native ordinary key3 is redirected; zero/invalid gain, unknown marker and other native keys retain stock routing.',
                'Full caller ordering and the metadata parameter converter between CREATE and Prepare remain unexecuted.',
                'No permanent bank-cell ownership, boot/NV lifecycle, physical code placement or recovery qualification.'],
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources})
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();require(not a.out.exists(),'Choose a new report path')
    r=run(a.stock.read_bytes(),a.out)
    print(json.dumps({k:r[k] for k in ('passed','code_bytes','old_image_uses_captured_not_latest_marker','render_consumers_connected')}))


if __name__=='__main__':main()
