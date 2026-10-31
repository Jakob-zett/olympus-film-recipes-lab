/* SPDX-License-Identifier: MIT
 * Image-owned v2 recipes, separate from original metadata and job storage.
 * Registry: 16-byte header then 29 rows (metadata, payload, generation, raw mode).
 * Explicit native init/bind API. Only allocation/free lifecycle hooks are wired.
 */
.text
.globl image_recipe_init, image_recipe_new, image_recipe_drop
.globl image_recipe_bind, image_recipe_get, image_recipe_copy_loop
.globl image_recipe_acquire, image_recipe_release, image_recipe_free_return
.globl image_recipe_malloc_return, image_recipe_drop_free_return
.globl image_recipe_discard_return, image_metadata_new_hook, image_metadata_free_hook
.globl image_recipe_end
.globl image_registry_entry
.set image_registry_entry, registry_entry

/* Startup only. Loader/caller supplies a new zero-header reserved registry. */
image_recipe_init:
    mov capture_registry,a0
    mov (a0),d0
    cmp 0,d0
    bne invalid_short
    mov 120,d1
    mov 0,d0
init_loop:
    mov d0,(a0)
    inc4 a0
    add -1,d1
    cmp 0,d1
    bne init_loop
    mov capture_registry,a0
    mov 0x52433245,d0
    mov d0,(a0)
    mov 0,d0
    ret [],4
invalid_short:
    mov 0,a0
    mov 0x9ec2,d0
    ret [],4

/* d0 handle -> a0 own row, a1 native row; status d0. No inferred free bytes. */
registry_entry:
    mov capture_registry,a0
    mov (a0),d1
    cmp 0x52433245,d1
    bne invalid_short
    cmp 1,d0
    bcs invalid_short
    cmp 29,d0
    bcc invalid_short
    mov d0,d1
    add d0,d0
    add d0,d0
    add d0,d0
    add d0,d0
    add d0,a0
    add 16,a0
    add d1,d1
    add d1,d1
    mov d1,a1
    add d1,d1
    add d1,d1
    add d1,a1
    add 0x618471a8,a1
    mov 0,d0
    ret [],4

/* d0 handle. Invalidate own row BEFORE releasing its owned payload. */
image_recipe_drop:
    call registry_entry,[],4
    cmp 0,d0
    bne drop_done
    mov a0,a2
    mov (4,a2),a3
    mov 0,d0
    mov d0,(a2)
    mov d0,(4,a2)
    mov d0,(12,a2)
    cmp 0,a3
    beq drop_done
    mov a3,a0
    call image_recipe_release,[d2,d3,a2,a3],32
image_recipe_drop_free_return:
drop_done:
    ret [d2,d3,a2,a3],32

/* d0 handle, a0 newly allocated native metadata. Called under original lock. */
image_recipe_new:
    mov d0,d2
    mov a0,a3
    call image_recipe_drop,[d2,d3,a2,a3],32
    cmp 0,d0
    bne new_done
    mov d2,d0
    call registry_entry,[],4
    cmp 0,d0
    bne new_done
    mov (8,a0),d0
    add 1,d0
    cmp 0,d0
    bne generation_ok
    mov 1,d0
generation_ok:
    mov d0,(8,a0)
    mov a3,(a0)
    mov 0,d0
new_done:
    ret [d2,d3,a2,a3],20

/* Borrowed getter. Native caller must still own the image while using it. */
image_recipe_get:
    call registry_entry,[],4
    cmp 0,d0
    bne get_done
    movhu (a1),d0
    btst 4,d0
    beq no_copy
    mov (12,a1),d0
    mov (a0),d1
    cmp d0,d1
    bne no_copy
    mov (4,a0),a0
    mov 0,d0
get_done:
    ret [],4
no_copy:
    mov 0,a0
    mov 0,d0
    ret [],4

/* Acquire: d0 handle, a1 expected metadata. Returns a0 leased body, d1 raw mode.
 * Registry owns one reference. A leased body can outlive image/handle reuse.
 */
image_recipe_acquire:
    mov a1,a3
    mov psw,d1
    mov d1,(4,sp)
    and 0xf7ff,psw
    call registry_entry,[],4
    cmp 0,d0
    bne acquire_restore
    mov a0,a2
    mov (4,a2),a0
    cmp 0,a0
    beq acquire_none
    movhu (a1),d0
    btst 4,d0
    beq acquire_bad
    mov (12,a1),d0
    mov (a2),d1
    cmp d0,d1
    bne acquire_bad
    mov a3,d0
    cmp d0,d1
    bne acquire_bad
    mov a0,a1
    add -16,a1
    mov (a1),d0
    cmp 0x43493145,d0
    bne acquire_bad
    mov (12,a1),d0
    cmp 4184,d0
    bne acquire_bad
    mov (8,a1),d0
    mov (8,a2),d1
    cmp d0,d1
    bne acquire_bad
    mov (4,a1),d0
    cmp 0,d0
    beq acquire_bad
    cmp -1,d0
    beq acquire_bad
    add 1,d0
    mov d0,(4,a1)
    mov (12,a2),d1
    mov 0,d0
    bra acquire_restore
acquire_none:
    mov 0,d0
    mov 0,d1
    bra acquire_restore
acquire_bad:
    mov 0,a0
    mov 0x9ec2,d0
acquire_restore:
    mov (4,sp),d2
    mov d2,psw
    ret [d2,d3,a2,a3],32

/* a0 leased body. Only the last reference frees its 16-byte-header allocation. */
image_recipe_release:
    mov a0,a3
    add -16,a3
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    mov (a3),d0
    cmp 0x43493145,d0
    bne release_bad
    mov (12,a3),d0
    cmp 4184,d0
    bne release_bad
    mov (4,a3),d0
    cmp 0,d0
    beq release_bad
    add -1,d0
    mov d0,(4,a3)
    cmp 0,d0
    bne release_retained
    mov d0,(a3)
    mov (4,sp),d1
    mov d1,psw
    mov a3,a0
    call native_free,[],4
