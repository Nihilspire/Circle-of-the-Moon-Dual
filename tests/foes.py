"""foes.py - the enemies' pictures on the DROPS cards (FG.enemy, read from the ROM) against what the emulator shows.
    foes.py log     walks into rooms that hold each enemy, beside where it stands, and logs every pose it shows (driver 'foes'; about 35 s, 5 at a time)
    foes.py check   draws each logged pose with the page's own code and compares every pixel; and every enemy that isn't a boss must have a picture
The log holds game art: it stays in ~/cotm-work/foes."""
import cm, rooms, struct, os, glob, sys, json, time, pickle
from concurrent.futures import ThreadPoolExecutor
BOSS = (68, 76, 84, 89, 95, 100, 101, 102, 103, 104)
WH = [[(1, 1), (2, 2), (4, 4), (8, 8)], [(2, 1), (4, 1), (4, 2), (8, 4)], [(1, 2), (1, 4), (2, 4), (4, 8)]]
def log():
    O = cm.W + '/foes'; os.makedirs(O, exist_ok=True); [os.remove(f) for f in glob.glob(O + '/p_*.bin')]
    rom = rooms.rom
    def room_ids(a, q):
        d = rooms.P(0x080D9A40 + 4 * a) + q * 0x1C - 0x8000000; return [v for v in struct.unpack_from('<8H', rom, d + 4)]
    # spots: every enemy type, up to 3 rooms each, two sides
    spots = {}
    for a in range(15):
        for q in range(rooms.AREAS[a]):
            for (x, y, t, p, f, c) in rooms.entities(a, q):
                if 0x80 <= t < 0x1D8: spots.setdefault(t, {}).setdefault((a, q), (x, y))
    jobs = []
    for t, r in sorted(spots.items()):
        for k, ((a, q), (x, y)) in enumerate(list(r.items())[:3]): jobs.append((t, a, q, max(20, x + (-60 if k % 2 == 0 else 60)), y))
    print('types', len(spots), 'jobs', len(jobs)); t0 = time.time()
    def one(j):
        t, a, q, x, y = j; e = rooms.enter(a, q, (x, y), 2)
        return cm.run(e[:1] + ['poke 0202538A 00', 'poke 0202538B 00'] + e[1:] + ['foes %s/p_%x_%d_%d.bin 420' % (O, t, a, q)])
    def safe(j):
        try: return one(j)
        except SystemExit as ex: return 'ERR %s %s' % (j, ex)
    with ThreadPoolExecutor(5) as ex: res = list(ex.map(safe, jobs))
    print('errors', [r[:120] for r in res if r.startswith('ERR')][:5], 'secs', round(time.time() - t0))
    P = {}; S = {}
    for f in glob.glob(O + '/p_*.bin'):
        b = open(f, 'rb').read(); i = 0
        while i < len(b):
            id, t, l, base, held, n = struct.unpack_from('<6I', b, i); i += 24; d = b[i:i + n]; i += n
            S.setdefault((id, l), {}).setdefault((d[:32], base), [t, base, 0, d, f])[2] += held
    for k, v in S.items(): P[k] = max(v.values(), key=lambda p: p[2])   # an enemy can be caught for a moment in another's colours: the ones it wears longest count
    pickle.dump(P, open(O + '/poses.pkl', 'wb'))
    ids = sorted({k[0] for k in P}); print('enemies seen', len(ids), 'missing', [i for i in range(131) if i not in ids]); print('poses', len(P))
def shown(d):
    """a logged pose as pixels { (x, y): BGR555 }: palette row, then per piece dx, dy, tile, flags, attr2 and its tiles"""
    px = {}; n = 32
    while n < len(d):
        dx, dy, t, f, a2 = struct.unpack_from('<hhHHH', d, n); n += 10; w, h = WH[f >> 14][f >> 6 & 3]; big = 2 if f & 0x2000 else 1; tl = d[n:n + w * h * 32 * big]; n += len(tl)
        if big == 2: return None
        for y in range(h * 8):
            for x in range(w * 8):
                if (dx + x, dy + y) in px: continue
                sx = w * 8 - 1 - x if f & 16 else x; sy = h * 8 - 1 - y if f & 32 else y; v = tl[((sy >> 3) * w + (sx >> 3)) * 32 + (sy & 7) * 4 + ((sx & 7) >> 1)]; v = v >> 4 if sx & 1 else v & 15
                if v: px[(dx + x, dy + y)] = struct.unpack_from('<H', d, v * 2)[0] & 0x7FFF
        if f & 1: break
    return px
ASLEEP = {(46, 0)}   # the Gargoyle stands as grey stone until it wakes; the card shows it awake, so only its shape is compared
def check():
    import linkpage
    P = pickle.load(open(cm.W + '/foes/poses.pkl', 'rb')); u32 = lambda o: struct.unpack_from('<I', rooms.rom, o)[0]
    asks = [(i, (l - u32(0xCD404 + i * 12)) // 8, k) for k, (i, l) in enumerate(sorted(P)) if i not in BOSS]; keys = sorted(P)
    with linkpage.page(cm.W + '/t/L1.bin') as pg:
        r = pg.evaluate("""function(a){var G=FG,w=G.world().enemies,px=function(c){if(!c)return null;var d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,o=[];for(var i=0;i<d.length;i+=4)o.push(d[i+3]?d[i]>>3|d[i+1]>>3<<5|d[i+2]>>3<<10:-1);return [c.width,c.height,o];};
          return {poses:a.map(function(q){return px(G.enemy(q[0],q[1]));}),all:w.map(function(e,i){var c=G.enemy(i);return [e.name,e.drops.length,c?c.width*c.height:0];})};}""".replace('function(a)', '(a)=>', 1), asks); errs = pg.errors
    same = other = 0; bad = []; ids = set()
    for (i, piece, k), g in zip(asks, r['poses']):
        e = shown(P[keys[k]][3])
        if not e or not g: bad.append((i, piece, 'nothing')); continue
        x0 = min(p[0] for p in e); y0 = min(p[1] for p in e); w = max(p[0] for p in e) - x0 + 1; h = max(p[1] for p in e) - y0 + 1; ink = [e.get((x + x0, y + y0), -1) for y in range(h) for x in range(w)]
        if (i, piece) in ASLEEP: ink = [v < 0 for v in ink]; g[2] = [v < 0 for v in g[2]]
        if [w, h, ink] == g: same += 1; ids.add(i)
        else: bad.append((i, piece, (w, h), g[:2], sum(a != b for a, b in zip(ink, g[2])) if [w, h] == g[:2] else 'size'))
    none = [(i, e[0]) for i, e in enumerate(r['all']) if not e[2] and i not in BOSS]; drop = [e[0] for i, e in enumerate(r['all']) if e[1] and not e[2]]
    print('poses the same to the pixel: %d of %d, %d enemies' % (same, len(asks), len(ids))); print('different', bad[:12]); print('no picture', none, drop, 'page errors', errs[:2])
    print('PASS' if not bad and not none and not drop and not errs else 'FAIL'); return not (bad or none or drop or errs)
if __name__ == '__main__':
    if sys.argv[1] == 'log': log()
    else: sys.exit(0 if check() else 1)
