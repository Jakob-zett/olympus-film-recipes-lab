/* SPDX-License-Identifier: MIT
 * Lab-only small marker transport. No spare OEM bytes, recipe allocation or
 * persistent writer. Native owner must remain alive until the job copy.
 */
.text
.global marker_rows_init, marker_find, marker_new, marker_free
.global marker_capture, marker_auto_prepare, marker_capture_end
.macro save_context
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d2
    add -4,sp
    mov d2,(4,sp)
.endm
.macro restore_context
    mov (4,sp),d2
    add 4,sp
    mov d2,psw
    movm (sp),[d2,d3,a2,a3,other]
.endm

/* Explicit fresh-start entry; not yet wired to camera startup. */
marker_rows_init:
    mov marker_rows,a0
    mov 29,d1
    mov 0,d0
init_loop:
    mov d0,(a0)
    inc4 a0
    add -1,d1
    bne init_loop
    ret [],4

/* d0 handle -> clear sidecar. Original slot storage remains untouched. */
clear_row:
    cmp 1,d0
    bcs clear_done
    cmp 29,d0
    bcc clear_done
    asl2 d0
    mov d0,a0
    add marker_rows,a0
    mov 0,d0
    mov d0,(a0)
clear_done:
    ret [],4

/* a0 exact original metadata pointer -> a0 marker row, d0 raw marker.
 * Zero or duplicate live owners return a0=0, d0=neutral. No guessed aliases.
 * CALL [d2,d3,a2,a3],20.
 */
marker_find:
    mov a0,a3
    mov native_slots+20,a2
    mov 1,d2
    mov 0,d3
find_loop:
    movhu (a2),d0
    btst 4,d0
    beq find_next
    mov (12,a2),d0
    mov a3,d1
    cmp d1,d0
    bne find_next
    cmp 0,d3
    bne find_missing
    mov d2,d3
find_next:
    add 20,a2
    add 1,d2
    cmp 29,d2
    bne find_loop
    cmp 0,d3
    beq find_missing
    asl2 d3
    mov d3,a0
    add marker_rows,a0
    mov (a0),d0
    ret [d2,d3,a2,a3],20
find_missing:
    mov 0,a0
    mov 0xe120ff00,d0
    ret [d2,d3,a2,a3],20

/* d0 -> exact supported marker or canonical neutral; preserves a0. */
normalize:
    cmp 0xe120ff00,d0
    beq normalized
    cmp 0xe120fe01,d0
    beq normalized
    cmp 0xe120fd02,d0
    beq normalized
    cmp 0xe120fc03,d0
    beq normalized
    mov 0xe120ff00,d0
normalized:
    ret [],4

marker_new:
    save_context
    mov d3,d0
    call clear_row,[],4
    restore_context
    /* Original seven-byte allocation tail prefix. */
    mov d0,a0
    clr d1
    movhu d1,(19764,a0)
    jmp native_new_resume

marker_free:
    save_context
    call clear_row,[],4
    restore_context
    .byte 0xf9,0x14,0x14,0xf1,0xe2
    jmp native_free_resume

marker_capture:
    save_context
    /* movm saves 48 bytes; PSW frame adds four. Original metadata SP+16. */
    mov (68,sp),a0
    call marker_find,[d2,d3,a2,a3],20
    cmp 0,a0
    beq capture_done
    cmp 0,d0
    bne capture_done
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne capture_neutral
    mov (committed_marker),d0
    call normalize,[],4
    bra capture_store
capture_neutral:
    mov 0xe120ff00,d0
capture_store:
    mov d0,(a0)
capture_done:
    restore_context
    /* Original seven-byte prefix before the Picture Mode record read. */
    clr d1
    mov 0x9481,d0
    jmp native_capture_resume

/* a0 original job, a1 converter context; no extra payload allocation. */
job_take:
    mov a0,a2
    cmp 0,a1
    beq job_bad
    mov (192,a1),d0
    mov a2,d1
    cmp d1,d0
    bne job_bad
    mov (188,a1),a0
    call marker_find,[d2,d3,a2,a3],20
    call normalize,[],4
    mov d0,(14888,a2)
    mov 0,d0
    ret [d2,d3,a2,a3],20
job_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],20

/* Real converter's Prepare call ABI. Internal Prepare calls are unmodified.
 * Every conversion refreshes the word, including private -> neutral.
 */
marker_auto_prepare:
    mov d0,(4,sp)
    mov d0,a0
    mov (128,sp),a1
    call job_take,[d2,d3,a2,a3],20
    cmp 0,d0
    bne prepare_done
    mov (4,sp),d0
    call native_prepare,[d2,d3,a2,a3],100
prepare_done:
    ret [d2,d3,a2,a3],100
marker_capture_end:
