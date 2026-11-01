"""Bounded E120 audit of the upstream alternate-cell storage approach. MIT.

Runs original bank/filter code against explicit synthetic ACTIVE/LIVE/Saved
payloads. A surviving marker is not proof that a cell is free on the camera.
"""
import argparse,json,struct
from pathlib import Path
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE,MAIN_SHA,CALLER,SP,SAVED,Region,ENGINE
from e120_lab.runtime import E120State
from e120_lab import settings_banks as banks

FILTER=0x6037BA84
ACTIVE,LIVE,STORED=0x19200010,0x19300010,0x19400010
GUARD=b'\xc3'*16
CANDIDATE=931


def mode_filters(image):
    require(sha(image)==MAIN_SHA,'Exact E120 1.4 required')
    rows=[];at=FILTER
    for _ in range(256):
        mode,variant,pointer,count,pad=struct.unpack_from('<HHIHH',image,at-BASE)
        if mode==0:break
        require(BASE<=pointer<pointer+count*4<=BASE+len(image) and 0<count<=1028,
                'Mode-filter extent differs')
        entries=[struct.unpack_from('<HBB',image,pointer-BASE+i*4) for i in range(count)]
        require(all(k<1028 and part in (0,1) for k,part,_ in entries),'Invalid native filter cell')
        rows.append(dict(mode=mode,variant=variant,address=hex(at),entries=entries))
        at+=12
    else:raise ValueError('Unterminated mode-filter table')
    require(len(rows)==70 and at==0x6037BDCC,'Reviewed filter count/end changed')
    return rows


