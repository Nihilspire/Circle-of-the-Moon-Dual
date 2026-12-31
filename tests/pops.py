"""pops.py [area[/room] ...] - enemies that come or go inside the wide picture instead of over its edge (driver 'pops'). Nathan is carried through every
room with enemies along each height they stand at, both ways, 2 px a frame. Prints by enemy; the whole log goes to ~/cotm-work/pops/log.txt.
"side 1" are the ones only WIDE shows."""
import cm, rooms, struct, sys, os, re, time, collections
from concurrent.futures import ThreadPoolExecutor
W = os.environ.get('POPS_W', '284'); want = sys.argv[1:]
# POPS_OLD=1: the starts of the flying enemies left where the game has them (each number one off, so gbacore.c doesn't know it)
OLD = ['rpoke 08%06X 01' % a for a in (0x495E4, 0x49644, 0x2929C, 0x292D4, 0x2933C)] if os.environ.get('POPS_OLD') else []
O = cm.W + '/pops'; os.makedirs(O, exist_ok=True); t0 = time.time(); jobs = []
for a in range(15):
    for q in range(rooms.AREAS[a]):
        if want and str(a) not in want and '%d/%d' % (a, q) not in want: continue
        es = [e for e in rooms.entities(a, q) if 0x80 <= e[2] < 0x1D8]
        if not es or (a, q) == (0, 2): continue
        ys = sorted({min(e[1] // 96, 40) for e in es}); w = struct.unpack_from('<I', rooms.rom, rooms.rec(a, q) - 0x8000000)[0]
        for b in ys:
            g = [e for e in es if min(e[1] // 96, 40) == b]; y = g[len(g) // 2][1]; lo = max(24, min(e[0] for e in g) - 330); hi = max(e[0] for e in g) + 330
            jobs.append((a, q, y, lo, hi))
def one(j):
    a, q, y, lo, hi = j; n = (hi - lo) // 2
    try: return j, cm.run(rooms.enter(a, q, (lo, y), 2) + OLD + ['wide ' + W, 'pops %d %d %d 2' % (n, lo, y), 'pops %d %d %d -2' % (n, hi, y)])
    except SystemExit as e: return j, 'ERR ' + str(e)
with ThreadPoolExecutor(int(os.environ.get('POPS_J', '6'))) as ex: res = list(ex.map(one, jobs))
C = collections.Counter(); R = collections.defaultdict(set); M = collections.Counter(); err = 0
with open(O + '/log%s.txt' % os.environ.get('POPS_TAG', ''), 'w') as f:
    for (a, q, y, lo, hi), o in res:
        err += o.startswith('ERR') or o.count('pops done') != 2
        for l in o.splitlines():
            if l.startswith(('pop ', 'miss ', 'ERR')): f.write('%d/%d y%d %s\n' % (a, q, y, l))
            m = re.match(r'pop \d+ (in|out) type (\w+) id (-?\d+) slot \d+ new (\d) .*side (\d)', l)
            if m: k = (m[5], m[1], 'new' if m[4] == '1' else 'shown', m[2], m[3]); C[k] += 1; R[k].add('%d/%d' % (a, q))
            m = re.match(r'miss (\d+) type (\w+) slot \d+ (\w+)', l)
            if m: M[m[2] + ' ' + m[3]] += 1
print('sweeps', len(jobs), 'errors', err, 'secs', round(time.time() - t0))
for k, n in sorted(C.items(), key=lambda t: (-int(t[0][0]), t[0][1], -t[1])):
    if k[0] == '1': print('side', *k[1:], 'x', n, sorted(R[k])[:6])
print('in the middle too:', sum(n for k, n in C.items() if k[0] == '0'), ' not in the sprite list:', dict(M.most_common(24)))
