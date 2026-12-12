"""Scan a RISC-V ELF32 module for auipc+addi pairs that point at given strings, without relying on a disassembler.

Usage: python -I scripts/find_pcrel_refs.py module.mod BASE_HEX needle [needle ...]
Addresses are printed as Ghidra shows them (BASE + p_vaddr + offset in segment).
"""
import struct
import sys

path, base = sys.argv[1], int(sys.argv[2], 16)
needles = [n.encode() for n in sys.argv[3:]]
d = open(path, 'rb').read()
phoff, phentsize, phnum = struct.unpack_from('<I', d, 0x1c)[0], struct.unpack_from('<H', d, 0x2a)[0], struct.unpack_from('<H', d, 0x2c)[0]
segs = []
for i in range(phnum):
    p_type, p_off, p_vaddr, _, p_filesz, p_memsz, p_flags, _ = struct.unpack_from('<IIIIIIII', d, phoff + i * phentsize)
    if p_type == 1:
        segs.append((p_off, p_vaddr, p_filesz))

def addr(off):
    for o, v, sz in segs:
        if o <= off < o + sz:
            return base + v + (off - o)
    return None

targets = {}
for n in needles:
    start = 0
    while True:
        i = d.find(n, start)
        if i < 0:
            break
        a = addr(i)
        if a is not None:
            end = d.find(b'\0', i)
            targets[a] = d[i:end].decode('latin1')
        start = i + 1

def sext(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v

hits = {}
for o, v, sz in segs:
    for p in range(o, o + sz - 16, 2):
        w = struct.unpack_from('<I', d, p)[0]
        if w & 0x7f != 0x17 or (w & 3) != 3:
            continue
        rd = (w >> 7) & 31
        hi = w & 0xfffff000
        pc = base + v + (p - o)
        for q in range(p + 4, p + 16, 2):
            x = struct.unpack_from('<I', d, q)[0]
            if (x & 0x7f) == 0x13 and ((x >> 12) & 7) == 0 and ((x >> 15) & 31) == rd:
                t = (pc + sext(hi, 32) + sext(x >> 20, 12)) & 0xffffffff
                if t in targets:
                    hits.setdefault(t, []).append(pc)
for t in sorted(targets):
    print('%08x  %-45s  refs: %s' % (t, targets[t][:45], ', '.join('%08x' % h for h in hits.get(t, [])) or '-'))
