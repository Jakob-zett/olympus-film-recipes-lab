# E120 foreign-CPU startup contract (static, bounded)

Status: native per-CPU binding and conditional inbox-writer excerpts are now
qualified in four isolated cases. No physical secondary CPU or device was
accessed. This is not a scheduler, live-peer, inter-CPU, or physical boot
qualification. [Native results](evidence/foreign-cpu-startup.json).

## Pinned input and arithmetic

`generated/decoded/e120-main.bin` was read before disassembly. Its size is
21,364,672 bytes and its SHA-256 is
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
The image base is `0x60021020`; all addresses below were recomputed from the
image bytes (little-endian 32-bit fields), not inferred from a stride.

The existing CPU0 config at `0x60041410` has `config+380 = 3`,
`config+332 = 0xa1c64740`, and `config+320 = 0x40` (64 entries, 256 bytes).
The wait loop at `0x60031f35..0x60031f99` enumerates indices `1..config+380-1`,
loads each config from the shared table at `0x8ff00004 + 4*CPU-index`, then
reads that config's `+332` inbox pointer. A first inbox word of `0xffffffff`
means no pending item; no empty-inbox assumption is supplied here.

## Native CPU1 producer

Entry `0x60033920` rejects any CPU index other than 1. At
`0x60033932..0x60033946` it computes `0x8ff00004 + 4*CPU-index` and stores the
immediate config pointer `0x6004159c` into that slot, then calls the common
config binder `0x600334c1`. This is the actual CPU1 binding; it does not reuse
the CPU0 immediate `0x60041410`.

Bytes at the CPU1 config were recomputed as:

| field | value |
|---|---:|
| `0x6004159c + 320` | `0x40` (64 entries) |
| `0x6004159c + 332` | `0xa1c64b70` |
| `0x6004159c + 380` | `0x3` |

The actual pointer load at `0x6003398d..0x60033999` obtains `config+332`.
The surrounding startup waits on the native service at `0x60039275`, then
`0x600339ac..0x600339ba` writes `0xffffffff`
to 64 consecutive 32-bit inbox entries. Therefore the producer/source/dest/
extent is: CPU1 entry `0x60033920`; source config `0x6004159c` fields +332/+320;
destination `0xa1c64b70`; extent `64 * 4 = 256` bytes; value per word
`0xffffffff`.

## Native CPU2 producer

Entry `0x600339d0` rejects any CPU index other than 2. At
`0x600339e2..0x600339f6` it computes the same shared table index and stores the
distinct immediate config pointer `0x60041728`, then calls the common config
binder `0x600334c1`.

Bytes at the CPU2 config were recomputed as:

| field | value |
|---|---:|
| `0x60041728 + 320` | `0x10` (16 entries) |
| `0x60041728 + 332` | `0xa1c64d98` |
| `0x60041728 + 380` | `0x3` |

The pointer load at `0x60033a3d..0x60033a49` obtains `config+332`; the surrounding
startup waits on the same native service. Writer `0x60033a5c..0x60033a6a`
then writes `0xffffffff` to 16 consecutive 32-bit inbox
entries. Therefore the producer/source/dest/extent is: CPU2 entry `0x600339d0`;
source config `0x60041728` fields +332/+320; destination `0xa1c64d98`; extent
`16 * 4 = 64` bytes; value per word `0xffffffff`.

## Boundary

The [bounded verifier](foreign_cpu_startup.py) executes each CPU's original
entry guard/binding, then separately composes the ROM pointer load and
post-gate writer. Two poison fills per CPU produce the same outputs with
read-only guards intact. The common initializer and gate admission/release
are not executed. Thus the inbox-clearing result is conditional on a startup
point, not proof of the contents of a running peer's inbox.

The [joined wait](evidence/myset-foreign-binding.json) transfers only the four
natively generated CPU1 binding bytes. It deliberately does not transfer any
FF inbox output. The exact clone now stops at `0x60031f71`, Read32
`0xa1c64b70`; the original snapshot is unchanged. No queue/peer result is
supplied and no further inbox-state continuation is justified by this proof.

This does not prove that either entry was physically scheduled,
released, acknowledged, or returned; it does not prove the contents or
ownership of the peer RAM; and it does not establish reset/restart ordering,
interrupt delivery, cache coherence, or a camera task's peer lifecycle. The
earlier CPU0 slot-read fault is closed only within the declared native-binding
scenario. No guessed counters, acknowledgements, peer replies, or generic
RTOS model are added.

## Native kernel object-list boundary (one targeted path)

The initializer chain at `0x60032d7b` calls `0x60032e2a` immediately after
the task-record loop. `0x60032e2a` loads `config+128` and consumes a
zero-terminated sequence of 12-byte records: it reads a 16-bit header at
record offset `+0`, maps the high 4 bits through the per-CPU table at
`config+204`, maps the low 12 bits as a 4-byte index, reads the object pointer
from the selected table cell minus 4, and stores the record's pointer field
(`+8`) into object offset `+52`. The loop advances by 12 bytes and stops when
the header is zero.

Recomputed ROM pointers are CPU0 `config+128 = 0x6003a614`, CPU1
`config+128 = 0x6003d1b0`, and CPU2 `config+128 = 0x6003da84`. The first
16-bit header at each of these three lists is `0x0000`; therefore this native
path consumes zero records for each CPU. It produces no semaphore ID 54 and no
semaphore count. The prior task list (`config+124`) is a separate 28-byte
record loop and is not a semaphore-count source. The runtime semaphore 54
wait therefore remains without a proven object/count producer; no host count
or proxy object was injected.

