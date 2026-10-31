/* SPDX-License-Identifier: MIT
 * ABI adapter for the original indirect section-constructor loop.
 * No file access, allocation, source-owner creation or profile selection here.
 */
.text
.globl preset_registry_constructor
preset_registry_constructor:
    add -4,sp
    call image_recipe_init,[],4
    ret [],4
