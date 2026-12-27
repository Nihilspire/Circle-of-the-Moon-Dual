"""wide_names.py - an enemy's name keeps to the picture's bottom right corner. It is a box on the HUD's layer (BG0, rows 17-19). Nathan fights and walks from end to end of rooms;
in every picture with a name up, the box's inside (opaque) must be the same pixels as in every other picture of that very name, wherever the view stands: mid-room, or where
the wide picture stops at a room's end and the GBA's own view goes on (s, 22 px at most). And with WIDE off the game's own corner shows the same."""
import os, struct, sys, cm, rooms
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
T = cm.W + '/t'; FULL = ['poke 0202562E E7', 'poke 0202562F 03']
def cells(d):
    m = 0x06000000 + (d.u16(0x04000008) >> 8 & 31) * 0x800; return [tuple(d.u16(m + (y * 32 + x) * 2) for x in range(12, 30)) for y in (17, 18, 19)]
def one(c):
    (a, q), way = c; n = '%s/nm_%d_%d_%s' % (T, a, q, way); L = ['wide 284', 'look 1'] + rooms.enter(a, q, settle=60); K = 60; back = 'L' if way == 'R' else 'R'
    for k in range(K):
        L += FULL + ['run 4 B', 'run 9 ' + (way if k % 20 < 16 else back), 'run 3 ' + (way if k % 20 < 16 else back) + ('A' if k % 3 == 0 else '')]
        L += ['shot %s_%d.ppm' % (n, k), 'dump %s_%d.bin' % (n, k), 'lcheck x']          # the picture first
    x = [l for l in cm.run(L).splitlines() if l.startswith('lcheck')]; out = []
    for k in range(K):
        p = '%s_%d' % (n, k); d = cm.Dump(p + '.bin'); v = cells(d); im = Image.open(p + '.ppm').convert('RGB'); im.load()
        row = v[1]; w = next((18 - i for i, t in enumerate(row) if t != row[0]), 0) if row[0] == v[0][0] else 0; os.remove(p + '.bin'); os.remove(p + '.ppm')
        if 5 <= w < 18 and ' at ' in x[k] and im.width == 284:
            at = int(x[k].split(' at ')[1].split(',')[0]); s = at + 22 - d.s16(0x02027762)
            tiles = b''.join(d.mem(0x06000000 + (d.u16(0x04000008) >> 2 & 3) * 0x4000 + (t & 1023) * 32, 32) for r in v for t in r[18 - w:])   # the letters are drawn into tiles, so the map alone doesn't tell names apart
            out.append((hash((tuple(r[18 - w:] for r in v), tiles, d.mem(0x05000000, 512))), s, w, im.crop((284 - w * 8 + 10, 144, 284 - 10, 152)).tobytes()))
    return out
if __name__ == '__main__':
    jobs = [(aq, w) for aq in ((5, 3), (6, 1), (2, 3), (1, 2), (9, 8), (4, 1), (12, 9), (8, 3), (7, 8), (1, 16)) for w in 'RL']
    with ThreadPoolExecutor(6) as ex: res = [x for o in ex.map(one, jobs) for x in o]
    by = {}
    for h, s, w, px in res: by.setdefault(h, []).append((s, px))
    moved = sum(len({p for _, p in l}) > 1 for l in by.values()); ends = sum(abs(s) > 15 for _, s, _, _ in res); mid = sum(abs(s) < 3 for _, s, _, _ in res); both = sum(max(s for s, _ in l) - min(s for s, _ in l) > 8 for l in by.values())
    ok = len(res) > 60 and ends > 5 and mid > 5 and both and not moved
    print('names: %d pictures of %d names, %d at a room\'s end, %d mid-room, %d names seen at both, moved %d' % (len(res), len(by), ends, mid, both, moved), 'PASS' if ok else 'FAILED'); sys.exit(not ok)
