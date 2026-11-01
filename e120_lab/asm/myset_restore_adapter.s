/* SPDX-License-Identifier: MIT
 * Shortcut return coordinator, F0/64; d1 must be action2.
 * Owns early handoff lock. Does not replace the original settings core.
 * Only known native inhibit status1 permits cancellation back to phase3.
 */
.text
.globl myset_restore_adapter,restore_original_entry_return,myset_restore_adapter_end
myset_restore_adapter:
    cmp 2,d1
    bne restore_bad
    mov psw,d2
    btst 0x800,d2
    beq restore_bad
    mov (0x8050),d3
    cmp 0,d3
    bne restore_bad
    /* Fixed core is admitted only for the original virtual receiver type. */
    cmp 0,a0
    beq restore_bad
    mov a0,d0
    and 3,d0
    cmp 0,d0
    bne restore_bad
    mov (284,a0),a1
    cmp 0,a1
    beq restore_bad
    mov a1,d0
    and 3,d0
    cmp 0,d0
    bne restore_bad
    mov (a1),d0
    cmp native_restore_vtable,d0
    bne restore_bad
    mov adapter_busy,a3
    and 0xf7ff,psw
    mov (a3),d3
    cmp 0,d3
    bne restore_unlock_psw
    mov (4,a3),d3
    mov (8,a3),d0
    or d0,d3
    cmp 0,d3
    bne restore_unlock_psw
    mov (runtime_storage),d0
    cmp 2,d0
    bne restore_unlock_psw
    mov return_history,a1
    mov (4,a1),d0
    cmp 3,d0
    bne restore_unlock_psw
    mov (native_shortcut_flag),d0
    cmp 1,d0
    bne restore_unlock_psw
    mov 1,d0
    mov d0,(a3)
    mov d2,psw
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne restore_pre_inhibit
    call myset_return_bank_intact,[d2,d3,a2,a3],32
    cmp 0,d0
    bne restore_release
    call myset_return_prepare_return,[d2,d3,a2,a3],32
    cmp 0,d0
    bne restore_release
    mov 5,d0
    mov d0,(8,a3)
    mov 0,d0
    call original_shortcut_core,[d2,d3],16
restore_original_entry_return:
    mov adapter_busy,a3
    cmp 1,d0
    beq restore_cancel
    cmp 0,d0
    bne restore_uncertain
    movbu (native_write_inhibit),d0
    cmp 0,d0
    bne restore_uncertain
    call myset_return_settings_match,[d2,d3,a2,a3],32
    cmp 0,d0
    bne restore_uncertain
    mov return_history,a1
    mov (a1),d0
    call myset_return_finish_return,[d2,d3,a2,a3],32
    cmp 0,d0
    bne restore_uncertain
    mov 0,d1
    mov d1,(native_shortcut_flag)
    mov d1,(8,a3)
    bra restore_release
restore_cancel:
    mov 0,d0
    call preset_runtime_finish,[d2,d3,a2,a3],64
    cmp 0,d0
    bne restore_uncertain
    mov return_history,a1
    mov 3,d1
    mov d1,(4,a1)
    mov 1,d0
    mov d0,(8,a1)
    mov 0,d1
    mov d1,(8,a3)
    bra restore_release
restore_uncertain:
    mov 4,d1
    mov d1,(8,a3)
    mov 0x9ec5,d0
    mov return_history,a1
    mov d0,(8,a1)
    bra restore_release
restore_pre_inhibit:
    mov 1,d0
restore_release:
    mov d0,(12,a3)
    mov 0,d1
    mov d1,(a3)
    ret [d2,d3,a2,a3],64
restore_unlock_psw:
    mov d2,psw
restore_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64
myset_restore_adapter_end:
