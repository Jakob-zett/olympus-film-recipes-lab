/* SPDX-License-Identifier: MIT
 * Original bank-save CALL ABI C0/12. Only the first managed bank0 save
 * seals history, after the actual native transfer and full block comparison.
 */
.text
.globl myset_bank_save_adapter,myset_bank_save_adapter_end
.macro BANK_SAVE_REGS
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
.macro BANK_RESTORE_REGS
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
myset_bank_save_adapter:
    BANK_SAVE_REGS
    mov (4,sp),d0
    cmp 0,d0
    bne bank_save_stock
    mov (20,sp),d0
    btst 0x800,d0
    beq bank_save_stock
    mov (0x8050),d0
    cmp 0,d0
    bne bank_save_stock
    mov (runtime_storage),d0
    cmp 7,d0
    bne bank_save_stock
    mov adapter_busy,a0
    mov (a0),d0
    cmp 1,d0
    bne bank_save_stock
    mov (8,a0),d0
    cmp 1,d0
    bne bank_save_stock
    mov return_history,a0
    mov (4,a0),d0
    cmp 1,d0
    bne bank_save_stock
    BANK_RESTORE_REGS
    call original_bank_save,[d2,d3],12
    BANK_SAVE_REGS
    call myset_return_seal_history,[d2,d3,a2,a3],32
    cmp 0,d0
    beq bank_save_done
    mov adapter_busy,a0
    mov 4,d0
    mov d0,(8,a0)
    mov return_history,a0
    mov 0x9ec5,d0
    mov d0,(8,a0)
bank_save_done:
    BANK_RESTORE_REGS
    ret [d2,d3],12
bank_save_stock:
    BANK_RESTORE_REGS
    jmp original_bank_save
myset_bank_save_adapter_end:
