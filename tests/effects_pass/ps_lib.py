"""The app's LookRenderer over captured looks: each spot's picture before and after the grid, averaged in light over whole game pixels. A copy can have parts changed (patches)."""
import sys, os, json, base64, subprocess, tempfile, shutil
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, T); sys.dont_write_bytecode = True
import cm, looks_draw as LD, numpy as np
D = cm.W + '/pass24/'; HERE = os.path.dirname(os.path.abspath(__file__))
ON = ('fx', 'water', 'lcd'); K = 6
OLD = D + 'LookRenderer_010.java'                       # 0.10's own file, the 'before' every copy is made from
def build(name, patches=(), src=None):
    o = D + 'b_' + name; shutil.rmtree(o, ignore_errors=True); os.makedirs(o); subprocess.run([sys.executable, T + '/looks/mkstub.py', o + '/src'], check=True); os.makedirs(o + '/my')
    t = open(src or OLD, encoding='utf-8').read(); x = open(LD.SRC + 'LookFx.java', encoding='utf-8').read()
    for a, b in patches:
        n = t.count(a), x.count(a); assert sorted(n) == [0, 1], (name, a, n)
        if n[0]: t = t.replace(a, b)
        else: x = x.replace(a, b)
    open(o + '/my/LookRenderer.java', 'w', encoding='utf-8').write(t); open(o + '/my/LookFx.java', 'w', encoding='utf-8').write(x)
    lr = open(T + '/looks/LookRun.java', encoding='utf-8').read(); assert lr.count('k < times - 3') == 1; open(o + '/my/LookRun.java', 'w', encoding='utf-8').write(lr.replace('k < times - 3', 'k < times - 1'))
    fs = [os.path.join(d, f) for d, _, l in os.walk(o + '/src') for f in l] + [o + '/my/LookRenderer.java', o + '/my/LookFx.java'] + [LD.SRC + n for n in ('FrameQueue.java',)] + [o + '/my/LookRun.java']
    subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', o + '/c'] + fs, check=True); return o
PAGE = open(T + '/looks/replay.html', encoding='utf-8').read().replace("if (n === 'SHOT') return c[0];", "if (n === 'bindFramebuffer' && c[1]) LAST = c[1];\n  if (n === 'SHOT') return c[0];").replace('</script></body>', '''
let LAST = 0;
const SQ = new Float32Array(256); for (let i = 0; i < 256; i++) SQ[i] = i * i;
function avg(k) { const W = cv.width, H = cv.height, w = W / k, h = H / k, p = new Uint8Array(W * H * 4), s = new Float32Array(w * h * 3), o = new Uint8Array(w * h * 3);
  gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, p);
  for (let y = 0; y < H; y++) { const r = (h - 1 - (y / k | 0)) * w; for (let x = 0, i = y * W * 4; x < W; x++, i += 4) { const j = (r + (x / k | 0)) * 3; s[j] += SQ[p[i]]; s[j + 1] += SQ[p[i + 1]]; s[j + 2] += SQ[p[i + 2]]; } }
  for (let i = 0; i < s.length; i++) o[i] = Math.min(255, Math.round(Math.sqrt(s[i] / k / k)));
  let b = ''; for (let i = 0; i < o.length; i += 8192) b += String.fromCharCode.apply(null, o.subarray(i, i + 8192)); return btoa(b); }
function both(k, grid) { gl.bindFramebuffer(gl.FRAMEBUFFER, null); const a = avg(k); if (!grid) return [a, a]; gl.bindFramebuffer(gl.FRAMEBUFFER, O[LAST]); const b = avg(k); gl.bindFramebuffer(gl.FRAMEBUFFER, null); return [b, a]; }
</script></body>''')
def width(f): t = np.fromfile(f, '<i4', 4); return int(t[1] - 2 * t[2])
def draw(o, files, opts=ON, light=1, depth=1, settle=60, keep=None, movie=False):
    """{file: (lit, lit with grid)} as uint8 160 x w x 3; all files as wide as each other. keep(name, png) gets the full picture."""
    from playwright.sync_api import sync_playwright
    if not files: return {}
    w = width(files[0]); log = '%s/calls%d.jsonl' % (o, os.getpid()); size = (w * K, 160 * K); R = {}; page = '%s/p%d.html' % (o, os.getpid()); open(page, 'w', encoding='utf-8').write(PAGE); at = 0
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        for i in range(0, len(files), 24 if not movie else 9999):
            part = files[i:i + 24] if not movie else files; pg = b.new_page(); pg.goto('file://' + page); assert pg.evaluate('([w, h]) => init(w, h)', list(size))
            subprocess.run(['java', '-Xmx400m', '-cp', o + '/c', 'com.jack.cotmdual.LookRun', log, '%dx%d' % size, str(light), str(depth), str(settle), *opts, *(['movie'] if movie else []), *part], check=True, stdout=subprocess.DEVNULL); buf = []; k = 0
            for l in open(log):
                buf.append(l)
                if l.startswith('["SHOT"'):
                    n = pg.evaluate('l => feed(l)', buf); buf = []; a = pg.evaluate('([k, g]) => both(k, g)', [K, 'lcd' in opts]); R[part[k]] = tuple(np.frombuffer(base64.b64decode(s), np.uint8).reshape(160, w, 3) for s in a)
                    if keep: keep(part[k], pg.evaluate('grab()'))
                    k += 1
            e = pg.evaluate('errs'); assert not e, e; pg.close()
        b.close()
    os.remove(log); os.remove(page); return R
