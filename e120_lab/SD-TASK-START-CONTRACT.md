# E120 SD task 95: bounded start/caller contract

Status: **negative static result** (4 November 2026). This is an offline,
bounded lookup against the decoded E120 main image. It performed no camera,
flash, SD, USB, network, or device operation. The byte-window evidence and
hashes are in [`generated/sd-task-start-v1/report.json`](../generated/sd-task-start-v1/report.json).

## Fixed identity and registration

The image is `generated/decoded/e120-main.bin`, base `0x60021020`, length
`21,364,672`, SHA-256
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.

CPU0 record 95 is at `0x6003a128` (stride 28) and is:

```text
id=0x5f, word4=0, word8=0, entry=0x60eb8522, word16=0x2d, allocation_size_source=0x800, aux=0
```

Its pointer-table cell is `0x6003e0ec`, containing task object
`0x61804ed0`. The generic record-to-object copy transfers the 24-byte record
suffix from source offset 4 to object offset 68; the entry consequently lands
at `0x61804f1c` (object + 76). These are registration/object-construction
facts, not proof that the task is dispatched.

## What the bounded caller paths establish

The startup-sequence function `0x60032bd8` is called by `0x60032b23` and
iterates the CPU0 runtime array. For each object it checks the object state
mask at `object+16` and bit 2 at `object+68`, then calls the object initializer
`0x60032654`. The path contains no load or comparison of ID `0x5f`, entry
`0x60eb8522`, record `0x6003a128`, pointer cell `0x6003e0ec`, or object
`0x61804ed0`. Thus task 95 can enter this path only if its object is already in
the runtime array and satisfies the runtime gates. ROM pointer-table
membership is already proven by the lookup above; runtime initialization and
activation timing remain unqualified.

The direct callers of `0x60032654` are `0x600307c8`, `0x600308c7`,
`0x60031d2d`, `0x60032c18`, `0x60036c18`, and `0x6003781b`. Their bounded
windows show object-state/list operations and, in one path, a CPU-index branch;
none binds the calls to task ID `0x5f` or the record-95 entry. The initializer
resets object fields and may call `0x60034b87`; it is not a public task-start
wrapper and does not itself dispatch `0x60eb8522`.

The two requested API wrappers are also independent of task 95 in the bounded
static paths:

* `0x602ca7c9` calls `0x602be184` then `0x60e533d0`; its only direct caller
  found here is `0x6084df3e`.
* `0x602ca7e5` calls `0x602be184` and repeated `0x602be1c3`; its only direct
  caller found here is `0x6084ddb9`.

Neither wrapper nor either caller references the task-95 ID, record, pointer,
object, or entry. The entry body at `0x60eb8522` is present as the record’s
entry word and contains its own startup calls, but no encoded direct `CALL` to
that address occurs in the scanned image. Its eventual invocation is therefore
an unresolved indirect scheduler/task-dispatch contract.

## Contract conclusion

The evidence establishes this order only:

1. record 95 registration and pointer-table binding;
2. generic record-to-object field copy;
3. runtime-array/state-gate inspection;
4. conditional object initialization.

It does **not** establish an explicit caller, queue insertion, public start
wrapper, scheduler dispatch, physical trigger, or task execution for ID `0x5f`.
No claim is made about service ID60, a physical OK key or SD mount/update.
Only Stock Main was read; that describes the analysis input and does not
prove updater execution is independent of modified or damaged section3.
