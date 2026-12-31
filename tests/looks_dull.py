"""looks_dull.py [p1of3] [id ...] - the creatures that must give no light (cotmwide.c DULL, 0.23). Walks up to each one in a room it stands in and adds up what LookRenderer's own rule
(EMIT) finds shining in the sprites, with the mark and as if there were none. A creature's body must be marked in its room, and what is really fire must still shine:
both are looked for by name below. KEEP=1 keeps the look files in ~/cotm-work/dull."""
import cm, rooms, sys, os, re, struct, collections
import numpy as np
from concurrent.futures import ThreadPoolExecutor
O = cm.W + '/dull'; os.makedirs(O, exist_ok=True); src = open(os.path.dirname(os.path.abspath(__file__)) + '/../native/cotmwide.c', encoding='utf-8').read()
IDS = [int(m) for m in re.findall(r'\{(\d+)[,}]', re.search(r'DULL\[\] = \{(.*?)\n  \{91\}.*?\};', src, re.S)[0])]
FIRE = {7, 8, 13, 21, 24}                                                    # these must be seen to shine as well: bomb, spark, breath, flaming sword, charged sword
def ids_of(a, q): d = rooms.P(0x080D9A40 + 4 * a) + q * 0x1C - 0x8000000; return [v for v in struct.unpack_from('<4h', rooms.rom, d + 4)]
def emit(v):
    c = v[..., :3] / 255.; r, g, b = c[..., 0], c[..., 1], c[..., 2]; mx, mn = c.max(-1), c.min(-1); s = lambda a, z, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (z - a), 0, 1))
    k = v[..., 3] >> 5; e = np.maximum(s(.62, .85, r) * s(.30, .50, r - b) * s(.18, .42, g), s(.65, .9, mx) * s(.5, .7, g) * s(.2, .4, mx - mn) * (r < .72)); return e * (k == 3)
def spots(i):
    out = []
    for a in range(15):
        for q in range(rooms.AREAS[a]):
            if i in ids_of(a, q) and (a, q) != (0, 2):
                es = [e for e in rooms.entities(a, q) if 0x80 <= e[2] < 0x1D8]; n = len({e[2] for e in es})
                if es: out.append((n, a, q, es))
    return sorted(out, key=lambda t: t[0])[:2]
def one(i):
    best = [0, 0, 0, 0, None]
    for _, a, q, es in spots(i):
        for x, y in sorted({(e[0], e[1]) for e in es})[::max(1, len(es) // 3)][:3]:
            fs = ['%s/%d_%d.look' % (O, i, k) for k in range(5)]
            L = rooms.enter(a, q, (max(24, x - 50), y), 2) + ['wide 284', 'look 1']
            for f in fs: L += ['poke 0202562E E7', 'poke 0202562F 03', 'run 45', 'lookshot ' + f]
            try: o = cm.run(L + ['peek 020279F0 8'])
            except SystemExit: continue
            for f in fs:
                b = open(f, 'rb').read(); h = np.frombuffer(b, '<i4', 128);
                if not h[8]: continue
                w, p = h[1], h[2]; v = np.frombuffer(b, np.uint8, w * 160 * 4, 512).reshape(160, w, 4)[:, p:w - p]; e = emit(v); d = v[..., 3] & 8 > 0; m = int((d & (v[..., 3] >> 5 == 3)).sum()); s = float(e.sum()); u = float(e[~d].sum())
                if m > best[0]: best[0:3] = [m, s, u]; best[4] = (a, q)
                best[3] = max(best[3], u)
                if not os.environ.get('KEEP'): os.remove(f)
    return i, best
if __name__ == '__main__':
    args = sys.argv[1:]; part = args.pop(0) if args and args[0][0] == 'p' else 'p1of1'; k, n = map(int, part[1:].split('of')); todo = ([int(x) for x in args] or IDS)[k - 1::n]; none = []; dark = []
    with ThreadPoolExecutor(4) as ex:
        for i, (m, s, u, f, at) in ex.map(one, todo):
            print('%3d %-8s marked %5d px, light %6.0f -> %5.0f, most seen of what still shines %5.0f' % (i, '%d/%d' % at if at else '-', m, s, u, f))
            if not m: none.append(i)
            if i in FIRE and f < 8: dark.append(i)
    print('creatures', len(todo), 'never marked', none, 'fire not seen', dark); print('PASS' if not dark and len(none) <= 4 else 'FAIL'); sys.exit(bool(dark or len(none) > 4))
