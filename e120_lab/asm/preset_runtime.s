/* SPDX-License-Identifier: MIT
 * Explicit CPU0 task API. No implicit boot/file/menu event is claimed here.
 * Runtime record: state, base owner, destination owner, reserved, last status,
 * last successful private ID, reserved, reserved (32 bytes, initially zero).
 * States: 0 idle, 1 starting, 2 ready, 3 stopping, 4 selecting.
 */
.text
.globl preset_runtime_start,preset_runtime_choose,preset_runtime_stop,runtime_end

/* d0 expected state, d1 desired state. CPU0 local exclusion only. */
runtime_claim:
    mov psw,d2
    btst 0x800,d2
    beq runtime_claim_bad
    mov (0x8050),d3
    cmp 0,d3
    bne runtime_claim_bad
    mov capture_registry,a0
    mov (a0),d3
    cmp 0x52433245,d3
    bne runtime_claim_bad
    and 0xf7ff,psw
    mov runtime_storage,a0
    mov (a0),d3
    cmp d0,d3
    bne runtime_claim_restore
    mov d1,(a0)
    mov d2,psw
    mov 0,d0
    ret [d2,d3],12
runtime_claim_restore:
    mov d2,psw
runtime_claim_bad:
    mov 0x9ec2,d0
    ret [d2,d3],12

/* a0 immutable stock request, d0 exact request size; [d2,d3,a2,a3],64. */
preset_runtime_start:
    mov a0,(4,sp)
    mov d0,(8,sp)
    cmp 1116,d0
    bne runtime_bad
    cmp 0,a0
    beq runtime_bad
    mov a0,d0
    and 3,d0
    cmp 0,d0
    bne runtime_bad
    mov 0,d0
    mov 1,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (4,a3),d0
    mov (8,a3),d1
    or d1,d0
    cmp 0,d0
    bne runtime_start_corrupt
    mov 0,d0
    mov d0,(12,sp)
    mov d0,(16,sp)
    mov runtime_owner_descriptor,a0
    call native_owner_create,[d2,a2,a3],16
    mov d0,(12,sp)
    cmp 0,d0
    beq runtime_start_nomem
    mov runtime_owner_descriptor,a0
    call native_owner_create,[d2,a2,a3],16
    mov d0,(16,sp)
    cmp 0,d0
    beq runtime_start_nomem
    mov (12,sp),a0
    mov (4,sp),a1
    mov (8,sp),d0
    call preset_baseline,[d2,d3,a2,a3],96
    cmp 0,d0
    bne runtime_start_rollback
    mov (12,sp),d0
    mov d0,(4,a3)
    mov (16,sp),d0
    mov d0,(8,a3)
    mov 0,d0
    mov d0,(16,a3)
    mov d0,(20,a3)
    mov 2,d0
    mov d0,(a3)
    mov 0,d0
    bra runtime_return
runtime_start_nomem:
    mov 0x9ec3,d0
runtime_start_rollback:
    mov d0,(20,sp)
    mov (16,sp),d0
    cmp 0,d0
    beq runtime_start_free_base
    call native_owner_destroy,[d2,a2,a3],16
runtime_start_free_base:
    mov (12,sp),d0
    cmp 0,d0
    beq runtime_start_failed
    call native_owner_destroy,[d2,a2,a3],16
runtime_start_failed:
    mov (20,sp),d0
    mov d0,(16,a3)
    mov 0,d1
    mov d1,(a3)
    bra runtime_return
runtime_start_corrupt:
    /* Do not destroy unknown pointers. Remain unavailable for explicit audit. */
    mov 0x9ec2,d0
    mov d0,(16,a3)
    bra runtime_return

/* a0 immutable validated-by-bank buffer, d0 length, d1 ID. Frame F0,64. */
preset_runtime_choose:
    mov a0,(4,sp)
    mov d0,(8,sp)
    mov d1,(12,sp)
    mov 2,d0
    mov 4,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (4,a3),d0
    mov d0,(16,sp)
    mov (8,a3),d0
    mov d0,(20,sp)
    mov sp,a0
    add 4,a0
    call bank_select,[d2,d3,a2,a3],96
    mov d0,(16,a3)
    cmp 0,d0
    bne runtime_choose_done
    mov (12,sp),d1
    mov d1,(20,a3)
runtime_choose_done:
    mov 2,d1
    mov d1,(a3)
    bra runtime_return

/* No outstanding source leases allowed, except our own selection pin.
 * Captured image/job payloads have independent ownership. Frame F0,64. */
preset_runtime_stop:
    mov 2,d0
    mov 3,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (4,a3),a0
    mov a0,(8,sp)
    mov (8,a3),a1
    mov a1,(12,sp)
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    movhu (14668,a0),d0
    cmp 0,d0
    bne runtime_stop_busy
    mov capture_registry,a0
    mov (4,a0),d1
    movhu (14668,a1),d0
    cmp a1,d1
    beq runtime_stop_selected
    cmp 0,d0
    bne runtime_stop_busy
    bra runtime_stop_unpinned
runtime_stop_selected:
    cmp 1,d0
    bne runtime_stop_busy
    call preset_clear,[d2,d3,a2,a3],32
runtime_stop_unpinned:
    mov (4,sp),d0
    mov d0,psw
    mov (12,sp),d0
    call native_owner_destroy,[d2,a2,a3],16
    mov (8,sp),d0
    call native_owner_destroy,[d2,a2,a3],16
    mov 0,d0
    mov d0,(4,a3)
    mov d0,(8,a3)
    mov d0,(16,a3)
    mov d0,(20,a3)
    mov d0,(a3)
    bra runtime_return
runtime_stop_busy:
    mov (4,sp),d0
    mov d0,psw
    mov 2,d0
    mov d0,(a3)
runtime_bad:
    mov 0x9ec2,d0
runtime_return:
    ret [d2,d3,a2,a3],64

.balign 4
runtime_owner_descriptor:
    .long 0,0,0x100
runtime_end:
