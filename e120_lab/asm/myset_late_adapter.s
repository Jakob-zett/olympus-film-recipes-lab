/* SPDX-License-Identifier: MIT
 * Explicit laboratory late API: F0/64, a0 stock object, d0 key, d1 action0/1.
 * Requires an early-return handoff (phase2), matching key and pending ID.
 * Stock late dispatcher executes unchanged. Its status is not a success test.
 * Native bank readback plus write-inhibit checks guard private publication.
 * This does not certify hardware completion or support shortcut restoration.
 */
.text
.globl myset_late_adapter,myset_late_adapter_end,late_original_return,late_normal_return
myset_late_adapter:
    mov d0,(4,sp)
    mov d1,(8,sp)
    mov a0,(12,sp)
    mov psw,d2
    btst 0x800,d2
    beq late_bad
    mov (0x8050),d3
    cmp 0,d3
    bne late_bad
    cmp 53,d0
    bcs late_bad
    cmp 56,d0
    bhi late_bad
    cmp 1,d1
    bhi late_bad
    mov adapter_busy,a3
    and 0xf7ff,psw
    mov (a3),d3
    cmp 0,d3
    bne late_busy_restore
    cmp 56,d0
    bne late_handoff_check
    mov runtime_storage,a1
    mov (a1),d3
    cmp 0,d3
    beq late_stock_admission
late_handoff_check:
    mov (8,a3),d3
    cmp 2,d3
    bne late_busy_restore
    mov (4,a3),d3
    cmp d0,d3
    bne late_busy_restore
    mov runtime_storage,a1
    mov (a1),d3
    cmp 7,d3
    bne late_busy_restore
    mov (24,a1),d3
    cmp 56,d0
    beq late_unbind_id
    add -52,d0
    bra late_pending_id
late_unbind_id:
    mov 0,d0
late_pending_id:
    cmp d0,d3
    bne late_busy_restore
    movbu (native_write_inhibit),d3
    cmp 0,d3
    bne late_busy_restore
    mov 1,d3
    mov d3,(a3)
    mov 3,d3
    mov d3,(8,a3)
    mov d2,psw
    mov (4,sp),d0
    mov (8,sp),d1
    mov (12,sp),a0
    cmp 0,d1
    beq late_normal
    call original_late_dispatch,[],8
late_original_return:
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne late_retry
    mov 41,d0
    call native_public_get,[d2,d3,a2,a3],20
    mov (4,sp),d1
    add -48,d1
late_expected_bank:
    cmp d1,d0
    bne late_retry
late_commit:
    mov 1,d0
    call preset_runtime_finish,[d2,d3,a2,a3],64
    cmp 0,d0
    bne late_finish_error
    mov 0,d1
    mov d1,(4,a3)
    mov d1,(8,a3)
    bra late_release
late_normal:
    call myset_normal_apply,[d2,d3,a2,a3],64
late_normal_return:
    cmp 0,d0
    beq late_commit
    cmp 1,d0
    beq late_retry
    cmp 0x9ec2,d0
    beq late_retry_status
    mov 4,d1
    mov d1,(8,a3)
    bra late_release
late_finish_error:
    mov runtime_storage,a1
    mov (a1),d1
    cmp 7,d1
    beq late_retry_status
    mov 4,d1
    mov d1,(8,a3)
    bra late_release
late_retry:
    mov 0x9ec2,d0
late_retry_status:
    mov 2,d1
    mov d1,(8,a3)
late_release:
    mov d0,(12,a3)
    mov 0,d1
    mov d1,(a3)
    ret [d2,d3,a2,a3],64
late_stock_admission:
    mov (8,a3),d3
    cmp 0,d3
    bne late_busy_restore
    mov (4,a3),d3
    cmp 0,d3
    bne late_busy_restore
    mov (4,a1),d3
    mov (8,a1),d0
    or d0,d3
    mov (12,a1),d0
    or d0,d3
    cmp 0,d3
    bne late_busy_restore
    mov capture_registry,a1
    mov (4,a1),d3
    mov (8,a1),d0
    or d0,d3
    mov (12,a1),d0
    or d0,d3
    cmp 0,d3
    bne late_busy_restore
    mov 1,d3
    mov d3,(a3)
    mov d2,psw
    mov (4,sp),d0
    mov (8,sp),d1
    mov (12,sp),a0
    call original_late_dispatch,[],8
    bra late_release
late_busy_restore:
    mov d2,psw
late_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64
myset_late_adapter_end:
