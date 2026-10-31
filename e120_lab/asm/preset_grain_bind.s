/* SPDX-License-Identifier: MIT
 * Emulator-only native grain routing/configuration for retained E120 presets.
 * Working slots and operation links are checked before extension fields.
 */
.text
.globl route_hook, config_hook, mixer_hook, lookup_job, lookup_context
.globl route_trampoline, config_trampoline, mixer_trampoline, linear_tone, grain_code_end

.macro SAVE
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
.endm
.macro RESTORE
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
.endm

/* a0 = job, return a0 = retained private descriptor or zero. */
lookup_job:
    mov a0,a2
    mov (13332,a2),a0
    cmp 0,a0
    beq no_job
    mov (5228,a2),a3
    cmp 0,a3
    beq no_job
    movhu (14668,a3),d0
    cmp 0,d0
    beq no_job
    mov a3,a1
    add 1640,a1
    mov 3,d2
slot_loop:
    cmp a1,a0
    beq owned_slot
    add 4184,a1
    add -1,d2
    cmp 0,d2
    bne slot_loop
    bra no_job
owned_slot:
    mov (32,a0),d0
    cmp 0x52503145,d0
    bne no_job
    movhu (36,a0),d0
    cmp 1,d0
    bne no_job
    movhu (38,a0),d0
    cmp 12,d0
    bne no_job
    movhu (42,a0),d0
    cmp 0,d0
    bne no_job
    mov (44,a0),d0
    cmp 0x52473145,d0
    bne no_job
    movhu (48,a0),d0
    cmp 1,d0
    bne no_job
    movhu (50,a0),d0
    cmp 12,d0
    bne no_job
    movhu (52,a0),d0
    cmp 1024,d0
    bhi no_job
    movhu (54,a0),d0
    cmp 0,d0
    bne no_job
    ret [d2,d3,a2,a3],16
no_job:
    mov 0,a0
    ret [d2,d3,a2,a3],16

/* a0 = context. Recognize only reviewed Grainy-Film image stages.
 * No global 'currently selected' preset is read. */
lookup_context:
    mov (4,a0),a3
    mov (48,a0),d2
    cmp 0x01010068,d2
    beq key_one
    cmp 0x01020068,d2
    bne no_context
    mov 0x00680201,d1
    bra verify_key
key_one:
    mov 0x00680101,d1
verify_key:
    mov (8,a3),d0
    cmp d1,d0
    bne no_context
    movbu (16,a3),d0
    cmp 0,d0
    beq kind_zero
    cmp 3,d0
    bne no_context
    movhu (28,a3),d0
    cmp 0x302,d0
    beq kind_three_format
    cmp 0x400,d0
    bne no_context
kind_three_format:
    movhu (576,a3),d0
    cmp 0,d0
    bne no_context
    movhu (12,a3),d0
    cmp 0x100,d0
    beq verify_operation
    cmp 0x101,d0
    bne no_context
    bra verify_operation
kind_zero:
    movhu (28,a3),d0
    cmp 0x100,d0
    beq kind_zero_format
    cmp 0x200,d0
    bne no_context
kind_zero_format:
    movhu (12,a3),d0
    cmp 0,d0
    beq verify_operation
    cmp 0x100,d0
    bne no_context
verify_operation:
    mov (a3),d0
    cmp 0x60487edf,d0
    bne no_context
    mov (4,a3),a2
    cmp 0,a2
    beq no_context
    mov (a2),a0
    cmp 0,a0
    beq no_context
    mov a0,a1
    add 14044,a1
    mov 16,d2
operation_loop:
    cmp a1,a2
    beq operation_inside
    add 52,a1
    add -1,d2
    cmp 0,d2
    bne operation_loop
    bra no_context
operation_inside:
    mov (8,a2),a1
    cmp a3,a1
    bne no_context
    call lookup_job,[d2,d3,a2,a3],16
    ret [d2,d3,a2,a3],20
no_context:
    mov 0,a0
    ret [d2,d3,a2,a3],20

route_hook:
    SAVE
    mov (16,sp),a3
    call lookup_job,[d2,d3,a2,a3],16
    cmp 0,a0
    beq route_restore
    movhu (52,a0),d0
    cmp 0,d0
    beq route_restore
    movhu (12,a3),d0
    cmp 0,d0
    bne route_restore
    movhu (14,a3),d0
    cmp 3,d0
    bne route_restore
    movhu (20,a3),d0
    cmp 0,d0
    bne route_restore
    mov 0x00680101,d0
    mov d0,(12,a3)
    mov 0x01010068,d0
    mov d0,(12176,a3)
route_restore:
    RESTORE
    jmp route_trampoline
route_trampoline:
    mov a0,(12,sp)
    mov a0,a3
    call native_route_first,[d3,a2,a3],16
    jmp native_route_resume

config_hook:
    add -8,sp
    mov a0,(4,sp)
    call config_trampoline,[a2],8
    SAVE
    mov (68,sp),a3
    mov a3,a0
    call lookup_context,[d2,d3,a2,a3],20
    cmp 0,a0
    beq config_restore
    mov (12,a3),a2
    mov 0,d0
    mov d0,(76,a2)
    mov (4,a3),a1
    movbu (16,a1),d0
    cmp 0,d0
    beq early_tone
    movhu (12,a1),d0
    cmp 0x101,d0
    bne early_tone
    mov (8,a0),a0
    mov a0,(4656,a2)
    bra config_restore
early_tone:
    mov linear_tone,a0
    mov a0,(4656,a2)
config_restore:
    RESTORE
    add 8,sp
    ret [a2],8
config_trampoline:
    mov a0,a2
    inc4 a2
    mov (a2),a1
    movbu (16,a1),d0
    jmp native_config_resume

mixer_hook:
    add -8,sp
    mov a0,(4,sp)
    call mixer_trampoline,[d2,d3,a2,a3],20
    SAVE
    mov (68,sp),a3
    mov a3,a0
    call lookup_context,[d2,d3,a2,a3],20
    cmp 0,a0
    beq mixer_restore
    mov (4,a3),a1
    movhu (12,a1),d0
    cmp 0x100,d0
    bne mixer_restore
    mov (8,a3),a2
    add 6056,a2
    mov (4,a2),d0
    cmp 0x0eee2001,d0
    bne mixer_restore
    mov 0x04000400,d0
    mov d0,(68,a2)
    mov 1024,d0
    mov d0,(72,a2)
    movhu (52,a0),d0
    mov d0,(112,a2)
mixer_restore:
    RESTORE
    add 8,sp
    ret [d2,d3,a2,a3],20
mixer_trampoline:
    mov a0,a3
    mov (8,a3),d0
    mov 6056,a0
    jmp native_mixer_resume

.balign 2
linear_tone:
.set sample,0
.rept 256
.hword (sample*1023)/255
.set sample,sample+1
.endr
grain_code_end:
