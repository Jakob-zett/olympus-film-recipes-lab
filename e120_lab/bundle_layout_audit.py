"""Bounded size audit for the E120 preset bundle.

This is a numerical layout aid.  It does not decide that a section is free,
does not rewrite the bundle, and does not qualify a camera load.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from e120_lab import complete_bundle as bundle
from e120_lab.lab import ROOT, require, select_e120, sha
from penf_code_space_audit import pointer_candidates

BANK_BYTES = 64 + 3 * 640
ALIGNMENT = 0x800  # loader request fixtures use the 2 KiB unit; candidate only


def round_up(value, alignment=ALIGNMENT):
    return (value + alignment - 1) // alignment * alignment


def text_size(source):
    """Assemble one existing source and return its .text size."""
    with tempfile.TemporaryDirectory(prefix="e120-layout-") as temp:
        obj = Path(temp) / "part.o"
        subprocess.run([str(bundle.build_tools.AS), "-o", str(obj), str(source)],
                       check=True, capture_output=True, text=True)
        objdump = ROOT / "toolchains/mn103-disasm-build/binutils/objdump"
        listing = subprocess.check_output([str(objdump), "-h", str(obj)], text=True)
    for row in listing.splitlines():
        fields = row.split()
        if len(fields) >= 3 and fields[1] == ".text":
            return int(fields[2], 16)
    raise ValueError(f"no .text section in {source}")


def audit(image, import_bytes=None):
    require(sha(image) == bundle.MAIN_SHA, "Exact E120 1.4 main required")
    # The current linked size is a checked build fact.  The import object size
    # is measured from the source used by complete_bundle, avoiding a guessed
    # source-level byte count.
    measured_import = text_size(bundle.importer.ASM) if import_bytes is None else import_bytes
    linked_report = json.loads((ROOT / 'e120_lab/evidence/complete-bundle-unbind.json').read_text())
    require(linked_report['main_sha256'] == sha(image) and linked_report['code_sha256'] == bundle.CODE_SHA,
            'Current linked bundle evidence does not match this firmware')
    current_code = linked_report['code_bytes']
    current_total = current_code + bundle.REGISTRY_BYTES + bundle.RUNTIME_BYTES
    rows = []
    for name, code, embedded in (
        ("current_external_bank", current_code, 0),
        ("current_embedded_bank", current_code, BANK_BYTES),
        ("no_import_external_bank", current_code - measured_import, 0),
        ("no_import_embedded_bank", current_code - measured_import, BANK_BYTES),
    ):
        used = code + bundle.REGISTRY_BYTES + bundle.RUNTIME_BYTES + embedded
        rows.append({
            "variant": name, "code_bytes_estimate": code, "import_text_bytes": measured_import,
            "embedded_bank_bytes": embedded, "registry_bytes": bundle.REGISTRY_BYTES,
            "runtime_bytes": bundle.RUNTIME_BYTES, "used_bytes": used,
            "current_section_bytes": bundle.END - bundle.EXTENSION,
            "slack_or_overflow": (bundle.END - bundle.EXTENSION) - used,
            "minimum_raw_section_bytes": used,
            "loader_aligned_section_bytes_candidate": round_up(used),
            "loader_bytes_over_current_candidate": round_up(used) - (bundle.END - bundle.EXTENSION),
            "exact_link_required": name != "current_external_bank",
        })
    # Scan the original bytes for literal candidates in each expanded range.
    # This is intentionally only an inventory: no candidate is approved as free.
    reference_ranges = []
    # The caller passes the decoded main image; the main-only scan is useful
    # for detecting collisions in the newly requested tail.  Other components
    # are left to the existing complete_bundle_space audit.
    for end in (0x60664800, 0x60665000):
        hits = list(pointer_candidates(image, bundle.EXTENSION, end))
        reference_ranges.append({"end": hex(end), "bytes": end - bundle.EXTENSION,
                                 "main_literal_candidates": len(hits),
                                 "sample": hits[:8], "placement_approved": False})
    return {
        "passed": True, "main_sha256": sha(image), "bank_bytes": BANK_BYTES,
        "current_code_bytes_checked": current_code,
        "current_section": {"start": hex(bundle.EXTENSION), "end": hex(bundle.END),
                             "bytes": bundle.END - bundle.EXTENSION,
                             "gap_before_registry": bundle.REGISTRY - (bundle.EXTENSION + current_code)},
        "import_text_bytes_measured": measured_import, "variants": rows,
        "expanded_range_reference_inventory": reference_ranges,
        "loader_endpoint_operand": {"address": "0x60042041", "stock_literal": "0x60662000",
                                     "baseline_candidate_literal": hex(bundle.END),
                                     "required_for_expansion": "rewrite to selected expanded end and requalify native request"},
        "loader_extent_note": "The aligned extent is a numerical candidate only; section bounds, references, caches, MPU/DMA and reload remain unqualified.",
        "source_sha256": {"e120_lab/bundle_layout_audit.py": sha(Path(__file__).read_bytes()),
                          "e120_lab/complete_bundle.py": sha(Path(bundle.__file__).read_bytes()),
                          "e120_lab/evidence/complete-bundle-unbind.json": sha((ROOT/'e120_lab/evidence/complete-bundle-unbind.json').read_bytes()),
                          "e120_lab/recipe_bank.py": sha((ROOT/'e120_lab/recipe_bank.py').read_bytes())},
        "physical_space_proven": False, "camera_accessed": False,
    }


def run(stock, out):
    _, blocks = select_e120(stock)
    report = audit(blocks[0].payload)
    out.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new output file")
    print(json.dumps(run(args.stock.read_bytes(), args.out), indent=2))


if __name__ == "__main__":
    main()
