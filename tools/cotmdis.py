#!/usr/bin/env python3
"""cotmdis.py ADDR [N] ... - Thumb disassembly from the player's ROM (~/cotm-work/rom.gba) with literals resolved.
cotmdis.py -f ADDR   the whole function round ADDR (from its push to its last return)
cotmdis.py -x VALUE  every aligned word in the ROM equal to VALUE (literal pools and tables)
cotmdis.py -c ADDR   every bl to ADDR"""
import sys, os, struct, capstone
W = os.environ.get('COTM_WORK', os.path.expanduser('~/cotm-work'))
rom = open(W + '/rom.gba', 'rb').read()
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
def u16(a): return struct.unpack_from('<H', rom, a & 0x1FFFFFF)[0]
def u32(a): return struct.unpack_from('<I', rom, a & 0x1FFFFFF)[0]
def bl_target(a):
    h, l = u16(a), u16(a + 2)
    if h & 0xF800 != 0xF000 or l & 0xF800 != 0xF800: return None
    o = (h & 0x7FF) << 12 | (l & 0x7FF) << 1
    if o & 0x400000: o -= 0x800000
    return (a + 4 + o) & 0xFFFFFFFF
def start(a):
    a &= ~1
    while a > 0x08000000 and u16(a) & 0xFF00 != 0xB500: a -= 2
    return a
def dis(a, n=None):
    a &= ~1; end = a + n * 2 if n else None; out = []; far = 0; b = a
    while True:
        if end and b >= end: break
        i = next(md.disasm(rom[b & 0x1FFFFFF:(b & 0x1FFFFFF) + 4], b), None)
        if not i: out.append('%08X  .hword %04X' % (b, u16(b))); b += 2; continue
        s = '%08X  %-6s %s' % (b, i.mnemonic, i.op_str); h = u16(b)
        if h & 0xF800 == 0x4800:
            l = ((b + 4) & ~3) + (h & 0xFF) * 4; s += '    ; =%08X' % u32(l)
        t = None
        if i.mnemonic.startswith('b') and i.op_str.startswith('#'):
            t = int(i.op_str[1:], 16)
            if i.mnemonic != 'bl': far = max(far, t)
        out.append(s)
        done = h & 0xFF00 == 0xBD00 or h & 0xFF87 == 0x4700 or (h & 0xF800 == 0xE000 and t is not None and t <= b)
        b += i.size
        if not end and done and b > far: break
        if not end and b - a > 6000: break
    return out
if __name__ == '__main__':
    v = sys.argv[1:]
    if v[0] == '-x':
        x = struct.pack('<I', int(v[1], 16)); p = rom.find(x)
        while p >= 0:
            if p % 4 == 0: print('%08X' % (0x08000000 + p), 'in fn %08X' % start(0x08000000 + p))
            p = rom.find(x, p + 1)
    elif v[0] == '-c':
        t = int(v[1], 16) & ~1
        for a in range(0x08000000, 0x08000000 + int(v[2], 16) if len(v) > 2 else 0x08200000, 2):
            if bl_target(a) == t: print('%08X in fn %08X' % (a, start(a)))
    elif v[0] == '-f':
        for x in v[1:]: print('\n'.join(dis(start(int(x, 16))))); print()
    else: print('\n'.join(dis(int(v[0], 16), int(v[1]) if len(v) > 1 else None)))
