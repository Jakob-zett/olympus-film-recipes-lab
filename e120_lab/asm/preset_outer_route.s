/* SPDX-License-Identifier: MIT
 * Earlier bounded route correction. Requires an already retained preset;
 * deliberately does not borrow the global current block without ownership.
 */
.text
.globl outer_route, outer_end
outer_route:
    mov d0,(-4,sp)
    mov psw,d0
    add -64,sp
    mov d0,(48,sp)
    mov d1,(4,sp)
    mov d2,(8,sp)
    mov d3,(12,sp)
    mov a0,(16,sp)
    mov a1,(20,sp)
    mov a2,(24,sp)
    mov a3,(28,sp)
    mov mdr,d0
    mov d0,(32,sp)
    mov (16,sp),a3
    call retained_preset,[d2,d3,a2,a3],16
    cmp 0,a0
    beq restore
    movhu (52,a0),d0
    cmp 0,d0
    beq restore
    movhu (12,a3),d0
    cmp 0,d0
    bne restore
    movhu (14,a3),d0
    cmp 3,d0
    bne restore
    movhu (20,a3),d0
    cmp 0,d0
    bne restore
    mov 0x00680101,d0
    mov d0,(12,a3)
    mov 0x01010068,d0
    mov d0,(12176,a3)
restore:
    mov (32,sp),d0
    mov d0,mdr
    mov (4,sp),d1
    mov (8,sp),d2
    mov (12,sp),d3
    mov (16,sp),a0
    mov (20,sp),a1
    mov (24,sp),a2
    mov (28,sp),a3
    mov (48,sp),d0
    mov d0,psw
    mov (60,sp),d0
    add 64,sp
    mov a0,a2
    mov a2,a3
    inc4 a3
    movbu (22,a3),d1
    jmp outer_resume
outer_end:
