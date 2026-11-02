/* SPDX-License-Identifier: MIT
 * Each entry runs under the stock 769 lock, after the stock nonzero ID was
 * assigned to d2. The two recipe reservations share that critical section.
 * The stock caller receives its original ID. The next allocation skips both
 * newly reserved IDs. Never enter an additional lock here.
 */
.text
.globl oem_hsl_reserve,oem_rgb_reserve,oem_tone_reserve

.macro channel name,field,counter,resume
\name:
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d3
    add -4,sp
    mov d3,(4,sp)
    mov recipe_a+\field,a0
    mov recipe_b+\field,a1
    mov (a0),d0
    mov (a1),d1
    or d1,d0
    bne 3f
    mov d2,d0
    inc d0
    bne 1f
    inc d0
1:
    mov d0,(a0)
    inc d0
    bne 2f
    inc d0
2:
    mov d0,(\counter)
    mov d0,(a1)
    call publish_complete,[],4
3:
    mov (4,sp),d3
    add 4,sp
    mov d3,psw
    movm (sp),[d2,d3,a2,a3,other]
    mov 769,d0
    call native_unlock,[d2,a2],12
    jmp \resume
.endm

channel oem_hsl_reserve,20,0xa1c21644,hsl_resume
channel oem_rgb_reserve,4,0xa1c21648,rgb_resume
channel oem_tone_reserve,12,0xa1c2164c,tone_resume

publish_complete:
    mov recipe_a,a0
    mov recipe_b,a1
    .irp offset,4,12,20
        mov (\offset,a0),d0
        cmp 0,d0
        beq publish_done
        mov (\offset,a1),d0
        cmp 0,d0
        beq publish_done
    .endr
    mov 0x52473245,d0
    mov d0,(140,a0)
    mov d0,(140,a1)
publish_done:
    ret [],4
