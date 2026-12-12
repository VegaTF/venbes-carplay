# Late re-apply of the saved settings for applets.axf (Melis, RV64, fixed load address).
#
# applets_main installs the saved brightness once, early; mixture.mod later sets the brightness from mixture.bin and wins.
# `hook` replaces the call to FUN_e921902e inside FUN_e921af2e: it starts one small thread, then runs the original call.
# The thread waits and re-applies the saved backlight (desktop slot 0xd48 = dsk_display_apply_backlight) 6 times, then ends.
        .option norvc
# Absolute addresses (FN_*, SLOT_BACKLIGHT) come from the linker: see scripts/build_applets_hook.py.
        .equ    PASSES,           6
        .equ    DELAY_TICKS,      300
        .equ    STACK_BYTES,      0x1000
        .equ    PRIORITY,         6

        .text
        .globl  hook
hook:
        addi    sp, sp, -16
        sd      ra, 8(sp)

.Lh:    auipc   a0, %pcrel_hi(late_apply)
        addi    a0, a0, %pcrel_lo(.Lh)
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
        li      s0, PASSES
1:      li      a0, DELAY_TICKS
        jal     ra, FN_DELAY
.Lslot: auipc   t0, %pcrel_hi(SLOT_BACKLIGHT)
        ld      t0, %pcrel_lo(.Lslot)(t0)
        jalr    ra, 0(t0)
        addi    s0, s0, -1
        bnez    s0, 1b
        li      a0, 0xff
        jal     ra, FN_THREAD_DELETE
        ld      ra, 24(sp)
        ld      s0, 16(sp)
        addi    sp, sp, 32
        ret
