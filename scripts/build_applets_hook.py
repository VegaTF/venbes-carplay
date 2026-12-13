"""Add the late-apply hook to applets.axf (firmware F133_PND_V002.03.13.003.03.001 only).

Usage: python -I scripts/build_applets_hook.py in/applets.axf out/applets.axf

1. Assembles scripts/hooks/applets_late_apply.S with the installed LLVM (clang, ld.lld, llvm-objcopy) at the first free
   address after the module's memory image.
2. Adds the code as a new PROGBITS section (.text2) right after .bss (dump_tool stores modules section by section and
   ignores program headers), moving the section header table and .shstrtab to the end of the file.
3. Replaces `jal ra, FUN_e921902e` at e921b0f2 (inside FUN_e921af2e) with `jal ra, hook`.
Refuses to run unless the original bytes match.
"""
import os
import struct
import subprocess
import sys
import tempfile

LLVM = r'C:\Program Files\LLVM\bin'
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hooks', 'applets_late_apply.S')
BASE = 0xE9200000
CALL_SITE = 0xE921B0F2
ORIGINAL_JAL = bytes.fromhex('efd0dff3')   # jal ra, e921902e
SYMBOLS = {
    'FN_THREAD_CREATE': 0xE92216B4, 'FN_DELAY': 0xE9221724, 'FN_THREAD_DELETE': 0xE92216D0,
    'FN_ORIGINAL': 0xE921902E,
    # desktop.mod export table slots (same calls as the Display page, FUN_e9219e54 without its factory restore)
    'SLOT_GET_APP_PARA': 0xE1F00018, 'SLOT_SET_BRIGHT': 0xE1F000B0, 'SLOT_SET_CONTRAST': 0xE1F000C0,
    'SLOT_SET_HUE': 0xE1F000D0, 'SLOT_SET_SATURATION': 0xE1F000E0, 'SLOT_SET_ENHANCE': 0xE1F00120,
    'SLOT_APPLY_BACKLIGHT': 0xE1F00D48, 'SLOT_FLUSH': 0xE1F00010,
    # esTIME syscall wrappers: get/set date (u16 year, u8 month, u8 day) and time (u8 hour, minute, second)
    'FN_GET_DATE': 0xE9221938, 'FN_GET_TIME': 0xE9221950, 'FN_SET_DATE': 0xE9221968, 'FN_SET_TIME': 0xE9221980,
}


def build_cave(address):
    tmp = tempfile.mkdtemp()
    obj, elf, raw = (os.path.join(tmp, n) for n in ('h.o', 'h.elf', 'h.bin'))
    run = lambda *a: subprocess.run([os.path.join(LLVM, a[0])] + list(a[1:]), check=True)
    run('clang.exe', '--target=riscv64-unknown-elf', '-march=rv64imac', '-c', SRC, '-o', obj)
    defs = [f'--defsym={k}={v:#x}' for k, v in SYMBOLS.items()]
    run('ld.lld.exe', '-m', 'elf64lriscv', '--no-relax', f'-Ttext={address:#x}', '-e', 'hook', *defs, obj, '-o', elf)
    run('llvm-objcopy.exe', '-O', 'binary', '--only-section=.text', elf, raw)
    return open(raw, 'rb').read()


def jal(pc, target):
    off = target - pc
    assert off % 2 == 0 and -(1 << 20) <= off < (1 << 20)
    o = off & 0x1FFFFF
    word = (((o >> 20) & 1) << 31) | (((o >> 1) & 0x3FF) << 21) | (((o >> 11) & 1) << 20) | (((o >> 12) & 0xFF) << 12)
    return struct.pack('<I', word | (1 << 7) | 0x6F)


def main(src, dst):
    d = bytearray(open(src, 'rb').read())
    shoff, shent, shnum, shstrndx = (struct.unpack_from('<I', d, 0x20)[0], struct.unpack_from('<H', d, 0x2E)[0],
                                     struct.unpack_from('<H', d, 0x30)[0], struct.unpack_from('<H', d, 0x32)[0])
    assert shent == 40
    heads = [list(struct.unpack_from('<IIIIIIIIII', d, shoff + i * shent)) for i in range(shnum)]
    strsec = heads[shstrndx]
    strtab = bytes(d[strsec[4]:strsec[4] + strsec[5]])
    name = lambda h: strtab[h[0]:strtab.index(b'\0', h[0])].decode()
    names = [name(h) for h in heads]
    text, bss = heads[names.index('.text')], heads[names.index('.bss')]
    assert text[3] == BASE
    cave_at = (bss[3] + bss[5] + 15) & ~15          # first free address after the module's memory image
    cave = build_cave(cave_at)
    site = text[4] + (CALL_SITE - BASE)
    assert d[site:site + 4] == ORIGINAL_JAL, f'unexpected bytes at call site: {d[site:site + 4].hex()}'
    d[site:site + 4] = jal(CALL_SITE, cave_at)
    # the packer stores the module section by section: the code becomes a new PROGBITS section after .bss
    def align(buf, n=16):
        buf.extend(bytes(-len(buf) % n))
    align(d)
    new_str_off = len(strtab)
    new_strtab = strtab + b'.text2\0'
    strtab_at = len(d)
    d.extend(new_strtab)
    align(d)
    cave_file_at = len(d)
    d.extend(cave)
    align(d)
    heads[shstrndx][4], heads[shstrndx][5] = strtab_at, len(new_strtab)
    heads.insert(names.index('.bss') + 1, [new_str_off, 1, 0x6, cave_at, cave_file_at, len(cave), 0, 0, 4, 0])
    new_shoff = len(d)
    for h in heads:
        d.extend(struct.pack('<IIIIIIIIII', *h))
    struct.pack_into('<I', d, 0x20, new_shoff)
    struct.pack_into('<HH', d, 0x30, len(heads), shstrndx + 1)
    open(dst, 'wb').write(d)
    print(f'cave at {cave_at:#x}, {len(cave)} bytes as section .text2; call site {CALL_SITE:#x}: jal -> {cave_at:#x}; wrote {dst}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
