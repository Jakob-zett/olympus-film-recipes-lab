/* SPDX-License-Identifier: MIT
 * Indirect section-constructor ABI: initialize both fixed descriptor tags.
 */
.text
.globl preset_registry_constructor,oem_generation_constructor_end
preset_registry_constructor:
    add -4,sp
    call marker_generations_init,[a2],8
    ret [],4
.balign 4
oem_generation_constructor_end:
