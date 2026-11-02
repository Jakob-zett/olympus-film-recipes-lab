"""Bounded fresh review of outstanding OEM layout literal matches.

Resource JPEG syntax is decoded where the asset boundary is unambiguous. Main
and opaque/resource payload matches remain unresolved; no ownership conclusion
is inferred from bytes or absence alone.
"""
import argparse
import io
import json
import subprocess
from collections import Counter
from pathlib import Path

from PIL import Image

from e120_lab.lab import ROOT, require, select_e120, sha
from tools.penf_code_space_reference_audit import containing_asset, jpeg_layout

LAYOUT = ROOT / 'e120_lab/evidence/oem-mode-layout.json'
BASE = 0x60021020
DISASM = ROOT / 'toolchains/mn103-disasm-build/binutils/objdump'
IMAGE = ROOT / 'generated/decoded/e120-main.bin'


def window(image, offset):
    start = max(0, offset - 16)
    return image[start:offset + 20].hex()


def disassembly(offset):
    address = BASE + offset
    end = address + 24
    result = subprocess.run([str(DISASM), '-D', '-z', '-b', 'binary', '-m', 'mn10300',
                             '--insn-width=12', '--adjust-vma=0x60021020',
                             f'--start-address={address:#x}', f'--stop-address={end:#x}',
                             str(IMAGE)], capture_output=True, text=True, check=True)
    return '\n'.join(result.stdout.splitlines()[-12:])


def resource_review(block, offset):
    try:
        asset, path = containing_asset(block, offset)
        raw = block.payload[asset['start']:asset['end']]
    except Exception as exc:
        return {'classification': 'opaque_resource_payload', 'resolved': False,
                'asset_boundary': 'unresolved', 'reason': f'asset-boundary-check:{type(exc).__name__}'}
    row = {'resource_path': path, 'asset_start': hex(asset['start']),
           'asset_bytes': len(raw), 'asset_sha256': sha(raw)}
    prefix = next((i for i in (0, 64) if raw[i:i + 3] == b'\xff\xd8\xff'), None)
    if prefix is None:
        return dict(row, classification='opaque_resource_payload', resolved=False,
                    asset_boundary='bounded', reason='no-reviewed-JPEG-prefix')
    try:
        data = raw[prefix:]
        layout = jpeg_layout(data)
        relative = offset - asset['start'] - prefix
        spans = [span for span in layout['scans'] if span['start'] <= relative and relative + 4 <= span['end']]
        with Image.open(io.BytesIO(data)) as photo:
            photo.load()
            dimensions = list(photo.size)
        if len(spans) != 1:
            return dict(row, classification='opaque_resource_payload', resolved=False,
                        asset_boundary='bounded', reason='literal-not-inside-one-JPEG-scan',
                        dimensions=dimensions, offset_in_jpeg=relative, scan_count=len(spans))
        return dict(row, classification='jpeg_entropy', resolved=True, asset_boundary='bounded',
                    fully_decoded=True, dimensions=dimensions, offset_in_jpeg=relative,
                    entropy_span=spans[0])
    except Exception as exc:
        return dict(row, classification='opaque_resource_payload', resolved=False,
                    asset_boundary='bounded', reason=f'JPEG-review:{type(exc).__name__}')


def run(stock, out):
    layout = json.loads(LAYOUT.read_text())
    _, blocks = select_e120(stock)
    require(layout['stock_sha256'] == sha(stock) and layout['main_sha256'] == sha(blocks[0].payload),
            'OEM layout evidence belongs to another firmware')
    decoded_sha = sha(IMAGE.read_bytes())
    require(decoded_sha == sha(blocks[0].payload), 'Decoded main image does not match selected E120 payload')
    outstanding = [row for row in layout['literal_matches'] if not row['previously_locally_explained']]
    require(len(outstanding) == layout['without_prior_local_explanation'] == 23,
            'Outstanding OEM literal count changed')
    reviewed = []
    for source in outstanding:
        row = dict(source)
        block = next(block for block in blocks if hex(block.kind) == source['component'])
        offset = int(source['offset'], 16)
        reported = int(source['value'], 16)
        actual = int.from_bytes(block.payload[offset:offset + 4], 'little')
        require(actual == reported, f'Literal mismatch at {source["offset"]}: {actual:#x} != {reported:#x}')
        if source['component'] == '0x106':
            row.update(resource_review(block, offset))
        elif source['component'] == '0x100':
            row.update(classification='unresolved_main_literal', resolved=False,
                       surrounding_bytes=window(block.payload, offset), disassembly_window=disassembly(offset),
                       reason='bounded disassembly does not establish pointer ownership')
        else:
            row.update(classification='unresolved_component_payload', resolved=False,
                       reason='component is outside the bounded main/resource proof')
        reviewed.append(row)
    counts = Counter(row['classification'] for row in reviewed)
    result = {
        'passed': True, 'stock_sha256': sha(stock), 'main_sha256': sha(blocks[0].payload),
        'decoded_main_sha256': decoded_sha,
        'input_literal_count': layout['literal_count'], 'outstanding_input_count': len(outstanding),
        'reviewed_count': len(reviewed), 'rows': reviewed, 'classification_counts': dict(counts),
        'resolved_count': sum(bool(row['resolved']) for row in reviewed),
        'placement_approved': False, 'physical_space_proven': False,
        'camera_accessed': False, 'firmware_exported': False,
        'limits': ['JPEG decoding proves only that a literal lies inside a decoded entropy span.',
                   'Main and opaque resource matches remain unresolved; no free-space or ownership claim is made.',
                   'No native whole-image run, loader write, firmware export or camera operation was performed.'],
        'source_sha256': {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                          (Path(__file__), LAYOUT, ROOT/'tools/penf_code_space_reference_audit.py',
                           ROOT/'tools/oly_container.py', IMAGE, DISASM)},
    }
    out.write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new evidence path')
    report = run(args.stock.read_bytes(), args.out)
    print(json.dumps({'passed': True, 'reviewed': report['reviewed_count'],
                      'resolved': report['resolved_count'],
                      'counts': report['classification_counts']}))


if __name__ == '__main__':
    main()
