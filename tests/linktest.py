"""linktest.py - the Link page's tabs, end card and tour, in headless Chromium with real touches.
    python3 tests/linktest.py door|drops|tabs|frames|following|end|panel|tour|drawer|night [size's name]      (needs drive.c dumps in ~/cotm-work/t: L1.bin/json, L2.bin, all.pic, t.kit)
Pictures hold game art: they go to ~/cotm-work/lshots and stay on this computer."""
import json, os, sys
import cm, linkpage
W = cm.W; OUT = W + '/lshots'; os.makedirs(OUT, exist_ok=True)
SEEN = json.load(open(W + '/t/L1.json')); FULL, EARLY, PICS, KIT = (W + '/t/' + n for n in ('L1.bin', 'L2.bin', 'all.pic', 't.kit'))
bad = []; n = 0; ONLY = sys.argv[2] if len(sys.argv) > 2 else ''
def ok(what, good, more=''):
    global n; n += 1
    if not good: bad.append(what); print('FAIL', what, more)
def buttons(pg): return pg.evaluate('__cm.buttons()')
def at(pg, x, y):
    k = pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [r.width/c.width,r.height/c.height,r.left,r.top]})()")
    return x * k[0] + k[2], y * k[1] + k[3]
def spot(pg, label):
    b = [b for b in buttons(pg) if b['label'] == label]
    return at(pg, b[0]['x'] + b[0]['w'] / 2, b[0]['y'] + b[0]['h'] / 2) if b else None
class Fingers:
    """touches through the browser's own input, as a finger's arrive"""
    def __init__(s, pg): s.pg = pg; s.c = pg.context.new_cdp_session(pg); s.c.send('Emulation.setTouchEmulationEnabled', {'enabled': True, 'maxTouchPoints': 5})
    def send(s, kind, pts): s.c.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': p[0], 'y': p[1], 'id': i} for i, p in enumerate(pts)]})
    def tap(s, p): s.send('touchStart', [p]); s.send('touchEnd', [])
    def stroke(s, pts):
        s.send('touchStart', [pts[0]])
        for p in pts[1:]: s.send('touchMove', [p])
        s.send('touchEnd', [])
    def press(s, label, wait=330):
        p = spot(s.pg, label); ok('button ' + label, p is not None, [b['label'] for b in buttons(s.pg)])
        if p: s.tap(p); s.pg.wait_for_timeout(wait)
q = lambda pg: pg.evaluate('__cm.quiet()')
hall = lambda pg: pg.evaluate("JSON.parse(localStorage.getItem('cm.hall')||'[]')")
FLAG = "__ew[0x25374+(0xBC>>3)]"
def ending(pg):
    pg.evaluate(FLAG + '&=~(1<<(0xBC&7))'); pg.wait_for_timeout(300); pg.evaluate(FLAG + '|=1<<(0xBC&7)'); pg.wait_for_timeout(300)
    pg.evaluate('__ew[0x25846]=1'); pg.wait_for_timeout(900)
def scribble(pg):
    s = q(pg)['sig']; return [at(pg, s['x'] + s['w'] * (0.2 + 0.05 * i), s['y'] + s['h'] * (0.4 + 0.15 * (i % 2))) for i in range(12)]

def tabs():
    for name, size, dump in (('small', (256, 240), FULL), ('thor', (310, 290), FULL), ('wide', (1080, 480), EARLY), ('tall', (540, 1200), EARLY), ('duo', (675, 776), FULL)):
        if ONLY not in ('', name): continue
        with linkpage.page(dump, SEEN, PICS, size, 1, kit=KIT) as pg:
            f = Fingers(pg)
            pg.screenshot(path=f'{OUT}/{name}_map.png'); f.press('PULL', 400); ok(name + ' opens', pg.evaluate('__cm.drawer()')['t'] == 1)
            for t in ('Drops', 'Quest', 'Cards', 'Status'):
                f.press(t, 200); ok(f'{name} {t} tab', pg.evaluate('__cm.tab()') == t.lower()); pg.screenshot(path=f'{OUT}/{name}_{t}.png')
            if name == 'duo':
                f.press('Drops', 200); f.press('Track', 200); ok('track', pg.evaluate("__calls.some(function(c){return c[0]==='target'})"))
            ok(name + ' errors', not pg.errors, pg.errors[:3])

