"""screen_look.py top | link | menu | even | pics outdir - "Screen look" (0.7), the LCD grid and the CRT on both screens.
top:  LookRenderer's own code (looks_draw.py): a room and a menu with each; no GL error, about as bright as without, the pattern where it belongs, the curved CRT's corners dark and the flat one's not, the same after a change of size or a
      new context; and its shader's text is assets/link/screen.js's.
link: the Link page: nothing over it when off; each look over it, as bright, taps landing where they are seen (the CRT's glass is curved), switched while open, a lost context and no WebGL at all leave the plain page.
menu: the same for the menus, picked there; no curve under RetroAchievements' pictures.
even: the light patch by patch and the lines one by one, on a card made up here, at every size the app draws at (look_even.py); a whole picture's light, above, hides what this finds.
pics: both screens in each look, for people to look at. Pictures hold game art: ~/cotm-work or Renders only."""
import io, json, os, re, shutil, sys, tempfile
import numpy as np
from PIL import Image
import cm, linkpage
H = os.path.dirname(os.path.abspath(__file__)); A = H + '/../app/'; bad = []; n = 0
FULL, PICS, KIT = (cm.W + '/t/' + n for n in ('L1.bin', 'all.pic', 't.kit')); SEEN = json.load(open(cm.W + '/t/L1.json'))
def ck(ok, what, more=''):
    global n; n += 1
    if not ok: bad.append(what); print('FAIL', what, more, flush=True)
lin = lambda a: (np.asarray(a).astype(float) / 255) ** 2.2
def shown(new, old): return lin(new).mean() / lin(old).mean()                       # light, as the eye adds a pattern up
def png(pg): return np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
def corner(a): return a[:3, :3].max() < 12 and a[-3:, -3:].max() < 12

def looks(d):
    import looks_draw as L
    r, _, m, w = L.frames(d); return r, m, w
def top():
    import looks_draw as L
    js = open(A + 'assets/link/screen.js', encoding='utf-8').read(); jv = open(A + 'src/com/jack/cotmdual/LookRenderer.java', encoding='utf-8').read()
    a = ''.join(re.findall(r"'((?:[^'\\]|\\.)*)'", re.search(r'var BODY = \[\n(.*?)\]\.join', js, re.S).group(1))); b = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', re.search(r'String SCREEN = HEAD(.*?);\n', jv, re.S).group(1)))
    ck(len(a) > 800 and a == b, 'both screens have the same shader')
    d = tempfile.mkdtemp(prefix='lookt_', dir=cm.W); o = L.build(); room, menu, _ = looks(d); size = (1920, 1080); ALL = ('fx', 'water')
    try:
        plain, e = L.draw([room, menu], size, 1, 1, ALL, 45, o); ck(not e, 'plain: GL', e)
        for k in ('lcd', 'crt', 'crtflat'):
            r, e = L.draw([room, menu], size, 1, 1, ALL + (k,), 45, o); ck(not e, k + ': GL', e)
            for i, w in enumerate(('room', 'menu')):
                p, q = np.array(plain[i][1]), np.array(r[i][1]); s = shown(q, p); ck(.8 < s < 1.15, f'{k} {w}: as bright', round(s, 3)); print(k, w, 'light %.2f' % s)
                g, g0 = (lin(x[:, 900:1020]).mean((1, 2)) for x in (q, p)); f, base = (np.abs(np.fft.rfft(x - x.mean())) for x in (g, g0)); ck(f[160] > 4 * base[160] and f[160] > .03 * g.sum(), f'{k} {w}: a line for each of the 160', (f[160].round(1), base[160].round(1), g.sum().round(1))); print('  lines %.2f of the light' % (f[160] / g.sum()))
            c = [x[3:9, 3:9].max() + x[-9:-3, 3:9].max() for x in (np.array(r[0][1]), np.array(plain[0][1]))]; ck(c[1] > 20 and (c[0] < 12) == (k == 'crt'), k + ': corners', c)
            r2, e = L.draw([room], size, 1, 1, ALL + (k, 'resize'), 45, o); ck(not e, k + ' resized: GL', e); ck(np.abs(np.array(r2[0][1]).astype(int) - np.array(r[0][1]).astype(int)).max() == 0, k + ': the same after a change of size')
            r2, e = L.draw([menu, room], size, 0, 0, (k, 'context'), 5, o); ck(not e, k + ' new contexts: GL', e); ck(np.array(r2[1][1]).mean() > 10, k + ': there after a new context')
            r2, e = L.draw([room], (426, 240), 0, 0, (k,), 5, o); r3, _ = L.draw([room], (426, 240), 0, 0, (), 5, o)
            if k == 'lcd': ck(np.abs(np.array(r2[0][1]).astype(int) - np.array(r3[0][1]).astype(int)).max() <= 1, 'lcd: no pattern where a game pixel is 1.5 of the screen\'s')
    finally: shutil.rmtree(d); shutil.rmtree(o)

