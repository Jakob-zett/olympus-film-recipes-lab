/* SPDX-License-Identifier: MIT
 * Transfer a leased image recipe into the already qualified job-owned layout.
 * Called only at the original metadata converter's Prepare call site.
 */
.text
.globl image_auto_prepare, image_job_take, image_job_copy_loop
.globl image_job_malloc_return, image_job_failed_free_return, image_job_bridge_end

/* a0 metadata -> leased body in a0, prepared raw mode in d1, status d0.
 * Resolve by metadata identity; do not assume every context +184 is a handle.
 */
image_from_metadata:
    mov a0,a3
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    mov capture_registry,a2
    mov (a2),d0
    cmp 0x52433245,d0
    bne find_bad
    add 32,a2
    mov 1,d2
    mov 0,d3
find_loop:
    mov (a2),d0
    mov a3,d1
    cmp d0,d1
    bne find_next
    mov (4,a2),d0
    cmp 0,d0
    bne find_candidate
    mov (12,a2),d0
    cmp 0,d0
    beq find_next
find_candidate:
    cmp 0,d3
    bne find_bad
    mov d2,d3
    mov a2,(8,sp)
find_next:
    add 16,a2
    add 1,d2
    cmp 29,d2
    bne find_loop
    cmp 0,d3
    beq find_none
    mov (8,sp),a0
    mov (12,a0),d0
    cmp 0x9ec2,d0
    beq find_capture_error
    cmp 0x9ec3,d0
    beq find_capture_error
    mov (4,a0),d0
    cmp 0,d0
    beq find_bad
    mov d3,d0
    mov a3,a1
    call image_recipe_acquire,[d2,d3,a2,a3],32
    cmp 0,d0
    bne find_restore
    cmp 0,a0
    beq find_bad
    bra find_restore
find_capture_error:
    mov d0,(12,sp)
    mov d3,d0
    call image_registry_entry,[],4
    cmp 0,d0
    bne find_bad
    movhu (a1),d0
    btst 4,d0
    beq find_bad
    mov (12,a1),d0
    mov a3,d1
    cmp d0,d1
    bne find_bad
    mov (12,sp),d0
    mov 0,a0
    bra find_restore
find_none:
    mov 0,a0
    mov 0,d0
    mov 0,d1
    bra find_restore
find_bad:
    mov 0,a0
    mov 0x9ec2,d0
find_restore:
    mov (4,sp),d2
    mov d2,psw
    ret [d2,d3,a2,a3],32

/* a0 job, a1 original outer context. Frame 80, saves d2,d3,a2,a3. */
image_job_take:
    mov a0,a3
    mov a1,a2
    mov (192,a2),d0
    mov a3,d1
    cmp d0,d1
    bne job_bad
    mov (14888,a3),d0
    cmp 0x534a3145,d0
    beq job_already
    cmp 0,d0
    bne job_bad
    mov (14892,a3),d0
    cmp 0,d0
    bne job_bad
    mov (188,a2),a0
    cmp 0,a0
    beq job_none
    call image_from_metadata,[d2,d3,a2,a3],32
    cmp 0,d0
    bne job_done
    cmp 0,a0
    beq job_none
    mov a0,(8,sp)
    mov d1,(12,sp)
    mov (13332,a3),d0
    cmp 0,d0
    bne job_release_bad
    mov (5228,a3),d0
    cmp 0,d0
    bne job_release_bad
    mov psw,d0
    btst 0x800,d0
    beq job_release_bad
    mov (12176,a3),d0
    cmp 3,d1
    beq check_ordinary
    cmp 104,d1
    bne job_release_bad
    cmp 0x01010068,d0
    bne job_release_bad
    bra job_allocate
check_ordinary:
    cmp 3,d0
    bne job_release_bad
job_allocate:
    mov 4184,d0
    call native_malloc,[],4
image_job_malloc_return:
    mov a0,(16,sp)
    cmp 0,a0
    beq job_allocation_failed
    mov a0,a2
    mov (8,sp),a1
    mov 1046,d2
image_job_copy_loop:
    mov (a1),d0
    mov d0,(a2)
    inc4 a1
    inc4 a2
    add -1,d2
    cmp 0,d2
    bne image_job_copy_loop
    mov (16,sp),a2
    mov a2,a0
    add 3360,a0
    mov a0,(8,a2)
    mov a2,a0
    add 256,a0
    mov a0,(16,a2)
    call native_rgb_generation,[d2],8
    mov d0,(4,a2)
    call native_tone_generation,[d2],8
    mov d0,(12,a2)
    call native_hsl_generation,[d2],8
    mov d0,(20,a2)
    mov (8,sp),a0
    call image_recipe_release,[d2,d3,a2,a3],32
    cmp 0,d0
    bne job_free_bad
    mov a3,a1
    add 14888,a1
    mov (16,sp),a0
    mov a0,(4,a1)
    mov a0,(13332,a3)
    mov 0,d0
    mov d0,(8,a1)
    mov d0,(12,a1)
    mov d0,(20,a1)
    movhu d0,(18,a1)
    movhu (5704,a3),d0
    movhu d0,(16,a1)
    mov (12,a3),d0
    mov d0,(24,a1)
    mov (12176,a3),d0
    mov d0,(28,a1)
    mov 0x534a3145,d0
    mov d0,(a1)
    mov 0,d0
    ret [d2,d3,a2,a3],80
job_free_bad:
    mov (16,sp),a0
    call native_free,[],4
image_job_failed_free_return:
    bra job_bad
job_release_bad:
    mov (8,sp),a0
    call image_recipe_release,[d2,d3,a2,a3],32
    bra job_bad
job_allocation_failed:
    mov (8,sp),a0
    call image_recipe_release,[d2,d3,a2,a3],32
    mov 0,a0
    mov 0x9ec3,d0
    ret [d2,d3,a2,a3],80
job_already:
    mov (14892,a3),a0
    cmp 0,a0
    beq job_bad
job_none:
    mov 0,d0
job_done:
    ret [d2,d3,a2,a3],80
job_bad:
    mov 0,a0
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],80

/* Original Prepare ABI, frame 100. Parent context is at parent SP+28.
 * Internal calls to the original Prepare entry remain unchanged.
 */
image_auto_prepare:
    mov d0,(4,sp)
    mov d0,a0
    mov (128,sp),a1
    call image_job_take,[d2,d3,a2,a3],80
    cmp 0,d0
    bne auto_done
    mov (4,sp),d0
    call prior_auto_prepare,[d2,d3,a2,a3],100
auto_done:
    ret [d2,d3,a2,a3],100
image_job_bridge_end:
