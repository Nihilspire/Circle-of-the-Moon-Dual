"""Capture every screen of every room with Nathan standing in it: ~/cotm-work/pass24/look/<area>_<room>_<screen>_<n>.look, index in cap.json. ps_cap.py [area/room ...] adds only those."""
import sys, os, json, re, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
import cm, rooms, numpy as np
from concurrent.futures import ThreadPoolExecutor
D = cm.W + '/pass24/'; WIDE = 284; ALIVE = ['poke 0202562E E7', 'poke 0202562F 03']
def size(aq):
    """the main layer's size in pixels"""
    o = cm.run(rooms.enter(*aq) + ['peek 02027898 1', 'peek 020230F0 192']); h = [bytes.fromhex(l.split(':')[1]) for l in o.splitlines() if re.match(r'[0-9A-F]{8}: ', l)]; h = [h[0], b''.join(h[1:])]
    n = h[0][0] + 1; b = h[1]; w, k = (int.from_bytes(b[n * 0x40 + i:n * 0x40 + i + 2], 'little') * 32 for i in (0x10, 0x12)) if n < 3 else (256, 256); return (w, k) if 200 < w < 8000 and 100 < k < 8000 else (512, 512)
def keepable(f, aq):
    if not os.path.exists(f): return None
    t = np.fromfile(f, '<i4', 128)
    if t[8] and (int(t[5]), int(t[6])) == aq and np.fromfile(f, np.uint8, 160 * t[1] * 4, offset=512).reshape(-1, 4)[:, :3].max(1).mean() > 3: return int(t[3]), int(t[4]), int(t[1] - 2 * t[2])
def shot(aq, pos, tag, k):
    """three looks: settled, after a walk, after a jump"""
    L = rooms.enter(*aq, pos)[:-1] + ALIVE + ['wide %d' % WIDE, 'look 1', 'run 90']; F = []
    for i, mv in enumerate(('run 4', 'run 30 ' + 'LR'[k & 1], 'run 14 ' + 'LR'[k & 1] + 'A')): f = '%slook/%02d_%02d_%s_%d.look' % ((D,) + aq + (tag, i)); F.append(f); L += ALIVE + [mv, 'lookshot ' + f]
    try: cm.run(L)
    except SystemExit as e: print('driver', aq, pos, str(e)[:100], flush=True)
    out = []
    for f in F:
        c = keepable(f, aq)
        if c:
            with open(f, 'r+b') as h: h.seek(72); h.write(bytes(4))          # events saved up between looks aren't this frame's
            out.append([f, *c])
        elif os.path.exists(f): os.remove(f)
    return out
def room(aq):
    W, H = size(aq); es = sorted({e[:2] for e in rooms.entities(*aq) if 16 < e[0] < W - 16 and 30 < e[1] < H}); got = []; seen = set(); nx, ny = max(1, round(W / 256)), max(1, round(H / 176))
    def keep(o):
        for g in o:
            k = (g[1] // 64, g[2] // 64)
            if k in seen: os.remove(g[0])
            else: seen.add(k); got.append(g)
    keep(shot(aq, None, 'e', 0))
    for y in range(ny):
        for x in range(nx):
            here = [e for e in es if e[0] * nx // W == x and e[1] * ny // H == y]; keep(shot(aq, here[len(here) // 2] if here else (W * (2 * x + 1) // (2 * nx), H * (2 * y + 1) // (2 * ny)), 's%d%02d' % (y, x), x + y))
    return [aq, [W, H], got]
if __name__ == '__main__':
    todo = [tuple(map(int, x.split('/'))) for x in sys.argv[1:]]; J = json.load(open(D + 'cap.json')) if todo else []
    if not todo: shutil.rmtree(D + 'look', ignore_errors=True); os.makedirs(D + 'look'); todo = [(a, q) for a, n in enumerate(rooms.AREAS) for q in range(n)]
    with ThreadPoolExecutor(int(os.environ.get('JOBS', 14))) as ex: R = list(ex.map(room, todo))
    J = [r for r in J if tuple(r[0]) not in todo] + R; json.dump(J, open(D + 'cap.json', 'w'))
    print('rooms', len(J), 'looks', sum(len(r[2]) for r in J), 'rooms with none', [r[0] for r in J if not r[2]], 'narrow', sum(g[3] < 284 for r in J for g in r[2]), 'largest', max(r[1] for r in J))
