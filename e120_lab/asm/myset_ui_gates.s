/* SPDX-License-Identifier: MIT
 * Isolated section-2 bridges. No complete Myset/restore claim.
 * Early CALL owns C0/16; late JMP owns no new frame until its nested call.
 */
.text
.globl early_ui_gate,late_ui_gate,bank_save_gate,myset_ui_gates_end
.macro SAVE
    add -32,sp
    mov d0,(4,sp)
    mov d1,(8,sp)
    mov a0,(12,sp)
    mov a1,(16,sp)
    mov psw,d0
    mov d0,(20,sp)
    mov mdr,d0
    mov d0,(24,sp)
.endm
.macro RESTORE
    mov (24,sp),d0
    mov d0,mdr
    mov (20,sp),d0
    mov d0,psw
    mov (16,sp),a1
    mov (12,sp),a0
    mov (8,sp),d1
    mov (4,sp),d0
    add 32,sp
.endm
.macro READY
    mov 3,d0
    call native_section_ready,[d2],4
    cmp 0,d0
.endm
/* Returns with zero flag only if clean and unbound; caller owns SAVE frame. */
.macro CLEAN reject
    mov adapter_handoff,a0
    mov (a0),d0
    mov (4,a0),d1
    or d1,d0
    mov (8,a0),d1
    or d1,d0
    cmp 0,d0
    bne \reject
    mov (runtime_storage),d0
    cmp 0,d0
    beq 1f
    cmp 2,d0
    bne \reject
1:
    mov capture_registry,a0
    mov (4,a0),d0
    mov (8,a0),d1
    or d1,d0
    mov (12,a0),d1
    or d1,d0
    cmp 0,d0
    bne \reject
.endm
early_ui_gate:
    SAVE
    READY
    beq early_stock
    mov (4,sp),d0
    cmp 53,d0
    bcs early_other
    cmp 56,d0
    bhi early_other
    RESTORE
    /* Tail call preserves exact incoming C0/16 frame and return address. */
    jmp early_adapter
early_other:
    CLEAN early_reject
early_stock:
    RESTORE
    jmp original_early_core
early_reject:
    RESTORE
    mov 0x9ec2,d0
    ret [d2,d3],16

late_ui_gate:
    SAVE
    READY
    beq late_stock
    mov adapter_handoff,a0
    mov (a0),d0
    cmp 0,d0
    bne late_reject
    mov (8,a0),d0
    cmp 0,d0
    beq late_clean
    cmp 2,d0
    bne late_reject
    mov (4,a0),d0
    mov (4,sp),d1
    cmp d0,d1
    bne late_reject
    cmp 53,d1
    bcs late_reject
    cmp 56,d1
    bhi late_reject
    mov (8,sp),d0
    cmp 1,d0
    bhi late_reject
    RESTORE
    call late_adapter,[d2,d3,a2,a3],64
    bra late_return
late_clean:
    mov (8,sp),d0
    cmp 2,d0
    bne late_plain
    mov return_history,a0
    mov (4,a0),d0
    cmp 0,d0
    beq late_plain
    cmp 3,d0
    bne late_reject
    RESTORE
    call restore_adapter,[d2,d3,a2,a3],64
    bra late_return
late_plain:
    CLEAN late_reject
late_stock:
    RESTORE
    call original_late_core,[],8
    bra late_return
late_reject:
    RESTORE
    mov 0x9ec2,d0
late_return:
    /* Recreate the original completed CALL's MDR and its consumed return
     * slot. Keep every actual callee result register and PSW unchanged. */
    SAVE
    mov late_resume,d0
    mov d0,(24,sp)
    mov d0,(32,sp)
    RESTORE
    jmp late_resume
bank_save_gate:
    SAVE
    READY
    beq bank_save_plain
    RESTORE
    jmp bank_save_adapter
bank_save_plain:
    RESTORE
    jmp original_bank_save
myset_ui_gates_end:
