"""Patch desktop.mod: (A) a failed or overlapping audio-source switch never leaves the amplifier muted, (B) the settings
checksum no longer covers its own field, so settings.bin survives a reboot.

Usage: python -I scripts/patch_desktop.py in/desktop.mod out/desktop.mod

FUN_e1f038b6 (source switch) mutes, switches, then unmutes only if sound was on at entry. Two leaks:
  1) null root-window handle at e1f03912 returns -1 without unmuting;
  2) an overlapping switch reads "sound off" at entry (the other switch already muted) and never unmutes.
Patch 1 redirects the null-handle branch to the restore tail; patch 2 makes the restore unconditional (ba86(1) itself
re-checks the blocking conditions, so it only unmutes when nothing else forbids sound).
(C) FUN_e1f08fba (set_lcd_backlight) silently does nothing unless the display driver reports "on" (ioctl 2 == 1). The boot-time
apply of the saved brightness (FUN_e1f0a13a via applets_main) probably runs earlier than that, so the boot keeps the
mixture.bin value (maximum). The bne at e1f0902a becomes a nop. Experimental: unverified until tested on the unit.
(B) FUN_e1f0a8d8 is CRC32 over 0x5244 bytes of the 0x5248-byte registry, but the stored checksum sits at 0x5240, inside that
range. The writer stores CRC(buffer with the old field inside), the loader recomputes with the new field inside: they can
never match, so every boot logs "check_sum not match" and rebuilds factory defaults. Shortening the range to 0x5240
(addi a2,a2,0x244 -> 0x240 at e1f0a91e) makes writer and loader agree; the first boot after the patch rebuilds defaults once.
Refuses to run unless the original bytes match, so it only patches firmware F133B-MP5 V002.03.13.003.03.001.
"""
import struct
import sys

BASE = 0xE1F00000


def c_beqz(rs1p, offset):
    # offset is signed, even, in -256..254; rs1p is the compressed register index (x8+rs1p)
    assert offset % 2 == 0 and -256 <= offset <= 254
    o = offset & 0x1FF
    h = (0b110 << 13) | (((o >> 8) & 1) << 12) | (((o >> 3) & 3) << 10) | (rs1p << 7)
    h |= (((o >> 6) & 3) << 5) | (((o >> 1) & 3) << 3) | (((o >> 5) & 1) << 2) | 0b01
    return struct.pack('<H', h)


PATCHES = [
    (0xE1F03912, c_beqz(2, 0xE1F038CA - 0xE1F03912), c_beqz(2, 0xE1F03926 - 0xE1F03912),
     'c.beqz a0,e1f038ca -> c.beqz a0,e1f03926: null handle now falls into the restore tail'),
    (0xE1F03926, c_beqz(1, 0xE1F038CC - 0xE1F03926), b'\x01\x00',
     'c.beqz s1,e1f038cc -> c.nop: restore always runs'),
    (0xE1F0A91E, bytes.fromhex('13064624'), bytes.fromhex('13060624'),
     'addi a2,a2,0x244 -> 0x240: settings CRC stops covering its own field'),
    (0xE1F0902A, bytes.fromhex('e310f7fe'), bytes.fromhex('13000000'),
     'bne a4,a5 -> nop: set_lcd_backlight applies the value even if the display driver does not report "on" yet'),
]


def main(src, dst):
    data = bytearray(open(src, 'rb').read())
    phoff = struct.unpack_from('<I', data, 0x1C)[0]
    assert struct.unpack_from('<H', data, 0x2C)[0] == 1
    _, p_off, p_vaddr, _, p_filesz, _, _, _ = struct.unpack_from('<IIIIIIII', data, phoff)
    assert p_vaddr == BASE, 'unexpected load address, wrong module?'
    for addr, old, new, why in PATCHES:
        off = p_off + (addr - p_vaddr)
        assert data[off:off + len(old)] == old, f'{addr:08x}: found {data[off:off + len(old)].hex()}, expected {old.hex()}'
        data[off:off + len(new)] = new
        print(f'{addr:08x} file+{off:#x}: {old.hex()} -> {new.hex()}  ({why})')
    open(dst, 'wb').write(data)
    print('wrote', dst)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
