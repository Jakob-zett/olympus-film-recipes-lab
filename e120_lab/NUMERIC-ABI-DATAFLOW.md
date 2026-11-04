# E120 numeric ABI dataflow (bounded)

Date: 2026-11-04. Scope: static inspection of the stock E120 1.4 main payload only; no emulator, firmware, camera, or hardware changes.

## New bounded fact

At `0x604be671`, the caller loads a pointer from `(4,sp)` into `a0`. It loads
`uint16_t` from `[a0]`, advances `a0` by two, arithmetic-shifts the first
loaded word by three into `d3`, then loads `uint16_t` from `[a0]` (the
pointer's second word) into `d0`. After the range check, the accepted branch
at `0x604be683` computes

```
D0 = zero_extended uint16_t([P + 2]) - D2 (32-bit register operation)
call 0x60134383
```

Here `P` is the pointer loaded from `(4,sp)`, `D2` is the pre-existing
register value, and `D3 = arithmetic_shift_right(uint16_t([P]), 3)` is a
separate value used later. This is a raw register/operand contract; the
32-bit `d0` result must not be assigned an integer-versus-fixed-point type.

The call target is exactly `f9 e0 40; de 00 00` (`udf14 64,d0; retf`). The
first post-call instruction loads `0x43800000` into `d1`, and the next call
passes `d1,d0` to `0x601342c8` (`udf05 d1,d0`). Therefore the producer
contract visible at this call site is: a raw 32-bit `D0` word enters and a
raw 32-bit `D0` word is consumed immediately by another integer-register
extension operation. The word's numeric type is unknown; the return path does
not expose or consume a floating register.

The nearby second site at `0x604be6ac` calls `0x6013438c`, whose bytes are
`exthu d0; f9 e0 40; retf`; its raw `D0` result is then passed through
`0x601342da` (`udf04 d1,d0`). This independently shows the same data-register
register ABI around the paired helper.

## Interpretation boundary

GNU `-m am33-2` renders `f9 e0 40` as `fadd fd4,fd0`, but that rendering alone
cannot satisfy the observed caller contract: this call site supplies and
consumes only a raw data-register `D0` word, while the harness exports no FPU
register state.
The base `-m mn10300` rendering (`udf14 64,d0`) is consistent with the
Panasonic MN1030/MN103S UDF00-15 result-in-data-register family, but the
operation selected by immediate `64`, and any SoC-specific implementation,
remain unqualified. This is ABI evidence, not proof of numeric semantics.

No conversion result, IEEE behavior, trap behavior, or FPU enablement is
inferred. Do not replace the instruction with NOP or guessed arithmetic.

## Primary-source search result (2026-11-04)

The Panasonic *MN1030/MN103S Series Instruction Set* manual
([PDF](https://www.bitsavers.org/components/panasonic/panaXseries/13250-040E_MN1030_MN103S_Series_Instruction_Manual.pdf),
Appendix instruction tables, pp. 98–99) specifies UDF04/UDF05/UDF14 as
user-extension instructions whose operation result is written to `Dn`; the
immediate form is described generically as `imm8(sign_ext) Op Dn → Dn`.
Its extension-function chapter says UDF00–UDF15 perform user-defined
operations and return the result to a data register, while UDF20–UDF35 only
transfer operands. It mentions model-dependent multiplier, multiply-
accumulate, saturation, and other application operations, but gives no
Panasonic-wide assignment for immediate `0x40`, UDF04, or UDF05. Thus the
primary manual supports the integer UDF ABI and explicitly leaves the
operation mapping implementation/model-specific; it does not provide a
compatibility implementation for E120.

## Reproduction anchors

* Input: `generated/decoded/e120-main.bin`, base `0x60021020`, SHA-256
  `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
* Static disassembly: local GNU Binutils `objdump`, `-m mn10300` and
  `-m am33-2`, restricted to the address window around `0x604be685` and
  `0x60134383`.
* Reproducible caller byte window: address range `0x604be671` (inclusive) to
  `0x604be6b8` (exclusive), hex
  `5c04f0602002f8c80383f060a2c305cc8d00f108ddfe5cc7ff0000fccd00008043dd365cc7ff000081fccc00000040dd4526c7fff0245c0482f060dde05cc7ff000089dd265cc7`,
  SHA-256 `39a9de26c58fe50c075621a02fa17ff36306a4f0404304a128c7ca867a8ef5fa`.
* The existing `tools/mn103_runner.c` hard-codes `--architecture=mn10300` and
  exports 32 integer registers; this report does not alter that runner.