def end(panel=False):
    """the card, the big field, SAVE, sign again, double taps, a palm, BACK, the app folding it; panel: SINGLE SCREEN, with the small box"""
    for name, size, whole in ((('panel', (494, 554), (944, 554)), ('duopanel', (741, 948), (1875, 925))) if panel else (('thor', (310, 290), (310, 290)), ('duo', (675, 776), (675, 776)), ('side', (266, 561), (944, 554)))):
        if ONLY not in ('', name): continue
        with linkpage.page(FULL, SEEN, PICS, size, 1, kit=KIT) as pg:
            f = Fingers(pg); go = lambda s, w=330: (pg.set_viewport_size({'width': s[0], 'height': s[1]}), pg.wait_for_timeout(w))
            pg.evaluate("Native.panelFull=function(o){__calls.push(['full',o]);};Native.panelCompact=function(o){__calls.push(['small',o]);};Native.panelOn=function(){return %s;}" % ('true' if panel else 'false'))
            calls = lambda: pg.evaluate("__calls.splice(0)")
            ending(pg); s = q(pg); ok(name + ' card', s['report'] and not s['pad'] and not s['closed'], s); pg.screenshot(path=f'{OUT}/end_{name}_1card.png')
            # nothing is drawn on the small field; a stroke begun on it opens the big one as the finger lifts
            p = scribble(pg); f.stroke(p[:4]); pg.wait_for_timeout(50); s = q(pg)
            ok(name + ' opens', s['pad'] and s['ink'] == 0, s); ok(name + ' asks for the screen', calls() == [['full', True]]); go(whole)
            pg.screenshot(path=f'{OUT}/end_{name}_2pad.png'); f.press('Save'); ok(name + ' save with no ink does nothing', q(pg)['pad'] and not hall(pg))
            # the palm: a second finger neither draws nor presses
            p = scribble(pg); sv = spot(pg, 'Save'); f.send('touchStart', [p[0]]); f.send('touchStart', [p[0], sv]); f.send('touchMove', [p[3], sv]); f.send('touchEnd', [p[3]]); f.send('touchEnd', [])
            pg.wait_for_timeout(50); s = q(pg); ok(name + ' palm', s['pad'] and s['ink'] == 1 and not hall(pg), s)
            f.press('Clear'); ok(name + ' clear', q(pg)['ink'] == 0)
            f.stroke(scribble(pg)); pg.wait_for_timeout(30); pg.screenshot(path=f'{OUT}/end_{name}_3ink.png')
            f.press('Back', 40); s = q(pg); ok(name + ' back keeps the ink', not s['pad'] and s['ink'] == 1 and not hall(pg)); calls(); go(size)
            pg.screenshot(path=f'{OUT}/end_{name}_4back.png'); f.press('Signature', 40); go(whole)
            pg.evaluate('onPadShut()'); go(size); s = q(pg); ok(name + ' folded by the app', not s['pad'] and s['ink'] == 1)
            f.press('Signature', 40); go(whole); calls(); f.stroke(scribble(pg))
            sv = spot(pg, 'Save'); f.tap(sv); f.tap(sv); pg.wait_for_timeout(40)      # straight after a stroke, and twice
            s = q(pg); h = hall(pg); ok(name + ' saved once', len(h) == 1 and h[0]['sig'].startswith('data:image/png') and not s['closed'], (len(h), s))
            if panel:
                ok(name + ' small box', s['small'] and not s['pad'], s); ok(name + ' asks for the box', calls() == [['small', True]]); go((222, 166)); pg.screenshot(path=f'{OUT}/end_{name}_5small.png')
                f.press('Card', 40); ok(name + ' box to card', not q(pg)['small'] and calls() == [['small', False]])
            else: ok(name + ' to the card', not s['pad'] and calls() == [['full', False]])
            go(size); pg.screenshot(path=f'{OUT}/end_{name}_6signed.png')
            f.press('Sign again', 40); go(whole); f.stroke(scribble(pg)); f.press('Save', 40); go((222, 166) if panel else size); ok(name + ' signed again: one card', len(hall(pg)) == 1)
            if panel: f.press('Card', 40); go(size)
            f.press('Close'); ok(name + ' closed', q(pg)['closed']); pg.screenshot(path=f'{OUT}/end_{name}_7closed.png')
            f.press('End card'); ok(name + ' comes back', not q(pg)['closed'])
            f.press('Close'); pg.evaluate('__ew[0x25846]=0'); pg.wait_for_timeout(600); f.press('PULL', 400); f.press('Quest', 150); ok(name + ' tabs after it', pg.evaluate('__cm.tab()') == 'quest')
            for kind in ('Signature',):                                              # the game quit with the field up: the app gets its page back
                pg.evaluate('__ew[0x25846]=1'); pg.wait_for_timeout(700); f.press('End card'); f.press(kind); calls(); pg.evaluate('__run=false'); pg.wait_for_timeout(300)
                s = q(pg); ok(name + ' quit', not s['pad'] and not s['report'] and ['full', False] in calls(), s)
            ok(name + ' errors', not pg.errors, pg.errors[:3])

def tour():
    with linkpage.page(FULL, SEEN, PICS, (675, 776), 1, tour=True, kit=KIT) as pg:
        f = Fingers(pg); pg.wait_for_timeout(4500); steps = 0
        for i in range(20):
            b = [b['label'] for b in buttons(pg) if b['label'] in ('TOUR Next', 'TOUR Done')]
            if not b: break
            if i in (0, 3, 4, 5): pg.screenshot(path=f'{OUT}/tour{i}.png')
            steps += 1; f.press(b[0], 150)
        ok('tour ends and is marked', steps == len(pg.evaluate('_linkTour().steps')) and not pg.evaluate('__cm.drawer()')['on'] and pg.evaluate("localStorage.getItem('cm.tour')") == '1', steps)
        ok('tour errors', not pg.errors, pg.errors[:3])

def drawer():
    """the LINK panel (0.2): shut at first, slides from the right in about 260 ms, covers the map's taps, the button's call, a scene, the tour's return"""
    for name, size in (('small', (256, 240)), ('duo', (675, 776)), ('wide', (1080, 480))):
        if ONLY not in ('', name): continue
        with linkpage.page(FULL, SEEN, PICS, size, 1, kit=KIT) as pg:
            f = Fingers(pg); d = lambda: pg.evaluate('__cm.drawer()'); zoom = lambda: pg.evaluate('__cm.opts().zoom'); W_ = pg.evaluate('__cm.size()[0]'); H_ = pg.evaluate('__cm.size()[1]')
            ok(name + ' shut at first', not d()['on'] and d()['x'] == W_); ok(name + ' no tabs or FF on the map', not [b for b in buttons(pg) if b['label'] in ('Drops', 'Quest', 'Cards', 'Status', 'FF')])
            shot = lambda: pg.evaluate("document.getElementById('c').toDataURL()"); pg.evaluate('__ew[0x25846]=1'); pg.wait_for_timeout(700); logo = shot(); pg.evaluate('__ew[0x25846]=0'); pg.wait_for_timeout(500)
            z = zoom(); f.tap(at(pg, W_ / 2, H_ / 2)); pg.wait_for_timeout(120); ok(name + ' map zooms', zoom() != z); f.tap(at(pg, W_ / 2, H_ / 2)); pg.wait_for_timeout(120); ok(name + ' and back', zoom() == z)
            pg.evaluate("window.__xs=[];window.__t0=performance.now();onDrawer();(function g(){var q=__cm.drawer();__xs.push([performance.now()-__t0,q.x,q.t]);if(q.t<1&&performance.now()-__t0<2000)requestAnimationFrame(g);})()"); pg.wait_for_timeout(700)
            xs = pg.evaluate('__xs'); ok(name + ' slides', len(xs) > 4 and all(a[1] >= b[1] for a, b in zip(xs, xs[1:])) and xs[-1][2] == 1 and 200 < xs[-1][0] < 500, xs[-1])
            x = d()['x']; ok(name + ' some map stays', x >= 14, x)
            hid = [b['label'] for b in buttons(pg) if b['label'] in ('NEXT', 'FF', 'Drops') and b['x'] + b['w'] / 2 > x]; ok(name + ' no FF, no NEXT under it', 'FF' not in hid and 'NEXT' not in hid, hid)
            pg.evaluate("__cm.setTab('status')"); f.tap(at(pg, (x + W_) / 2, H_ / 2)); pg.wait_for_timeout(120); ok(name + ' a tap on the panel leaves the map', zoom() == z and d()['on'])
            f.press('PULL', 60); pg.evaluate('onDrawer()'); pg.wait_for_timeout(500); ok(name + ' turned back half way', d()['on'] and d()['t'] == 1, d())
            pg.evaluate('__ew[0x25846]=1'); pg.wait_for_timeout(700); pg.evaluate('onDrawer()'); ok(name + ' a scene: the logo, no pull tab', q(pg)['quiet'] and not [b for b in buttons(pg) if b['label'] == 'PULL'] and d()['on'])
            ok(name + ' the logo has the whole screen, panel open or shut', shot() == logo and not buttons(pg), [b['label'] for b in buttons(pg)]); pg.screenshot(path=f'{OUT}/{name}_quiet.png')
            pg.evaluate('__ew[0x25846]=0'); pg.wait_for_timeout(500); f.press('PULL', 500); ok(name + ' shuts', d()['t'] == 0 and d()['x'] == W_)
            # LINK MAP and LINK PANEL on one screen (0.14): what MainActivity tells the page, and what the page asks back
            pg.evaluate("window.__puts=[];window.__one=true;Native.panelOn=function(){return __one;};Native.panel=function(o){__puts.push(o);};0"); puts = lambda: pg.evaluate('__puts')
            def key(out): pg.evaluate('onPanelKey(%s)' % ('true' if out else 'false')); pg.wait_for_timeout(400)
            key(True); ok(name + ' LINK PANEL, the Link away: it comes with the panel open', d()['on'] and d()['t'] == 1 and puts() == [], (d(), puts()))
            key(False); ok(name + ' again: both away, the panel open till out of sight', d()['on'] and puts() == [False], (d(), puts()))
            pg.evaluate('onLinkOut(false)'); ok(name + ' then the arrow: the map', not d()['on'] and d()['t'] == 0, d())
            key(False); ok(name + ' LINK PANEL over the map: the panel comes', d()['on'] and d()['t'] == 1); key(False); ok(name + ' and goes, the map stays', not d()['on'] and puts() == [False], (d(), puts()))
            f.press('PULL', 400); pg.evaluate('onLinkOut(false)'); ok(name + ' left open by the pull tab: the arrow brings it as it was', d()['on']); pg.evaluate('onLinkOut(true)'); ok(name + ' LINK MAP: always the map', not d()['on'] and d()['t'] == 0)
            key(True); f.press('PULL', 400); key(False); ok(name + ' the pull tab in between: the panel comes', d()['on']); key(False); ok(name + ' and the map stays', not d()['on'] and puts() == [False], (d(), puts()))
            pg.evaluate('__ew[0x25846]=1'); pg.wait_for_timeout(700); key(True); key(False); ok(name + ' in a scene: the Link comes and goes', puts() == [False, False], puts()); pg.evaluate('__ew[0x25846]=0'); pg.wait_for_timeout(500); pg.evaluate('onLinkOut(false)')
            key(True); pg.evaluate('__one=false'); key(False); ok(name + ' a screen of its own: the panel alone', not d()['on'] and puts() == [False, False], (d(), puts()))
            pg.evaluate('__one=true;_linkTourGo(0)'); key(True); pg.evaluate('_linkTourGo(-1)'); ok(name + ' brought during the tour: open after it', d()['on'], d()); pg.evaluate('onLinkOut(true)')
            ok(name + ' errors', not pg.errors, pg.errors[:3])

def night():
    """the castle picture read from the ROM against the emulator's own video memory (t/art52.bin, the story's last still)"""
    import struct
    d = cm.Dump(W + '/t/art52.bin'); vr = d.mem(0x6000000, 0x18000); pal = d.mem(0x5000000, 0x200); want = []
    for y in range(288):
        for x in range(240):
            e = struct.unpack_from('<H', vr, 0x8000 + (y // 8 * 32 + x // 8) * 2)[0]; X = 7 - x % 8 if e & 0x400 else x % 8; Y = 7 - y % 8 if e & 0x800 else y % 8
            b = vr[0x8000 + (e & 0x3FF) * 32 + Y * 4 + X // 2]; v = b >> 4 if X & 1 else b & 15; want.append(struct.unpack_from('<H', pal, ((e >> 12) * 16 + v) * 2)[0])
    with linkpage.page(FULL, SEEN, PICS, (675, 776), 1, kit=KIT) as pg:
        got = pg.evaluate("(function(){var c=FG.night();if(!c)return [];var d=c.getContext('2d').getImageData(0,0,240,288).data,o=[];for(var i=0;i<d.length;i+=4)o.push(Math.round(d[i]*31/255)|Math.round(d[i+1]*31/255)<<5|Math.round(d[i+2]*31/255)<<10);return o;})()")
        diff = sum((a & 0x7FFF) != b for a, b in zip(want, got)); ok('castle picture', len(got) == len(want) and diff == 0, (len(got), diff))
        # a ROM without it (a hack): the cloth alone, no error
        pg.evaluate("FG.night=function(){return null;};MapArt.forget();__cm.tick()"); ok('no picture: the cloth alone', not pg.errors, pg.errors[:2])

def frames():
    """the map's borders (0.19): each one its own, drawn at every size, chosen from the menus, and never under the words or over the map"""
    for name, size in (('small', (256, 240)), ('thor', (310, 290)), ('wide', (1080, 480)), ('tall', (540, 1200)), ('duo', (675, 776))):
        if ONLY not in ('', name): continue
        with linkpage.page(FULL, SEEN, PICS, size, 1, kit=KIT) as pg:
            fs = pg.evaluate('MapArt.FRAMES'); seen = set(); ok(name + ' four borders', fs == ['chain', 'scroll', 'bat', 'pewter'], fs)
            for f in fs:
                pg.evaluate("onMenu({opts:{frame:'%s'}})" % f); pg.wait_for_timeout(120)
                r = pg.evaluate("""(f)=>{var c=document.getElementById('c'),w=c.width,h=c.height,F=MapArt.frame(w,h,f),d=F.getContext('2d').getImageData(0,0,w,h).data,e=MapArt.shade(w,h,f).getContext('2d').getImageData(0,0,w,h).data,I=MapArt.INSET,K=MapArt.CORNER,ink=0,inWords=0,inMap=0,gaps=0,sum=0,x,y;
                  for(y=0;y<h;y++)for(x=0;x<w;x++){var a=d[(y*w+x)*4+3];if(!a)continue;ink++;sum=(sum*31+d[(y*w+x)*4]+d[(y*w+x)*4+1]*3+d[(y*w+x)*4+2]*7)%1000000007;
                    if(x>=K+6&&x<w-K-6&&(y>=I+3&&y<I+10||y>=h-I-12&&y<h-I-4))inWords++;if(x>=K+2&&x<w-K-2&&y>=I+3&&y<h-I-3||y>=K+2&&y<h-K-2&&x>=I+3&&x<w-I-3)inMap++;}
                  for(x=0;x<w;x++){var any=0;for(y=0;y<I;y++)any|=d[(y*w+x)*4+3]|e[(y*w+x)*4+3];if(!any)gaps++;}
                  return {ink:ink,words:inWords,map:inMap,gaps:gaps,sum:sum,saved:JSON.parse(localStorage.getItem('cm.opts')).frame};}""", f)
                ok(f'{name} {f}: drawn all round, clear of the words and the map', r['ink'] > 2000 and not r['words'] and not r['map'] and not r['gaps'], r); ok(f'{name} {f} kept', r['saved'] == f, r); seen.add(r['sum'])
            ok(name + ' each its own', len(seen) == 4, seen); ok(name + ' an unknown one is the first', pg.evaluate("MapArt.frame(300,300,'x')===MapArt.frame(300,300,'chain')")); ok(name + ' errors', not pg.errors, pg.errors[:3])

def following():
    """the next target's mark (0.19): for every target, at both zooms, it is the square in the clear or an arrow in the clear pointing at it; never under the frame's corners, the words or the pull tab"""
    for name, size in (('small', (256, 240)), ('thor', (310, 290)), ('duo', (675, 776))):
        if ONLY not in ('', name): continue
        with linkpage.page(EARLY, SEEN, PICS, size, 1, kit=KIT) as pg:
            f = Fingers(pg); pg.evaluate("onMenu({opts:{zoom:2,frame:'chain'}})"); pg.wait_for_timeout(120); f.press('NEXT', 150); seen = set()
            w, h, K, tw = pg.evaluate("[document.getElementById('c').width,document.getElementById('c').height,MapArt.CORNER,0]")
            for k in range(16):                                    # which way the arrow points can be read from its shape alone
                a = k * 3.14159265 / 8; r = pg.evaluate("""(a)=>{var c=document.getElementById('c'),g=c.getContext('2d'),X=c.width>>1,Y=c.height>>1;g.fillStyle='#000';g.fillRect(X-16,Y-16,33,33);__cm.arrow({x:X,y:Y,a:a});
                  var d=g.getImageData(X-16,Y-16,33,33).data,i,f0=99,f1=-99,v0=99,v1=-99,p=[];for(i=0;i<1089;i++)if(d[i*4]>200){var x=i%33-16,y=(i/33|0)-16,f=x*Math.cos(a)+y*Math.sin(a),v=y*Math.cos(a)-x*Math.sin(a);p.push([f,v]);f0=Math.min(f0,f);f1=Math.max(f1,f);v0=Math.min(v0,v);v1=Math.max(v1,v);}
                  var w=function(lo,hi){var a=99,b=-99;p.forEach(function(q){if(q[0]>=lo&&q[0]<=hi){a=Math.min(a,q[1]);b=Math.max(b,q[1]);}});return b-a+1;};return [(f1-f0+1)/(v1-v0+1),w(f1-3,f1),w(f0,f0+5)];}""", a)
                ok(f'{name} the arrow at {k * 22.5:.0f} degrees: longer than wide, narrow at the tip', r[0] > 1.25 and r[1] < r[2] * .6, r)          # 0.19's equal-sided one: 0.9
            order = pg.evaluate("[0xA8,0xB3,0xA9,0xB4,0xAA,0xB5,0xAB,0xB6,0x2A,0xB7,0xAC,0xB8,0xAE,0xB9,0xAF,0xBA,0xB0,0xBB]"); shots = 0
            for z in (1, 2):
                pg.evaluate("onMenu({opts:{zoom:%d}})" % z)
                for k in range(len(order)):                                    # every target in the game's order, those before it done
                    pg.evaluate("(q)=>{q[0].forEach(function(f,i){var a=0x25374+(f>>3),b=1<<(f&7);if(i<q[1])__ew[a]|=b;else __ew[a]&=~b;});}", [order, k]); pg.wait_for_timeout(260)
                    if pg.evaluate('__cm.next()') is None: f.press('NEXT', 90)
                    m = pg.evaluate('__cm.next()'); ok(f'{name} x{z} target {k} has a mark', m is not None)
                    if not m: continue
                    seen.add(bool(m.get('far'))); r = 6 if m.get('far') else -6
                    ok(f'{name} x{z} target {k} in the clear', 13 <= m['x'] <= w - 13 and 24 <= m['y'] <= h - 24 and not ((m['x'] < K + r or m['x'] > w - K - r) and (m['y'] < K + r or m['y'] > h - K - r)), (m, w, h))
                    if m.get('far') and shots < 6:
                        shots += 1; t = pg.evaluate("new Promise(function(d){var n=0,i=setInterval(function(){var c=document.getElementById('c'),m=__cm.next(),p=c.getContext('2d').getImageData(m.x,m.y,1,1).data;if(p[0]>200&&p[2]<120||++n>60){clearInterval(i);d(n);}},16);})")
                        ok(f'{name} x{z} target {k}: the arrow is drawn', t <= 60, t); pg.screenshot(path=f'{OUT}/{name}_arrow{shots}.png')
            ok(name + ' both the square and the arrow came up', seen == {True, False}, seen); e = [x for x in pg.errors if 'willReadFrequently' not in x]; ok(name + ' errors', not e, e[:3])

def drops():
    """DROPS lists the area you're in and nothing else (the DS Duals' way): every area against the rooms' own lists, no boss before it's met, FILTER, a row picked, a drop tracked elsewhere"""
    for name, size in (('small', (256, 240)), ('thor', (310, 290)), ('duo', (675, 776)), ('wide', (1080, 480)), ('tall', (540, 1200))):
        if ONLY not in ('', name): continue
        with linkpage.page(FULL, SEEN, PICS, size, 1, kit=KIT) as pg:
            f = Fingers(pg); f.press('PULL', 400); f.press('Drops', 200); pg.screenshot(path=f'{OUT}/area_{name}.png'); d = lambda: pg.evaluate('__cm.drops()'); names = lambda: [b['label'] for b in buttons(pg)]
            r = d(); ok(name + ' an area, a card from it', r['ids'] and r['card'] in r['ids'], r); ok(name + ' one FILTER, no ALL or HERE', 'Filter' in names() and not {'All', 'Here'} & set(names()), names())
            if name == 'duo':
                bad_ = pg.evaluate("""()=>{var H=__cm,w=H.world(),r=H.ram(),o=[],n=0,seen=[],by={},save=__watch.kills;
                  w.rooms.forEach(function(q){var k=q.a;if(q.a<0||!q.cells.length)return;(by[k]=by[k]||[]).push(q);});
                  Object.keys(by).forEach(function(k){by[k].slice(0,3).forEach(function(q){r.area=q.a;r.room=q.q;
                    var s=H.drops(),want=w.enemies.filter(function(e){return e.drops.length&&e.rooms.some(function(i){var q=w.rooms[i];return q.a==k;});});n++;seen.push(s.ids.length);
                    if(String(s.key)!==String(k))o.push(['area',k,s.key]);
                    s.ids.forEach(function(i){if(!want.some(function(e){return e.id===i;})&&q.enemies.indexOf(i)<0&&__watch.here.indexOf(i)<0)o.push(['not from here',k,i]);});
                    want.forEach(function(e){if(!e.boss&&s.ids.indexOf(e.id)<0)o.push(['left out',k,e.id]);});
                    if(s.ids.length&&s.ids.indexOf(s.card)<0)o.push(['card',k,s.card]);});});
                  return {bad:o,areas:Object.keys(by).length,rooms:n,most:Math.max.apply(null,seen),all:w.enemies.length};}""")
                ok('every area', not bad_['bad'] and bad_['areas'] >= 10 and bad_['most'] < bad_['all'] / 2, bad_); print('areas', bad_['areas'], 'rooms', bad_['rooms'], 'most enemies', bad_['most'], 'of', bad_['all'])
                b = pg.evaluate("""()=>{var H=__cm,w=H.world(),r=H.ram(),k=__watch.kills,o=[];
                  w.enemies.filter(function(e){return e.boss&&e.drops.length;}).forEach(function(e){var h=e.rooms.map(function(i){return w.rooms[i];}).filter(function(q){return q.a>=0;})[0];if(!h)return;
                    var q=w.rooms.filter(function(q){return q.cells.length&&q.a===(function(q){return q.a;})(h)&&q.enemies.indexOf(e.id)<0;})[0];if(!q)return;r.flags[e.boss>>3]&=~(1<<(e.boss&7));r.area=q.a;r.room=q.q;
                    H.setWatch(k.map(function(){return 0;}));var a=H.drops().ids.indexOf(e.id)>=0;H.setWatch(k.map(function(){return 1;}));var c=H.drops().ids.indexOf(e.id)>=0;H.setWatch(k);o.push([e.id,a,c]);});return o;}""")
                ok('a boss only once met', all(x[1:] == [False, True] for x in b), b); print('bosses that leave something', len(b))
            pg.wait_for_timeout(200); r = d()
            lst = pg.evaluate("__cm.listBox('drops')")
            if len(r['ids']) > 1:                                                  # the first row: it becomes the card, and leaves the rows
                f.tap(at(pg, lst['x'] + lst['w'] / 3, lst['y'] + 8)); pg.wait_for_timeout(200); s = d(); first = [i for i in r['ids'] if i != r['card']][0]; ok(name + ' a row picked', s['card'] == first and s['ids'] == r['ids'], (r, s, first))
            ok(name + ' room for a row', lst['h'] >= 23, lst)
            f.press('Filter', 200); s = d(); ok(name + ' FILTER', set(s['shown']) <= set(s['ids']) and pg.evaluate("JSON.parse(localStorage.getItem('cm.opts')).filter") == 'missing', s); pg.screenshot(path=f'{OUT}/area_{name}_missing.png')
            f.press('Missing', 200); ok(name + ' and off', d()['shown'] == s['ids'] and pg.evaluate("JSON.parse(localStorage.getItem('cm.opts')).filter") == 'here')
            # a drop tracked from another area: its line and STOP stay, the card is still from here
            far = pg.evaluate("()=>{var H=__cm,s=H.drops().ids,e=H.world().enemies.filter(function(e){return e.drops.length&&!e.boss&&s.indexOf(e.id)<0;})[0],d=e.drops[0];__watch.t=[e.id,d.id==null?d[0]:d.id,4,0,-1];return e.id;}"); pg.wait_for_timeout(700)
            s = d(); ok(name + ' tracked elsewhere', s['card'] in s['ids'] and far not in s['ids'] and names().count('Stop') == 1, (s, names())); pg.screenshot(path=f'{OUT}/area_{name}_far.png')
            pg.evaluate('__calls.splice(0)'); f.press('Stop', 100); ok(name + ' STOP', ['target', 0, 0] in pg.evaluate('__calls'), pg.evaluate('__calls'))
            pg.evaluate("localStorage.setItem('cm.opts', JSON.stringify({v:1,filter:'all',zoom:2,frame:'moon'}))"); pg.reload(); pg.wait_for_function('window.__cm && __cm.ram() !== undefined'); pg.wait_for_timeout(500)
            o = pg.evaluate('__cm.opts()'); ok(name + ' ALL kept from before: the area, the rest as it was', o['filter'] == 'here' and o['zoom'] == 2 and o['frame'] == 'moon', o)
            ok(name + ' errors', not pg.errors, pg.errors[:3])

def door():
    """at a door the room's number changes some frames before Nathan's place does: the marker waits, and isn't drawn off the map"""
    put = "(a)=>{var p=function(o,v){__ew[o]=v&255;__ew[o+1]=v>>8&255;};__ew[0x253FC]=a[0];__ew[0x253FD]=a[1];p(0x36,a[2]);p(0x3A,a[3]);__cm.tick();return __cm.cell();}"
    with linkpage.page(FULL, SEEN, PICS, (640, 480), kit=KIT) as pg:
        A = pg.evaluate(put, [9, 18, 60, 383]); B = pg.evaluate(put, [9, 8, 60, 383]); ok('the marker waits', A and A == B, (A, B))
        C = pg.evaluate(put, [9, 8, 1526, 127]); own = pg.evaluate("(c)=>{var w=__cm.world(),r=w.rooms[w.room[c[1]*64+c[0]]];return [r.a,r.q];}", C); ok('then stands in the new room', own == [9, 8], (C, own))
        pg.evaluate(put, [9, 8, 60, 383]); pg.wait_for_timeout(800); D = pg.evaluate(put, [9, 8, 60, 383]); ok('and never waits for good', D != C, (C, D)); ok('errors', not pg.errors, pg.errors[:3])

{'door': door, 'following': following, 'frames': frames, 'drops': drops, 'tabs': tabs, 'drawer': drawer, 'night': night, 'end': end, 'panel': lambda: end(True), 'tour': tour}[sys.argv[1]]()
print(sys.argv[1], 'PASS' if not bad else 'FAILED %d' % len(bad), n, 'checks')
sys.exit(bool(bad))
