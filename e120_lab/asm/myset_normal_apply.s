/* SPDX-License-Identifier: MIT
 * Normal Myset application, F0/64: d0 key53..56, d1 action0, a0 dispatcher.
 * Capture the actual old property41. The original normal core restores it.
 * Direct core call preserves its C0/20 ABI and exposes native inhibit status1.
 */
.text
.globl myset_normal_apply,normal_core_return,myset_target_bank_matches,myset_normal_apply_end
myset_normal_apply:
    mov d0,(4,sp)
    cmp 0,d1
    bne normal_bad
    cmp 53,d0
    bcs normal_bad
    cmp 56,d0
    bhi normal_bad
    cmp 0,a0
    beq normal_bad
    mov a0,d0
    and 3,d0
    cmp 0,d0
    bne normal_bad
    mov (284,a0),a1
    cmp 0,a1
    beq normal_bad
    mov a1,d0
    and 3,d0
    cmp 0,d0
    bne normal_bad
    mov (a1),d0
    cmp native_mcon_vtable,d0
    bne normal_bad
    mov 41,d0
    call native_current_get,[],4
    cmp 8,d0
    bhi normal_bad
    mov d0,(8,sp)
    mov (4,sp),d0
    call original_normal_core,[d2,d3],20
normal_core_return:
    cmp 1,d0
    beq normal_return
    cmp 0,d0
    bne normal_uncertain
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne normal_uncertain
    mov 41,d0
    call native_current_get,[],4
    mov (8,sp),d1
    cmp d1,d0
    bne normal_uncertain
    mov (4,sp),d0
    add -52,d0
    call myset_target_bank_matches,[d2,d3,a2,a3],32
    cmp 0,d0
    bne normal_uncertain
    mov 0,d0
    bra normal_return
normal_uncertain:
    mov 0x9ec5,d0
    bra normal_return
normal_bad:
    mov 0x9ec2,d0
normal_return:
    ret [d2,d3,a2,a3],64

/* d0 stored bank1..8; compare its full dense block with the current block.
 * Original initialized record pointers and serialized access are prerequisites.
 * This is a transfer check, not proof of all effective Current properties. */
myset_target_bank_matches:
    cmp 1,d0
    bcs target_bad
    cmp 8,d0
    bhi target_bad
    mov d0,d2
    mov (native_current_bank_pointer),a2
    mov (native_saved_bank_pointer),a3
    cmp 0,a2
    beq target_bad
    cmp 0,a3
    beq target_bad
    mov a2,d0
    mov a3,d1
    or d1,d0
    and 3,d0
    cmp 0,d0
    bne target_bad
target_advance:
    mov a3,d0
    add 8224,d0
    cmp a3,d0
    bcs target_bad
    mov d0,a3
    add -1,d2
    cmp 0,d2
    bne target_advance
    mov a2,d0
    add 8224,d0
    cmp a2,d0
    bcs target_bad
    mov a3,d1
    add 8224,d1
    cmp a3,d1
    bcs target_bad
    cmp a3,d0
    bls target_compare
    cmp a2,d1
    bhi target_bad
target_compare:
    mov 2056,d2
target_word:
    mov (a2),d0
    mov (a3),d1
    cmp d0,d1
    bne target_bad
    inc4 a2
    inc4 a3
    add -1,d2
    cmp 0,d2
    bne target_word
    mov 0,d0
    ret [d2,d3,a2,a3],32
target_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],32
myset_normal_apply_end:
