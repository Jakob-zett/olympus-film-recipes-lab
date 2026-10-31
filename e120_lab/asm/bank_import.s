/* SPDX-License-Identifier: MIT
 * Read-only import into caller-owned staging memory.
 * Request: path, staging pointer, capacity=1984, unresolved-close token.
 * A nonzero close token blocks reuse; no automatic blind close retry.
 */
.text
.globl bank_import, bank_import_select, bank_import_end
bank_import:
    mov a0,a3
    mov (12,a3),d0
    cmp 0,d0
    bne invalid_request
    mov (8,a3),d0
    cmp 1984,d0
    bne invalid_request
    mov (4,a3),a2
    cmp 0,a2
    beq invalid_request
    mov a2,d0
    and 3,d0
    cmp 0,d0
    bne invalid_request
    mov (a3),a0
    cmp 0,a0
    beq invalid_request
    mov 0,d0
    mov d0,(a2)
    mov import_read_mode,a1
    call native_open,[],4
    cmp 0,a0
    beq import_bad
    mov a0,(12,a3)
    mov 0,d0
    mov 1,d1                 /* Olympus END, not C SEEK_CUR. */
    call native_seek,[d2,d3,a2,a3],20
    cmp 0,d0
    bne close_bad
    mov (12,a3),a0
    call native_tell,[d2,a2,a3],16
    cmp 1984,d0
    bne close_bad
    mov (12,a3),a0
    mov 0,d0
    mov 2,d1                 /* Olympus ABSOLUTE, not C SEEK_END. */
    call native_seek,[d2,d3,a2,a3],20
    cmp 0,d0
    bne close_bad
    mov a2,a0
    mov (12,a3),a1
    mov 1,d0
    mov 1984,d1
    call native_read,[d2,d3,a2,a3],24
    cmp 1984,d0
    bne close_bad
    mov (12,a3),a0
    mov 0,d0
    mov 1,d1
    call native_seek,[d2,d3,a2,a3],20
    cmp 0,d0
    bne close_bad
    mov (12,a3),a0
    call native_tell,[d2,a2,a3],16
    cmp 1984,d0
    bne close_bad
    mov (12,a3),a0
    call native_close,[d2,a2,a3],16
    cmp 0,d0
    bne import_bad
    mov 0,d0
    mov d0,(12,a3)
    mov a2,a0
    mov 1984,d0
    call bank_validate,[d2,d3,a2,a3],80
    cmp 0,d0
    bne import_bad
    mov a2,a0
    mov 0,d0
    ret [d2,d3,a2,a3],64
close_bad:
    mov (12,a3),a0
    call native_close,[d2,a2,a3],16
    cmp 0,d0
    bne import_bad
    mov 0,d0
    mov d0,(12,a3)
import_bad:
    mov 0,d0
    mov d0,(a2)              /* Failed staging data cannot remain a valid bank. */
invalid_request:
    mov 0,a0
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64

/* Extended trusted request adds private ID, baseline owner, destination owner.
 * Select only after a complete, closed and validated read. */
bank_import_select:
    mov a0,a3
    mov (16,a3),d0
    cmp 1,d0
    bcs invalid_request
    cmp 3,d0
    bhi invalid_request
    call bank_import,[d2,d3,a2,a3],64
    cmp 0,d0
    bne import_select_done
    mov a0,(4,sp)
    mov 1984,d0
    mov d0,(8,sp)
    mov (16,a3),d0
    mov d0,(12,sp)
    mov (20,a3),d0
    mov d0,(16,sp)
    mov (24,a3),d0
    mov d0,(20,sp)
    mov sp,a0
    add 4,a0
    call bank_select,[d2,d3,a2,a3],96
import_select_done:
    ret [d2,d3,a2,a3],64
import_read_mode:
    .asciz "r"
bank_import_end:
