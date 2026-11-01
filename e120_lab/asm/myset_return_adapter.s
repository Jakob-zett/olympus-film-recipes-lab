/* SPDX-License-Identifier: MIT
 * Lab-only private Myset return adapter.  Every public entry is F0/32.
 * HISTORY is deliberately outside the expanded registry/runtime.  Locals use
 * SP+4 onward; SP+0 is never used as scratch.  No UI/camera callsite is wired.
 */
.text
.globl myset_return_save_previous,myset_return_prepare_return
.globl myset_return_finish_return,myset_return_adapter_end

/* Common context/lock admission.  d0 is destroyed. */
return_admit:
    mov psw,d2
    btst 0x800,d2
    beq return_bad_context
    mov (0x8050),d3
    cmp 0,d3
    bne return_bad_context
    mov return_busy,a3
    and 0xf7ff,psw
    mov (a3),d3
    cmp 0,d3
    bne return_busy_restore
    mov 1,d3
    mov d3,(a3)
    mov d2,psw
    mov 0,d0
    ret [d2,d3],12
return_busy_restore:
    mov d2,psw
return_bad_context:
    mov 0x9ec2,d0
    ret [d2,d3],12

/* save_previous(): idle runtime, and never overwrite a valid history. */
myset_return_save_previous:
    call return_admit,[d2,d3],12
    cmp 0,d0
    bne return_direct
    mov return_history,a1
    mov (4,a1),d0
    cmp 0,d0
    bne return_save_fail
    mov return_runtime,a0
    mov (a0),d0
    cmp 2,d0
    bne return_save_fail
    mov return_registry,a2
    mov (a2),d0
    cmp 0x52433245,d0
    bne return_save_fail
    /* Runtime destination must own the selected registry owner. */
    mov (8,a0),a3
    cmp 0,a3
    beq return_save_fail
    mov (4,a2),d0
    cmp a3,d0
    bne return_save_unbound
    mov (14648,a3),d1
    mov (8,a2),d0
    cmp d1,d0
    bne return_save_fail
    cmp 0,d1
    beq return_save_unbound
    mov (20,a0),d0
    cmp 1,d0
    bcs return_save_fail
    cmp 3,d0
    bhi return_save_fail
    bra return_save_store
return_save_unbound:
    /* A truly unbound registry has no owner or pin.  Current may retain an
     * old slot after a legitimate native unbind; that is not a new binding. */
    mov (4,a2),d0
    cmp 0,d0
    bne return_save_fail
    mov (8,a2),d0
    cmp 0,d0
    bne return_save_fail
    mov (12,a2),d0
    cmp 0,d0
    bne return_save_fail
    mov 0,d0
return_save_store:
    mov d0,(a1)
    mov 1,d0
    mov d0,(4,a1)
    mov 0,d0
    mov d0,(8,a1)
    bra return_release_ok
return_save_fail:
    mov 0x9ec2,d0
    bra return_release
return_save_reject:
    bra return_direct

/* prepare_return(): read history, then execute real native prepare_owned. */
myset_return_prepare_return:
    call return_admit,[d2,d3],12
    cmp 0,d0
    bne return_direct
    mov return_history,a1
    mov (4,a1),d0
    cmp 1,d0
    beq return_prepare_state
    cmp 3,d0
    bne return_prepare_fail
return_prepare_state:
    mov return_runtime,a0
    mov (a0),d0
    cmp 2,d0
    bne return_prepare_fail
    mov (a1),d0
    mov a1,(4,sp)
    call preset_runtime_prepare_owned,[d2,d3,a2,a3],64
    mov (4,sp),a1
    cmp 0,d0
    bne return_prepare_native_fail
    mov 2,d1
    mov d1,(4,a1)
    mov 0,d1
    mov d1,(8,a1)
    bra return_release
return_prepare_native_fail:
    mov d0,(8,a1)
    bra return_release
return_prepare_fail:
    mov 0x9ec2,d0
    mov d0,(8,a1)
    bra return_release
return_prepare_reject:
    bra return_direct

/* finish_return(id): require pending+matching ID and Current[41] == 0. */
myset_return_finish_return:
    mov d0,(12,sp)
    call return_admit,[d2,d3],12
    cmp 0,d0
    bne return_direct
    mov return_history,a1
    mov a1,(4,sp)
    mov (4,a1),d0
    cmp 2,d0
    bne return_finish_fail
    mov (12,sp),d0
    mov (a1),d1
    cmp d0,d1
    bne return_finish_fail
    mov return_runtime,a0
    mov (a0),d0
    cmp 7,d0
    bne return_finish_fail
    /* Compare pending ID against history, not state constant. */
    mov (a1),d1
    mov (24,a0),d3
    cmp d1,d3
    bne return_finish_fail
    mov 41,d0
    call native_public_get,[d2,d3,a2,a3],20
    mov (4,sp),a1
    cmp 0,d0
    bne return_finish_fail
    mov 1,d0
    call preset_runtime_finish,[d2,d3,a2,a3],64
    mov (4,sp),a1
    cmp 0,d0
    bne return_finish_native_fail
    mov 0,d1
    mov d1,(a1)
    mov d1,(4,a1)
    mov d1,(8,a1)
    mov d1,(12,a1)
    bra return_release
return_finish_native_fail:
    mov d0,(8,a1)
    bra return_release
return_finish_fail:
    mov 0x9ec2,d0
    mov d0,(8,a1)
    bra return_release
return_finish_reject:
    bra return_direct

return_release_ok:
    mov 0,d0
return_release:
    mov return_busy,a3
    mov 0,d1
    mov d1,(a3)
    ret [d2,d3,a2,a3],32

return_direct:
    ret [d2,d3,a2,a3],32

.balign 4
myset_return_adapter_end:
