# Boot hook for applets.axf (Melis, RV64, fixed load address).
#
# 1. Display settings: at boot applets only re-applies the backlight and the volume. The Display page values (brightness,
#    contrast, hue, saturation at app 0 +0x34..+0x40, and the +0xb1 byte) are saved in setting.bin but only applied when
#    a slider moves. The firmware's own "apply everything" routine (FUN_e9219e54) restores factory values first.
# 2. Clock: the unit has no RTC battery and boots at 01/01/2024 until the iPhone sends the time. The last known date and
#    time are kept in app 0 +0x60 (u16 year, u8 month, u8 day) and +0x64 (u8 hour, minute, second), the fields the
#    factory restore reads, and restored at boot when the clock is behind them.
# `hook` replaces the call to FUN_e921902e inside FUN_e921af2e: it restores the clock, starts one thread, then runs the
# original call.
        .option norvc
# Absolute addresses (FN_*, SLOT_*) come from the linker: see scripts/build_applets_hook.py.
        .equ    PASSES,           3
        .equ    DELAY_TICKS,      300          # 10 ms ticks
        .equ    SAVE_TICKS,       30000        # 5 minutes: bounds flash wear to one settings write per 5 minutes
        .equ    MIN_YEAR,         2025         # anything older is the no-battery default, never worth keeping
        .equ    STACK_BYTES,      0x1000
        .equ    PRIORITY,         6
        .equ    DATE,             0x60
        .equ    TIME,             0x64

# call the desktop.mod export stored in table slot \slot, arguments already in a0
        .macro  call_slot slot
        la      t0, \slot
        ld      t0, 0(t0)
        jalr    ra, 0(t0)
        .endm

# \out = year << 16 | month << 8 | day of the date struct at \base
        .macro  date_key out, base, tmp
        lhu     \out, 0(\base)
        slli    \out, \out, 16
        lbu     \tmp, 2(\base)
        slli    \tmp, \tmp, 8
        or      \out, \out, \tmp
        lbu     \tmp, 3(\base)
        or      \out, \out, \tmp
        .endm

        .text
        .globl  hook
hook:
        addi    sp, sp, -16
        sd      ra, 8(sp)
        jal     ra, restore_clock
        la      a0, late_apply
        li      a1, 0
        li      a2, STACK_BYTES
        li      a3, PRIORITY
        jal     ra, FN_THREAD_CREATE
        jal     ra, FN_ORIGINAL
        ld      ra, 8(sp)
        addi    sp, sp, 16
        ret

# a0 = settings of app 0, or 0
app_para:
        addi    sp, sp, -16
        sd      ra, 8(sp)
        li      a0, 0
        call_slot SLOT_GET_APP_PARA
        ld      ra, 8(sp)
        addi    sp, sp, 16
        ret

restore_clock:
        addi    sp, sp, -32
        sd      ra, 24(sp)
        sd      s0, 16(sp)
        sd      s1, 8(sp)
        jal     ra, app_para
        beqz    a0, 9f
        mv      s1, a0
        lhu     t1, DATE(s1)
        li      t2, MIN_YEAR
        bltu    t1, t2, 9f
        addi    t3, s1, DATE
        date_key s0, t3, t1                  # s0 = saved date key (output must differ from the base register)
        mv      a0, sp                       # 8 bytes at 0(sp) for the current date
        sd      zero, 0(sp)
        jal     ra, FN_GET_DATE
        date_key t1, sp, t2
        bgeu    t1, s0, 9f                   # clock already at or past the saved date
        addi    a0, s1, DATE
        jal     ra, FN_SET_DATE
        addi    a0, s1, TIME
        jal     ra, FN_SET_TIME
9:      ld      ra, 24(sp)
        ld      s0, 16(sp)
        ld      s1, 8(sp)
        addi    sp, sp, 32
        ret

save_clock:
        addi    sp, sp, -32
        sd      ra, 24(sp)
        sd      s1, 16(sp)
        jal     ra, app_para
        beqz    a0, 9f
        mv      s1, a0
        sd      zero, 0(sp)
        mv      a0, sp
        jal     ra, FN_GET_DATE
        lhu     t1, 0(sp)
        li      t2, MIN_YEAR
        bltu    t1, t2, 9f                   # never overwrite a real date with the no-battery default
        lw      t1, 0(sp)
        sw      t1, DATE(s1)
        sd      zero, 0(sp)
        mv      a0, sp
        jal     ra, FN_GET_TIME
        lbu     t1, 0(sp)
        sb      t1, TIME(s1)
        lbu     t1, 1(sp)
        sb      t1, TIME+1(s1)
        lbu     t1, 2(sp)
        sb      t1, TIME+2(s1)
        call_slot SLOT_FLUSH
9:      ld      ra, 24(sp)
        ld      s1, 16(sp)
        addi    sp, sp, 32
        ret

late_apply:
        addi    sp, sp, -32
        sd      ra, 24(sp)
        sd      s0, 16(sp)
        sd      s1, 8(sp)
        li      s0, PASSES
1:      li      a0, DELAY_TICKS
        jal     ra, FN_DELAY
        jal     ra, app_para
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
3:      li      a0, SAVE_TICKS               # runs for the whole session
        jal     ra, FN_DELAY
        jal     ra, save_clock
        j       3b
