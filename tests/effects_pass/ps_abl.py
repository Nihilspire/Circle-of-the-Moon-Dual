"""ps_abl.py VARIANT... - each room's worst spot for every limit it goes over, drawn with one part off: px_VARIANT/"""
import sys, os, json, time, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_run import *
def worst(M):
    B = {}
    K = dict(up=lambda m: m['up'], dn=lambda m: -m['dn'], wash=lambda m: m['wash'], white=lambda m: m['white'], lost=lambda m: m['lost'])
    for n, x in M.items():
        for k, f in F.items():
            if f(x['both']):
                key = (x['area'], x['room'], k)
                if key not in B or K[k](x['both']) > K[k](M[B[key]]['both']): B[key] = n
    return B
def one(j):
    o, fs, name = j
    for f, (li, bo) in draw(o, fs, ps_var.OPTS.get(name, ON)).items(): np.savez_compressed(D + 'px_%s/%s.npz' % (name, nm(f)), light=li, both=bo)
if __name__ == '__main__':
    B = worst(json.load(open(D + 'm_now.json'))); json.dump([list(k) + [v] for k, v in B.items()], open(D + 'worst.json', 'w')); fs = sorted({D + 'look/%s.look' % n for n in B.values()}); print(len(B), 'faults', len(fs), 'spots', flush=True)
    for name in sys.argv[1:]:
        t0 = time.time(); o = build(name, ps_var.V[name]); os.makedirs(D + 'px_' + name, exist_ok=True)
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 10))) as p: list(p.imap_unordered(one, [(o, g, name) for g in groups(fs, 24)]))
        print(name, '%.0f s' % (time.time() - t0), flush=True)
