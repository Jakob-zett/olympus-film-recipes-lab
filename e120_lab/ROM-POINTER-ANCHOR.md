# ROM pointer anchor: `0x6003E33F`

Checked 4 November 2026. **One original pointer-table overlap is qualified; physical placement remains unproven.**

## Evidence

- Exact decoded E120 main image: `generated/decoded/e120-main.bin`, base `0x60021020`, SHA-256 `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
- CPU configuration word at `0x60041410 + 204` is the table pointer `0x6003DF74`.
- The original consumer beginning at `0x60031AEB` loads that configuration field (`mov (204,a0),a1`), masks its requested ID with `0x0FFF`, scales it with `asl2`, and accesses **`table + ((id & 0x0FFF) * 4) - 4`**. Its original validation reads the maximum low ID through config +60: `0x60041344 +2` contains **255**.
- For ID **243**, the aligned cell is `0x6003E33C` (zero-based index242). Its decoded bytes are `b8 93 80 61`, i.e. pointer `0x618093B8`. Its successor contains `30 94 80 61`, value `0x61809430`.
- The target `0x6003E33F` is byte3 of the first cell. The raw four-byte window begins `61 30 94 80` (`0x80943061` little-endian); it crosses those two cells.
- This corrects the rejected draft's index370, wrong cell value, wrong cross-boundary bytes, and omitted -4 displacement. The [reproducible check](rom_pointer_anchor.py) asserts the exact main hash, getter instruction bytes, limit, cell values and arithmetic. The [result](evidence/rom-pointer-anchor.json) passes.

## Qualification boundary

This locally explains one of the seven prior main-image hits: six main hits, eleven opaque-resource hits and one component101 hit remain (**18 total**). It does not prove physical ROM mapping, ownership/free space of the proposed extension, scheduler initialization, or camera-task use. `physical_space_proven` remains `false`.

Reproduce with the lab Python and `PYTHONPATH=.`:

```sh
python -m e120_lab.rom_pointer_anchor \
  --image generated/decoded/e120-main.bin \
  --out generated/rom-pointer-anchor-verified/report.json
```
