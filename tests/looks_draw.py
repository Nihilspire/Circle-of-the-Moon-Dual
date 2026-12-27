"""looks_draw.py outdir WxH light depth [stretch|integer|context|fx|water|movie|lcd|crt|crtflat] a.look ... - the pictures LookRenderer makes: its own Java runs on
the desktop against a GL that writes the calls down (looks/mkstub.py, LookRun.java), and headless Chromium runs them again in WebGL (looks/replay.html). Pictures
hold game art: ~/cotm-work or Renders only.
looks_draw.py test - what must hold: all off, the picture is the game's to the bit; the HUD and what isn't a room stay as they are with them on; no GL error; a fade stays dark.
looks_draw.py testfx - the same with hits and water on; each thing that can happen in a frame shows, near where it happened, not over the HUD."""
import base64, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image
import io, cm
H = os.path.dirname(os.path.abspath(__file__)); SRC = H + '/../app/src/com/jack/cotmdual/'
def build():
    o = tempfile.mkdtemp(prefix='looks_', dir=cm.W); subprocess.run([sys.executable, H + '/looks/mkstub.py', o + '/src'], check=True)
    fs = [os.path.join(d, f) for d, _, l in os.walk(o + '/src') for f in l] + [SRC + 'LookRenderer.java', SRC + 'LookFx.java', SRC + 'FrameQueue.java', H + '/looks/LookRun.java']
    subprocess.run(['javac', '-nowarn', '-d', o + '/c'] + fs, check=True); return o
def shot(pg):
    s = pg.evaluate('grab()'); assert len(s) > 1000, 'no picture: %r, canvas %s, errors %s' % (s[:40], pg.evaluate('[cv.width, cv.height]'), pg.evaluate('errs')); return s
def draw(files, size=(1920, 1080), light=1, depth=1, opts=(), settle=60, o=None):
    """[(name, picture)] of the files, and the GL errors"""
    from playwright.sync_api import sync_playwright
    o = o or build(); log = o + '/calls%d.jsonl' % os.getpid(); out = []
    subprocess.run(['java', '-cp', o + '/c', 'com.jack.cotmdual.LookRun', log, '%dx%d' % size, str(light), str(depth), str(settle), *opts, *files], check=True, stdout=subprocess.DEVNULL)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader']); pg = b.new_page(); pg.goto('file://' + H + '/looks/replay.html')
        assert pg.evaluate('([w, h]) => init(w, h)', list(size)), 'no WebGL'; buf = []
        for l in open(log):
            buf.append(l)
            if l.startswith('["SHOT"'): n = pg.evaluate('l => feed(l)', buf); buf = []; out.append((n, Image.open(io.BytesIO(base64.b64decode(shot(pg)))).convert('RGB')))
        errs = pg.evaluate('errs'); b.close()
    os.remove(log); return out, errs
def look(f):
    """its pictures and its header (native/gbacore.h gba_look)"""
    b = open(f, 'rb').read(); t = np.frombuffer(b, '<i4', 128); n = 3 if t[8] else 1; return np.frombuffer(b, np.uint8, n * 160 * t[1] * 4, 512).reshape(n, 160, t[1], 4), t
def frames(d):
    """a room, a one-screen room, the pause screen, the Waterway"""
    import rooms; e = rooms.enter
    cm.run(['wide 284', 'look 1'] + e(6, 1) + ['lookshot %s/room.look' % d] + e(3, 5) + ['run 60', 'lookshot %s/two.look' % d, 'run 8 T', 'run 60', 'lookshot %s/menu.look' % d] + e(10, 3) + ['run 60', 'lookshot %s/water.look' % d])
    return [d + '/%s.look' % n for n in ('room', 'two', 'menu', 'water')]
