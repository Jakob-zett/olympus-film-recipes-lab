/* SPDX-License-Identifier: MIT
 * E2CR header +4/+8/+12: selected owner, pinned source slot, raw base mode.
 * Selection owns one original source reference until explicitly cleared.
 */
.text
.globl preset_select, preset_clear, capture_selected, selection_setter_hook
.globl selection_producer_hook, preset_selection_end

preset_clear:
    mov capture_registry,a2
    mov (a2),d0
    cmp 0x52433245,d0
    bne clear_done
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    mov (4,a2),a3
    mov 0,d0
    mov d0,(4,a2)
    mov d0,(8,a2)
    mov d0,(12,a2)
    mov (4,sp),d1
    mov d1,psw
    cmp 0,a3
    beq clear_done
    mov a3,d0
    call native_release,[],4
clear_done:
    mov 0,d0
    ret [d2,d3,a2,a3],32

/* a0 source owner, or zero to return to unbound stock processing. */
preset_select:
    mov a0,a3
    mov capture_registry,a2
    mov (a2),d0
    cmp 0x52433245,d0
    bne select_bad
    mov psw,d0
    btst 0x800,d0
    beq select_bad
    call preset_clear,[d2,d3,a2,a3],32
    cmp 0,a3
    beq select_ok
    mov a3,a1
    mov (14648,a1),a0
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne select_bad
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    movhu (14668,a3),d0
    cmp 65535,d0
    beq select_full
    mov a3,d0
    call native_acquire,[],4
    mov a0,(8,sp)
    mov (4,sp),d1
    mov d1,psw
    mov a3,a1
    call validate_source,[d2,d3,a2,a3],20
    cmp 1,d0
    bne select_release_bad
    mov (8,sp),a0
    movhu (148,a0),d0
    cmp 0,d0
    beq select_normal
    mov 104,d0
    mov 12,d1
    bra select_base
select_normal:
    mov 3,d0
    mov 2,d1
select_base:
    mov d0,(12,sp)
    mov d1,(16,sp)
    mov 111,d0
    call native_public_set,[d2,d3,a2],16
    cmp 111,d0
    bne select_release_bad
    mov 111,d0
    call native_public_get,[d2,d3,a2,a3],20
    mov (16,sp),d1
    cmp d0,d1
    bne select_release_bad
    mov (12,sp),d0
    cmp 104,d0
    bne select_publish
    mov 362,d0
    mov 1,d1
    call native_public_set,[d2,d3,a2],16
    cmp 362,d0
    bne select_release_bad
    mov 362,d0
    call native_public_get,[d2,d3,a2,a3],20
    cmp 1,d0
    bne select_release_bad
select_publish:
    mov psw,d0
    mov d0,(4,sp)
    and 0xf7ff,psw
    mov (8,sp),d0
    mov (14648,a3),d1
    cmp d0,d1
    bne select_stale
    mov d0,(8,a2)
    mov (12,sp),d0
    mov d0,(12,a2)
    mov a3,(4,a2)
    mov (4,sp),d1
    mov d1,psw
select_ok:
    mov 0,d0
    ret [d2,d3,a2,a3],64
select_full:
    mov (4,sp),d1
    mov d1,psw
    bra select_bad
select_stale:
    mov (4,sp),d1
    mov d1,psw
select_release_bad:
    mov a3,d0
    call native_release,[],4
select_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],64

/* d0 native image handle; a1 original settings input. Capture once per image.
 * Original producer is void-like; a failed selected recipe is latched in the
 * owned row's mode word and must be rejected at job preparation.
 */