VIS = "(function(){var s=document.getElementById('screen');if(!s||getComputedStyle(s).display==='none')return null;var a=s.getBoundingClientRect(),b=document.getElementById('c').getBoundingClientRect();return [Math.abs(a.left-b.left)+Math.abs(a.top-b.top)+Math.abs(a.width-b.width)+Math.abs(a.height-b.height),s.width,s.height,getComputedStyle(s).pointerEvents];})()"
def seen_at(pg, x, y):
    """where on the curved glass (0..1) the canvas's own point x, y is seen, by the shader's sums and not by CotmScreen.from"""
    x, y = x * 2 - 1, y * 2 - 1; u, v = x, y
    for _ in range(40): u, v = x / (1 + .028 * v * v), y / (1 + .045 * u * u)
    return u / 2 + .5, v / 2 + .5
def link():
    for name, size, dpr in (('thor', (620, 540), 2), ('duo', (675, 776), 1), ('small', (300, 260), 1)):
        with linkpage.page(FULL, SEEN, PICS, size, dpr, kit=KIT) as pg:
            ck(pg.evaluate(VIS) is None, name + ': nothing over it when off'); pg.wait_for_timeout(200); p = png(pg)
            # small, without a pattern: only the softening shows, 1.49 with the frame of 0.18 and 1.65 with the finer chain of 0.19; a pattern gives 3 and up
            for k in ('lcd', 'crtflat', 'crt'):                                         # duo is at 2 to 1, where a look has a third of its strength and the grid is faint (it had no line left there before 'even' was held, only 8% more light)
                pg.evaluate("onScreen('%s')" % k); pg.wait_for_timeout(250); v = pg.evaluate(VIS); q = png(pg); ck(v and v[0] < .01 and v[3] == 'none', f'{name} {k}: over the canvas, takes no touches', v)
                s = shown(q, p); ck(.78 < s < 1.15, f'{name} {k}: as bright', round(s, 3)); print(name, k, 'light %.2f' % s); m = np.abs(q.astype(int) - p).mean(); print('  differs by %.2f' % m); ck(m > (2 if (name, k) == ('duo', 'lcd') else 4) if name != 'small' or k == 'crt' else m < 2.2, f'{name} {k}: seen, but for a pattern where there is no room for one', round(m, 2)); ck((pg.evaluate('CotmScreen.from(.9,.9)') != [.9, .9]) == (k == 'crt'), f'{name} {k}: curved or not')
            # taps: the pull tab, from where it is seen, and just beside it
            W, H_ = pg.evaluate('__cm.size()'); c = pg.evaluate("(function(){var r=document.getElementById('c').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")
            pg.evaluate("window.__p=null;document.getElementById('c').addEventListener('pointerdown',function(e){window.__p=[e.clientX,e.clientY];},true)")
            t = [b for b in pg.evaluate('__cm.buttons()') if b['label'] == 'PULL'][0]; u, v = seen_at(pg, (t['x'] + t['w'] / 2) / W, (t['y'] + t['h'] / 2) / H_); pg.mouse.click(c[0] + u * c[2], c[1] + v * c[3]); pg.wait_for_timeout(450); ck(pg.evaluate('__cm.drawer()')['t'] == 1, name + ': the pull tab, under the CRT')
            for lab in ('Status', 'Drops'):                                     # the tabs in the top right corner, where the glass bends most: their edges
                t = [b for b in pg.evaluate('__cm.buttons()') if b['label'] == lab][0]; u, v = seen_at(pg, (t['x'] + t['w'] - 1.5) / W, (t['y'] + t['h'] - 1.5) / H_); pg.mouse.click(c[0] + u * c[2], c[1] + v * c[3]); pg.wait_for_timeout(150); ck(pg.evaluate('__cm.tab()') == lab.lower(), f'{name}: {lab}, at its corner')
            pg.evaluate("window.__l=document.getElementById('screen').getContext('webgl').getExtension('WEBGL_lose_context');__l.loseContext()"); pg.wait_for_timeout(300); ck(pg.evaluate(VIS) is None and pg.evaluate('CotmScreen.from(.9,.9)') == [.9, .9], name + ': a lost context leaves the page')
            pg.evaluate('__l.restoreContext()'); pg.wait_for_timeout(400); ck(pg.evaluate(VIS) is not None and corner(png(pg)), name + ': and it comes back')
            pg.evaluate("onScreen('off')"); ck(pg.evaluate(VIS) is None, name + ': off again'); err = [e for e in pg.errors if 'CONTEXT_LOST' not in e and 'GPU stall' not in e]; ck(not err, name + ': errors', err[:3])
    with linkpage.page(FULL, SEEN, PICS, (675, 776), 1, kit=KIT, look='crt') as pg: pg.wait_for_timeout(200); ck(pg.evaluate(VIS) is not None, 'kept: there as the page loads')
    with linkpage.page(FULL, SEEN, PICS, (675, 776), 1, kit=KIT, look='crt', init="(function(){var g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t){return /webgl/.test(t)?null:g.apply(this,arguments);};})();") as pg:
        pg.wait_for_timeout(200); ck(pg.evaluate(VIS) is None and png(pg).mean() > 10 and pg.evaluate('CotmScreen.from(.9,.9)') == [.9, .9] and not pg.errors, 'no WebGL: the plain page', pg.errors[:3])

def menu():
    from menupage import browser, menu as open_, go, RA, ACH
    with browser() as b:
        pg = open_(b, mode='pause', kit=KIT, ra=RA, ach=ACH, size=(960, 540), settings={'devUnlock': True}); go(pg, 'Settings', 'Picture', 'Graphics'); ck(pg.evaluate(VIS) is None, 'menu: off'); p = png(pg)
        for k in ('lcd', 'crt', 'crtflat'):
            go(pg, 'Screen look'); pg.wait_for_timeout(200); v = pg.evaluate(VIS); q = png(pg); s = shown(q, p); ck(v and v[0] < .01 and .78 < s < 1.2, f'menu {k}: seen as it is picked', (v, round(s, 3))); print('menu', k, 'light %.2f' % s)
        for _ in range(3): go(pg, 'Screen look')                                   # round to the curved one
        pg.wait_for_timeout(100); ck(pg.evaluate('CotmScreen.kind()') == 2, 'menu: round again'); go(pg, 'Water and shine'); W, H_ = pg.evaluate('__menu.size()'); r = pg.evaluate("(function(){var r=document.getElementById('c').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")
        hs = [h for h in pg.evaluate('__menu.hits()') if h['label'].startswith('Layered depth')]; c0 = len(pg.evaluate('__calls')); u, v = seen_at(pg, (hs[0]['x'] + 1.5) / W, (hs[0]['y'] + 1.5) / H_); pg.mouse.click(r[0] + u * r[2], r[1] + v * r[3]); ck(any(c[:2] == ['set', 'depth'] for c in pg.evaluate('__calls')[c0:]), 'menu: a click at a button\'s corner, under the CRT')
        for _ in range(3): pg.evaluate("pad('back')")
        pic = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='; go(pg, 'Achievements'); pg.wait_for_timeout(200); ck(pg.evaluate('CotmScreen.from(.9,.9)') != [.9, .9], 'no pictures: curved')
        pg.context.close(); ach = dict(ACH, list=[dict(x, badge=pic) for x in ACH['list']], icon=pic); pg = open_(b, mode='pause', kit=KIT, ra=RA, ach=ach, size=(960, 540), settings={'screen': 'crt'}); go(pg, 'Achievements'); pg.wait_for_timeout(300)
        ck(pg.evaluate(VIS) is not None and pg.evaluate('CotmScreen.from(.9,.9)') == [.9, .9], 'pictures over it: no curve'); err = [e for e in pg.errors if 'GPU stall' not in e]; ck(not err, 'menu: errors', err[:3])

