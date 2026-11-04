# E120 expanded section: post-read/cache contract audit

Status: static callee audit plus an independently executed packet fragment
for Stock and the exact candidate. No camera, storage write, MMIO service or
candidate-byte change.

## Result

The expanded endpoint is consumed by the original loader's read request. The
post-read continuation constructs a descriptor for `0x60080B75`; that callee
consumes descriptor words and writes fixed hardware-register pairs. Its exact
hardware role is not identified, so it must not be called a cache flush or MPU
update without further E120 proof.

## Exact current path

At `0x6004206f..0x6004212a`, the original continuation:

1. Reads the selected section at `0xa1c1803c` and status at `0xa1c18045`.
2. Calls `0x60069138` with the existing stack frame and startup state.
3. Builds a descriptor at `SP+12` (bytes `00 00 08 01 01`), calls the
   global-end selector at `0x6004200d` with selector `8`, stores its result at
   `SP+20`, converts a table-derived address through `0x6007f640` into `SP+24`,
   and stores `1` at `SP+28`.
4. Calls `0x60081056` with no arguments, then calls `0x60080b75` with
   `a0=SP+12`.
5. At `0x6004210c`, calls the constructor dispatcher `0x6006da1c` with section
   index `a2`.
6. Sets the loaded-mask byte at `0xa1c18044`, clears the selector, and returns
   at `0x6004212a`.

The inspected `0x60081056` body clears the low two bits in `0x99700000` and writes zero to
`0x99700004`. One-level callee `0x60080b75` consumes descriptor words and
writes `0x99700040..0x9970007c` register pairs plus global control bits. The
hardware role remains unidentified; do not label it cache/MPU without proof.
The earlier `0x99700070` address was a little-endian decoding error: literal
bytes `00 00 70 99` are `0x99700000`.
The diagnostic branch now identifies the SDK routine as
`per_dbg_sup_setting` ([source audit](evidence/range-controller-source.json)).
The source's debug-support name further rules out treating this path as a
proven cache-maintenance mechanism. Silicon-level permissions remain unknown.

The [native packet probe](loader_region_packet_probe.py) executes
`0x600420b7..0x600420f7` on both byte-exact Stock and the current full candidate.
The 20 packet bytes are equal. Its address words are `0x61104000` (selector8,
SP+20) and `0x60673000` (SP+24), not `0x603f0000`. The latter comes from
table `0x60026cd0 + 3*12`, word+8: the following section4 boundary. Candidate
END3 `0x60665000` is before that numeric interval, so this packet cannot be
described as a new explicit mapping of the extension. Neither does the raw
interval establish that the extension is unmapped: grant/deny/cache meanings
remain unknown. [Native comparison](evidence/loader-region-packet.json).

The [register-writer probe](loader_register_writer_probe.py) verifies that
packet+12 (`0x60673000`) goes to `0x99700058` and packet+8 (`0x61104000`)
to `0x9970005c`. Two fills, write-only outputs and read-only neighbors pass.
This is a post-admission excerpt, not a complete controller call. The strict
entry stops immediately at read32 `0x99700000`; no register-zero or readiness
value is supplied. Hardware meaning and complete controller return remain open.

The endpoint-dependent read itself remains coherent: the candidate changes
`0x60042041` from `0x60662000` to `0x60665000`; the loader wrapper then reads
the original `0x11000` + `0x260000` chunks and an endpoint-derived final
`0x4000` chunk, totaling `0x275000`. This proves the logical extent path only.

## What blocks delivery

The current evidence still lacks E120-specific proof of instruction-cache
visibility, MPU/executable permissions, DMA coherency, physical ownership, and
quiescent unload/reload for the extra `0x3000` bytes. The static path does not
show a stale `0x272000` length in descriptor setup. The next bounded task is
to identify the E120 meaning of this descriptor; do not add a guessed flush or
a guessed region descriptor.

## Inputs and hashes

- Decoded E120 1.4 main: `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
- Current `oem_linked.py` source: `ef6f3e1b77832b21f026804e90bc5a54f2db4340d7f76724819520e242a5eac8`.
- Current `oem_linked_boot.py` source: `76f82bbed81e4c2427c92686e9c0cb9f077f4f71c681574ffb743bdc548efbec`.
- Current `loader_completion.py` source: `db41973c45e6cbe3383b1f56ba2a71d331a9076de6fa3753f5cd0fbdcef6e220`.