capture_selected:
    mov d0,(4,sp)
    mov a1,(8,sp)
    call image_registry_entry,[],4
    cmp 0,d0
    bne capture_done
    mov a0,a3
    mov (12,a3),d0
    cmp 0,d0
    bne capture_done
    mov (4,a3),d0
    cmp 0,d0
    bne capture_done
    mov capture_registry,a2
    mov psw,d0
    mov d0,(12,sp)
    and 0xf7ff,psw
    mov (4,a2),d0
    cmp 0,d0
    beq capture_no_selection
    mov d0,(16,sp)
    mov (8,a2),d1
    mov d1,(20,sp)
    mov (12,a2),d1
    mov d1,(24,sp)
    mov d0,a0
    movhu (14668,a0),d1
    cmp 65535,d1
    beq capture_pin_failed
    call native_acquire,[],4
    mov a0,(28,sp)
    mov (12,sp),d1
    mov d1,psw
    mov (4,sp),d0
    call native_metadata_get,[],20
    mov a0,(32,sp)
    mov (8,a3),d0
    mov d0,(36,sp)
    mov (a3),d0
    mov a0,d1
    cmp d0,d1
    bne capture_bad
    mov (20,sp),d0
    mov (28,sp),d1
    cmp d0,d1
    bne capture_bad
    mov (12,sp),d0
    btst 0x800,d0
    beq capture_bad
    mov (8,sp),a0
    movbu (1806,a0),d0
    cmp 0,d0
    bne capture_bad
    mov 0x9481,d0
    mov 0,a0
    mov 0,d1
    call native_record_get,[d2,d3],12
    mov (24,sp),d1
    cmp d0,d1
    bne capture_bad
    cmp 104,d1
    bne capture_bind
    mov 0x44c1,d0
    mov 0,a0
    mov 0,d1
    call native_record_get,[d2,d3],12
    cmp 1,d0
    bne capture_bad
capture_bind:
    mov (4,sp),d0
    mov (16,sp),a1
    call image_recipe_bind,[d2,d3,a2,a3],64
    cmp 0,d0
    bne capture_record_error
    cmp 0,a0
    beq capture_bad
    mov (12,a3),d0
    mov (24,sp),d1
    cmp d0,d1
    bne capture_bad
    mov 0,d0
    bra capture_release
capture_bad:
    mov 0x9ec2,d0
capture_record_error:
    mov d0,(40,sp)
    mov (8,a3),d0
    mov (36,sp),d1
    cmp d0,d1
    bne capture_release_saved
    mov (32,sp),d0
    mov d0,(a3)
    mov (40,sp),d0
    mov d0,(12,a3)
capture_release_saved:
    mov (40,sp),d0
capture_release:
    mov d0,(40,sp)
    mov (16,sp),d0
    call native_release,[],4
    mov (40,sp),d0
capture_done:
    ret [d2,d3,a2,a3],80
capture_pin_failed:
    mov (12,sp),d1
    mov d1,psw
    mov 0x9ec2,d0
    mov d0,(12,a3)
    bra capture_done
capture_no_selection:
    mov (12,sp),d1
    mov d1,psw
    mov 0,d0
    bra capture_done

/* All ordinary public changes of base/variant explicitly leave private mode. */
selection_setter_hook:
    add -12,sp
    mov d0,(4,sp)
    mov d1,(8,sp)
    exthu d0
    cmp 111,d0
    beq setter_clear
    cmp 362,d0
    bne setter_resume
setter_clear:
    call preset_clear,[d2,d3,a2,a3],32
setter_resume:
    mov (4,sp),d0
    mov (8,sp),d1
    add 12,sp
    mov d1,d3
    mov d3,d2
    exthu d0
    mov d0,a2
    jmp native_setter_resume

/* Original producer entry ABI: d0 input, a0 settings, a1 handle structure. */
selection_producer_hook:
    add -16,sp
    mov d0,(4,sp)
    mov a0,(8,sp)
    mov a1,(12,sp)
    mov (a1),d0
    mov a0,a1
    call capture_selected,[d2,d3,a2,a3],80
    mov (4,sp),d0
    mov (8,sp),a0
    mov (12,sp),a1
    add 16,sp
    mov d0,(20,sp)
    mov a0,(24,sp)
    mov (a1),d0
    jmp native_producer_resume
preset_selection_end:
