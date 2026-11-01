"""Build an isolated GNU MN103 simulator with unsigned MULQU immediates.

The checked-in/default simulator is never modified.  This builder copies the
generated GNU ``semantics.c`` into an ignored output directory, applies exactly
two unsigned immediate fixes (8 and 16 bit), and links that object before the
stock ``libsim.a``.  The resulting runner is for comparison experiments only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "toolchains/mn103-gnu-build"
SIM = BUILD / "sim"
SOURCE = SIM / "mn10300/semantics.c"
ENGINE = BUILD / "penf-mn103"
OUTDIR = ROOT / "generated/mulqu-engine"
CORRECTED_OUT = OUTDIR / "penf-mn103-corrected"
PINNED_SOURCE_SHA256 = "8cfa96983fdcab2e0ef238884dae703f0ca163356189685be86a55022c8b0c86"
PINNED_ENGINE_SHA256 = "5568935daa5265e7248da54dbb202536ba98480b8574f992bbae0be327f214a3"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch_semantics(source: str) -> tuple[str, list[dict]]:
    replacements = [
        ("(uint64_t)EXTEND8 (IMM8)", "(uint64_t)(uint8_t)(IMM8)", "mulqu_imm8"),
        ("(uint64_t) EXTEND16 (FETCH16(IMM16A, IMM16B))",
         "(uint64_t)(uint16_t)(FETCH16(IMM16A, IMM16B))", "mulqu_imm16"),
    ]
    patched = source
    rows = []
    for old, new, label in replacements:
        count = patched.count(old)
        if count != 1:
            raise ValueError(f"expected one {label} pattern, found {count}")
        patched = patched.replace(old, new)
        rows.append({"label": label, "old": old, "new": new, "count": count})
    return patched, rows


def build(out: Path) -> dict:
    out=out.resolve()
    if out.resolve() != CORRECTED_OUT.resolve():
        raise ValueError(f"alternate output must be the stable project path {CORRECTED_OUT}")
    if not SOURCE.is_file() or not ENGINE.is_file():
        raise FileNotFoundError("pinned GNU simulator build is missing")
    if sha(SOURCE) != PINNED_SOURCE_SHA256 or sha(ENGINE) != PINNED_ENGINE_SHA256:
        raise ValueError("unrecognized generated source or default engine hash")
    source_text = SOURCE.read_text()
    patched, replacements = patch_semantics(source_text)
    work = OUTDIR
    work.mkdir(parents=True, exist_ok=True)
    patched_source = work / "semantics.c"
    patched_source.write_text(patched)
    fragment = work / "mulqu.mk"
    fragment.write_text(f"""ALT_SRC := {patched_source}\nALT_OBJ := {work / 'semantics.o'}\nALT_RUNNER := mn10300/penf_runner.o\nALT_OUT := {out}\nALT_INCLUDES := -Imn10300 -I$(srcdir)/mn10300 -I$(srcdir)/common -I$(srcdir)/../include\nALT_ARCH_FLAGS := -DPOLL_QUIT_INTERVAL=0x20 -DWITH_TARGET_WORD_BITSIZE=32 -DWITH_TARGET_WORD_MSB=31\n\n$(ALT_OBJ): $(ALT_SRC)\n\t$(COMPILE) $(ALT_INCLUDES) $(ALT_ARCH_FLAGS) -c -o $@ $<\n\n$(ALT_OUT): $(ALT_OBJ) mn10300/libsim.a $(SIM_COMMON_LIBS)\n\t$(LINK) $(ALT_RUNNER) $(ALT_OBJ) mn10300/libsim.a $(SIM_COMMON_LIBS) $(LIBS)\n""")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["make", "-f", "Makefile", "-f", str(fragment),
                    str(out), "V=1"], cwd=SIM, check=True)
    manifest = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": sha(SOURCE),
        "patched_source_sha256": sha(patched_source),
        "stock_engine_sha256": sha(ENGINE),
        "output": str(out),
        "output_sha256": sha(out),
        "replacements": replacements,
        "default_engine_unchanged": sha(ENGINE) == PINNED_ENGINE_SHA256,
        "link_order": ["existing mn10300/penf_runner.o", "patched semantics.o", "mn10300/libsim.a"],
        "hardware_claim": False,
    }
    (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def _execute_case(engine: Path, code: bytes, operand: int):
    # This function is called only in the isolated --micro-child process.
    sys.path.insert(0, str(ROOT / "tools"))
    import penf_emulator
    penf_emulator.ENGINE = engine
    penf_emulator._engine_digest_at.cache_clear()
    address, stack = 0x18000000, 0x18010000
    regions = [penf_emulator.Region("code", address, code, "rx"),
               penf_emulator.Region("stack", stack, bytes(0x1000), "rw")]
    result = penf_emulator.execute(
        regions, {"pc": address, "sp": stack + 0x800, "d0": operand,
                  "mdrq": 0, "psw": 0}, address + len(code), limit=20)
    if result["status"] != "returned":
        raise RuntimeError(f"microtest did not return: {result}")
    return {k: result["registers"][k] for k in ("d0", "mdrq", "psw")}


def microtests(stock_engine: Path, alternate: Path) -> dict:
    """Run signed-vs-unsigned immediate counterexamples in a child process."""
    cases=[]
    for width,values in ((8,(0,1,127,128,196,255)),(16,(0,1,32767,32768,65535))):
        for immediate in values:
            for operand in (0,1,3,0xffffffff):
                code=bytes((0xf9 if width==8 else 0xfb,0x14))+immediate.to_bytes(width//8,'little')
                cases.append((f'imm{width}',code,operand))
    # Signed siblings must keep their original behavior after the two patches.
    cases.extend((('signed8',bytes.fromhex('f90080'),3),
                  ('signed16',bytes.fromhex('fb000080'),3),
                  ('imm8_add',bytes.fromhex('f914c4fcc0a07e8a61'),1)))
    payload = json.dumps({"stock": str(stock_engine), "alternate": str(alternate),
                          "cases": [(name, code.hex(), operand) for name, code, operand in cases]})
    child = subprocess.run([sys.executable, "-m", "e120_lab.mulqu_engine", "--micro-child"],
                           input=payload, text=True, capture_output=True)
    if child.returncode:
        raise RuntimeError(f"isolated mulqu microtest failed: {child.stderr[-2000:]}")
    report = json.loads(child.stdout)
    if not report['passed']:raise ValueError('Corrected engine failed multiplication/control probe')
    report["expected_unsigned"] = True
    report["hardware_claim"] = False
    return report


def _micro_child() -> None:
    data = json.loads(sys.stdin.read())
    rows = []
    for name, encoded, operand in data["cases"]:
        code = bytes.fromhex(encoded)
        stock = _execute_case(Path(data["stock"]), code, operand)
        alternate = _execute_case(Path(data["alternate"]), code, operand)
        width=8 if name in ('imm8','imm8_add','signed8') else 16
        immediate=int.from_bytes(code[2:2+width//8],'little',signed=name.startswith('signed'))
        multiplier=operand if not name.startswith('signed') or operand<0x80000000 else operand-0x100000000
        product=(immediate*multiplier)&0xffffffffffffffff
        low=product&0xffffffff
        if name.endswith("_add"):
            low=(low+0x618a7ea0)&0xffffffff
        expected = {"d0": low, "mdrq": (product >> 32) & 0xffffffff,
                    "psw": (1 if low == 0 else 0) | (2 if low & 0x80000000 else 0)}
        rows.append({"kind": name, "immediate": hex(immediate), "operand": hex(operand),
                     "stock": stock, "alternate": alternate,
                     "expected_low_high": expected,
                     "alternate_matches_unsigned": all(alternate[k] == v for k, v in expected.items()),
                     "stock_matches_unsigned": all(stock[k] == v for k, v in expected.items())})
    print(json.dumps({"passed": all(r["alternate_matches_unsigned"] for r in rows),
                      "rows": rows}))


def main():
    p = argparse.ArgumentParser(); p.add_argument("--out", type=Path); p.add_argument("--micro-child", action="store_true")
    if ("--micro-child" in sys.argv):
        _micro_child(); return
    args = p.parse_args();
    if args.out is None: p.error("--out is required")
    print(json.dumps(build(args.out), indent=2))


if __name__ == "__main__": main()