def probe(stock,out):
    _,blocks=select_e120(stock);image=blocks[0].payload
    rows=mode_filters(image);used={part:{k for row in rows for k,p,_ in row['entries'] if p==part} for part in (0,1)}
    occupied=sorted(used[1]&set(range(931,967)))
    require(len(occupied)==25 and CANDIDATE not in used[1],'Alternate-cell candidate/conflict set differs')
    state=E120State(image,0x602CBA56,0x80,8,regions=[Region('cpu0',0x8050,bytes(4))])
    initial_active=banks.markers(0x22,banks.ACTIVE_WORDS)
    initial_live=banks.markers(0x33,1030)
    initial_saved=banks.markers(0x44,banks.BANK_WORDS)
    for name,address,data in [('active',ACTIVE,initial_active),('live',LIVE,initial_live),('saved',STORED,initial_saved)]:
        state.ram(name,address-16,GUARD+data+GUARD)
    state.ram('native_bank_pointers',0x61871804,struct.pack('<3I',STORED,ACTIVE,LIVE))
    def call(entry,mask,frame,regs):
        state.write(CALLER,b'\xdd'+struct.pack('<i',entry-CALLER)+bytes((mask,frame)))
        state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0x800,**regs)
        result=state.run({CALLER+7},limit=1000000)
        require(result['status']=='breakpoint' and state.regs['pc']==CALLER+7 and state.regs['sp']==SP and
                all(state.regs[k]==v for k,v in SAVED.items()),f'Native storage/filter boundary: {result}')
        return state.regs['d0']
    def word(address):return struct.unpack('<I',state.read(address,4))[0]
    def active_set(key,part,value):
        before=state.read(ACTIVE,banks.ACTIVE_WORDS*4)
        call(0x602CBA7F,0x80,8,dict(d0=key,d1=part,a0=value))
        expected=bytearray(before);struct.pack_into('<I',expected,4*(part*1028+key),value)
        require(state.read(ACTIVE,len(before))==expected,'Original alternate writer changed another cell')
        require(call(0x602CBA56,0x80,8,dict(d0=key,d1=part))==value,'Original alternate readback differs')
    def filter_row(mode,variant):return next(r for r in rows if (r['mode'],r['variant'])==(mode,variant))
    def gather(mode,variant):
        prior=state.read(ACTIVE,banks.ACTIVE_WORDS*4);live=state.read(LIVE,1030*4)
        expected=bytearray(prior)
        for key,part,_ in filter_row(mode,variant)['entries']:
            expected[4*(part*1028+key):4*(part*1028+key+1)]=live[key*4:key*4+4]
        call(0x602A47AD,0xF0,24,dict(d0=mode,d1=variant))
        require(state.read(ACTIVE,len(prior))==expected and state.read(LIVE,len(live))==live,
                'Native LIVE-to-ACTIVE filter footprint differs')
    def apply(mode,variant):
        active=state.read(ACTIVE,banks.ACTIVE_WORDS*4);prior=state.read(LIVE,1030*4)
        expected=bytearray(prior)
        for key,part,_ in filter_row(mode,variant)['entries']:
            expected[key*4:key*4+4]=active[4*(part*1028+key):4*(part*1028+key+1)]
        call(0x602A4748,0xF0,24,dict(d0=mode,d1=variant))
        require(state.read(LIVE,len(prior))==expected and state.read(ACTIVE,len(active))==active,
                'Native ACTIVE-to-LIVE filter footprint differs')
    # Counterexample: a valid upstream H1 word reaches an E120 OEM field.
    h1=0x4831FE01;active_set(939,1,h1);apply(3,2)
    mapping=struct.unpack_from('<HH',image,0x603AA9E0-BASE+939*4)
    require(word(LIVE+939*4)==h1 and mapping==(0x9679,3), 'PEN-F slot conflict counterexample differs')
    collision=dict(key=939,part=1,mode=3,variant=2,marker=hex(h1),
                   live_value=hex(word(LIVE+939*4)),current_record=hex(mapping[0]),record_index=mapping[1],
                   live_transfer_executed=True,effective_current_write_executed=False)
    # A candidate not selected by any reviewed filter survives actual gather,
    # save and reload. This deliberately does not declare it semantically free.
    candidate_address=ACTIVE+4*(1028+CANDIDATE)
    marker_a,marker_b=0xE120FE01,0xE120FD02
    saved_before=state.read(STORED,banks.BANK_WORDS*4)
    active_set(CANDIDATE,1,marker_a);gather(3,0)
    require(word(candidate_address)==marker_a,'Candidate overwritten by part0 gather')
    a=state.read(ACTIVE,banks.STRIDE);call(0x602CB9E9,0xC0,12,dict(d0=0))
    active_set(CANDIDATE,1,marker_b);gather(3,2)
    require(word(candidate_address)==marker_b,'Candidate overwritten by mixed-part gather')
    b=state.read(ACTIVE,banks.STRIDE);call(0x602CB9E9,0xC0,12,dict(d0=1))
    saved=state.read(STORED,banks.BANK_WORDS*4)
    require(saved==a+b+saved_before[2*banks.STRIDE:],'Bank saves changed unrelated storage/tail')
    readbacks=[]
    for bank,wanted,block in ((0,marker_a,a),(1,marker_b,b)):
        tail=state.read(ACTIVE+banks.STRIDE,16)
        call(0x602CB9AD,0xC0,12,dict(d0=bank))
        require(state.read(ACTIVE,banks.STRIDE)==block and word(candidate_address)==wanted and
                state.read(ACTIVE+banks.STRIDE,16)==tail,'Candidate reload or tail differs')
        before_live=word(LIVE+CANDIDATE*4);apply(3,0)
        require(word(LIVE+CANDIDATE*4)==before_live,'Unlisted candidate unexpectedly published to LIVE')
        readbacks.append(dict(bank=bank,marker=hex(wanted),native_reload=True,published_to_live=False))
    for address,size in ((ACTIVE,banks.ACTIVE_WORDS*4),(LIVE,1030*4),(STORED,banks.BANK_WORDS*4)):
        require(state.read(address-16,16)==GUARD and state.read(address+size,16)==GUARD,'Guard overwritten')
    result=dict(passed=True,stock_sha256=sha(stock),main_sha256=sha(image),native_instructions=state.steps,
                filter_table=hex(FILTER),filter_rows=len(rows),unique_part0_keys=len(used[0]),unique_part1_keys=len(used[1]),
                penf_cell_part1_conflicts=occupied,collision=collision,candidate_key=CANDIDATE,candidate_part=1,
                candidate_filter_absence=True,candidate_gather_save_reload_survived=True,candidate_readbacks=readbacks,
                candidate_ownership_proven=False,candidate_capture_transport_proven=False,
                nv_persistence_tested=False,camera_accessed=False,firmware_exported=False,
                decision='Direct PEN-F cell reuse conflicts. Native bank-backed marker transport is viable in these bounded calls; ownership and committed publication/capture remain unqualified.',
                limits=['Synthetic, guarded ACTIVE/LIVE/Saved record payloads and CPU0 pointer cells; original code executes without fabricated service success.',
                        '70 compiled filters are audited; absence there does not exclude other direct readers/writers or prove camera-mode reachability.',
                        'A marker surviving bank primitives is not permission to use the cell on a camera.',
                        'No full Myset transition, reset/migration/NV store lifecycle, image snapshot, HSL/tone/WB/grain application or pixels are claimed.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                               (Path(__file__),ROOT/'e120_lab/settings_banks.py',ROOT/'e120_lab/runtime.py',ENGINE)})
    out.mkdir(parents=True,exist_ok=False);(out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--stock',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();require(not a.out.exists(),'Choose a new output directory')
    r=probe(a.stock.read_bytes(),a.out)
    print(json.dumps({k:r[k] for k in ('passed','filter_rows','candidate_gather_save_reload_survived','candidate_ownership_proven','native_instructions')}))

if __name__=='__main__':main()
