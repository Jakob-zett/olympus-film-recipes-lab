/* SPDX-License-Identifier: MIT
 * Extend only the image-job allocation. Initialize the owned 32-byte tail
 * before the original constructor can take any cleanup/error branch.
 */
.text
.globl allocation_hook, allocation_hook_end
allocation_hook:
    call native_malloc,[],4
    add -16,sp
    mov d0,(4,sp)
    mov a1,(8,sp)
    mov a0,a1
    cmp 0,a1
    beq done
    add 14888,a1
    mov 0,d0
    mov d0,(a1)
    mov d0,(4,a1)
    mov d0,(8,a1)
    mov d0,(12,a1)
    mov d0,(16,a1)
    mov d0,(20,a1)
    mov d0,(24,a1)
    mov d0,(28,a1)
done:
    mov (8,sp),a1
    mov (4,sp),d0
    add 16,sp
    ret [],4
allocation_hook_end:
