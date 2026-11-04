# E120 instruction/"conversion" research (bounded, read-only)

Date: 2026-11-04. Input: `generated/decoded/e120-main.bin`, loaded at `0x60021020`.

## Finding

The bytes at `0x60134383` and `0x6013438d` are `f9 e0 40`. GNU Binutils' default
`-m mn10300` disassembly prints this as `udf14 64,d0`, because that mode does not
admit the AM33-2 instruction set. The same pinned local Binutils build with
`-m am33-2` prints **`fadd fd4,fd0`** at both addresses. This is an exact opcode
table result, not an inference from the nearby `exthu`.

The earlier bytes at `0x6013424a` are `fb e0 80 00`; default mode prints an
undefined form, while `-m am33-2` prints **`fadd fd8,fd0,fd0`**. Thus both
sites decode as double-precision FPU adds under AM33-2. This establishes an
alternative decoding only; it does not identify E120's hardware semantics.

The local GNU simulator's AM33-2 source defines the conversion instructions as
separate encodings: `ftoi` (`fb 40 ...`) and `itof` (`fb 42 ...`). Both are
explicitly routed to `fpu_unimp_exception` in the simulator; this does not prove
the camera's implementation. Under AM33-2 these bytes are not those conversion
opcodes. The simulator also gates AM33-2 FPU instructions on PSW.FE.

## Architecture and trap interpretation

The opcode table marks `fadd` as machine `AM33_2`, while the generic `udf14`
entries have machine `0`. The two disassembler modes therefore interpret the
same reserved instruction space differently. Neither decoding establishes
whether E120 uses AM33-2 floating-point semantics, a SoC-specific extension or
an undefined-instruction/ROM service. The MN103SA7D/A7G manual pointer is a lab
reference, not proof of E120's exact core variant. Do not patch a NOP or invent
IEEE conversion semantics.

The local runner hard-codes base MN10300 and exports only the integer register
state. AM33-2's separate FPU register file is not an input/output of the harness.
This proves a simulator limitation, but does not prove how the actual firmware
handles these opcodes. An architecture switch alone would be insufficient.
The integer caller state and its ABI must be reconciled with whichever numeric
instruction interpretation is proposed.

The [current caller-dataflow audit](NUMERIC-ABI-DATAFLOW.md) closes one part
of that ABI question. At `0x604be671`, the code loads pointer P from `(4,sp)`,
reads its two halfwords, and calls `0x60134383` with the raw register operation
`D0 = uint16(P+2) - D2`. The separately shifted first halfword is in D3,
not D2. The returned D0 is passed with D1=`0x43800000` to `0x601342c8`.
The paired helper at `0x6013438c` likewise has a data-register boundary.
This establishes the operand/register flow, not the word's numeric type or
operation64's semantics. A source-hashed byte window is retained in the
audit; the generic primary manual supplies no E120-specific operation map.

The Panasonic MN1030/MN103S instruction manual provides a stronger base-mode
interpretation: UDF00–15 pass operands to a user extension-function unit and
write its user-defined result into the data register. Immediate forms supply
the immediate operand as well; UDF20–35 are transfer-only forms. This makes
an extension-unit numeric service consistent with the observed integer ABI,
but does not identify E120's operation selector0x40 or its side effects.
The manual is a [Panasonic primary document](https://www.bitsavers.org/components/panasonic/panaXseries/13250-040E_MN1030_MN103S_Series_Instruction_Manual.pdf)
hosted by Bitsavers; the user-extension instruction chapter distinguishes the
two families. SoC-specific programming evidence remains necessary.

## Primary/local evidence

* `toolchains/mn103-disasm-build/binutils/objdump` (GNU Binutils 2.47.50.20260923)
  gives the two architecture-dependent decodings above.
* `toolchains/mn103-gnu-src/opcodes/m10300-opc.c`: `fadd` entries are tagged
  `AM33_2`; generic `udf14` entries encode `f9e000` with `SIMM8,DN0`.
* `toolchains/mn103-gnu-src/sim/mn10300/am33-2.igen`: exact `fadd` patterns and
  separate `ftoi`/`itof` patterns.
* `toolchains/mn103-gnu-src/sim/mn10300/interp.c`: FPU-disabled and
  unimplemented-FPU exception paths.
* Panasonic MN103SA7D/A7G manual pointer retained by the lab:
  `https://mk4-wiki.denkdose.de/_media/artikel/nav_nx/teardown/mn103s.pdf`.
  The PDF was not fetched in this bounded pass; no page claim is made here.

## Status

Architecture-dependent disassembly is qualified; exact E120 opcode semantics,
hardware enablement, exception behavior and numeric ABI remain **unknown**.
The competing FPU and UDF/SoC-extension hypotheses remain open. This note does
not authorize emulator or firmware changes.
