/* SPDX-License-Identifier: MIT
 * Owned preset copy for a job with the separately qualified 32-byte tail.
 * Source leases are held only during validation/copy, then released.
 */
.text
.globl snapshot_take, snapshot_drop, snapshot_get, snapshot_apply_wb
.globl snapshot_copy_loop, snapshot_copy_done, snapshot_malloc_return
.globl packer_hook, job_free_hook, owned_code_end
.globl validate_source

/* a0 = source descriptor, a1 = source owner. d0: 0 legacy, 1 valid, 2 invalid. */
validate_source:
    mov a0,a2
    cmp 0,a2
    beq legacy
    add 1640,a1
    mov 3,d2
slot_loop:
    cmp a1,a2
    beq private_slot
    add 4184,a1
    add -1,d2
    cmp 0,d2
    bne slot_loop
    bra legacy
private_slot:
    mov (128,a2),d0
    cmp 0x52503245,d0
    beq private_v2
    mov (32,a2),d0
    cmp 0x52503145,d0
    beq invalid
    bra legacy
private_v2:
    movhu (132,a2),d0
    cmp 2,d0
    bne invalid
    movhu (134,a2),d0
    cmp 12,d0
    bne invalid
    movhu (138,a2),d0
    cmp 0,d0
    bne invalid
    movbu (136,a2),d0
    extb d0
    cmp -7,d0
    blt invalid
    cmp 7,d0
    bgt invalid
    movbu (137,a2),d0
    extb d0
    cmp -7,d0
    blt invalid
    cmp 7,d0
    bgt invalid
    mov a2,a1
    add 3360,a1
    mov (8,a2),a0
    cmp a1,a0
    bne invalid
    mov a2,a1
    add 256,a1
    mov (16,a2),a0
    cmp a1,a0
    bne invalid
    mov (a2),d0
    cmp native_main_start,d0
    bcs invalid
    cmp native_last_curve,d0
    bhi invalid
    and 1,d0
    cmp 0,d0
    bne invalid
    mov (140,a2),d0
    cmp 0x52473245,d0
    bne invalid
    movhu (144,a2),d0
    cmp 2,d0
    bne invalid
    movhu (146,a2),d0
    cmp 12,d0
    bne invalid
    movhu (148,a2),d0
    cmp 1024,d0
    bhi invalid
    movhu (150,a2),d0
    cmp 0,d0
    bne invalid
valid:
    mov 1,d0
    ret [d2,d3,a2,a3],20
legacy:
    mov 0,d0
    ret [d2,d3,a2,a3],20
invalid:
    mov 2,d0
    ret [d2,d3,a2,a3],20

/* a0 = extended image job. d0=status, a0=owned recipe or zero.
 * The caller supplies a 64-byte frame, including saved d2,d3,a2,a3. */
snapshot_take:
    mov a0,a3
    mov (14888,a3),d0
    cmp 0x534a3145,d0       /* E1JS */
    beq already_owned
    cmp 0,d0
    bne bad_state
    mov (14892,a3),d0
    cmp 0,d0
    bne bad_state
    mov (13332,a3),d0
    cmp 0,d0
    bne bad_state          /* Do not overwrite an unrelated live stage lease. */
    mov (5228,a3),a1
    cmp 0,a1
    beq no_profile
    mov a1,(4,sp)
    mov (14648,a1),a0
    call validate_source,[d2,d3,a2,a3],20
    cmp 0,d0
    beq no_profile
    cmp 1,d0
    bne bad_state
    /* Allocation and native tag generators require the reviewed task context. */
    mov psw,d0
    btst 0x800,d0
    beq bad_state
    mov (4,sp),a1
    mov psw,d1
    mov d1,(40,sp)
    and 0xf7ff,psw
    movhu (14668,a1),d0
    cmp 65535,d0
    beq counter_full
    mov a1,d0
    call native_acquire,[],4
    mov a0,(8,sp)
    mov (40,sp),d1
    mov d1,psw
    mov (4,sp),a1
    call validate_source,[d2,d3,a2,a3],20
    mov d0,(12,sp)
    cmp 1,d0
    bne release_unusable
    mov 4184,d0
    call native_malloc,[],4
snapshot_malloc_return:
    mov a0,(16,sp)
    cmp 0,a0
    beq allocation_failed
    mov a0,a2
    mov (8,sp),a1
    mov 1046,d2
snapshot_copy_loop:
    mov (a1),d0
    mov d0,(a2)
    inc4 a1
    inc4 a2
    add -1,d2
    cmp 0,d2
    bne snapshot_copy_loop
snapshot_copy_done:
    mov (16,sp),a2
    mov a2,a0
    add 3360,a0
    mov a0,(8,a2)
    mov a2,a0
    add 256,a0
    mov a0,(16,a2)
    /* Same generation sources/fields used by the stock table producer. */
    call native_rgb_generation,[d2],8
    mov d0,(4,a2)
    call native_tone_generation,[d2],8
    mov d0,(12,a2)
    call native_hsl_generation,[d2],8
    mov d0,(20,a2)
    mov (4,sp),d0
    call native_release,[],4
    mov a3,a1
    add 14888,a1
    mov (16,sp),a0
    mov a0,(4,a1)
    mov a0,(13332,a3)
    mov (4,sp),d0
    mov d0,(8,a1)
    mov (8,sp),d0
    mov d0,(12,a1)
    movhu (5704,a3),d0
    movhu d0,(16,a1)
    mov 0,d0
    movhu d0,(18,a1)
    mov d0,(20,a1)
    mov (12,a3),d0
    mov d0,(24,a1)
    mov (12176,a3),d0
    mov d0,(28,a1)
    mov 0x534a3145,d0
    mov d0,(a1)            /* Publish initialized tail last. */
    mov 0,d0
    ret [d2,d3,a2,a3],64
already_owned:
    mov (14892,a3),a0
    cmp 0,a0
    beq bad_state
    mov 0,d0
    ret [d2,d3,a2,a3],64
counter_full:
    mov (40,sp),d1
    mov d1,psw
    bra bad_state
release_unusable:
    mov (4,sp),d0
    call native_release,[],4
    mov (12,sp),d0
    cmp 0,d0
    beq no_profile
    bra bad_state
allocation_failed:
    mov (4,sp),d0
    call native_release,[],4
    mov 0,a0
    mov 0x9ec3,d0
    ret [d2,d3,a2,a3],64
bad_state:
    mov 0,a0
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64
no_profile:
    mov 0,a0
    mov 0,d0
    ret [d2,d3,a2,a3],64

/* Getter: a0 job -> a0 owned recipe or zero. */
snapshot_get:
    mov (14888,a0),d0
    cmp 0x534a3145,d0
    bne no_snapshot
    mov (14892,a0),a0
    ret [],0
no_snapshot:
    mov 0,a0
    ret [],0

/* WB remains a separate explicit operation for integration qualification. */
snapshot_apply_wb:
    mov a0,a2
    call snapshot_get,[],0
    cmp 0,a0
    beq no_wb
    movhu (136,a0),d0
    movhu d0,(5704,a2)
    movhu (14906,a2),d0
    or 1,d0
    movhu d0,(14906,a2)
    mov 0,d0
    ret [a2],8
no_wb:
    mov 0x9ec2,d0
    ret [a2],8

/* Drop the owned recipe; never decrement the global source again. */
snapshot_drop:
    mov a0,a3
    mov (14888,a3),d0
    cmp 0,d0
    beq nothing_to_drop
    cmp 0x534a3145,d0
    bne bad_drop
    mov (14892,a3),a2
    cmp 0,a2
    beq bad_drop
    movhu (14906,a3),d0
    btst 1,d0
    beq wb_not_applied
    movhu (14904,a3),d0
    movhu d0,(5704,a3)
wb_not_applied:
    mov (13332,a3),a1
    cmp a2,a1
    bne preserve_other_binding
    mov 0,d0
    mov d0,(13332,a3)
preserve_other_binding:
    mov a3,a1
    add 14888,a1
    mov 8,d2
    mov 0,d0
clear_tail:
    mov d0,(a1)
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne clear_tail
    mov a2,a0
    call native_free,[],4
nothing_to_drop:
    mov 0,d0
    ret [d2,d3,a2,a3],32
bad_drop:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],32

/* Restore the retained copy after a legacy per-stage acquire overwrote +13332. */
packer_hook:
    add -16,sp
    mov d0,(4,sp)
    mov a1,(8,sp)
    mov (14888,a0),d0
    cmp 0x534a3145,d0
    bne packer_restore
    mov (14892,a0),a1
    cmp 0,a1
    beq packer_restore
    mov a1,(13332,a0)
packer_restore:
    mov (8,sp),a1
    mov (4,sp),d0
    add 16,sp
    /* Original six-byte packer prefix. */
    mov a1,a2
    mov a0,d3
    mov a1,a0
    mov 36,a3
    jmp native_packer_resume

/* Original destructor already cleaned its normal/ART resources and companion. */
job_free_hook:
    add -8,sp
    mov a0,(4,sp)
    call snapshot_drop,[d2,d3,a2,a3],32
    mov (4,sp),a0
    call native_free,[],4
    add 8,sp
    ret [],4
owned_code_end:
