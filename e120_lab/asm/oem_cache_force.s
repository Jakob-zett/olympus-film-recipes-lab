/* SPDX-License-Identifier: MIT
 * Original binding runs first. Rebuild the complete supported Grainy Film
 * configuration for each kind-0/kind-3 request. Both our color recipes and
 * the original grain modes therefore acquire fresh coefficients and curves.
 */
.text
.globl oem_bind_hook,oem_bind_end
oem_bind_hook:
    add -8,sp
    mov a0,(4,sp)
    call oem_bind_stock,[d2,d3,a2,a3],36
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d2
    add -4,sp
    mov d2,(4,sp)
    cmp 0,d0
    bne bind_done
    mov (56,sp),a3
    mov (48,a3),d0
    cmp 0x01010068,d0
    beq grain_request
    cmp 0x01020068,d0
    bne bind_done
grain_request:
    mov (4,a3),a0
    movbu (16,a0),d0
    cmp 0,d0
    beq bind_refresh
    cmp 3,d0
    bne bind_done
bind_refresh:
    mov -1,d0
    mov d0,(56,a3)
bind_done:
    mov (4,sp),d2
    add 4,sp
    mov d2,psw
    movm (sp),[d2,d3,a2,a3,other]
    add 8,sp
    ret [d2,d3,a2,a3],36

oem_bind_stock:
    mov a1,a2
    mov a0,d3
    inc4 a0
    mov a0,(16,sp)
    jmp native_bind_resume
oem_bind_end:
