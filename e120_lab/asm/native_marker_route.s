/* SPDX-License-Identifier: MIT
 * Resolve grain routing from the captured image before the original CREATE.
 * Original key converter runs first; only ordinary key 3 is admitted here.
 */
.text
.global marker_key_hook, marker_key_trampoline, marker_key_end
marker_key_hook:
    add -12,sp
    mov a0,(4,sp)
    mov a1,(8,sp)
    call marker_key_trampoline,[d2,d3,a2,a3],28
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d2
    add -4,sp
    mov d2,(4,sp)
    mov (60,sp),a1
    mov a1,d0
    and 3,d0
    bne key_done
    mov (a1),d0
    cmp 0x00030000,d0
    bne key_done
    mov (56,sp),a0
    mov (188,a0),a0
    call marker_find,[d2,d3,a2,a3],20
    cmp 0xe120fe01,d0
    beq definition_a
    cmp 0xe120fd02,d0
    bne key_done
    mov recipe_b,a0
    bra check_definition
definition_a:
    mov recipe_a,a0
check_definition:
    mov (140,a0),d0
    cmp 0x52473245,d0
    bne key_done
    mov (144,a0),d0
    cmp 0x000c0002,d0
    bne key_done
    movhu (148,a0),d0
    cmp 0,d0
    beq key_done
    cmp 1024,d0
    bhi key_done
    movhu (150,a0),d0
    cmp 0,d0
    bne key_done
    mov (60,sp),a1
    mov 0x00680101,d0
    mov d0,(a1)
key_done:
    mov (4,sp),d2
    add 4,sp
    mov d2,psw
    movm (sp),[d2,d3,a2,a3,other]
    add 12,sp
    ret [d2,d3,a2,a3],28
marker_key_trampoline:
    mov a0,(4,sp)
    mov (188,a0),d0
    jmp native_key_resume
marker_key_end:
