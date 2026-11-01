/* SPDX-License-Identifier: MIT
 * One explicit CPU0 task call, F0/32. No static-constructor or UI hook.
 * Existing runtime start owns rollback of owner/baseline failures. If the
 * embedded-bank install fails after our successful start, stop our runtime
 * before returning the original error. Never stop an already-running system
 * when start itself rejects the call. Other runtime mutation must be serialized
 * by the eventual caller; this is not an inter-task or inter-CPU mutex.
 */
.text
.globl preset_embedded_start,embedded_start_bank_return,embedded_start_stop_return
preset_embedded_start:
    mov embedded_selector_seed,a0
    mov 1116,d0
    call preset_runtime_start,[d2,d3,a2,a3],64
    cmp 0,d0
    bne embedded_start_return
    mov embedded_recipe_bank,a0
    mov 1984,d0
    call preset_runtime_install_bank,[d2,d3,a2,a3],64
embedded_start_bank_return:
    cmp 0,d0
    beq embedded_start_return
    mov d0,(4,sp)
    call preset_runtime_stop,[d2,d3,a2,a3],64
embedded_start_stop_return:
    cmp 0,d0
    bne embedded_start_cleanup_failed
    mov (4,sp),d0
    bra embedded_start_return
embedded_start_cleanup_failed:
    mov 0x9ec5,d0
embedded_start_return:
    ret [d2,d3,a2,a3],32
