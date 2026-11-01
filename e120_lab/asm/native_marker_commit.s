/* SPDX-License-Identifier: MIT
 * Emulator-only E120 commit-tail adapter. Source-cell ownership and physical
 * placement are NOT qualified. No bank write or persistent commit is added.
 */
.text
.global marker_commit, marker_commit_end
marker_commit:
    movm [d2,d3,a2,a3,other],(sp)
    mov psw,d2
    add -4,sp
    mov d2,(4,sp)
    mov 931,d0
    mov 1,d1
    call native_active_get,[d2],8
    /* Accept precisely the four versioned/checksummed recipe references.
     * Zero/ordinary OEM values and malformed tags become captured neutral.
     */
    cmp 0xe120ff00,d0
    beq publish
    cmp 0xe120fe01,d0
    beq publish
    cmp 0xe120fd02,d0
    beq publish
    cmp 0xe120fc03,d0
    beq publish
    mov 0xe120ff00,d0
publish:
    mov d0,(committed_marker)
    mov (4,sp),d2
    add 4,sp
    mov d2,psw
    movm (sp),[d2,d3,a2,a3,other]
    /* Exact displaced original tail, including changed-ID count and ABI. */
    mov a2,d0
    exthu d0
    ret [d2,d3,a2,a3],36
marker_commit_end:
