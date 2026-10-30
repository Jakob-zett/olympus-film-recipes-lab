"""Bounded native desktop H/S/Y responses using E120 source coefficients.

SPDX-License-Identifier: MIT
Private ARM64 entrypoints pinned to the user's signed OM Workspace 2.5.0.2.
Synthetic arithmetic objects, not complete RAW development or a camera ISP.
"""
import argparse
import ctypes as C
from itertools import product
import json
import os
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, TABLE, MAIN_SHA

LIB_SHA = '2fd0124a524fae7a5cff0ee30dd4d155ef9c79c3bdf193192a9600d5e84a7b05'
ENTRY = {'anchor':0x2DE0,'unpack':0x126BA0,'correct':0x128000,'area':0x129084}
TABLE_OFFSET = 0x4AE
GUARD = 64
SIZE = 0x2000
AXES = {'h':12,'s':14,'l':16}


class NativeColor:
    def __init__(self, library):
        require(platform.system() == 'Darwin' and platform.machine() == 'arm64',
                'This probe requires native macOS ARM64')
        require(sha(library.read_bytes()) == LIB_SHA, 'Unreviewed processing library')
        self.lib = C.CDLL(str(library.resolve()))
        self.base = C.cast(self.lib.OlyPomegranateInitialize,C.c_void_p).value-ENTRY['anchor']
        self.unpack = C.CFUNCTYPE(C.c_int,C.c_void_p)(self.base+ENTRY['unpack'])
        self.correct = C.CFUNCTYPE(None,C.c_void_p,*([C.POINTER(C.c_int)]*6),C.c_bool)(self.base+ENTRY['correct'])
        self.object = C.create_string_buffer(bytes([0xA5])*(SIZE+2*GUARD))
        self.parameters = C.create_string_buffer(bytes([0x5A])*(SIZE+2*GUARD))
        self.obj = C.addressof(self.object)+GUARD
        self.param = C.addressof(self.parameters)+GUARD
        self.values = [C.c_int() for _ in range(6)]
        self.pointers = [C.byref(x) for x in self.values]
        self.call_count = 0

    def set_table(self, table):
        require(len(table) == 3028, 'Exactly 3028 source bytes required')
        table = bytes(table)
        C.memset(self.obj,0,SIZE)
        C.memset(self.param,0,SIZE)
        C.memmove(self.param+TABLE_OFFSET,table,len(table))
        struct.pack_into('<Q',self.object,GUARD+8,self.param)
        require(self.unpack(self.obj) == 0,'Native LUT unpack failed')
        self.expected_param = C.string_at(self.param,SIZE)
        self.expected_object = C.string_at(self.obj,SIZE)
        self.guard_check()

    def response(self, hue, saturation, luminance):
        require(0 <= hue < 32768 and 0 <= saturation <= 1023 and 0 <= luminance <= 1023,
                'Sample outside inspected H/S/Y domain')
        for val,number in zip(self.values[3:],(hue,saturation,luminance)):
            val.value = number
        total = [0,0,0]
        # The real YCC16 caller invokes both six-record groups with these flags.
        for group in (False,True):
            for val in self.values[:3]:val.value=0
            self.correct(self.obj,*self.pointers,group)
            total = [a+v.value for a,v in zip(total,self.values[:3])]
            self.call_count += 1
        require(tuple(v.value for v in self.values[3:]) == (hue,saturation,luminance),
                'Const inputs changed')
        return tuple(total)

    def guard_check(self):
        for buf,fill in ((self.object,0xA5),(self.parameters,0x5A)):
            require(buf.raw[:GUARD] == bytes([fill])*GUARD and
                    buf.raw[GUARD+SIZE:GUARD*2+SIZE] == bytes([fill])*GUARD,
                    'Native write crossed a supplied object boundary')
        require(C.string_at(self.param,SIZE) == self.expected_param,
                'Read-only source parameters changed')
        require(C.string_at(self.obj,SIZE) == self.expected_object,
                'Scalar correction modified its initialized object')


def run(stock, library):
    _, blocks = select_e120(stock)
    main = blocks[0].payload
    require(sha(main) == MAIN_SHA,'Requires exact E120 1.4')
    table = main[TABLE-BASE:TABLE-BASE+3028]
    flags = struct.unpack_from('<H',table,3024)[0]
    require(flags == 0x3C7,'Source active-record mask differs')
    engine = NativeColor(library)
    samples = list(product(range(0,32768,256),(64,256,512,768),(64,256,512,768,960)))
    engine.set_table(table)
    baseline = [engine.response(*s) for s in samples]
    engine.guard_check()
    rows = []
    for record,axis in product(range(12),AXES):
        changed = bytearray(table)
        at = record*28+AXES[axis]
        struct.pack_into('<h',changed,at,struct.unpack_from('<h',changed,at)[0]+17)
        engine.set_table(changed)
        values = [engine.response(*s) for s in samples]
        engine.guard_check()
        deltas = [tuple(b-a for a,b in zip(old,new)) for old,new in zip(baseline,values)]
        changed_samples = [(s,d) for s,d in zip(samples,deltas) if any(d)]
        if not flags & (1<<record):
            require(not changed_samples,'Inactive record unexpectedly affected pixels')
        rows.append(dict(record=record,axis=axis,raw_delta=17,enabled_by_stock_mask=bool(flags&(1<<record)),
                         changed_samples=len(changed_samples),
                         changed_output_axes=[a for i,a in enumerate(('h','s','y')) if any(d[i] for d in deltas)],
                         delta_ranges=[[min(d[i] for d in deltas),max(d[i] for d in deltas)] for i in range(3)],
                         by_luminance={str(y):sum(any(d) for s,d in zip(samples,deltas) if s[2]==y)
                                       for y in (64,256,512,768,960)},
                         first_witnesses=[dict(input_hsy=s,delta_hsy=d) for s,d in changed_samples[:3]]))
    require(any(r['changed_samples'] for r in rows),'No positive coefficient response')
    # Independent falsification: zero all amplitudes; separately disable all
    # region bits. Both must eliminate the correction, not merely look similar.
    controls = []
    for label in ('zero_amplitudes','zero_region_mask'):
        neutral = bytearray(table)
        if label == 'zero_amplitudes':
            for i in range(12):struct.pack_into('<3h',neutral,i*28+12,0,0,0)
        else:
            struct.pack_into('<H',neutral,3024,0)
        engine.set_table(neutral)
        require(all(engine.response(*s) == (0,0,0) for s in samples),label+' failed')
        engine.guard_check()
        controls.append(dict(name=label,samples=len(samples),all_corrections_zero=True))
    # Reinstall the original data after all counterfactuals.
    engine.set_table(table)
    require([engine.response(*s) for s in samples] == baseline,'Original response not restored')
    engine.guard_check()
    return dict(passed=True,library_sha256=LIB_SHA,stock_sha256=sha(stock),main_sha256=sha(main),
                source_table_sha256=sha(table),native_entrypoints={k:hex(v) for k,v in ENTRY.items()},
                table_offset_in_desktop_parameters=hex(TABLE_OFFSET),sample_count=len(samples),
                scalar_function_calls=engine.call_count,stock_mask=hex(flags),
                active_record_indices=[i for i in range(12) if flags&(1<<i)],
                single_axis_responses=rows,negative_controls=controls,stock_restoration_exact=True,
                buffer_canaries_and_read_only_inputs_intact=True,
                desktop_scalar_pixels_executed=True,full_image_rendered=False,camera_pixels_validated=False,
                camera_accessed=False,firmware_exported=False,
                limits=['E120 source data is injected into an explicitly built desktop parameter object; automatic E120 RAW routing is not yet shown.',
                        'Only original LUT unpacking and per-pixel H/S/Y correction run. No demosaic, color matrix, full RGB/JPEG, NR or grain render.',
                        'Inputs are internal H/S/Y samples, not calibrated RGB hue names or photographs.',
                        'No proof that the physical ISP rounds, clips or orders stages exactly like this desktop implementation.',
                        'The unchanged original desktop library is loaded only in a child process; software installation and camera helpers are not invoked.'],
                source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                    (Path(__file__),ROOT/'e120_lab/lab.py',ROOT/'e120_lab/native_probe.py',ROOT/'tools/oly_container.py')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--frameworks',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    require(not args.out.exists(),'Choose a new report path')
    if not args.worker:
        env=dict(os.environ,DYLD_FRAMEWORK_PATH=str(args.frameworks.resolve()))
        result=subprocess.run([sys.executable,'-m','e120_lab.workspace_color_probe',*sys.argv[1:],'--worker'],
                              cwd=ROOT,env=env,timeout=120)
        require(result.returncode==0,'Isolated native worker failed')
        return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    library=args.frameworks/'OlyPomegranate_arm.framework/Versions/A/OlyPomegranate_arm'
    report=run(args.stock.read_bytes(),library)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,samples=report['sample_count'],
                         native_scalar_calls=report['scalar_function_calls'],
                         active_records=report['active_record_indices'],full_image_rendered=False)))


if __name__=='__main__':main()
