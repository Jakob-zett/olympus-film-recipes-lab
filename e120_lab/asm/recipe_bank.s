/* SPDX-License-Identifier: MIT
 * E1BK: three independent pointer-free definitions, 1984 bytes total.
 * Trusted caller request: bank, byte length, private ID, baseline owner, output owner.
 */
.text
.globl bank_validate, bank_select, bank_code_end
.globl bank_stage,bank_commit,bank_cancel,bank_commit_select

/* a0 bank; fixed admitted extent, CRC field treated as zero. */
bank_crc:
    mov a0,a2
    mov -1,d2
    mov 0,d3
crc_byte:
    movbu (a2),d0
    inc a2
    cmp 56,d3
    bcs crc_input
    cmp 60,d3
    bcc crc_input
    mov 0,d0
crc_input:
    xor d0,d2
    mov 8,d1
crc_bit:
    mov d2,d0
    and 1,d0
    lsr 1,d2
    cmp 0,d0
    beq crc_next_bit
    xor 0xedb88320,d2
crc_next_bit:
    add -1,d1
    cmp 0,d1
    bne crc_bit
    add 1,d3
    cmp 1984,d3
    bne crc_byte
    mov d2,d0
    xor -1,d0
    ret [d2,d3,a2,a3],32

/* a0/a1 names, 32 bytes each; d0 = equality. */
names_equal:
    mov 8,d2
names_loop:
    mov (a0),d0
    mov (a1),d1
    cmp d0,d1
    bne names_differ
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne names_loop
    mov 1,d0
    ret [d2],8
names_differ:
    mov 0,d0
    ret [d2],8

/* a0 bank, d0 byte length. Reject before any destination/source-owner access. */
bank_validate:
    cmp 1984,d0
    bne bank_bad
    mov a0,d1
    and 3,d1
    cmp 0,d1
    bne bank_bad
    mov a0,a3
    mov (a3),d0
    cmp 0x4b423145,d0
    bne bank_bad
    movhu (4,a3),d0
    cmp 1,d0
    bne bank_bad
    movhu (6,a3),d0
    cmp 3,d0
    bne bank_bad
    mov (8,a3),d0
    cmp 640,d0
    bne bank_bad
    mov (12,a3),d0
    cmp 1984,d0
    bne bank_bad
    mov (16,a3),d0
    cmp 0,d0
    beq bank_bad
    mov (20,a3),d0
    cmp 0,d0
    bne bank_bad
    mov (60,a3),d0
    cmp 0,d0
    bne bank_bad
    mov a3,a1
    add 24,a1
    mov bank_firmware_sha,a0
    mov 8,d2
hash_loop:
    mov (a0),d0
    mov (a1),d1
    cmp d0,d1
    bne bank_bad
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne hash_loop
    mov a3,a0
    call bank_crc,[d2,d3,a2,a3],32
    mov (56,a3),d1
    cmp d0,d1
    bne bank_bad
    mov a3,a2
    add 64,a2
    mov 1,d3
record_loop:
    mov (a2),d0
    cmp d0,d3
    bne bank_bad
    mov a2,a1
    add 4,a1
    mov 0,d0
    mov d0,(4,sp)
    mov d0,(8,sp)
    mov 0,d2
name_loop:
    movbu (a1),d0
    inc a1
    mov (4,sp),d1
    cmp 0,d1
    bne name_padding
    cmp 0,d0
    beq name_end
    cmp 32,d0
    bcs bank_bad
    cmp 126,d0
    bhi bank_bad
    cmp 0,d2
    bne name_character
    cmp 32,d0
    beq bank_bad
name_character:
    mov d0,(8,sp)
    bra name_next
name_end:
    cmp 0,d2
    beq bank_bad
    mov (8,sp),d1
    cmp 32,d1
    beq bank_bad
    mov 1,d0
    mov d0,(4,sp)
    bra name_next
name_padding:
    cmp 0,d0
    bne bank_bad
name_next:
    add 1,d2
    cmp 32,d2
    bne name_loop
    mov (4,sp),d0
    cmp 1,d0
    bne bank_bad
    mov a2,a1
    add 36,a1
    mov 2,d2
wb_loop:
    movbu (a1),d0
    inc a1
    extb d0
    cmp -7,d0
    blt bank_bad
    cmp 7,d0
    bgt bank_bad
    add -1,d2
    cmp 0,d2
    bne wb_loop
    movhu (38,a2),d0
    cmp 1024,d0
    bhi bank_bad
    mov a2,a1
    add 40,a1
    mov 33,d2
hsl_validate:
    movhu (a1),d0
    add 2,a1
    exth d0
    cmp 0,d0
    beq hsl_next
    cmp 17,d0
    beq hsl_next
    cmp -17,d0
    bne bank_bad
