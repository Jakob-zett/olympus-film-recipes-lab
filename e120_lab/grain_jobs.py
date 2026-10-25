"""Native ART-grain job-list selection, not execution of image jobs.

SPDX-License-Identifier: MIT
"""
import argparse
from itertools import product
import json
from pathlib import Path
import struct

from e120_lab.lab import ROOT, select_e120, sha, require
from e120_lab.native_probe import CONTEXT, Region, call, memory, ENGINE

ENTRY = 0x604892EE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    _, blocks = select_e120(args.stock.read_bytes())
    image = blocks[0].payload
    cases = []
    for key, alternate, format_bits in product((2,5,0x01010068,0x01020068), (0,1), (0,0x10,0x100)):
        job = bytearray(0x4000)
        struct.pack_into('<I',job,12176,key)
        struct.pack_into('<H',job,20,format_bits)
        job[12188] = alternate
        result = call(image, ENTRY, 0xF0, 36, {'a0':CONTEXT}, [Region('job',CONTEXT,job,'rw',True)])
        output = memory(result,'job')
        count = struct.unpack_from('<H',output,12182)[0]
        require(0 < count <= 20, 'Native job count outside reviewed list capacity')
        entries = [list(struct.unpack_from('<3I',output,11852+12*i)) for i in range(count)]
        if format_bits == 0:
            expected = [[0x60488C75,0,0]] if key in (2,5) else [
                [0x60488920,0,0], [0x6048C10A,0x6048C091,0], [0x6048C483,0,0]]
            require(entries == expected, 'Reviewed normal/grain job-list distinction changed')
        cases.append({'key':hex(key),'alternate':alternate,'format_bits':hex(format_bits),
                      'count':count,'entries':[[hex(v) for v in row] for row in entries],
                      'instructions':result['completed']})
    report = {'passed':True,'main_sha256':sha(image),'cases':cases,
              'scope':'Native list selection only; no allocation, mask generation, image jobs, pixel data or completion IRQs executed',
              'grain_strength_or_size_control_proven':False,'recipe_profiles_created':False,
              'camera_accessed':False,
              'source_sha256':{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                              (Path(__file__),ROOT/'e120_lab/native_probe.py',ENGINE)}}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'cases':len(cases),'grain_jobs_executed':False}))


if __name__ == '__main__':
    main()
