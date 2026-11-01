/* SPDX-License-Identifier: MIT
 * Bounded marker -> immutable descriptor lookup. No allocation, owner,
 * history, menu, persistence or pixel code is included here.
 */
.text
.global marker_descriptor_get, marker_generations_init, marker_prepare_hook
.global marker_packer_hook, marker_consumers_end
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

/* a0 = original E120 job; return a0 = fixed descriptor or zero.
 * The marker is copied by native_marker_capture.s to job+14888.
 */
marker_descriptor_get:
    mov (14888,a0),d0
    cmp marker_a,d0
    beq descriptor_a
    cmp marker_b,d0
    beq descriptor_b
    mov 0,a0
    ret [],0
descriptor_a:
    mov descriptor_a_addr,a0
    ret [],0
descriptor_b:
    mov descriptor_b_addr,a0
    ret [],0

/* Explicit once-per-start initialization, before descriptors become immutable.
 * Original shared tag generators, no private generation counter. CALL[a2],8.
 */
marker_generations_init:
.irp descriptor,descriptor_a_addr,descriptor_b_addr
    mov \descriptor,a2
    call native_rgb_generation,[d2],8
    mov d0,(4,a2)
    call native_tone_generation,[d2],8
    mov d0,(12,a2)
    call native_hsl_generation,[d2],8
    mov d0,(20,a2)
.endr
    ret [a2],8

/* Original Prepare is called with a temporary recipe WB shift. Restore the
 * input shift on every normal/error return; the resolved gains remain private.
 */
marker_prepare_hook:
    add -16,sp
    mov d0,(4,sp)
    mov d0,a0
    movhu (5704,a0),d1
    mov d1,(8,sp)
    mov 0,d1
    mov d1,(12,sp)
    call marker_descriptor_get,[],0
    cmp 0,a0
    beq prepare_original
    movhu (136,a0),d0
    mov (4,sp),a0
    movhu d0,(5704,a0)
    mov 1,d0
    mov d0,(12,sp)
prepare_original:
    mov (4,sp),d0
    call prepare_trampoline,[d2,d3,a2,a3],100
    save_context
    mov (64,sp),d0
    cmp 0,d0
    beq prepare_return
    mov (56,sp),a0
    mov (60,sp),d0
    movhu d0,(5704,a0)
prepare_return:
    restore_context
    add 16,sp
    ret [d2,d3,a2,a3],100
prepare_trampoline:
    mov d0,(44,sp)
    mov d0,a0
    call native_prepare_reset,[d2,a2],12
    jmp native_prepare_resume

/* Original packer runs first. Bind only its request, never JOB+13332, so the
 * original owner-acquire/release/destructor machinery cannot own our constants.
 */
marker_packer_hook:
    add -12,sp
    mov a0,(4,sp)
    mov a1,(8,sp)
    call packer_trampoline,[d2,d3,a2,a3],28
    save_context
    mov (56,sp),a0
    call marker_descriptor_get,[],0
    cmp 0,a0
    beq packer_return
    mov (60,sp),a1
    mov a0,(960,a1)
packer_return:
    restore_context
    add 12,sp
    ret [d2,d3,a2,a3],28
packer_trampoline:
    mov a1,a2
    mov a0,d3
    mov a1,a0
    mov 36,a3
    jmp native_packer_resume
marker_consumers_end:
