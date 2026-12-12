"""Carve the single PT_LOAD segment of a Melis ELF32 module into a flat binary (zero-filled up to memsz).

Melis modules are RV64 code inside an ELF32 container, so Ghidra's ELF loader picks the wrong processor.
Usage: python -I scripts/carve_elf_segment.py module.mod out.bin   (prints the load address to use as base)
"""
import struct
import sys

d = open(sys.argv[1], 'rb').read()
phoff = struct.unpack_from('<I', d, 0x1c)[0]
phnum = struct.unpack_from('<H', d, 0x2c)[0]
assert phnum == 1, 'expected a single program header'
_, off, vaddr, _, filesz, memsz, _, _ = struct.unpack_from('<IIIIIIII', d, phoff)
open(sys.argv[2], 'wb').write(d[off:off + filesz] + b'\0' * (memsz - filesz))
print('base=0x%08x size=0x%x' % (vaddr, memsz))