def even():
    """each look's light patch by patch, and its lines one by one (look_even.py): LookRenderer's own drawing at every screen's size, and screen.js over every page's"""
    import looks_draw as L, look_even as E, multiprocessing as mp
    from menupage import browser
    d = tempfile.mkdtemp(prefix='lookt_', dir=cm.W); o = L.build(); magic = int(re.search(r'MAGIC = (0x\w+)', open(A + 'src/com/jack/cotmdual/LookRenderer.java', encoding='utf-8').read()).group(1), 16); jobs = []
    try:
        for w in (284, 240):                                                        # WIDE SCREEN's picture, and the GBA's own
            h = np.zeros(128, '<i4'); h[[0, 1, 15]] = magic, w, 512 + w * 640; open(f'{d}/{w}.look', 'wb').write(h.tobytes() + np.dstack([E.card(w, 160), np.full((160, w), 255, np.uint8)]).tobytes())
            jobs += [(s, z, w, k, ()) for s, z in E.SCREENS.items() for k in E.KINDS] + [('Konkr, whole pixels', (960, 640), w, 'lcd', ('integer',)), ('Pocket Duo, Thor', (1920, 1080), w, '', ())]
        with mp.get_context('fork').Pool(6) as P: got = P.map(L._job, [([f'{d}/{w}.look'], z, 0, 0, op + ((k,) if k else ()), 3, o) for _, z, w, k, op in jobs], 1)
        for (s, z, w, k, op), (r, e) in zip(jobs, got):
            x, y, W, H_ = E.place(z, w, 160, bool(op)); p = np.array(r[0][1])[y:y + H_, x:x + W]; ck(not e, f'{s} {w} {k}: GL', e)
            if k: E.judge(ck, s, p, w, 160, k)
            else: E.same(ck, s, p, w, 160)
    finally: shutil.rmtree(d); shutil.rmtree(o)
    PAGES = {'Link, Pocket Duo': (320, 240, 1280, 960), 'Link, Thor': (309, 270, 1236, 1080), 'Link, Konkr': (480, 320, 960, 640), 'Link, Surface Duo': (270, 360, 1350, 1800), 'Link, Pocket S': (426, 240, 2556, 1440), 'Link above': (480, 270, 1920, 1080),
             'menu above': (320, 180, 1920, 1080), 'menu, Pocket Duo below': (256, 192, 1280, 960), 'menu, Thor below': (248, 216, 1240, 1080), 'menu, Konkr': (240, 161, 960, 644), 'menu, Pocket S': (285, 160, 2565, 1440)}      # as the pages lay themselves out there
    with browser() as b: E.pages(ck, b, A + 'assets/link/screen.js', 'CotmScreen', PAGES)

def pics(out):
    import looks_draw as L
    os.makedirs(out, exist_ok=True); d = tempfile.mkdtemp(prefix='lookt_', dir=cm.W); o = L.build(); fs = looks(d)
    for k in ('off', 'lcd', 'crt', 'crtflat'):
        r, e = L.draw(fs, (1920, 1080), 1, 1, ('fx', 'water') + (() if k == 'off' else (k,)), 45, o)
        for nm, im in r: im.save(f'{out}/top_{nm}_{k}.png')
        with linkpage.page(FULL, SEEN, PICS, (620, 540), 2, kit=KIT, look=k) as pg:
            pg.wait_for_timeout(300); pg.screenshot(path=f'{out}/link_map_{k}.png'); pg.evaluate('onDrawer()'); pg.wait_for_timeout(500); pg.evaluate("__cm.setTab('status')"); pg.wait_for_timeout(200); pg.screenshot(path=f'{out}/link_panel_{k}.png')
    from menupage import browser, menu as open_, go
    with browser() as b: pg = open_(b, mode='pause', kit=KIT, size=(960, 540), dpr=2, settings={'screen': 'crt'}); go(pg, 'Settings', 'Picture', 'Graphics'); pg.wait_for_timeout(200); pg.screenshot(path=out + '/menu_crt.png')
    shutil.rmtree(d); shutil.rmtree(o)
if sys.argv[1] == 'pics': pics(sys.argv[2])
else: {'top': top, 'link': link, 'menu': menu, 'even': even}[sys.argv[1]](); print('screen_look', sys.argv[1], n, 'checks', 'PASS' if not bad else '%d FAILED' % len(bad)); sys.exit(bool(bad))
