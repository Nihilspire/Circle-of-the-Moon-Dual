"""rooms.py - the castle's rooms from the ROM, and walking into any of them on the desktop driver.
Room records: 0x0866F840[area] + room * 0x60 (layers, camera, +0x5C exits: area, room, side, 0, s16 dx, s16 dy).
Entities: 0x080D9A40[area] + room * 0x1C. The driver walks out of the Audience Room's left door (st/w1.st), whose exits
are rewritten in the driver's memory first (rpoke), then puts Nathan where something stands in the new room."""
import struct, cm
W = cm.W
rom = open(cm.ROM, 'rb').read()
P = lambda a: struct.unpack_from('<I', rom, a - 0x8000000)[0]
AREAS = [6, 26, 8, 25, 4, 26, 9, 28, 26, 24, 20, 6, 21, 3, 25]
rec = lambda a, q: P(0x0866F840 + 4 * a) + q * 0x60
origin = lambda a, q: tuple(rom[P(0x0866EB08 + 4 * a) - 0x8000000 + 2 * q:][:2])

def entities(a, q):
    d = P(0x080D9A40 + 4 * a) + q * 0x1C; e = P(d) - 0x8000000; out = []
    while len(out) < 300:
        x, y, t, p, f, u, c = struct.unpack_from('<hhHHHBB', rom, e)
        if c & 0x80: break
        out.append((x, y, t, p, f, c)); e += 12
    return out

EX = P(rec(3, 5) + 0x5C)

def enter(a, q, pos=None, settle=100):
    """driver lines that leave Nathan in room (a, q)"""
    if pos is None and (a, q) == (0, 2): pos = (128, 60)       # the last fight: he falls in from the top
    if pos is None:
        es = entities(a, q)
        good = [e for e in es if e[2] in (0x1E4, 0x1E8, 0x1E6)] or [e for e in es if e[2] < 0x1D0 and 16 < e[0]] or es or [(120, 80)]
        pos = good[len(good) // 2][:2]
    L = ['load ' + W + '/st/w1.st']
    for i in range(4): L += ['rpoke %08X %02X' % (EX + 8 * i, a), 'rpoke %08X %02X' % (EX + 8 * i + 1, q)]
    L += ['run 221 L']                         # the game sets his place at 219 and the camera follows it soon after 221: moved any earlier (till 0.6: 213) he falls out of the room, any later the tile map is stale
    x, y = max(pos[0], 16), max(pos[1] - 4, 40)
    for k, v in enumerate(struct.pack('<hh', 0, x) + struct.pack('<hh', 0, y)): L.append('poke %08X %02X' % (0x02000034 + k, v))
    return L + ['run %d' % settle]
