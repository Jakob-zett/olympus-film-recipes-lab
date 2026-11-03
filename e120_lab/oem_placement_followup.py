"""Bounded follow-up for OEM section placement and literal candidates.

This is static evidence only. Seven main-image hits remain unresolved. Bounded
disassembly does not establish instruction boundaries. Loader/allocation sizes
are recorded without treating unclaimed bytes as free physical storage.
"""
import argparse
import json
import subprocess
from pathlib import Path

from e120_lab.lab import ROOT, require, select_e120, sha
from e120_lab.native_probe import BASE, MAIN_SHA

REVIEW = ROOT / 'e120_lab/evidence/oem-space-review.json'
OBJDUMP = ROOT / 'toolchains/mn103-preset-build/binutils/objdump'
START = 0x603F0000
ORIGINAL_END = 0x60662000
PROPOSED_END = 0x60665000
NEXT_SECTION = 0x60673000
LOADER_BYTES = 0x272000
JOB_CREATE = 0x60485CF0
ORIGINAL_JOB_BYTES = 14888
EXTENDED_JOB_BYTES = ORIGINAL_JOB_BYTES + 32

# These are the seven outstanding 0x100-component candidates from the bound
# review.  Their bytes are retained for targeted review only.  No code-entry,
# CFG, or structured-data proof is asserted here.
MAIN_HITS = (
    dict(offset=0x175B9E, address=0x60196BBE, value=0x60664354,
         bytes='54436660', first='asl2 d0', following='mov a0,(102,sp)'),
    dict(offset=0x23961, address=0x60044981, value=0x40941480,
         bytes='80149440', first='mov 20,d0', following='mov a1,a0'),
    dict(offset=0xF1D05E, address=0x60F3E07E, value=0x4094300C,
         bytes='0c309440', first='clr d3', following='mov (0x4094),d0'),
    dict(offset=0xF2D068, address=0x60F4E088, value=0x409421F2,
         bytes='f2219440', first='xor d0,d1', following='mov a1,a0'),
    dict(offset=0x1D31F, address=0x6003E33F, value=0x80943061,
         bytes='61309480', first='mov d0,(a1)', following='mov (0x8094),d0'),
    dict(offset=0x194097, address=0x601B50B7, value=0x80941102,
         bytes='02119480', first='movbu d0,(0x9411)', following='mov 0,d0'),
    dict(offset=0x10A12E4, address=0x610C2304, value=0x80943900,
         bytes='00399480', first='clr d0', following='movhu (0x8094),d1'),
)


def _window(image_path, address):
    # This is deliberately a bounded byte-context excerpt.  Starting objdump
    # at the hit does not establish an instruction boundary or CFG ownership.
    text = subprocess.check_output([
        str(OBJDUMP), '-b', 'binary', '-m', 'mn10300', '-D', '-z',
        '--insn-width=16', f'--adjust-vma={BASE:#x}',
        f'--start-address={address:#x}', f'--stop-address={address+8:#x}',
        str(image_path)], text=True)
    return text


def run(stock, out):
    _, blocks = select_e120(stock)
    image = blocks[0].payload
    require(sha(image) == MAIN_SHA, 'Exact E120 main required')
    review = json.loads(REVIEW.read_text())
    require(review['main_sha256'] == sha(image), 'Review belongs to another main image')
    decoded = ROOT / 'generated/decoded/e120-main.bin'
    require(decoded.exists() and sha(decoded.read_bytes())==sha(image),
            'Need exact decoded main for disassembly; encrypted package is not a substitute')

    rows = []
    for candidate in MAIN_HITS:
        raw = image[candidate['offset']:candidate['offset'] + 4]
        require(raw.hex() == candidate['bytes'],
                f"Hit bytes changed at {candidate['address']:#x}")
        window = _window(decoded, candidate['address']) if decoded.exists() else None
        data_candidate = candidate['address'] == 0x6003E33F
        rows.append(dict(candidate, raw_bytes=raw.hex(),
                         classification=('data_overlap_candidate' if data_candidate
                                         else 'unresolved_main_literal'),
                         resolved=False, instruction_boundary_proven=False,
                         cfg_proven=False, pointer_ownership=False,
                         candidate_interpretation=(
                             'Could be the last byte of an aligned 0x61xxxxxx '
                             'pointer cell followed by three bytes of the next '
                             '0x61809430-like cell; no table use is proven.'
                             if data_candidate else
                             'Bounded disassembly context is compatible with an '
                             'instruction-overlap hypothesis, but no code entry '
                             'or control-flow/data-structure proof is available.'),
                         disassembly_start=hex(candidate['address']),
                         disassembly_window_sha256=sha(window.encode()) if window else None,
                         disassembly_window_present=window is not None))

    transfer_end = START + LOADER_BYTES
    require(transfer_end == ORIGINAL_END, 'Loader request/end contract changed')
    placement = dict(
        original_section_start=hex(START), original_loader_end=hex(ORIGINAL_END),
        proposed_loader_end=hex(PROPOSED_END), next_original_section=hex(NEXT_SECTION),
        original_loader_bytes=hex(LOADER_BYTES), proposed_extra_bytes=hex(PROPOSED_END-ORIGINAL_END),
        gap_to_next_original_section=hex(NEXT_SECTION-PROPOSED_END),
        original_loader_contract='0x6004212D requests section 3 through 0x60662000; exact read callback model only',
        numeric_extent_only=True, physical_region_ownership='unproven',
        loader_ownership_proven=False, lifetime_after_transfer='unproven',
        allocation=dict(create=hex(JOB_CREATE), original_job_bytes=ORIGINAL_JOB_BYTES,
                        candidate_job_bytes=EXTENDED_JOB_BYTES,
                        source='e120_lab/job_lifecycle.py', physical_heap_bound_proven=False),
    )
    report = dict(
        probe_completed=True, stock_sha256=sha(stock), main_sha256=sha(image),
        review_sha256=sha(REVIEW.read_bytes()), main_hits=rows,
        placement=placement, physical_space_proven=False,
        firmware_exported=False, camera_accessed=False,
        experiments=['bounded disassembly context for seven remaining main hits',
                     'static loader/request and allocation-contract reconciliation'],
        limits=['The seven words remain unresolved; disassembly context does not prove instruction boundaries, CFG, or pointer ownership.',
                'Loader byte counts and endpoint are a logical transfer contract; NAND, MPU/cache/DMA and physical ownership are not executed.',
                'The +32 job tail is a candidate allocation change; physical heap lifetime and adjacent ownership remain unproven.',
                'No absence of references is treated as proof of free space.'],
        next_evidence='Prove the concrete storage/NAND ownership and lifetime contract for the extended section, or choose an independently owned region.',
        source_sha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (
            Path(__file__), REVIEW, ROOT/'e120_lab/loader_probe.py',
            ROOT/'e120_lab/loader_completion.py', ROOT/'e120_lab/job_lifecycle.py',
            ROOT/'e120_lab/complete_bundle.py',decoded,OBJDUMP)},
    )
    out.mkdir(parents=True, exist_ok=False)
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a new output directory')
    print(json.dumps(run(args.stock.read_bytes(), args.out), indent=2))


if __name__ == '__main__':
    main()
