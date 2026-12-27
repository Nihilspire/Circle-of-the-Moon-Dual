"""Hits, wounds, an enemy's end, MP spent (the fire book): the app's own bursts, frame by frame, each kind put on a quiet moment of five rooms; how much they add against the same frames without."""
import sys, os, json, multiprocessing as mp; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_lib import *; import rooms, cm; from PIL import Image, ImageDraw
KIND = {1: 'hit', 2: 'end', 3: 'wound', 5: 'MP'}; RM = [(6, 1), (3, 5), (10, 3), (1, 4), (7, 6)]; N = 36
def film(p):
    os.makedirs(D + 'hit', exist_ok=True); F = ['%shit/%02d_%02d_%02d.look' % ((D,) + p + (k,)) for k in range(N)]; cm.run(rooms.enter(*p)[:-1] + ['wide 284', 'look 1', 'run 90'] + sum([['run 1', 'lookshot ' + f] for f in F], []))
    for f in F:
        b = bytearray(open(f, 'rb').read()); b[72:76] = bytes(4); open(f, 'wb').write(b)
    return F
def one(j):
    o, F, k = j; G = []
    for i, f in enumerate(F):
        b = bytearray(open(f, 'rb').read()); g = f.replace('.look', '_k%d.look' % k)
        if k and i == 2: t = np.frombuffer(b, '<i4', 128); x, y = int(t[16]), int(t[17]); b[72:76] = (1).to_bytes(4, 'little'); b[80:96] = np.array([k, x + (30 if k in (1, 2) else 0), y, 1], '<i4').tobytes()
        open(g, 'wb').write(b); G.append(g)
    R = draw(o, G, movie=True); [os.remove(g) for g in G]; return j[1][0], k, [R[g][1] for g in G]
if __name__ == '__main__':
    o = build('hit', (), __import__('ps_var').SRC['app']); Fs = [film(a) for a in RM]
    with mp.get_context('fork').Pool(4) as p: R = {(f, k): v for f, k, v in p.imap_unordered(one, [(o, F, k) for F in Fs for k in (0, 1, 2, 3, 5)])}
    S = Image.new('RGB', (5 * 285, 5 * 174)); g = ImageDraw.Draw(S)
    for i, F in enumerate(Fs):
        _, cl, _ = raw(F[0]); base = R[F[0], 0]; line = []
        for c, k in enumerate((0, 1, 2, 3, 5)):
            v = R[F[0], k]
            if k:
                m = [cmp(b.astype(float), z.astype(float), cl) for b, z in zip(base, v)]; up = [x['up'] for x in m]; w = int(np.argmax(up)); mean = [x['lz'] - x['la'] for x in m]; line.append('%s up %.0f at frame %d, over 60 for %d frames, whole picture +%.1f' % (KIND[k], up[w], w - 2, sum(u > 60 for u in up), max(mean)))
            else: w = 2
            S.paste(Image.fromarray(v[w]), (c * 285, i * 174 + 13)); g.text((c * 285 + 2, i * 174), '%s %s' % (os.path.basename(F[0])[:-8], KIND.get(k, 'none')))
        print(os.path.basename(F[0])[:-8], ' | '.join(line))
    S.save(D + 's_hit.png')
