"""ps_run.py ref | NAME [all | new | over | N] - draw captured spots with build NAME and measure them against the game's picture with the wall slid as depth slides it ('ref', no light, no shadow): m_NAME.json, px_NAME/"""
import sys, os, json, time, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_lib import *
import ps_var
nm = lambda f: os.path.basename(f)[:-5]
def job(j):
    o, fs, name, save = j; R = {}
    if name == 'ref':
        for f, (li, _) in draw(o, fs, (), 0, 1, 4).items():
            a, cl, t = raw(f); np.savez_compressed(D + 'px_ref/%s.npz' % nm(f), ref=li); la, lr = lum(a), lum(li.astype(float)); g = (la > 40) & (lr < 10) & (cl < 2)
            cols = g.sum(0); R[nm(f)] = dict(area=int(t[5]), room=int(t[6]), gap=int(g.sum()), at=int(cols.argmax()), tall=int(cols.max()), moved=int((li != a).any(2).sum()))
        return R
    for f, (li, bo) in draw(o, fs, ps_var.OPTS.get(name, ON), *((0, 0) if name == 'grid' else (1, 1))).items():
        a0, cl, t = raw(f); a = np.load(D + 'px_ref/%s.npz' % nm(f))['ref'].astype(float) if name != 'grid' else a0; li, bo = li.astype(float), bo.astype(float)
        x = dict(area=int(t[5]), room=int(t[6]), x=int(t[3]), y=int(t[4]), light=cmp(a, li, cl), both=cmp(a, bo, cl), spr=edges(a, bo, cl == 3))
        
        if save: np.savez_compressed(D + 'px_%s/%s.npz' % (name, nm(f)), light=li.astype(np.uint8), both=bo.astype(np.uint8))
        R[nm(f)] = x
    return R
F = dict(up=lambda m: m['up'] > 60, dn=lambda m: m['dn'] < -60, wash=lambda m: m['wash'] > 12, white=lambda m: m['white'] > 2, lost=lambda m: m['lost'] > 10)
def over(m): return any(f(m) for f in F.values())
def said(name, R, which='both'):
    rm = lambda f: len({(x['area'], x['room']) for x in R.values() if f(x[which])}); b = [x[which] for x in R.values()]
    return '%-10s %-5s rooms over: ' % (name, which) + ' '.join('%s %d' % (k, rm(f)) for k, f in F.items()) + ' any %d | light x%.2f (5-95%%: %.2f-%.2f) max up %.0f' % (rm(over), *np.percentile([m['lz'] / max(1, m['la']) for m in b], [50, 5, 95]), max(m['up'] for m in b))
if __name__ == '__main__':
    name, what = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'all'; t0 = time.time()
    fs = sorted(g[0] for r in json.load(open(D + 'cap.json')) for g in r[2])
    if what == 'over': M = json.load(open(D + 'm_now.json')); fs = [f for f in fs if over(M[nm(f)]['both'])]
    elif what == 'new': old = json.load(open(D + 'm_%s.json' % name)); fs = [f for f in fs if nm(f) not in old]
    elif what.isdigit(): fs = fs[::max(1, len(fs) // int(what))]
    slide = [("col *= 1. - uDepth * wall * (.12 + .62 * smoothstep(.0, .75, ms.r) + .38 * ms.g * (1. - ms.r));", ""), ("col = mix(col, vec3(lum(col)) * vec3(.95, .95, 1.1), .10 * far * uDepth);", "")]
    o = build(name, slide if name == 'ref' else ps_var.V.get(name, []), ps_var.SRC.get(name)); os.makedirs(D + 'px_' + name, exist_ok=True); R = {}
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 14))) as p:
        for r in p.imap_unordered(job, [(o, g, name, what in ('all', 'new')) for g in groups(fs, 24)]): R.update(r)
    if what == 'new': R = {**old, **R}; what = 'all'
    json.dump(R, open(D + 'm_%s%s.json' % (name, '' if what == 'all' else '_' + what), 'w'), default=float)
    print(what, 'spots', len(R), 'rooms', len({(x['area'], x['room']) for x in R.values()}), '%.0f s' % (time.time() - t0))
    if name == 'ref': g = sorted(R.items(), key=lambda x: -x[1]['gap']); print('rooms with a gap over 60 pixels:', len({(x['area'], x['room']) for _, x in g if x['gap'] > 60 and x['tall'] > 12}), [(n, x['gap'], x['at'], x['tall']) for n, x in g[:12]])
    else: [print(said(name, R, w)) for w in ('light', 'both')]
