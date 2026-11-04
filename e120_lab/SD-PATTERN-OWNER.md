# E120 SD pattern-array owner: bounded lookup

Status: **bounded owner established for the copied Main DATA initializer**.

This is a new bounded static lookup against the verified original E120 1.4
main payload only. It does not qualify the SD route, a camera update, or any
physical loading path.

## Input guard

- `generated/decoded/e120-main.bin`
- length `21,364,672` (`0x01462000`)
- flat base `0x60021020`, end `0x61480fe0`
- SHA-256 `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`

The existing 11-record table at `0x60f6e958..0x60f6ea8c` is intact. Its
pattern-array words point to `0x615f9498..0x615f94d8`, outside the main flat
extent. The E120 wildcard pointer word remains `0x601ecf5c -> 0x60f6e898`
(`E120????BIN`).

## Two targeted owner paths

1. **Main-image pointer ownership scan.** Every little-endian occurrence of
   each of the eleven external target words occurs exactly once in the main
   payload, at the corresponding SD-table record (+16), e.g.
   `0x615f9498` at `0x60f6e968`. The final record at `0x60f6ea70` has
   `+16 = 0x615f949c` and count `4`.
2. **Existing startup/data-copy descriptors.** The pinned startup-data proof
   maps only the main initialized-data range
   `0x601d0000..0x601ef4cc` (128,204 bytes) to runtime
   `0x615dc540..0x615fba0c`. Its native request is the main-data tuple
   `0x404af000 -> 0xa15dc540`, length `0x1f4cc`; it does not name component
   `0x101`. Mapping by the exact copied-data delta gives:

   ```text
   0x615f9498 -> 0x601ecf58 -> 0x60f6e88c = S120????BIN
   0x615f949c -> 0x601ecf5c -> 0x60f6e898 = E120????BIN
   0x615f94a0 -> 0x601ecf60 -> 0x60f6e8a4 = G120????BIN
   0x615f94a4 -> 0x601ecf64 -> 0x60f6e8b0 = H120????BIN
   0x615f94a8 -> 0x601ecf68 -> 0x60f6e8bc = W120????BIN
   ```

   Thus the four-entry array owned by the final SD record is a copied Main
   DATA initializer and its first entry is the original E120 wildcard.

## Result

This proves the software ownership chain `copied Main DATA -> SD table
array -> S120/E120/G120/H120/W120 wildcard pool`, including the exact E120
entry. Component `0x101` is not needed for this owner chain. It does not prove
SD activation, camera acceptance, flash programming, recovery, or physical
delivery.

The [verifier](sd_pattern_owner.py) reruns the original startup-request
instructions through `initialization_probe.startup_data`, bounds the array
inside the returned DATA bytes and decodes all four pointers. The
[current report](evidence/sd-pattern-owner.json) pins the native request,
represented storage bytes and six source identities. It does not execute
the storage backend.