hsl_next:
    add -1,d2
    cmp 0,d2
    bne hsl_validate
    mov 3,d2
reserved_short:
    movhu (a1),d0
    add 2,a1
    cmp 0,d0
    bne bank_bad
    add -1,d2
    cmp 0,d2
    bne reserved_short
    mov 0,d1
    mov 256,d2
tone_validate:
    movhu (a1),d0
    add 2,a1
    cmp 1023,d0
    bhi bank_bad
    cmp d1,d0
    bcs bank_bad
    mov d0,d1
    add -1,d2
    cmp 0,d2
    bne tone_validate
    mov 4,d2
reserved_tail:
    mov (a1),d0
    inc4 a1
    cmp 0,d0
    bne bank_bad
    add -1,d2
    cmp 0,d2
    bne reserved_tail
    add 640,a2
    add 1,d3
    cmp 4,d3
    bne record_loop
    mov a3,a0
    add 68,a0
    mov a3,a1
    add 708,a1
    call names_equal,[d2],8
    cmp 0,d0
    bne bank_bad
    mov a3,a0
    add 68,a0
    mov a3,a1
    add 1348,a1
    call names_equal,[d2],8
    cmp 0,d0
    bne bank_bad
    mov a3,a0
    add 708,a0
    mov a3,a1
    add 1348,a1
    call names_equal,[d2],8
    cmp 0,d0
    bne bank_bad
    mov 0,d0
    ret [d2,d3,a2,a3],80
bank_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],80

/* a0 trusted 20-byte request: bank, length, ID, baseline owner, output owner. */
bank_select:
    mov 0,d1
    mov d1,(44,sp)
    bra bank_materialize
bank_stage:
    mov 1,d1
    mov d1,(44,sp)
bank_materialize:
    mov a0,a3
    mov (a3),a0
    mov a0,(8,sp)
    mov (4,a3),d0
    call bank_validate,[d2,d3,a2,a3],80
    cmp 0,d0
    bne select_done
    mov (8,a3),d0
    mov d0,(12,sp)
    cmp 1,d0
    bcs select_bad
    cmp 3,d0
    bhi select_bad
    mov (8,sp),a0
    add 64,a0
    cmp 1,d0
    beq record_found
    add 640,a0
    cmp 2,d0
    beq record_found
    add 640,a0
record_found:
    mov a0,(28,sp)
    mov (12,a3),a1
    mov a1,(16,sp)
    cmp 0,a1
    beq select_bad
    mov (16,a3),a2
    mov a2,(20,sp)
    cmp 0,a2
    beq select_bad
    cmp a1,a2
    beq select_bad
    mov (14652,a2),d0
    cmp 0,d0
    bne select_bad
    mov (14656,a2),d0
    cmp 0,d0
    bne select_bad
    mov (14648,a2),a0
    cmp 0,a0
    beq destination_empty
    mov a2,a1
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne select_bad
destination_empty:
    mov (16,sp),a1
    mov (14648,a1),a0
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne select_bad
    mov psw,d0
    btst 0x800,d0
    beq select_bad
    mov d0,(40,sp)
    and 0xf7ff,psw
    mov (16,sp),a1
    movhu (14668,a1),d0
    cmp 65535,d0
    beq source_full
    mov a1,d0
    call native_acquire,[],4
    mov a0,(24,sp)
    mov (40,sp),d1
    mov d1,psw
    mov (16,sp),a1
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne release_bad
    mov (24,sp),a0
    movhu (136,a0),d0
    cmp 0,d0
    bne release_bad
    movhu (148,a0),d0
    cmp 0,d0
    bne release_bad
    add 268,a0
    mov (28,sp),a1
    add 40,a1
    mov 11,d3
preflight_record:
    mov 3,d2
preflight_axis:
    movhu (a0),d0
    exth d0
    movhu (a1),d1
    exth d1
    add d1,d0
    cmp -32768,d0
    blt release_bad
    cmp 32767,d0
    bgt release_bad
    add 2,a0
    add 2,a1
    add -1,d2
    cmp 0,d2
    bne preflight_axis
    add 22,a0
    add -1,d3
    cmp 0,d3
    bne preflight_record
    mov (20,sp),a0
    mov a0,a1
    add 14652,a1
    call native_select,[d2,d3,a2,a3],24
    cmp 1,d0
    bne release_bad
    mov (20,sp),a0
    mov (14652,a0),a0
    mov a0,(32,sp)
    mov (24,sp),a1
    mov 1046,d2
copy_template:
    mov (a1),d0
    mov d0,(a0)
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne copy_template
    mov (32,sp),a2
    mov a2,a0
    add 3360,a0
    mov a0,(8,a2)
    mov a2,a0
    add 256,a0
    mov a0,(16,a2)
    mov (28,sp),a1
    movhu (36,a1),d0
    movhu d0,(136,a2)
    movhu (38,a1),d0
    movhu d0,(148,a2)
    add 112,a1
    mov a2,a0
    add 3360,a0
    mov 128,d2
copy_tone:
    mov (a1),d0
    mov d0,(a0)
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne copy_tone
    mov a2,a0
    add 268,a0
    mov (28,sp),a1
    add 40,a1
    mov 11,d3
apply_record:
    mov 3,d2
apply_axis:
    movhu (a0),d0
    exth d0
    movhu (a1),d1
    exth d1
    add d1,d0
    movhu d0,(a0)
    add 2,a0
    add 2,a1
    add -1,d2
    cmp 0,d2
    bne apply_axis
    add 22,a0
    add -1,d3
    cmp 0,d3
    bne apply_record
    mov (16,sp),d0
    call native_release,[],4
    mov (44,sp),d0
    cmp 1,d0
    beq stage_done
    call preset_clear,[d2,d3,a2,a3],32
    mov (20,sp),a0
    mov a0,a1
    add 14652,a1
    mov 1,d0
    call native_publish,[d2,a2,a3],20
    mov (20,sp),a0
    call preset_select,[d2,d3,a2,a3],64
    cmp 0,d0
    bne select_done
    mov (32,sp),a0
    mov (12,sp),d1
select_done:
    ret [d2,d3,a2,a3],96
stage_done:
    mov (32,sp),a0
    mov (12,sp),d1
    mov 0,d0
    ret [d2,d3,a2,a3],96
source_full:
    mov (40,sp),d1
    mov d1,psw
    bra select_bad
release_bad:
    mov (16,sp),d0
    call native_release,[],4
select_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],96

/* a0 owner. Internal validation of a reserved private stage; frame F0,32. */
check_stage:
    mov a0,a3
    cmp 0,a3
    beq stage_invalid
    mov a3,d0
    and 3,d0
    cmp 0,d0
    bne stage_invalid
    mov psw,d0
    btst 0x800,d0
    beq stage_invalid
    mov (14652,a3),a0
    cmp 0,a0
    beq stage_invalid
    mov (14648,a3),d0
    cmp a0,d0
    beq stage_invalid
    mov (14656,a3),d0
    cmp 0,d0
    bne stage_invalid
    mov a3,a1
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne stage_invalid
    mov 0,d0
    ret [d2,d3,a2,a3],32
stage_invalid:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],32

/* a0 owner, frame F0,64. Pre-publication refusal leaves selection intact.
 * 0x9ec5 means failure after publication and requires explicit teardown. */
bank_commit:
    mov a0,a3
    call check_stage,[d2,d3,a2,a3],32
    cmp 0,d0
    bne commit_done
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne commit_bad
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    mov capture_registry,a0
    mov (a0),d0
    cmp 0x52433245,d0
    bne commit_restore_bad
    mov (4,a0),a1
    movhu (14668,a3),d0
    cmp 0,a1
    beq commit_unselected
    cmp a3,a1
    bne commit_restore_bad
    cmp 1,d0
    bne commit_restore_bad
    bra commit_release_pin
commit_unselected:
    cmp 0,d0
    bne commit_restore_bad
commit_release_pin:
    call preset_clear,[d2,d3,a2,a3],32
    mov (4,sp),d0
    mov d0,psw
    mov a3,a0
    mov a3,a1
    add 14652,a1
    mov 1,d0
    call native_publish,[d2,a2,a3],20
bank_commit_select:
    mov a3,a0
    call preset_select,[d2,d3,a2,a3],64
    cmp 0,d0
    beq commit_done
    mov 0x9ec5,d0
commit_done:
    ret [d2,d3,a2,a3],64
commit_restore_bad:
    mov (4,sp),d0
    mov d0,psw
commit_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64

/* a0 owner, frame F0,32. Reserved scratch bytes become reusable. */
bank_cancel:
    mov a0,a3
    call check_stage,[d2,d3,a2,a3],32
    cmp 0,d0
    bne cancel_done
    mov 0,d0
    mov d0,(14652,a3)
cancel_done:
    ret [d2,d3,a2,a3],32

.balign 4
bank_firmware_sha:
    .byte 0x30,0x96,0x82,0xc0,0x5a,0x96,0xd3,0x07
    .byte 0x9e,0xbc,0xae,0x59,0x81,0x69,0xd4,0x87
    .byte 0xfe,0xa7,0xf8,0xb2,0x53,0x1d,0x8a,0xe9
    .byte 0x94,0x45,0xd6,0x3e,0x80,0xea,0x7a,0x39
bank_code_end:
