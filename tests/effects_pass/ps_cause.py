"""For each fault (room's worst spot): how much of it each part makes, at the same block. cause.json"""
import sys, os, json, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_run import *
VN = [v for v in ('nobase', 'nolamp', 'noshadow', 'noedge', 'noglow', 'nofog', 'noshine') if os.path.isdir(D + 'px_' + v)]
def one(w):
    a, q, k, n = w; f = D + 'look/%s.look' % n; _, cl, _ = raw(f); g = np.load(D + 'px_ref/%s.npz' % n)['ref'].astype(float); z = np.load(D + 'px_now/%s.npz' % n)['both'].astype(float); now = cmp(g, z, cl); out = {}
    for v in VN:
        y = np.load(D + 'px_%s/%s.npz' % (v, n))['both'].astype(float)
        if k in ('up', 'dn'):
            r, c = now[k + 'at']; ox = z.shape[1] % 16 // 2; s = np.s_[r * 12:r * 12 + 12, ox + c * 16:ox + c * 16 + 16]; m = cl[s] < 6; out[v] = float((lum(z[s]) - lum(y[s]))[m].mean())       # what the part adds there
        else: out[v] = now[k] - cmp(g, y, cl)[k]
    return a, q, k, n, float(now[k]), out, over(cmp(g, np.load(D + 'px_%s/%s.npz' % (VN[0], n))['both'].astype(float), cl))
if __name__ == '__main__':
    W = json.load(open(D + 'worst.json'))
    with mp.get_context('fork').Pool(6) as p: R = p.map(one, W)
    json.dump([r[:6] for r in R], open(D + 'cause.json', 'w'))
    for k in ('up', 'dn', 'wash', 'white', 'lost'):
        rs = [r for r in R if r[2] == k]; s = 1 if k != 'dn' else -1; C = collections.Counter(max(VN, key=lambda v: s * r[5][v]) for r in rs)
        fixed = {v: sum((s * (r[4] - r[5][v])) <= {'up': 60, 'dn': 60, 'wash': 12, 'white': 2, 'lost': 10}[k] for r in rs) for v in VN}
        print(k, len(rs), 'rooms | biggest part:', dict(C), '| under the limit with it off:', fixed, '| typical share', {v: round(float(np.median([r[5][v] for r in rs])), 1) for v in VN})
    M = json.load(open(D + 'm_now.json')); A = collections.defaultdict(list)
    for x in M.values(): A[x['area']].append(x)
    import names
    for a, xs in sorted(A.items()):
        rm = lambda f: len({x['room'] for x in xs if f(x['both'])}); print('%-27s rooms %d' % (names.area(a), len({x['room'] for x in xs})), 'over', rm(over), 'dark', rm(F['dn']), 'bright', rm(F['up']), 'lost', rm(F['lost']), 'light x%.2f' % np.median([x['both']['lz'] / max(1, x['both']['la']) for x in xs]), 'colour r%+.2f g%+.2f b%+.2f' % tuple(np.median([x['both'][c] for x in xs]) for c in ('red', 'green', 'blue')))
    sp = [e for x in M.values() for e in x['spr']]; print('characters and things', len(sp), 'under half their colour difference', sum(e[1] < .5 * e[0] and e[0] > 30 for e in sp), 'a new near-white patch over 20%', sum(e[5] > 20 for e in sp))
