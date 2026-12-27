#!/usr/bin/env python3
"""The game's text code: letters sorted by how often they are used, first glyph 0x28 (pointer table 0x086711E8)."""
T = "eatorinslhdcu.mwpgfybkAvHSMICDRT?W!P,BEG+'NY()Fx-[]><^_LUqj2Oz K0%51J3XYZ/48&"
T = "eatorinslhdcu.mwpgfybkAvHSMICDRT?W!P,BEG+'NY()Fx-[]><^_LUqj2OzK0%51J3XYZ/48&"
DEC = {0x28 + i: c for i, c in enumerate(T)}; DEC[0x26] = DEC[0x27] = ' '
ENC = {c: k for k, c in DEC.items()}; ENC[' '] = 0x26
def enc(s, sp=0x26): return bytes(sp if c == ' ' else ENC[c] for c in s)
def dec(b): return ''.join(DEC.get(x, '{%02x}' % x) for x in b)