def raw(f):
    v, t = LD.look(f); p = t[2]; g = v[0, :, p:v.shape[2] - p]; return g[..., :3].astype(float), g[..., 3] >> 5, t
lum = lambda a: a @ np.array([.299, .587, .114])
BY, BX = 12, 16
def cmp(a, z, cl):
    """z against the game's a, 0-255, blocks of 16 x 12 game pixels, the HUD's pixels left out. The limits are the DS Castlevanias' (Dec 24)."""
    la, lz = lum(a), lum(z); wd = cl < 6; h, w = la.shape; ox = w % BX // 2; hh = h // BY * BY; ww = w // BX * BX
    cut = lambda v: v[:hh, ox:ox + ww].reshape(hh // BY, BY, ww // BX, BX)
    n = cut(wd.astype(float)).sum((1, 3)); g = lambda v: cut(v * wd).sum((1, 3)) / np.maximum(n, 1); ok = n >= 96
    d = np.where(ok, g(lz) - g(la), 0); s = lambda v: np.sqrt(np.maximum(0, g(v * v) - g(v) ** 2)); sa, sz = s(la), s(lz); m = ok & (sa > 8)
    A, Z = la[wd], lz[wd]; dk = A < 24; pt = lambda i: [int(x) for x in np.unravel_index(i, d.shape)]; q = np.where(m, sz / np.maximum(sa, 1), 9)
    ca = a[wd].mean(0); cz = z[wd].mean(0); ca = ca / max(1, ca.mean()); cz = cz / max(1, cz.mean())
    return dict(la=A.mean(), lz=Z.mean(), up=d.max(), upat=pt(d.argmax()), dn=d.min(), dnat=pt(d.argmin()), wash=np.percentile(Z, 5) - np.percentile(A, 5), lift=(Z - A)[dk].mean() if dk.sum() > 200 else 0,
        white=((z[wd].min(1) > 215).mean() - (a[wd].min(1) > 215).mean()) * 100, crush=((Z < 10) & (A >= 48)).mean() * 100, det=float(sz[m].mean() / sa[m].mean()) if m.sum() > 4 else 1.,
        lost=float((q < .5).sum() / max(1, ok.sum()) * 100), lostat=pt(q.argmin()), red=(cz - ca)[0], green=(cz - ca)[1], blue=(cz - ca)[2])
def edges(a, z, mask):
    from scipy import ndimage
    L, n = ndimage.label(mask); out = []
    for i, sl in enumerate(ndimage.find_objects(L)):
        big = tuple(slice(max(0, s.start - 3), s.stop + 3) for s in sl); m = L[big] == i + 1; k = int(m.sum())
        if k < 60 or k > 9000: continue
        r = ndimage.binary_dilation(m, iterations=3) & ~mask[big]
        if r.sum() < 30: continue
        f = lambda v: float(np.linalg.norm(v[big][m].mean(0) - v[big][r].mean(0))); q = lambda v: float((v[big][m].min(1) > 215).mean() * 100)
        out.append((f(a), f(z), k, int(sl[1].start), int(sl[0].start), q(z) - q(a), float(lum(z[big][m]).mean() - lum(a[big][m]).mean())))
    return out
def grid_of(ramp): return lambda v: np.stack([np.interp(v[..., c], np.arange(256), ramp[:, c]) for c in range(3)], -1)
def groups(files, n):
    W = {}
    for f in files: W.setdefault(width(f), []).append(f)
    return [g[i::m] for g in W.values() for m in [(len(g) + n - 1) // n] for i in range(m)]     # never one room's looks after each other: its trails would carry over
