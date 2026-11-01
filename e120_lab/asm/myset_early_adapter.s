/* SPDX-License-Identifier: MIT
 * Laboratory early adapter: actual caller ABI C0/16, d0 core key, a0 object.
 * Reserve 20 additional local bytes without touching the original saved slots.
 * Keys53..55 map to private1..3; key56 stages unbinding when runtime is ready,
 * or calls stock directly without allocation when runtime/selection are idle.
 * This laboratory adapter is not installed at the UI callsite.
 * Prepare precedes the unchanged original core. Return0 retains pending state.
 * Only the proved original inhibit result1 permits automatic cancellation.
 */
.text
.globl myset_early_adapter,myset_early_adapter_end,early_after_original,early_cancel_return
myset_early_adapter:
    add -20,sp
    mov d0,(4,sp)
    mov a0,(8,sp)
    mov 0,d1
    mov d1,(16,sp)
    mov psw,d1
    mov d1,(12,sp)
    btst 0x800,d1
    beq early_reject
    mov (0x8050),d1
    cmp 0,d1
    bne early_reject
    cmp 53,d0
    bcs early_reject
    cmp 56,d0
    bhi early_reject
    /* Atomic CPU0-local ownership of the adapter word. */
    and 0xf7ff,psw
    mov adapter_busy,a1
    mov (a1),d1
    cmp 0,d1
    bne early_busy_restore
    mov 1,d1
    mov d1,(a1)
    mov (12,sp),d1
    mov d1,psw
    mov runtime_storage,a1
    mov (a1),d0
    cmp 0,d0
    bne early_history
    /* A restart cannot silently inherit a prior session's history. */
    mov return_history,a1
    mov (a1),d0
    mov (4,a1),d1
    or d1,d0
    mov (8,a1),d1
    or d1,d0
    mov (12,a1),d1
    or d1,d0
    cmp 0,d0
    bne early_history_bad
    mov runtime_storage,a1
    mov (4,sp),d0
    cmp 56,d0
    beq early_stock_admission
    call preset_embedded_start,[d2,d3,a2,a3],32
    cmp 0,d0
    bne early_clear_return
early_history:
    mov (runtime_storage),d0
    cmp 2,d0
    bne early_history_bad
    mov 41,d0
    call native_public_get,[d2,d3,a2,a3],20
    mov return_history,a1
    mov (4,a1),d1
    cmp 0,d1
    beq early_history_new
    cmp 3,d1
    bne early_history_bad
    /* Existing history belongs to the still-active native return bank. */
    cmp 0,d0
    beq early_history_bad
    cmp 8,d0
    bhi early_history_bad
    mov (a1),d1
    cmp 3,d1
    bhi early_history_bad
    call myset_return_bank_intact,[d2,d3,a2,a3],32
    cmp 0,d0
    bne early_clear_return
    bra early_prepare
early_history_new:
    /* The native pre-stage saves bank0 only when Current[41] is zero.
     * Do not invent a missing private history for an already-active bank. */
    cmp 0,d0
    bne early_history_bad
    call myset_return_save_previous,[d2,d3,a2,a3],32
    cmp 0,d0
    bne early_clear_return
    mov 1,d1
    mov d1,(16,sp)
early_prepare:
    mov (4,sp),d0
    cmp 56,d0
    beq early_unbind
    add -52,d0
    bra early_prepare_id
early_unbind:
    mov 0,d0
early_prepare_id:
    call preset_runtime_prepare_owned,[d2,d3,a2,a3],64
    cmp 0,d0
    bne early_clear_return
    mov adapter_busy,a1
    mov (4,sp),d0
    mov d0,(4,a1)
    mov 1,d0
    mov d0,(8,a1)
    mov (8,sp),a0
    mov (4,sp),d0
    call original_early_core,[d2,d3],16
early_after_original:
    cmp 0,d0
    beq early_returned_pending
    cmp 1,d0
    bne early_uncertain
    mov 0,d0
    call preset_runtime_finish,[d2,d3,a2,a3],64
early_cancel_return:
    cmp 0,d0
    bne early_uncertain
    mov adapter_busy,a1
    mov 0,d0
    mov d0,(4,a1)
    mov d0,(8,a1)
    mov 1,d0
    bra early_clear_return
early_returned_pending:
    mov (16,sp),d1
    cmp 1,d1
    bne early_history_sealed
    mov return_history,a1
    mov (4,a1),d1
    cmp 3,d1
    bne early_uncertain
early_history_sealed:
    mov 0,d1
    mov d1,(16,sp)
    mov adapter_busy,a1
    mov 2,d1
    mov d1,(8,a1)
    bra early_clear_return
early_stock_admission:
    mov (4,a1),d0
    mov (8,a1),d1
    or d1,d0
    mov (12,a1),d1
    or d1,d0
    cmp 0,d0
    bne early_uncertain
    mov capture_registry,a1
    mov (4,a1),d0
    mov (8,a1),d1
    or d1,d0
    mov (12,a1),d1
    or d1,d0
    cmp 0,d0
    bne early_uncertain
    mov (8,sp),a0
    mov (4,sp),d0
    call original_early_core,[d2,d3],16
    bra early_clear_return
early_uncertain:
    mov 0,d1
    mov d1,(16,sp)
    mov adapter_busy,a1
    mov 4,d1
    mov d1,(8,a1)
    mov 0x9ec5,d0
    bra early_clear_return
early_history_bad:
    mov 0x9ec2,d0
    bra early_clear_return
early_clear_return:
    mov (16,sp),d1
    cmp 1,d1
    bne early_unlock
    /* Only this call's newly saved history may be discarded after a native
     * cancel or pre-core prepare refusal restored the idle runtime. */
    mov (runtime_storage),d1
    cmp 2,d1
    bne early_uncertain
    mov return_history,a1
    mov 0,d1
    mov d1,(a1)
    mov d1,(4,a1)
    mov d1,(8,a1)
    mov d1,(12,a1)
early_unlock:
    mov adapter_busy,a1
    mov 0,d1
    mov d1,(a1)
    add 20,sp
    ret [d2,d3],16
early_busy_restore:
    mov (12,sp),d1
    mov d1,psw
early_reject:
    mov 0x9ec2,d0
    add 20,sp
    ret [d2,d3],16
myset_early_adapter_end:
