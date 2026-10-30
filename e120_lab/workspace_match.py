"""Read-only exact-byte correspondence search in explicitly supplied desktop files.

SPDX-License-Identifier: MIT
Does not download, install, load libraries, execute software or render pixels.
"""
import argparse
import json
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, reference_table, sha
from e120_lab.native_probe import BASE, MAIN_SHA, TABLE
from e120_lab.grain_source import package_read, ASSET_SHA

MAX_BYTES = 256 * 1024 * 1024
MAX_MATCHES = 64


def patterns(stock, penf=None):
    _, blocks = select_e120(stock)
    main = blocks[0].payload
    require(sha(main) == MAIN_SHA, 'Requires exact E120 1.4 main')
    table = main[TABLE-BASE:TABLE-BASE+3028]
    refs = {'e120_hsl_table':table, 'e120_hsl_records':table[:336]}
    for index in range(12):
        record = table[index*28:(index+1)*28]
        # A zero record is not a meaningful correspondence signature.
        if any(record):
            refs[f'e120_hsl_record_{index:02}'] = record
    for name, address in (('tone_605e134e',0x605E134E),('tone_605d8144',0x605D8144),
                          ('tone_605df74e',0x605DF74E),('tone_605e114e',0x605E114E),
                          ('grain_I_tone',0x605E1F4E),('grain_II_tone',0x605E2F4E)):
        refs['e120_'+name] = main[address-BASE:address-BASE+512]
    asset = package_read(blocks,0x43160800,1536*1536)
    require(sha(asset) == ASSET_SHA, 'Original grain asset differs')
    refs['e120_grain_asset'] = asset
    if penf is not None:
        refs['penf_color_reference'] = reference_table(penf)
    return refs


def locate(data, needle, limit=MAX_MATCHES):
    require(bool(needle) and any(needle), 'Empty/zero signature is not evidence')
    require(type(limit) is int and 0 < limit <= MAX_MATCHES, 'Invalid match cap')
    offsets, start = [], 0
    while True:
        found = data.find(needle, start)
        if found < 0:
            return dict(offsets=offsets, truncated=False)
        if len(offsets) == limit:
            return dict(offsets=offsets, truncated=True)
        offsets.append(found)
        start = found + 1


def scan_file(path, refs):
    require(path.is_file(), 'Provide an extracted library/resource file')
    require(path.suffix.lower() not in ('.dmg','.pkg','.zip','.gz','.7z'),
            'Extract the installer/archive before comparing its libraries')
    require(0 < path.stat().st_size <= MAX_BYTES, 'Input size outside 1..256 MiB')
    data = path.read_bytes()
    require(0 < len(data) <= MAX_BYTES, 'Input changed size during read')
    matches = {name:locate(data,needle) for name,needle in refs.items()}
    return dict(name=path.name, bytes=len(data), sha256=sha(data), matches=matches,
                matching_signatures=sum(bool(row['offsets']) for row in matches.values()),
                interpretation='Exact byte matches are data correspondences, not proof of an active E120 renderer.')


def framework_binaries(root):
    require(root.is_dir(), 'Framework directory is missing')
    found=[]
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open('rb') as file:
            magic=file.read(4)
        if magic in (b'\xcf\xfa\xed\xfe',b'\xca\xfe\xba\xbe'):
            found.append(path)
    require(bool(found), 'No supported Mach-O files found')
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,required=True)
    parser.add_argument('--penf-stock',type=Path)
    inputs=parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--library',type=Path,action='append')
    inputs.add_argument('--frameworks',type=Path,help='Recursively inspect Mach-O files in this extracted directory')
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    require(not args.out.exists(),'Choose a new report path')
    stock = args.stock.read_bytes()
    refs = patterns(stock,args.penf_stock)
    paths=args.library if args.library else framework_binaries(args.frameworks)
    rows=[]
    for path in paths:
        row=scan_file(path,refs)
        if args.frameworks:
            row['relative_path']=str(path.relative_to(args.frameworks))
        rows.append(row)
    report = dict(status='scanned', stock_sha256=sha(stock),
                  references={name:dict(bytes=len(value),sha256=sha(value)) for name,value in refs.items()},
                  files=rows, rendering_available=False, camera_accessed=False,
                  software_executed=False, firmware_exported=False,
                  limits=['No matches do not establish absence: data may be compressed, transformed or downloaded separately.',
                          'A match does not identify the active model branch, calling convention or pixel arithmetic.',
                          'File offsets are not virtual addresses, especially in universal Mach-O or PE files.',
                          'PEN-F reference matches do not imply equivalent E120 grain or COLOR support.'],
                  source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in
                      (Path(__file__),ROOT/'e120_lab/lab.py',ROOT/'e120_lab/native_probe.py',
                       ROOT/'e120_lab/grain_source.py',ROOT/'tools/oly_container.py',
                       ROOT/'provenance/firmware-inventory.json')})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as out:
        out.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status='scanned',files=len(rows),
                         files_with_matches=sum(bool(r['matching_signatures']) for r in rows),
                         rendering_available=False)))


if __name__ == '__main__':
    main()
