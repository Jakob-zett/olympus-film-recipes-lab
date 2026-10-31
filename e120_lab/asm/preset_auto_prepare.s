/* SPDX-License-Identifier: MIT
 * Called with the original Prepare ABI at the metadata-converter call site.
 * Internal/multipass calls of original Prepare are deliberately unchanged.
 */
.text
.globl auto_prepare, auto_prepare_end
.globl auto_error_save, auto_error_reload
auto_prepare:
    add -8,sp
    mov d0,(4,sp)
    mov d0,a0
    call snapshot_take,[d2,d3,a2,a3],64
    cmp 0,d0
    bne done
    cmp 0,a0
    beq original
    mov (4,sp),a1
    mov (12176,a1),d0
    cmp 3,d0
    beq check_mode
    cmp 0x01010068,d0
    bne unsupported
check_mode:
    movbu (5716,a1),d0
    cmp 0,d0
    bne unsupported
    movbu (32,a1),d0
    cmp 0,d0
    bne unsupported
    mov a1,a0
    call snapshot_apply_wb,[a2],8
    cmp 0,d0
    bne done
original:
    mov (4,sp),d0
    call original_prepare,[d2,d3,a2,a3],100
    cmp 0,d0
    beq done
    /* Preparation failed: no Run follows at the intercepted native caller. */
    /* SP+0 is the nested-call return slot. Keep the error in owned frame space. */
auto_error_save:
    mov d0,(8,sp)
    mov (4,sp),a0
    call snapshot_drop,[d2,d3,a2,a3],32
auto_error_reload:
    mov (8,sp),d0
    bra done
unsupported:
    mov (4,sp),a0
    call snapshot_drop,[d2,d3,a2,a3],32
    mov 0x9ec2,d0
done:
    add 8,sp
    ret [d2,d3,a2,a3],100
auto_prepare_end:
