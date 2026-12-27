"""ps_sheet.py out.png METRIC N [skip] [NAMES...] - the N worst rooms for a measure (one spot a room, look-alikes skipped): the game | everything on with the grid (| each named copy)"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_lib import *; import names
from PIL import Image, ImageDraw
def sheet(out, picks, cols, names=('now',), scale=1, which='both'):
    W = 284 * scale; H = 160 * scale; k = 1 + len(names); cw = W * k + 8; ch = H + 14; S = Image.new('RGB', (cols * cw, (len(picks) + cols - 1) // cols * ch), (18, 18, 22)); g = ImageDraw.Draw(S)
    for i, (n, txt) in enumerate(picks):
        x, y = i % cols * cw, i // cols * ch; g.text((x + 2, y + 1), txt, fill=(235, 235, 225)); ims = [raw(D + 'look/%s.look' % n)[0].astype(np.uint8)] + [np.load(D + 'px_%s/%s.npz' % (v, n))[which] for v in names]
        for j, a in enumerate(ims): S.paste(Image.fromarray(a).resize((W, H), 0), (x + j * W, y + 13))
    S.save(out)
def pick(M, metric, N, skip=0):
    s = {'up': 1, 'dn': -1, 'wash': 1, 'white': 1, 'lost': 1, 'dark': -1}[metric]; val = (lambda x: x['both']['lz'] / max(1, x['both']['la'])) if metric == 'dark' else (lambda x: x['both'][metric]); L = sorted(M.items(), key=lambda t: -s * val(t[1])); out = []; seen = set()
    for n, x in L:
        k = (x['area'], x['room']); sig = (x['area'], round(x['both']['la']), round(x['both']['lz']))
        if k in seen or sig in seen: continue
        seen |= {k, sig}; out.append((n, '%s %s %.2f x%.2f' % (names.name(k[1], k[0]), metric, val(x), x['both']['lz'] / max(1, x['both']['la']))))
    return out[skip:skip + N]
if __name__ == '__main__':
    M = json.load(open(D + 'm_now.json')); out, metric, N = sys.argv[1], sys.argv[2], int(sys.argv[3]); sheet(D + out, pick(M, metric, N, int(sys.argv[4]) if len(sys.argv) > 4 else 0), 3, tuple(sys.argv[5:]) or ('now',))
