"""Identify the actual display RPC pending after native exposure recomputation. MIT."""
import argparse
import json
from pathlib import Path
import struct
from e120_lab.lab import ROOT,require,select_e120,sha
from e120_lab.native_probe import BASE


def analyze(stock,frontier):
    _,blocks=select_e120(stock);image=blocks[0].payload
    require(frontier['stock_sha256']==sha(stock) and frontier['stop_pc']=='0x602ca76e' and
            frontier['full_prestage_returned'] is False,'Unexpected original-call frontier')
    events=frontier['exposure_semaphore_events']
    require(frontier['exposure_semaphore_held'] is None and len(events)>=2 and len(events)%2==0 and
            [e['operation'] for e in events]==['wait','release']*(len(events)//2),
            'Exposure critical section has not completed')
    windows={0x602C4F15:'cd1757f01c',0x602CA636:'cd2c01a00c',
             0x602CA686:'dd542cdafff048',0x6006D33F:'cdeac0f01c',
             0x6006D355:'cdd8bff018',0x6006D366:'cd5dbff014'}
    for at,hexbytes in windows.items():
        data=bytes.fromhex(hexbytes)
        require(image[at-BASE:at-BASE+len(data)]==data,f'Original RPC call changed at {at:#x}')
    regs={k:int(v,16) for k,v in frontier['boundary_registers'].items()}
    stack=bytes.fromhex(frontier['boundary_stack']['hex']);start=int(frontier['boundary_stack']['address'],16)
    def word(address):
        offset=address-start
        require(0<=offset<=len(stack)-4,'RPC field lies outside captured stack')
        return struct.unpack_from('<I',stack,offset)[0]
    require(start==regs['sp'] and regs['mdr']==0x602CA63B and regs['a2']==0x618717FA,
            'Pending RPC journal-lock frame differs')
    rpc_sp=start+12
    queue=regs['d3'];command=word(rpc_sp+4);payload=regs['a3']
    require(queue==struct.unpack_from('<H',image,0x60041110-BASE)[0]==0x92 and
            command==0x1B and word(rpc_sp+28)==0x602C4F1A,
            'Display destination, command or caller differs')
    require(word(rpc_sp+8)==0x6039D530 and image[0x6039D530-BASE:0x6039D530-BASE+11]==b'api_disp.c\0',
            'Native source label differs')
    label=image[0x603A4462-BASE:0x603A447F-BASE].split(b'\0')[0].decode('ascii')
    require(label=='api_disp_Set_Disp_Color_Mode','Display API identity differs')
    require(word(payload)==2,'Observed display color-mode payload changed')
    require(struct.unpack_from('<3H',image,0x60040DAC-BASE)==(52,53,54),
            'Native journal semaphore IDs differ')
    return dict(passed=True,stock_sha256=sha(stock),native_api_label=label,
        queue_id=hex(queue),command=hex(command),payload_pointer=hex(payload),payload_word=word(payload),
        pending_journal_lock=dict(index=2,semaphore=54,state_address='0x618717fa'),
        original_send='0x60069429',original_reply_receive='0x6006932d',reply_queue_delete='0x600692c3',
        rpc_entry='0x6006d2da',caller='0x602c4ebc',source_label='api_disp.c',
        exposure_lock_released=True,completed_exposure_lock_pairs=len(events)//2,
        full_myset_completed=False,reply_delivered=False,camera_accessed=False,
        verified_call_windows={hex(k):v for k,v in windows.items()},
        limits=['The target and payload are recovered from the actual stopped native frame, not guessed from a UI property.',
                'The original RPC creates a reply queue, sends and waits; delivery/receiver execution are not modeled as success.',
                'Color-mode word 2 is an internal protocol value, not a Fuji recipe or a decoded user-visible color-space name.'])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--frontier',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();require(not args.out.exists(),'Choose a new report')
    frontier=json.loads(args.frontier.read_text())
    for path,expected in frontier['source_sha256'].items():
        require(sha((ROOT/path).read_bytes())==expected,f'Stale frontier source: {path}')
    report=analyze(args.stock.read_bytes(),frontier)
    report['source_sha256']={str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in
                            (Path(__file__),args.frontier.resolve())}
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('passed','native_api_label','queue_id','command','full_myset_completed')}))


if __name__=='__main__':main()
