/* SPDX-License-Identifier: MIT
 * OEM metadata -> fixed native grain definition bridge.
 */
.text
.globl oem_key_hook,oem_prepare_hook,oem_mode_recipe_end

oem_metadata_marker:
    mov 0xe120ff00,d0
    movbu (18475,a0),d1
    cmp 2,d1
    beq metadata_a
    cmp 4,d1
    beq metadata_b
    ret [],4
metadata_a:
    mov marker_a,d0
    ret [],4
metadata_b:
    mov marker_b,d0
    ret [],4

/* a0 = exact metadata pointer; require exactly one valid live row. The
 * native halfword at row+16 is a resource handle, NOT a mode/group field. */
oem_owner_marker:
    mov a0,a3
    mov native_slots+20,a2
    mov 1,d2
    mov 0,d3
owner_loop:
    movhu (a2),d0
    btst 4,d0
    beq owner_next
    mov (12,a2),d0
    cmp a3,d0
    bne owner_next
    cmp 0,d3
    bne owner_bad
    mov 1,d3
owner_next:
    add 20,a2
    add 1,d2
    cmp 29,d2
    bne owner_loop
    cmp 1,d3
    bne owner_bad
    mov a3,a0
    call oem_metadata_marker,[],4
    ret [d2,d3,a2,a3],20
owner_bad:
    mov 0xe120ff00,d0
    ret [d2,d3,a2,a3],20

/* d0 marker; validate fixed E2GR definition at +140..+151. */
oem_definition_marker:
    cmp marker_a,d0
    beq definition_a
    cmp marker_b,d0
    bne definition_bad
definition_a:
    cmp marker_a,d0
    beq definition_a_slot
    mov recipe_b,a0
    bra definition_check
definition_a_slot:
    mov recipe_a,a0
definition_check:
    mov (140,a0),d1
    cmp 0x52473245,d1
    bne definition_bad
    mov (144,a0),d1
    cmp 0x000c0002,d1
    bne definition_bad
    movhu (148,a0),d1
    cmp 0,d1
    beq definition_bad
    cmp 1024,d1
    bhi definition_bad
    movhu (150,a0),d1
    cmp 0,d1
    bne definition_bad
    ret [],4
definition_bad:
    mov 0xe120ff00,d0
    ret [],4

/* d0/d1/a0/a1 return exactly as stock except for the ordinary key output. */
oem_key_hook:
    add -12,sp
    mov a0,(4,sp)
    mov a1,(8,sp)
    call oem_key_stock,[d2,d3,a2,a3],28
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d2
    add -4,sp
    mov d2,(4,sp)
    mov (56,sp),a0
    mov (188,a0),a0
    call oem_owner_marker,[d2,d3,a2,a3],20
    call oem_definition_marker,[],4
    cmp 0xe120ff00,d0
    beq key_restore
    mov (60,sp),a1
    mov a1,d1
    and 3,d1
    bne key_restore
    mov (a1),d1
    cmp marker_a,d0
    bne key_b
    cmp 0x00020000,d1
    beq key_set
    bra key_restore
key_b:
    cmp 0x00040000,d1
    bne key_restore
key_set:
    mov 0x00680101,d1
    mov d1,(a1)
key_restore:
    mov (4,sp),d2
    add 4,sp
    mov d2,psw
    movm (sp),[d2,d3,a2,a3,other]
    add 12,sp
    ret [d2,d3,a2,a3],28

oem_key_stock:
    mov a0,(4,sp)
    mov (188,a0),d0
    jmp native_key_resume

/* a0 = job; parent converter context is at SP+128. */
oem_prepare_hook:
    cmp 0,d0
    beq prepare_bad
    mov d0,(4,sp)
    mov (128,sp),a1
    mov 0xe120ff00,d1
    cmp 0,a1
    beq prepare_bad
    mov (192,a1),d2
    mov (4,sp),d3
    cmp d3,d2
    bne prepare_bad
    mov (188,a1),a0
    cmp 0,a0
    beq prepare_store
    call oem_owner_marker,[d2,d3,a2,a3],20
    mov d0,d1
    mov (4,sp),a0
    mov (12176,a0),d2
    cmp 0x01010068,d2
    bne prepare_neutral
    mov d1,d0
    call oem_definition_marker,[],4
    mov d0,d1
    bra prepare_store
prepare_neutral:
    mov 0xe120ff00,d1
prepare_store:
    mov (4,sp),a0
    mov d1,(14888,a0)
    mov (4,sp),d0
    call native_prepare,[d2,d3,a2,a3],100
    ret [d2,d3,a2,a3],100
prepare_bad:
    mov 0x9ec2,d0
    ret [d2,d3,a2,a3],100

.balign 4
oem_mode_recipe_end:
