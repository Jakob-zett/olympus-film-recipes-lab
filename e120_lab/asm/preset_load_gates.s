/* SPDX-License-Identifier: MIT
 * Gates reside with their section-2 callers. The stock readiness getter resides
 * in section 1. No section-3 code/data access before its native ready flag.
 */
.text
.globl gate_setter, gate_producer, gate_metadata_new, gate_metadata_free, gates_end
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
gate_setter:
    SAVE
    READY
    beq setter_stock
    RESTORE
    jmp selected_setter
setter_stock:
    RESTORE
    mov d1,d3
    mov d3,d2
    exthu d0
    mov d0,a2
    jmp native_setter_resume
gate_producer:
    SAVE
    READY
    beq producer_stock
    mov (runtime_storage),d0
    cmp 3,d0
    beq producer_busy
    cmp 4,d0
    beq producer_busy
    cmp 7,d0
    bcc producer_busy
    RESTORE
    jmp selected_producer
producer_busy:
    /* Only same-CPU exclusion is asserted. Never replace a bound image or an
     * earlier error. The original caller prefix/registers are still replayed. */
    and 0xf7ff,psw
    mov (16,sp),a0
    mov (a0),d0
    call image_registry_entry,[],4
    cmp 0,d0
    bne producer_stock
    mov (4,a0),d0
    cmp 0,d0
    bne producer_stock
    mov (12,a0),d0
    cmp 0,d0
    bne producer_stock
    movhu (a1),d0
    btst 4,d0
    beq producer_stock
    mov (12,a1),d0
    cmp 0,d0
    beq producer_stock
    mov (a0),d1
    cmp d0,d1
    bne producer_stock
    mov 0x9ec2,d0
    mov d0,(12,a0)
producer_stock:
    RESTORE
    mov d0,(20,sp)
    mov a0,(24,sp)
    mov (a1),d0
    jmp native_producer_resume
gate_metadata_new:
    SAVE
    READY
    beq metadata_new_stock
    RESTORE
    jmp selected_metadata_new
metadata_new_stock:
    RESTORE
    mov d0,a0
    clr d1
    movhu d1,(19764,a0)
    jmp native_metadata_new_resume
gate_metadata_free:
    SAVE
    READY
    beq metadata_free_stock
    RESTORE
    jmp selected_metadata_free
metadata_free_stock:
    RESTORE
    .byte 0xf9,0x14,0x14,0xf1,0xe2
    jmp native_metadata_free_resume
gates_end:
