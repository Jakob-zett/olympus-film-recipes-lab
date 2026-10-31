/* SPDX-License-Identifier: MIT
 * Fresh baseline owner from original E120 selectors, not host-supplied tables.
 * a0: trusted fresh native SourceOwner; a1: immutable 1116-byte stock request;
 * d0: request extent. Caller supplies [d2,d3,a2,a3],96.
 * This is a task-context API, not a static constructor or a menu hook.
 */
.text
.globl preset_baseline, baseline_end

/* Original Main span check. a0 address, d0 size. Return d0=0/1. */
baseline_rom_span:
    mov a0,d1
    cmp native_main_start,d1
    bcs baseline_span_bad
    add d1,d0
    bcs baseline_span_bad
    cmp native_main_end,d0
    bhi baseline_span_bad
    mov 1,d0
    ret [],4
baseline_span_bad:
    mov 0,d0
    ret [],4

preset_baseline:
    cmp 1116,d0
    bne baseline_bad
    mov psw,d0
    btst 0x800,d0
    beq baseline_bad
    cmp 0,a0
    beq baseline_bad
    cmp 0,a1
    beq baseline_bad
    mov a0,d0
    mov a1,d1
    or d1,d0
    and 3,d0
    cmp 0,d0
    bne baseline_bad
    mov a0,(4,sp)
    mov a1,(8,sp)
    mov (14648,a0),d0
    cmp 0,d0
    bne baseline_bad
    mov (14652,a0),d0
    cmp 0,d0
    bne baseline_bad
    mov (14656,a0),d0
    cmp 0,d0
    bne baseline_bad
    movhu (14668,a0),d0
    cmp 0,d0
    bne baseline_bad
    movhu (8,a1),d0
    cmp 0,d0
    bne baseline_bad
    movhu (10,a1),d0
    cmp 3,d0
    bne baseline_bad
    movbu (16,a1),d0
    cmp 0,d0
    bne baseline_bad
    mov (960,a1),d0
    cmp 0,d0
    bne baseline_bad
    movhu (28,a1),d0
    cmp 0x100,d0
    beq baseline_format_ok
    cmp 0x200,d0
    bne baseline_bad
baseline_format_ok:
    movbu (1063,a1),d0
    cmp 1,d0
    bhi baseline_bad
    mov a1,a0
    mov sp,a1
    add 12,a1
    mov a1,d0
    add 4,d0
    mov a1,d1
    add 8,d1
    call native_rgb_select,[d2,d3,a2,a3],28
    mov (12,sp),a0
    mov (16,sp),d0
    cmp a0,d0
    bne baseline_bad
    mov (20,sp),d0
    cmp a0,d0
    bne baseline_bad
    mov 512,d0
    call baseline_rom_span,[],4
    cmp 1,d0
    bne baseline_bad
    mov (8,sp),a0
    call native_hsl_select,[d2,a2,a3],12
    mov 52,d0
    call baseline_rom_span,[],4
    cmp 1,d0
    bne baseline_bad
    mov (a0),a0
    mov a0,(24,sp)
    mov 3088,d0
    call baseline_rom_span,[],4
    cmp 1,d0
    bne baseline_bad
    mov (8,sp),a0
    call native_extra_select,[d2,d3,a2,a3],24
    mov a0,(28,sp)
    mov 99,d0
    call baseline_rom_span,[],4
    cmp 1,d0
    bne baseline_bad
    /* Select a new slot only after the basic request/source checks. */
    mov (4,sp),a0
    mov a0,a1
    add 14652,a1
    call native_select,[d2,d3,a2,a3],24
    cmp 1,d0
    bne baseline_bad
    mov (4,sp),a0
    mov (14652,a0),a3
    mov a3,(32,sp)
    mov a3,a0
    mov 1046,d2
    mov 0,d0
baseline_clear:
    mov d0,(a0)
    inc4 a0
    add -1,d2
    cmp 0,d2
    bne baseline_clear
    mov (12,sp),d0
    mov d0,(a3)
    mov a3,d0
    add 256,d0
    mov d0,(16,a3)
    mov a3,d0
    add 3360,d0
    mov d0,(8,a3)
    /* Native parameter pair writes exactly two halfwords at +24/+26. */
    mov (8,sp),a0
    mov a3,a1
    add 24,a1
    mov a3,d0
    add 26,d0
    call native_control_select,[d2,d3,a2,a3],28
    mov (8,sp),a0
    movbu (48,a0),d0
    lsr 2,d0
    and 1,d0
    movbu d0,(28,a3)
    mov (28,sp),a1
    mov a3,a0
    add 29,a0
    mov 99,d2
baseline_extra_copy:
    movbu (a1),d0
    movbu d0,(a0)
    inc a1
    inc a0
    add -1,d2
    cmp 0,d2
    bne baseline_extra_copy
    mov (24,sp),a1
    mov a3,a0
    add 256,a0
    mov 772,d2
baseline_color_copy:
    mov (a1),d0
    mov d0,(a0)
    inc4 a1
    inc4 a0
    add -1,d2
    cmp 0,d2
    bne baseline_color_copy
    /* Getter may return a ROM curve or construct one in the supplied tail. */
    mov (8,sp),a0
    mov a3,a1
    add 3360,a1
    mov sp,a2
    mov a2,d0
    add 36,d0
    mov 0,d1
    mov d1,(36,sp)
    call native_tone_select,[d2,a2,a3],20
    mov a3,a1
    add 3360,a1
    cmp a1,a0
    beq baseline_tone_ready
    mov 512,d0
    call baseline_rom_span,[],4
    cmp 1,d0
    bne baseline_cancel
    mov 128,d2
baseline_tone_copy:
    mov (a0),d0
    mov d0,(a1)
    inc4 a0
    inc4 a1
    add -1,d2
    cmp 0,d2
    bne baseline_tone_copy
baseline_tone_ready:
    mov a3,a0
    add 3360,a0
    mov 256,d2
    mov 0,d1
baseline_tone_check:
    movhu (a0),d0
    cmp 1023,d0
    bhi baseline_cancel
    cmp d1,d0
    bcs baseline_cancel
    mov d0,d1
    add 2,a0
    add -1,d2
    cmp 0,d2
    bne baseline_tone_check
    mov 0x52503245,d0
    mov d0,(128,a3)
    mov 0x000c0002,d0
    mov d0,(132,a3)
    mov d0,(144,a3)
    mov 0x52473245,d0
    mov d0,(140,a3)
    mov (4,sp),a0
    mov a0,a1
    add 14652,a1
    mov 1,d0
    call native_publish,[d2,a2,a3],20
    mov (32,sp),a0
    mov 0,d0
    ret [d2,d3,a2,a3],96
baseline_cancel:
    mov (4,sp),a0
    mov 0,d0
    mov d0,(14652,a0)
baseline_bad:
    mov 0,a0
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],96
baseline_end:
