"""ps_report.py SHEETDIR REPORT.md - after ps_run.py now, ps_run.py app, ps_abl.py and ps_cause.py: a before/after sheet for each area (game art: local only), every measure as a CSV, and the rooms that were over a limit"""
import sys, os, json, csv; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_run import *; from ps_sheet import sheet; import names
LIM = dict(up=60, dn=60, wash=12, white=2, lost=10); WORD = dict(up='too bright', dn='too dark', wash='blacks greyed', white='near-white', lost='detail lost')
PART = dict(nobase='low base light', nolamp='shining things', noshadow='shadows', noedge='dark corners', noglow='glow', nofog='mist')
out, rep = sys.argv[1:3]; os.makedirs(out, exist_ok=True); N, A = (json.load(open(D + 'm_%s.json' % v)) for v in ('now', 'app'))
worst = lambda m: max(abs(m[k]) / l if k != 'dn' else max(0, -m[k]) / l for k, l in LIM.items()); R = {}
for n, x in N.items(): R.setdefault((x['area'], x['room']), []).append(n)
for a in range(15):
    ks = sorted(k for k in R if k[0] == a); P = []
    for k in ks:
        n = max(R[k], key=lambda n: worst(N[n]['both'])); f = [WORD[q] for q, g in F.items() if g(N[n]['both'])]; P.append((n, names.name(k[1], a) + (': ' + ', '.join(f) if f else '')))
    sheet('%s/%02d %s.png' % (out, a, names.area(a)), P, 2, ('now', 'app'))
with open(out + '/every picture measured.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); C = ('la', 'lz', 'up', 'dn', 'wash', 'white', 'lost', 'det', 'red', 'green', 'blue'); w.writerow(['room', 'camera x', 'y'] + ['0.10 ' + c for c in C] + ['0.11 ' + c for c in C])
    for n, x in sorted(N.items()): w.writerow([names.name(x['room'], x['area']), x['x'], x['y']] + [round(m[n]['both'][c], 3) for m in (N, A) for c in C])
cause = {(a, q, k): max(PART, key=lambda v: o.get(v, 0) * (-1 if k == 'dn' else 1)) for a, q, k, n, val, o in json.load(open(D + 'cause.json'))}
rows = []; bad = 0
for k in sorted(R):
    t = []; c = []; v = []
    for q, g in F.items():
        s = -1 if q == 'dn' else 1; old = max((N[n]['both'][q] * s for n in R[k])); new = max((A[n]['both'][q] * s for n in R[k]))
        if old > LIM[q] or new > LIM[q]: t.append(WORD[q]); c += [PART[cause[k + (q,)]]] if k + (q,) in cause else []; v.append('%s %.0f, now %.0f%s' % (WORD[q], old, new, ' (still over)' if new > LIM[q] else ''))
    if t: rows.append('| %s | %s | %s | %s |' % (names.name(k[1], k[0]), '; '.join(t), '; '.join(dict.fromkeys(c)) or '-', '; '.join(v)))
rm = lambda M, g: len({(x['area'], x['room']) for x in M.values() if g(x['both'])})
open(rep, 'a', encoding='utf-8').write('\n'.join(['| Room | Fault | Cause in 0.10 | 0.10, now 0.11 |', '|---|---|---|---|'] + rows) + '\n')
print(len(rows), 'rooms listed;', {k: (rm(N, g), rm(A, g)) for k, g in F.items()}, 'any', rm(N, over), rm(A, over))
for v, M in (('0.10', N), ('0.11', A)): sp = [e for x in M.values() for e in x['spr']]; print(v, 'faint things', sum(e[1] < .5 * e[0] and e[0] > 30 for e in sp), 'of', len(sp), 'light', np.percentile([x['both']['lz'] / max(1, x['both']['la']) for x in M.values()], [50, 5, 95]).round(2))