def test():
    import shutil; d = tempfile.mkdtemp(prefix='lookt_', dir=cm.W); bad = []; fs = frames(d); o = build()
    v, t = look(fs[0]); f = bytearray(open(fs[0], 'rb').read()); a = np.frombuffer(f, np.uint8, v.size).reshape(v.shape).copy(); a[..., :3] //= 6; open(d + '/fade.look', 'wb').write(bytes(f[:512]) + a.tobytes() + bytes(f[512 + v.size:]))
    assert [int(look(x)[1][8]) for x in fs] == [1, 1, 0, 1], 'rooms and the pause screen'
    def same(n, im, f, only=None):
        v, t = look(f); p = t[2]; w = v.shape[2]; g = v[0, :, p:w - p]; W = g.shape[1]; sx = im.shape[1] // W; m = im[sx // 2::sx, sx // 2::sx]; e = np.abs(m.astype(int) - g[..., :3]).max(2) > 0
        if only: e &= (g[..., 3] >> 5) == 6
        print(n, 'room' if t[8] else 'not a room', 'pixels that differ', int(e.sum())); bad.append(e.sum())
    for f, n in zip(fs, ('room', 'one screen', 'menu', 'water')):
        v, t = look(f); W = int(v.shape[2] - 2 * t[2]); size = (W * 3, 480)
        r, e = draw([f], size, 0, 0, o=o); same('off ' + n, np.array(r[0][1]), f); bad += e
        r, e = draw([f], size, 1, 1, o=o); same('on, HUD ' + n, np.array(r[0][1]), f, only=bool(t[8])); bad += e
        if t[8]: c = np.array(r[0][1]).astype(int); g = np.repeat(np.repeat(v[0, :, t[2]:t[2] + W, :3], 3, 0), 3, 1); print('  lit: mean', c.mean().round(1), 'was', g.mean().round(1)); bad.append(np.abs(c - g).mean() < 3)
    r, e = draw([fs[0], d + '/fade.look', fs[2], fs[1]], (852, 480), 1, 1, ('context',), 5, o); m = [np.array(i).mean() for _, i in r]; print('room, its fade, menu, room again in new contexts: mean', [round(x, 1) for x in m]); bad += e + [m[1] > m[0] * .45]
    f = bytearray(open(fs[0], 'rb').read()); f[28:32] = (255).to_bytes(4, 'little'); open(d + '/flash.look', 'wb').write(f)          # a flash mustn't leave the room darker
    m = [np.array(draw([fs[0], x] + [fs[0]] * 40, (852, 480), 1, 1, ('movie',), 60, o)[0][-1][1]).mean() for x in (fs[0], d + '/flash.look')]; print('room, and 40 frames after a flash: mean', [round(x, 2) for x in m]); bad.append(abs(m[1] / m[0] - 1) > .01)
    r, e = draw([fs[0], fs[2], fs[1]], (1240, 1080), 1, 1, ('integer',), 5, o); bad += e; print('errors', [x for x in bad if isinstance(x, str)])
    shutil.rmtree(o); shutil.rmtree(d); return any(bool(x) for x in bad)
def _job(j): return draw(*j)
def testfx():
    import shutil, multiprocessing as mp; d = tempfile.mkdtemp(prefix='lookt_', dir=cm.W); bad = []; o = build(); ALL = ('fx', 'water'); f, two, menu, water = frames(d)
    def ck(ok, what): print('ok  ' if ok else 'FAIL', what); bad.append(not ok)
    def px(im, w): a = np.array(im).astype(int); s = a.shape[1] // w; return a[s // 2::s, s // 2::s]
    v, t = look(f); p = t[2]; W = int(v.shape[2] - 2 * p); hud = (v[0, :, p:p + W, 3] >> 5 == 6) & (v[0, :, p:p + W, 3] & 2 == 0); flat = v[0, :, p:p + W, :3].astype(int); size = (W * 3, 480); ck(t[8] and hud.sum() > 1000, 'a room with a HUD (%d pixels)' % hud.sum())
    b = bytearray(open(f, 'rb').read()); h = np.frombuffer(b, '<i4', 128).copy(); base = d + '/base.look'; h[18] = 0; open(base, 'wb').write(h.tobytes() + bytes(b[512:]))
    KINDS = (1, 'a hit', 1), (2, 'an enemy down', 1), (3, 'Nathan hurt', 1), (4, 'something gained', 3), (5, 'MP spent', 1), (6, 'a DSS spell', 1), (6, 'another spell', 2); jobs = {}
    jobs['all'] = [f, menu, water], size, 1, 1, ALL, 45, o; jobs['dry'] = [water], size, 1, 1, ('fx',), 45, o; jobs['still'] = [base] * 4, size, 1, 1, ALL + ('movie',), 30, o; jobs['off'] = [f, water], size, 0, 0, (), 5, o
    for i, (kind, _, how) in enumerate(KINDS):
        g = h.copy(); g[18] = 1; g[20:24] = kind, h[3] + 150, h[4] + 100, how; open(d + '/ev%d.look' % i, 'wb').write(g.tobytes() + bytes(b[512:])); jobs[i] = [base, d + '/ev%d.look' % i, base, base], size, 1, 1, ALL + ('movie',), 30, o
    for n, c in ('wing', (239, 16, 16)), ('flame', (255, 165, 33)):          # a sprite there for one frame: red wings leave nothing behind, fire does
        a = np.frombuffer(b, np.uint8, v.size, 512).reshape(v.shape).copy(); a[0, 90:106, p + 140:p + 156] = (*c, 3 << 5); open(d + '/%s.look' % n, 'wb').write(h.tobytes() + a.tobytes() + bytes(b[512 + v.size:])); jobs[n] = [base, d + '/%s.look' % n, base, base], size, 1, 1, ALL + ('movie',), 30, o
    with mp.get_context('fork').Pool(6) as P: got = dict(zip(jobs, P.map(_job, jobs.values(), 1)))
    r, e = got['all']; m = px(r[0][1], W); bad.extend(e); ck(not (np.abs(m - flat).max(2) > 0)[hud].any(), 'the HUD is exact'); u, s = look(menu); g = u[0, :, s[2]:u.shape[2] - s[2], :3]
    w3 = np.array(r[1][1]).astype(int); k = min(size[0] / g.shape[1], 3); x0 = (size[0] - g.shape[1] * k) / 2; ys = ((np.arange(160) + .5) * k).astype(int); xs = (x0 + (np.arange(g.shape[1]) + .5) * k).astype(int); ck(s[8] == 0 and np.abs(w3[ys][:, xs] - g).max() == 0, 'the pause screen is flat and exact')
    dry, e = got['dry']; bad.extend(e); wet = look(water)[0][0, :, p:p + W, 3]; wet = (wet & 1 == 1) & (wet >> 5 != 6); c = np.abs(px(r[2][1], W) - px(dry[0][1], W)).max(2) > 6; ck(wet.sum() > 300 and c[wet].mean() > .2, 'water: %d pixels, %.0f%% of them differ with it on' % (wet.sum(), c[wet].mean() * 100))
    r, e = got['still']; still = [px(i, W) for _, i in r]; bad.extend(e); seen = []
    for i, (kind, name, _) in enumerate(KINDS):
        r, e = got[i]; bad.extend(e); m = [px(x, W) for _, x in r]; c = np.abs(m[3] - m[0]).max(2) > 24; y, x = np.nonzero(c); seen.append(m[3]); ck(not (np.abs(m[3] - still[3]).max(2) > 0)[hud].any(), name + ': not over the HUD')
        ck(len(x) > 40 and abs(np.median(x) - 150) < 45 and abs(np.median(y) - 85) < 45, '%s shows (%d pixels) where it is' % (name, len(x)))
    left = {}
    for n in ('wing', 'flame'): r, e = got[n]; bad.extend(e); left[n] = int(np.abs(px(r[2][1], W) - still[2]).max())
    ck(left['wing'] <= 4 and left['flame'] > 24, 'red wings leave no trail (%d), fire does (%d)' % (left['wing'], left['flame']))
    ck(np.abs(seen[5] - seen[6]).max() > 40, 'two spells, two colours'); r, e = got['off']; bad.extend(e); ck(np.abs(px(r[0][1], W) - flat).max() == 0, "all off: the game's own picture")
    shutil.rmtree(o); shutil.rmtree(d); print('errors', [x for x in bad if isinstance(x, str)]); return any(bool(x) for x in bad)
if __name__ == '__main__':
    if sys.argv[1] in ('test', 'testfx'): r = {'test': test, 'testfx': testfx}[sys.argv[1]](); print('FAILED' if r else 'PASS'); sys.exit(r)
    out, size, light, depth = sys.argv[1], tuple(map(int, sys.argv[2].split('x'))), *map(float, sys.argv[3:5]); r = sys.argv[5:]; os.makedirs(out, exist_ok=True)
    opts = [x for x in r if x in ('stretch', 'integer', 'context', 'fx', 'water', 'movie', 'lcd', 'crt', 'crtflat')]; ps, e = draw([x for x in r if x not in opts], size, light, depth, opts)
    for n, i in ps: i.save('%s/%s.png' % (out, n))
    print(len(ps), 'pictures', e[:4])
