/* SPDX-License-Identifier: MIT
 * Explicit CPU0 task API. No implicit boot/file/menu event is claimed here.
 * Runtime record: state, base owner, destination owner, owned bank, last status,
 * last successful private ID, pending ID, reserved (32 bytes, initially zero).
 * States: 0 idle, 1 starting, 2 ready, 3 stopping, 4 selecting, 5 installing,
 * 6 importing, 7 pending, 8 finishing, 9 failed after publication.
 * Import request/staging and an unresolved close token remain
 * caller-owned; the caller must keep them alive until their outcome is known.
 */
.text
.globl preset_runtime_start,preset_runtime_choose,preset_runtime_stop,runtime_end
.globl preset_runtime_install_bank,preset_runtime_choose_owned
.globl preset_runtime_import_bank
.globl preset_runtime_prepare_owned,preset_runtime_finish
.globl runtime_bank_malloc_return,runtime_bank_free_return,runtime_bank_discard_return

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
    mov (12,a3),d1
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
    mov (12,a3),d0
    cmp 0,d0
    beq runtime_choose_locked
    mov (4,sp),d1
    cmp d1,d0
    bne runtime_choose_bad
    bra runtime_choose_locked

/* d0 private ID; the source bank remains owned until runtime_stop. */
preset_runtime_choose_owned:
    mov d0,(12,sp)
    mov 2,d0
    mov 4,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (12,a3),d0
    cmp 0,d0
    beq runtime_choose_bad
    mov d0,(4,sp)
    mov 1984,d0
    mov d0,(8,sp)
runtime_choose_locked:
    mov (4,a3),d0
    mov d0,(16,sp)
    mov (8,a3),d0
    mov d0,(20,sp)
    mov sp,a0
    add 4,a0
    call bank_select,[d2,d3,a2,a3],96
runtime_choose_result:
    mov d0,(16,a3)
    cmp 0,d0
    bne runtime_choose_done
    mov (12,sp),d1
    mov d1,(20,a3)
runtime_choose_done:
    mov 2,d1
    mov d1,(a3)
    bra runtime_return
runtime_choose_bad:
    mov 0x9ec2,d0
    bra runtime_choose_result

/* a0 immutable input bank, d0 length. One install per runtime lifetime.
 * No active selection may be silently rebound to different definitions. */
preset_runtime_install_bank:
    mov a0,(4,sp)
    mov d0,(8,sp)
    mov 2,d0
    mov 5,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
runtime_install_locked:
    mov runtime_storage,a3
    mov (12,a3),d0
    cmp 0,d0
    bne runtime_bank_bad
    mov capture_registry,a0
    mov (4,a0),d0
    cmp 0,d0
    bne runtime_bank_bad
    mov (4,sp),a0
    mov (8,sp),d0
    call bank_validate,[d2,d3,a2,a3],80
    cmp 0,d0
    bne runtime_bank_finish
    mov 1984,d0
    call native_malloc,[],4
runtime_bank_malloc_return:
    cmp 0,a0
    beq runtime_bank_nomem
    mov a0,(12,sp)
    mov (4,sp),a1
    mov 496,d2
runtime_bank_copy:
    mov (a1),d0
    mov d0,(a0)
    inc4 a1
    inc4 a0
    add -1,d2
    cmp 0,d2
    bne runtime_bank_copy
    mov (12,sp),a0
    mov 1984,d0
    call bank_validate,[d2,d3,a2,a3],80
    cmp 0,d0
    bne runtime_bank_discard
    mov (12,sp),d1
    mov d1,(12,a3)
    mov 0,d1
    mov d1,(20,a3)
    bra runtime_bank_finish
runtime_bank_discard:
    mov d0,(16,sp)
    mov (12,sp),a0
    call native_free,[],4
runtime_bank_discard_return:
    mov (16,sp),d0
    bra runtime_bank_finish
runtime_bank_nomem:
    mov 0x9ec3,d0
    bra runtime_bank_finish
runtime_bank_bad:
    mov 0x9ec2,d0
runtime_bank_finish:
    mov d0,(16,a3)
    mov 2,d1
    mov d1,(a3)
    bra runtime_return

/* a0 caller-owned bank_import request. File access is read-only. Frame F0,64.
 * Keep the runtime unavailable during file I/O and private installation. */
preset_runtime_import_bank:
    mov a0,(4,sp)
    cmp 0,a0
    beq runtime_bad
    mov a0,d0
    and 3,d0
    cmp 0,d0
    bne runtime_bad
    mov 2,d0
    mov 6,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (12,a3),d0
    cmp 0,d0
    bne runtime_bank_bad
    mov capture_registry,a0
    mov (4,a0),d0
    cmp 0,d0
    bne runtime_bank_bad
    mov (4,sp),a0
    call bank_import,[d2,d3,a2,a3],64
    cmp 0,d0
    bne runtime_bank_finish
    mov a0,(4,sp)
    mov 1984,d0
    mov d0,(8,sp)
    bra runtime_install_locked

/* No outstanding source leases allowed, except our own selection pin.
 * Captured image/job payloads have independent ownership. Frame F0,64. */
preset_runtime_stop:
    mov runtime_storage,a0
    mov (a0),d0
    cmp 2,d0
    beq runtime_stop_claim
    cmp 9,d0
    bne runtime_bad
runtime_stop_claim:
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
    mov (12,a3),a0
    cmp 0,a0
    beq runtime_stop_owners
    call native_free,[],4
runtime_bank_free_return:
runtime_stop_owners:
    mov (12,sp),d0
    call native_owner_destroy,[d2,a2,a3],16
    mov (8,sp),d0
    call native_owner_destroy,[d2,a2,a3],16
    mov 0,d0
    mov d0,(4,a3)
    mov d0,(8,a3)
    mov d0,(12,a3)
    mov d0,(16,a3)
    mov d0,(20,a3)
    mov d0,(24,a3)
    mov d0,(28,a3)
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

/* d0 private ID, or zero to prepare unbinding. No original settings writes. */
preset_runtime_prepare_owned:
    mov d0,(12,sp)
    mov 2,d0
    mov 7,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (12,a3),d0
    cmp 0,d0
    beq runtime_prepare_bad
    mov d0,(4,sp)
    mov 1984,d0
    mov d0,(8,sp)
    mov (4,a3),d0
    mov d0,(16,sp)
    mov (8,a3),d0
    mov d0,(20,sp)
    mov (12,sp),d0
    cmp 0,d0
    beq runtime_prepare_unbind
    mov sp,a0
    add 4,a0
    call bank_stage,[d2,d3,a2,a3],96
runtime_prepare_result:
    mov d0,(16,a3)
    cmp 0,d0
    bne runtime_prepare_release
    mov (12,sp),d1
    mov d1,(24,a3)
    bra runtime_return
runtime_prepare_unbind:
    mov (8,a3),a0
    mov (14652,a0),d0
    cmp 0,d0
    bne runtime_prepare_bad
    bra runtime_prepare_result
runtime_prepare_bad:
    mov 0x9ec2,d0
    mov d0,(16,a3)
runtime_prepare_release:
    mov 2,d1
    mov d1,(a3)
    bra runtime_return

/* d0=0 cancel, d0=1 commit. Failure before publication remains pending (7).
 * Failure after publication is explicit state 9; only teardown is admitted. */
preset_runtime_finish:
    cmp 1,d0
    bhi runtime_bad
    mov d0,(4,sp)
    mov 7,d0
    mov 8,d1
    call runtime_claim,[d2,d3],12
    cmp 0,d0
    bne runtime_return
    mov runtime_storage,a3
    mov (8,a3),a0
    mov (4,sp),d0
    cmp 0,d0
    beq runtime_finish_cancel
    mov (24,a3),d0
    cmp 0,d0
    beq runtime_finish_unbind
    call bank_commit,[d2,d3,a2,a3],64
runtime_finish_commit_result:
    mov d0,(16,a3)
    cmp 0,d0
    bne runtime_finish_error
    mov (24,a3),d1
    mov d1,(20,a3)
    bra runtime_finish_release
runtime_finish_unbind:
    mov psw,d0
    mov d0,(8,sp)
    and 0xf7ff,psw
    mov capture_registry,a0
    mov (4,a0),a1
    cmp 0,a1
    beq runtime_finish_clear
    mov (8,a3),d0
    cmp a1,d0
    bne runtime_finish_foreign
runtime_finish_clear:
    call preset_clear,[d2,d3,a2,a3],32
    bra runtime_finish_unbind_restore
runtime_finish_foreign:
    mov 0x9ec2,d0
runtime_finish_unbind_restore:
    mov (8,sp),d1
    mov d1,psw
    bra runtime_finish_commit_result
runtime_finish_cancel:
    mov (24,a3),d0
    cmp 0,d0
    beq runtime_finish_cancel_result
    call bank_cancel,[d2,d3,a2,a3],32
runtime_finish_cancel_result:
    mov d0,(16,a3)
    cmp 0,d0
    bne runtime_finish_error
runtime_finish_release:
    mov 0,d1
    mov d1,(24,a3)
    mov 2,d1
    mov d1,(a3)
    bra runtime_return
runtime_finish_error:
    cmp 0x9ec5,d0
    beq runtime_finish_failed
    mov 7,d1
    mov d1,(a3)
    bra runtime_return
runtime_finish_failed:
    mov 9,d1
    mov d1,(a3)
    mov 0,d1
    mov d1,(20,a3)
    bra runtime_return

.balign 4
runtime_owner_descriptor:
    .long 0,0,0x100
runtime_end:
