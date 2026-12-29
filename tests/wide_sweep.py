"""wide_sweep.py [p1of4] [area/room ...] - WIDE over the whole of every room, not only where Nathan happens to walk: he is carried along every row of the room, 4 px
a frame, the camera behind him, and the room's block maps (what the side strips are drawn from) are held against video memory all the way, with the middle against
mGBA's own picture. A cell the camera has shown and that agreed is a cell the sides draw right. Prints what differs, how much of the room was seen, and the rooms
with a layer that has no block map (its sides come from video memory: to be looked at). Shots: ~/cotm-work/sweep, taken before a look (the look's own frame has the HUD in the middle)."""
import os, re, struct, sys
import cm, rooms
from concurrent.futures import ThreadPoolExecutor
W = cm.W; O = W + '/sweep'; os.makedirs(O, exist_ok=True)
put = lambda x, y: ['poke %08X %02X' % (0x02000034 + k, v) for k, v in enumerate(struct.pack('<hh', 0, x) + struct.pack('<hh', 0, y))]
HP = ['poke 0202562E E7', 'poke 0202562F 03']
# every max-up, card and relic taken and every boss beaten (flags 35-BD): rooms.enter puts him where something lies, and picking it up stops the game for 160 frames,
# after which the camera, left behind, leaps and the game's own tile map is stale
TAKEN = ['poke %08X %02X' % (0x02025374 + (f >> 3), 0xFF) for f in range(0x38, 0xB8, 8)] + ['poke 0202538B 3F', 'poke 0202537A FF']
def layers(d):
    """(main layer, its size in px, the layers shown that have no block map), by setup()'s own conditions"""
    main = d.u8(0x02027898) + 1; bad = []; dc = d.u16(0x04000000); size = None
    for n in range(4):
        l = 0x020230F0 + n * 0x40; cnt, io = d.u16(l + 2), d.u16(0x04000008 + n * 2)
        world = (d.u16(l) & 0xD100) == 0xC000 and not (cnt ^ io) & 0xFF8C and cnt >> 14 == 3 and not cnt & 0x80 and 0x08000000 <= d.u32(l + 4) < 0x08800000 and 0x02000000 <= d.u32(l + 0xC) < 0x02040000
        if n == main and world: size = (d.s16(l + 0x10) * 32, d.s16(l + 0x12) * 32)
        if n and dc >> (8 + n) & 1 and not world: bad.append(n)
    return main, size, bad
SW, SH = ((8, 16, 32, 64), (16, 32, 32, 64), (8, 8, 16, 32)), ((8, 16, 32, 64), (8, 8, 16, 32), (16, 32, 32, 64))
def over(d, y):
    """the sprites on line y cost more than the 1210 cycles a line has: the GBA (and mGBA) leaves the last ones out, WIDE draws them"""
    t = 0
    for j in range(128):
        a0, a1 = d.u16(0x07000000 + j * 8), d.u16(0x07000002 + j * 8); aff = a0 & 0x100
        if (not aff and a0 & 0x200) or a0 >> 14 == 3: continue
        w, h = SW[a0 >> 14][a1 >> 14], SH[a0 >> 14][a1 >> 14]; k = 2 if aff and a0 & 0x200 else 1; oy = a0 & 255; oy -= 256 * (oy + h * k > 256)
        if oy <= y < oy + h * k: t += 10 + 2 * w * k if aff else w
    return t > 1210
def one(aq): r = sweep(aq, 240); return r if r[4] else sweep(aq, 100)       # 7/21, 10/14, 14/24: left alone that long he is out of the room
def sweep(aq, settle):
    a, q = aq; f = '%s/%d_%d.bin' % (O, a, q); E = rooms.enter(a, q, settle=settle); E = E[:1] + TAKEN + E[1:]     # and the camera is held 160 frames or so after coming in
    cm.run(E + ['wide 284', 'run 2', 'dump ' + f]); d = cm.Dump(f); os.remove(f)
    main, size, bad = layers(d)
    if tuple(d.mem(0x020253FC, 2)) != aq or not size: return aq, size, bad, [], 0, 0, 0
    w, h = size; w = max(256, min(w, d.u8(0x020278A0 + (main - 1) * 4 + 1) * 256 or w))
    x0, y0 = d.s16(0x02000036), d.s16(0x0200003A); L = E + ['wide 284', 'run 2']; cam = 0x020230F0 + main * 0x40; shots = 0; k = 0
    xs, ys = (120, max(120, w - 120)), list(range(80, max(81, h - 79), 96)); ys = ys + [h - 80] if h > 160 and ys[-1] != h - 80 else ys
    x, y = x0, y0; path = [(x, y)]                           # from where he stands
    def go(tx, ty):                                          # 4 px a frame, one way at a time
        nonlocal x, y
        while (x, y) != (tx, ty):
            y += max(-4, min(4, ty - y))
            if y == ty: x += max(-4, min(4, tx - x))
            path.append((x, y))
    go(x, ys[0]); go(xs[0], ys[0])
    for i, r in enumerate(ys): go(x, r); go(xs[1] if i % 2 == 0 else xs[0], r)
    every = max(1, len(path) // 5)
    for k, (px, py) in enumerate(path + [path[-1]] * 12):
        L += put(px, py) + ['run 1']
        if k % every == every - 1 and shots < 6: L.append('shot %s/%d_%d_%d.ppm' % (O, a, q, shots)); shots += 1
        if k % 6 == 5: L += HP + ['peek %08X 8' % (cam + 0x18), 'peek 020253FC 2', 'wcheck s']
    seen = set(); out = []; cams = []; n = wide = left = 0
    at = [i for i, l in enumerate(L) if l == 'wcheck s']; was = None; stale = limit = leaps = 0
    for no, m in enumerate(re.finditer(r'%08X: (.*)\n020253FC: (\w+) (\w+)\nwcheck s w (\d+) s (-?\d+) room (\d+) main (\d+) bad (\d+) at (\S+) blk (\d+)/(\d+)' % (cam + 0x18), cm.run(L))):
        if (int(m[2], 16), int(m[3], 16)) != aq: left += 1; continue
        b = bytes(int(v, 16) for v in m[1].split()); cx, cy = struct.unpack('<hh', b[2:4] + b[6:8]); n += 1; wide += int(m[4]) > 240; cams.append((cx, cy))
        if was and max(abs(cx - was[0]), abs(cy - was[1])) > 60: stale = 1; leaps += 1     # over 8 px a frame: no walk does that. He was carried on while the game stood still
        was = (cx, cy)
        if not int(m[10]): stale = 0
        if int(m[8]) and not int(m[10]):
            cm.run(L[:at[no]] + ['run 1', 'dump ' + f]); d = cm.Dump(f); os.remove(f)
            if over(d, int(m[9].split(',')[1])): limit += 1; continue
        if stale: continue
        if int(m[8]) or int(m[10]): out.append('camera %d,%d middle %s blocks %s/%s' % (cx, cy, m[8], m[10], m[11]))
        else: seen |= {(i, j) for i in range(max(0, cx) >> 5, min(w, cx + 240) + 31 >> 5) for j in range(max(0, cy) >> 5, min(h, cy + 160) + 31 >> 5)}
    far = cams and max(c[0] for c in cams) - min(c[0] for c in cams)      # across, the way the sides go: end to end?
    return aq, (w, h), bad, out, n, wide, 100 * far // (w - 240) if w > 256 and cams else 100, left, limit, leaps
if __name__ == '__main__':
    todo = [(a, q) for a, n in enumerate(rooms.AREAS) for q in range(n) if (a, q) != (0, 2)]           # the last fight: wide_last.py
    args = sys.argv[1:]
    if args and args[0][0] == 'p': k, m = map(int, args.pop(0)[1:].split('of')); todo = todo[k - 1::m]
    if args: todo = [tuple(map(int, x.split('/'))) for x in args]
    N = WD = B = 0; low = []; vr = []; jm = []
    with ThreadPoolExecutor(5) as ex:
        ln = []
        for r in ex.map(one, todo):
            aq, size, bad, out, n, wide, pc = r[:7]; N += n; WD += wide; B += len(out) > 0
            if out: print('%d/%d' % aq, size, len(out), 'of', n, 'looks differ:', out[:3])
            if not n: print('%d/%d' % aq, size, 'NOT LOOKED AT'); B += 1
            if n and wide < n: print('%d/%d' % aq, size, n - wide, 'of', n, 'looks not wide')
            if pc < 95 and n: low.append('%d/%d %d%% (%d looks, %d after he left)' % (*aq, pc, n, r[7]))
            if r[8]: ln.append('%d/%d %d looks' % (*aq, r[8]))
            if r[9]: jm.append('%d/%d %d' % (*aq, r[9]))
            if bad: vr.append('%d/%d BG%s' % (*aq, ','.join(map(str, bad))))
    print('not seen from end to end:', low); print('layers with no block map:', vr); print('more sprites on a line than the GBA draws, WIDE draws them all:', ln); print('the camera leapt (the test\'s doing; left out till the tile map was whole again):', jm)
    print('wide_sweep: %d rooms, %d looks, %d wide, rooms that differ %d' % (len(todo), N, WD, B)); sys.exit(bool(B or not N))
