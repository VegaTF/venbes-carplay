# Late re-apply of the saved display settings for applets.axf (Melis, RV64, fixed load address).
#
# At boot applets only re-applies the backlight and the volume. The Display page values (brightness, contrast, hue,
# saturation at app 0 +0x34..+0x40, and the +0xb1 byte) are saved in setting.bin but only applied when a slider moves.
# The firmware's own "apply everything" routine (FUN_e9219e54) restores factory values first, so it cannot be used.
# `hook` replaces the call to FUN_e921902e inside FUN_e921af2e: it starts one small thread, then runs the original call.
        .option norvc
# Absolute addresses (FN_*, SLOT_*) come from the linker: see scripts/build_applets_hook.py.
        .equ    PASSES,           3
        .equ    DELAY_TICKS,      300
        .equ    STACK_BYTES,      0x1000
        .equ    PRIORITY,         6

# call the desktop.mod export stored in table slot \slot, arguments already in a0
        .macro  call_slot slot
        la      t0, \slot
        ld      t0, 0(t0)
        jalr    ra, 0(t0)
        .endm

        .text
        .globl  hook
hook:
        addi    sp, sp, -16
        sd      ra, 8(sp)
        la      a0, late_apply
        li      a1, 0
        li      a2, STACK_BYTES
        li      a3, PRIORITY
        jal     ra, FN_THREAD_CREATE
        jal     ra, FN_ORIGINAL
        ld      ra, 8(sp)
        addi    sp, sp, 16
        ret

late_apply:
        addi    sp, sp, -32
        sd      ra, 24(sp)
        sd      s0, 16(sp)
        sd      s1, 8(sp)
        li      s0, PASSES
1:      li      a0, DELAY_TICKS
        jal     ra, FN_DELAY
        li      a0, 0
        call_slot SLOT_GET_APP_PARA
        beqz    a0, 2f
        mv      s1, a0
        lw      a0, 0x38(s1)
        call_slot SLOT_SET_CONTRAST
        lw      a0, 0x34(s1)
        call_slot SLOT_SET_BRIGHT
        lw      a0, 0x3c(s1)
        call_slot SLOT_SET_HUE
        lw      a0, 0x40(s1)
        call_slot SLOT_SET_SATURATION
        lbu     a0, 0xb1(s1)
        call_slot SLOT_SET_ENHANCE
        call_slot SLOT_APPLY_BACKLIGHT
2:      addi    s0, s0, -1
        bnez    s0, 1b
        li      a0, 0xff
        jal     ra, FN_THREAD_DELETE
        ld      ra, 24(sp)
        ld      s0, 16(sp)
        ld      s1, 8(sp)
        addi    sp, sp, 32
        ret
