/* SPDX-License-Identifier: MIT
 * Emulator-only replacement call target at 0x60498d9a. No physical placement.
 * Preserve the original caller's null-source branch and following stores.
 */
.text
.globl hook_start, hook_end, wb_excerpt, wb_excerpt_end, first_wb_store, first_wb_copied, wb_values_copied
hook_start:
    call native_acquire,[],4
    mov d0,(-4,sp)
    mov psw,d0
    add -112,sp
    mov d0,(96,sp)
    mov d1,(68,sp)
    mov d2,(72,sp)
    mov d3,(76,sp)
    mov a0,(80,sp)
    mov a1,(84,sp)
    mov a2,(88,sp)
    mov a3,(92,sp)
    mov mdr,d0
    mov d0,(100,sp)

    /* Do not read an extension from arbitrary legacy descriptors. Only the
     * three blocks in the original 14672-byte owner qualify for inspection. */
    cmp 0,a0
    beq restore
    mov (5228,a3),a1
    cmp 0,a1
    beq restore
    add 1640,a1
    mov 3,d2
slot_loop:
    cmp a1,a0
    beq known_slot
    add 4184,a1
    add -1,d2
    cmp 0,d2
    bne slot_loop
    bra restore
known_slot:
    mov a0,a2
    mov (32,a2),d0
    cmp 0x52503145,d0       /* E1PR: private prototype header. */
    bne restore
    movhu (36,a2),d0
    cmp 1,d0
    bne reject_private
    movhu (38,a2),d0
    cmp 12,d0
    bne reject_private
    movhu (42,a2),d0
    cmp 0,d0
    bne reject_private
    movhu (12,a3),d0       /* Ordinary, non-ART request group. */
    cmp 0,d0
    bne reject_private
    movhu (14,a3),d0
    cmp 3,d0               /* Only the reviewed base mode. */
    bne reject_private
    movhu (44,a3),d0
    cmp 0x100,d0
    beq valid_format
    cmp 0x200,d0
    bne reject_private
valid_format:
    movbu (5718,a3),d0     /* Do not silently ignore ART WB modifiers. */
    cmp 0,d0
    bne reject_private
    movbu (5719,a3),d0
    cmp 0,d0
    bne reject_private
    movbu (40,a2),d0
    extb d0
    cmp -7,d0
    blt reject_private
    cmp 7,d0
    bgt reject_private
    movbu (41,a2),d1
    extb d1
    cmp -7,d1
    blt reject_private
    cmp 7,d1
    bgt reject_private
    /* Bounded nonzero gain ratios, not a measured sensor calibration. */
    mov a3,a1
    add 4978,a1
    mov 8,d2
check_gain:
    movhu (a1),d0
    cmp 16,d0
    bcs reject_private
    cmp 4095,d0
    bhi reject_private
    add 2,a1
    add -1,d2
    cmp 0,d2
    bne check_gain
    mov (80,sp),a2
    movbu (40,a2),d0
first_wb_store:
    movbu d0,(5704,a3)
first_wb_copied:
    movbu (41,a2),d1
    movbu d1,(5705,a3)
wb_values_copied:
    mov a3,(44,sp)
    mov a3,a0
    add 4,a0
    mov a0,(52,sp)
    add 36,a3
wb_excerpt:
    /* Exact original 0x60486294..0x6048631d. Three PC-relative calls are
     * rebased by the builder after linking; no copied absolute data changed. */
    .incbin "wb-caller.bin"
wb_excerpt_end:
    bra restore
reject_private:
    /* No partial private look on an unsupported input: retain original WB,
     * remove only the private color pointer. Original release still balances
     * the acquisition through job +5228. */
    mov 0,d0
    mov d0,(80,sp)         /* Original caller will store a null override. */
restore:
    mov (100,sp),d0
    mov d0,mdr
    mov (68,sp),d1
    mov (72,sp),d2
    mov (76,sp),d3
    mov (84,sp),a1
    mov (88,sp),a2
    mov (92,sp),a3
    mov (80,sp),a0
    mov (96,sp),d0
    mov d0,psw
    mov (108,sp),d0
    add 112,sp
    ret [],4
hook_end:
