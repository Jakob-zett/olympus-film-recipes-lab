/* SPDX-License-Identifier: MIT
 * Native bank0 identity and complete 2056-word readback. Public ABI F0/32.
 * Original initialized bank pointers and serialized CPU0 access are required.
 * CRC32 identifies accidental changes; it is not an authentication mechanism.
 */
.text
.globl myset_bank_crc,myset_return_seal_history
.globl myset_return_bank_intact,myset_return_settings_match,myset_bank_guard_end

/* a0 points to exactly 8224 readable bytes. */
myset_bank_crc:
    mov a0,a2
    mov -1,d2
    mov 8224,d3
bank_crc_byte:
    movbu (a2),d0
    inc a2
    xor d0,d2
    mov 8,d1
bank_crc_bit:
    mov d2,d0
    and 1,d0
    lsr 1,d2
    cmp 0,d0
    beq bank_crc_next
    xor 0xedb88320,d2
bank_crc_next:
    add -1,d1
    cmp 0,d1
    bne bank_crc_bit
    add -1,d3
    cmp 0,d3
    bne bank_crc_byte
    mov d2,d0
    xor -1,d0
    ret [d2,d3,a2,a3],32

/* a0 current, a1 saved; reject null, alignment, wrap and overlap. ABI00/4. */
bank_pointers:
    mov (native_current_bank_pointer),a0
    mov (native_saved_bank_pointer),a1
    cmp 0,a0
    beq bank_pointers_bad
    cmp 0,a1
    beq bank_pointers_bad
    mov a0,d0
    mov a1,d1
    or d1,d0
    and 3,d0
    cmp 0,d0
    bne bank_pointers_bad
    mov a0,d0
    add 8224,d0
    cmp a0,d0
    bcs bank_pointers_bad
    mov a1,d1
    add 8224,d1
    cmp a1,d1
    bcs bank_pointers_bad
    cmp a1,d0
    bls bank_pointers_ok
    cmp a0,d1
    bls bank_pointers_ok
bank_pointers_bad:
    mov 0x9ec2,d0
    ret [],4
bank_pointers_ok:
    mov 0,d0
    ret [],4

/* Only after the original bank0 save: require the complete source/destination
 * transfer to match before sealing. Phase3 binds the saved ID to this bank. */
myset_return_seal_history:
    mov return_history,a3
    mov (4,a3),d0
    cmp 1,d0
    bne bank_guard_bad
    call bank_pointers,[],4
    cmp 0,d0
    bne bank_guard_return
    mov 2056,d2
bank_seal_compare:
    mov (a0),d0
    mov (a1),d1
    cmp d0,d1
    bne bank_guard_bad
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne bank_seal_compare
    mov (native_saved_bank_pointer),a0
    call myset_bank_crc,[d2,d3,a2,a3],32
    mov d0,(12,a3)
    mov 3,d0
    mov d0,(4,a3)
    mov 0,d0
    bra bank_guard_return

myset_return_bank_intact:
    mov return_history,a3
    mov (4,a3),d0
    cmp 3,d0
    beq bank_guard_check
    cmp 2,d0
    bne bank_guard_bad
bank_guard_check:
    call bank_pointers,[],4
    cmp 0,d0
    bne bank_guard_return
    mov a1,a0
    call myset_bank_crc,[d2,d3,a2,a3],32
    mov (12,a3),d1
    cmp d0,d1
    bne bank_guard_bad
    mov 0,d0
    bra bank_guard_return

myset_return_settings_match:
    call myset_return_bank_intact,[d2,d3,a2,a3],32
    cmp 0,d0
    bne bank_guard_return
    call bank_pointers,[],4
    cmp 0,d0
    bne bank_guard_return
    mov 2056,d2
bank_compare_loop:
    mov (a0),d0
    mov (a1),d1
    cmp d0,d1
    bne bank_guard_bad
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne bank_compare_loop
    mov 0,d0
    bra bank_guard_return
bank_guard_bad:
    mov 0x9ec2,d0
bank_guard_return:
    ret [d2,d3,a2,a3],32
myset_bank_guard_end:
