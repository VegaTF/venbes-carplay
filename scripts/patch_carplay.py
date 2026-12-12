"""Apply the CarPlay watchdog patch (longer timeouts, more retries) to an extracted carplay.mod.

Usage: python -I scripts/patch_carplay.py in/carplay.mod out/carplay.mod

Refuses to run if any original byte differs from what the analysis recorded (contexto/arquitectura.md), so it only ever
patches the exact firmware version it was written for (F133B-MP5 V002.03.13.003.03.001).
"""
import struct
import sys

# (address, original bytes, patched bytes, meaning). Addresses are absolute, the ELF has one PT_LOAD at 0xe7a00000.
PATCHES = [
    (0xE7A21792, '0d6b', '1d6b', 'c.lui s6,3 -> c.lui s6,7'),
    (0xE7A217AC, '130b0bee', '130b0b53', 'addi s6,s6,-288 -> +1328: wifi timeout 12000 -> 30000'),
    (0xE7A21788, '156a', '296a', 'c.lui s4,5 -> c.lui s4,10'),
    (0xE7A21798, '130a0ae2', '130a0ac4', 'addi s4,s4,-480 -> -960: conn/feedback timeout 20000 -> 40000'),
    (0xE7A21E48, '0547', '1147', 'c.li a4,1 -> 4: retries 2 -> 5'),
    (0xE7A21952, '8547', '9147', 'c.li a5,1 -> 4: fail threshold, must match the line above'),
]


def main(src, dst):
    data = bytearray(open(src, 'rb').read())
    phoff = struct.unpack_from('<I', data, 0x1C)[0]
    assert struct.unpack_from('<H', data, 0x2C)[0] == 1, 'expected a single program header'
    _, p_off, p_vaddr, _, p_filesz, _, _, _ = struct.unpack_from('<IIIIIIII', data, phoff)
    assert p_vaddr == 0xE7A00000, 'unexpected load address, wrong module?'
    for addr, old, new, why in PATCHES:
        off = p_off + (addr - p_vaddr)
        assert off + len(old) // 2 <= p_off + p_filesz, f'{addr:08x} outside the segment'
        assert data[off:off + len(old) // 2].hex() == old, f'{addr:08x}: found {data[off:off + len(old) // 2].hex()}, expected {old}'
        data[off:off + len(new) // 2] = bytes.fromhex(new)
        print(f'{addr:08x} file+{off:#x}: {old} -> {new}  ({why})')
    open(dst, 'wb').write(data)
    print('wrote', dst)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