image_recipe_free_return:
    mov 0,d0
    ret [d2,d3,a2,a3],32
release_retained:
    mov (4,sp),d1
    mov d1,psw
    mov 0,d0
    ret [d2,d3,a2,a3],32
release_bad:
    mov (4,sp),d1
    mov d1,psw
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],32

/* d0 image handle, a1 source owner. First bind wins until actual image release.
 * Full v2 validation is shared with the previously qualified job snapshot.
 * Frame 64, saved d2,d3,a2,a3. No long copy/allocation with IRQs disabled.
 */
image_recipe_bind:
    mov d0,(24,sp)
    mov a1,(4,sp)
    call registry_entry,[],4
    cmp 0,d0
    bne bind_bad
    mov a0,a3
    movhu (a1),d0
    btst 4,d0
    beq bind_bad
    mov (12,a1),d0
    mov (a3),d1
    cmp d0,d1
    bne bind_bad
    mov d0,(8,sp)
    mov (8,a3),d0
    mov d0,(12,sp)
    mov (4,a3),a0
    cmp 0,a0
    bne bind_success
    mov (4,sp),a1
    cmp 0,a1
    beq bind_legacy
    mov (14648,a1),a0
    call validate_source,[d2,d3,a2,a3],20
    cmp 0,d0
    beq bind_legacy
    cmp 1,d0
    bne bind_bad
    mov psw,d0
    btst 0x800,d0
    beq bind_bad
    mov d0,(40,sp)
    and 0xf7ff,psw
    mov (4,sp),a1
    movhu (14668,a1),d0
    cmp 65535,d0
    beq bind_counter_full
    mov a1,d0
    call native_acquire,[],4
    mov a0,(20,sp)
    mov (40,sp),d1
    mov d1,psw
    mov (4,sp),a1
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne bind_release_bad
    mov 4200,d0
    call native_malloc,[],4
image_recipe_malloc_return:
    cmp 0,a0
    beq bind_allocation_failed
    mov 0x43493145,d0
    mov d0,(a0)
    mov 1,d0
    mov d0,(4,a0)
    mov (12,sp),d0
    mov d0,(8,a0)
    mov 4184,d0
    mov d0,(12,a0)
    add 16,a0
    mov a0,(16,sp)
    mov a0,a2
    mov (20,sp),a1
    mov 1046,d2
image_recipe_copy_loop:
    mov (a1),d0
    mov d0,(a2)
    inc4 a1
    inc4 a2
    add -1,d2
    cmp 0,d2
    bne image_recipe_copy_loop
    mov (16,sp),a2
    mov a2,a0
    add 3360,a0
    mov a0,(8,a2)
    mov a2,a0
    add 256,a0
    mov a0,(16,a2)
    mov (4,sp),d0
    call native_release,[],4
    mov psw,d0
    mov d0,(40,sp)
    and 0xf7ff,psw
    mov (24,sp),d0
    call registry_entry,[],4
    cmp 0,d0
    bne bind_stale
    mov (8,a3),d0
    mov (12,sp),d1
    cmp d0,d1
    bne bind_stale
    mov (a3),d0
    mov (8,sp),d1
    cmp d0,d1
    bne bind_stale
    mov (12,a1),d0
    cmp d0,d1
    bne bind_stale
    movhu (a1),d0
    btst 4,d0
    beq bind_stale
    mov (4,a3),d0
    cmp 0,d0
    bne bind_stale
    mov (16,sp),a0
    movhu (148,a0),d0
    cmp 0,d0
    beq ordinary_mode
    mov 104,d0
    bra set_mode
ordinary_mode:
    mov 3,d0
set_mode:
    mov d0,(12,a3)
    mov a0,(4,a3)
    mov (40,sp),d1
    mov d1,psw
bind_success:
    mov 0,d0
    ret [d2,d3,a2,a3],64
bind_counter_full:
    mov (40,sp),d1
    mov d1,psw
    bra bind_bad
bind_stale:
    mov (40,sp),d1
    mov d1,psw
    mov (16,sp),a0
    call image_recipe_release,[d2,d3,a2,a3],32
image_recipe_discard_return:
    bra bind_bad
bind_release_bad:
    mov (4,sp),d0
    call native_release,[],4
    bra bind_bad
bind_allocation_failed:
    mov (4,sp),d0
    call native_release,[],4
    mov 0,a0
    mov 0x9ec3,d0
    ret [d2,d3,a2,a3],64
bind_bad:
    mov 0,a0
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64
bind_legacy:
    mov 0,a0
    mov 0,d0
    ret [d2,d3,a2,a3],64

/* Original allocator publishes pointer before initializing metadata +19764. */
image_metadata_new_hook:
    add -8,sp
    mov d0,(4,sp)
    mov d0,a0
    mov d3,d0
    call image_recipe_new,[d2,d3,a2,a3],20
    mov (4,sp),d0
    add 8,sp
    mov d0,a0
    clr d1
    movhu d1,(19764,a0)
    jmp native_metadata_new_resume

/* Shared metadata release helper. Partial picture cleanup does not call it. */
image_metadata_free_hook:
    add -8,sp
    mov d0,(4,sp)
    call image_recipe_drop,[d2,d3,a2,a3],32
    mov (4,sp),d0
    add 8,sp
    /* Original udfu01 20,d0 and mov d0,a2, exactly five bytes. */
    .byte 0xf9,0x14,0x14,0xf1,0xe2
    jmp native_metadata_free_resume
image_recipe_end:
