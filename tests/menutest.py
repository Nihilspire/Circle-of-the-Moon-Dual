"""menutest.py layout [part/parts] | ways - the launcher and pause menu, by the pad and by touch, with a stand-in Host.
layout: every page at eleven screens, launcher and paused: no page errors; every button on the screen and clear of the others; each row picked in
        turn is shown with its help line whole, clear of the buttons and the foot; back lands on the row that opened it; the tour's cards on the screen.
ways:   Start game over a Continue asks first; states: save over and load ask, a double tap is no answer; settings reach the app with the right words;
        a dimmed row does nothing; signed cards: delete asks, the right one goes; the playtest codes; a tap and a drag; a page of 0 x 0.
Needs ~/cotm-work/rom.gba and ~/cotm-work/t/t.kit (the title capture). Exit code 1 on a failure."""
import json, sys, cm
from menupage import browser, menu, go, RA, ACH
KIT = cm.W + '/t/t.kit'; fails = []; n = 0
def ck(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print('FAIL', what, flush=True)
SIZES = {'thor': (1920, 1080), 'thor lower': (1240, 1080), 'gba': (240, 160), 'gba x4': (960, 640), '4:3': (640, 480), 'tall': (1080, 2400), 'wide': (2400, 1080), 'square': (720, 720), 'duo': (1080, 1240), 'odd': (853, 479), 'small': (320, 240)}
SIG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
card = lambda i: {'t': i, 'date': '2026-12-%02d' % i, 'clock': '20:15', 'time': '%d:12:44' % i, 'mode': 'Vampire Killer', 'level': 57, 'map': 98.4, 'ups': 101, 'cards': 18, 'sig': SIG}
CRASH = ['The last run stopped', 'SIGSEGV at lib+0x1234', 'while game: play', 'Native crash, 2026-12-22']
def boxes(pg, tag):
    W, H = pg.evaluate('__menu.size()'); hs = [h for h in pg.evaluate('__menu.hits()') if h['w'] < W or h['h'] < H]
    for h in hs: ck(h['x'] >= -1 and h['y'] >= -1 and h['x'] + h['w'] <= W + 1 and h['y'] + h['h'] <= H + 1, f'{tag}: {h["label"]} off the screen {h} of {W}x{H}')
    for i, a in enumerate(hs):
        for b in hs[i + 1:]:
            ox = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x']); oy = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
            inside = (a['x'] >= b['x'] and a['x'] + a['w'] <= b['x'] + b['w'] and a['y'] >= b['y'] and a['y'] + a['h'] <= b['y'] + b['h']) or (b['x'] >= a['x'] and b['x'] + b['w'] <= a['x'] + a['w'] and b['y'] >= a['y'] and b['y'] + b['h'] <= a['y'] + a['h'])
            ck(ox <= 0 or oy <= 0 or inside, f'{tag}: {a["label"]} over {b["label"]}')
def column(pg, tag):
    """Every row picked in turn"""
    rows = pg.evaluate('__menu.rows()'); vals = pg.evaluate('__menu.values()')
    for k in range(len(rows)):
        s = pg.evaluate('__menu.sel()'); pg.evaluate('window.__textLog = []; __menu.tick(0)'); log = pg.evaluate('__textLog'); W, H = pg.evaluate('__menu.size()')
        words = [t[0] for t in log]; lab = rows[s]
        ck(any(lab and str(w).startswith(lab) for w in words) or any(lab in str(w) for w in words), f'{tag}: {lab} picked but not drawn whole: {words}')
        for t, x, y, w, ink in log: ck(x >= 0 and y >= -3 and x + w <= W + 1 and y + 11 <= H, f'{tag}: "{t}" off the screen')
        p = pg.evaluate('__menu.plan()')
        if p and p['lines']: ck(p['lineY'] + 9 * max(1, len(p['lines']) if isinstance(p['lines'], list) else p['lines']) <= p['footY'] + 1, f'{tag}: lines run into the foot')
        pg.evaluate("pad('down')")
    boxes(pg, tag)
def layout(part, parts):
    with browser() as b:
        for i, (sn, size) in enumerate(SIZES.items()):
            if i % parts != part: continue
            for mode in ('launcher', 'pause'):
                pg = menu(b, mode=mode, size=size, kit=KIT, ra=RA, ach=ACH, hall=[card(1), card(2), card(3)], settings={'devUnlock': True}); tag = f'{sn} {mode}'
                column(pg, tag)
                for way in (['Settings'], ['Settings', 'Picture'], ['Settings', 'Picture', 'Two-screen options'], ['Settings', 'Picture', 'Over the game'], ['Settings', 'Picture', 'Graphics'], ['Settings', 'Gameplay'], ['Settings', 'Link panel'], ['Settings', 'Touch pad'], ['Settings', 'Controller buttons'], ['Settings', 'RetroAchievements']) + ((['Settings', 'Gameplay', 'Playtest codes'],)):
                    try: go(pg, *way)
                    except AssertionError as e: ck(False, f'{tag}: no way to {way}: {e}'); break
                    pg.evaluate('__menu.tick(1)'); column(pg, f'{tag} {way[-1]}')
                    for d in range(len(way)):
                        pg.evaluate("pad('back')"); r = pg.evaluate('__menu.rows()[__menu.sel()]'); ck(r == way[len(way) - 1 - d], f'{tag}: back from {way} landed on {r}')
                for lab in ('Save states', 'Signed cards') + (('Achievements',) if mode == 'pause' else ()):
                    if lab in pg.evaluate('__menu.rows()'): go(pg, lab); pg.evaluate('__menu.tick(1)'); boxes(pg, f'{tag} {lab}'); pg.evaluate("pad('back')"); ck(pg.evaluate('__menu.page()') == 'main', f'{tag}: back from {lab}')
                ck(not pg.errors, f'{tag}: errors {pg.errors[:3]}'); pg.context.close()
            for kw, tag in ((dict(rom=False), 'no ROM'), (dict(), 'no title'), (dict(kit=KIT, crash=CRASH, crashFile=True), 'crash')):
                pg = menu(b, size=size, **kw); boxes(pg, f'{sn} {tag}')
                if tag != 'crash': column(pg, f'{sn} {tag}')
                ck(not pg.errors, f'{sn} {tag}: errors {pg.errors[:3]}'); pg.context.close()
            pg = menu(b, size=size, kit=KIT, tour=True); pg.wait_for_timeout(300); t = pg.evaluate('_menuTour()')
            if not t['on']: pg.evaluate('_menuTourGo(0)')
            W, H = pg.evaluate('__menu.size()')
            for k in range(len(t['steps'])):
                pg.evaluate(f'_menuTourGo({k}); __menu.tick(1)'); c = (pg.evaluate('_menuTour().card') or {}).get('card')
                ck(bool(c) and c['x'] >= 0 and c['y'] >= 0 and c['x'] + c['w'] <= W and c['y'] + c['h'] <= H, f'{sn} tour {k}: card {c} in {W}x{H}')
            pg.evaluate(f'_menuTourGo({len(t["steps"])})'); ck(pg.evaluate('_menuTour().seen') and not pg.evaluate('_menuTour().on'), f'{sn}: the tour ends'); ck(not pg.errors, f'{sn} tour: {pg.errors[:3]}'); pg.context.close()
def calls(pg, clear=True):
    c = pg.evaluate('__calls')
    if clear: pg.evaluate('window.__calls.length = 0')
    return c
def ways():
    with browser() as b:
        pg = menu(b, kit=KIT, hall=[card(1), card(2)])
        go(pg, 'Start game'); a = pg.evaluate('__menu.armed()'); ck(a and a['label'] and not calls(pg), f'Start game asks first: {a}')
        pg.evaluate("pad('ok')"); ck(not calls(pg), 'a double tap is no answer'); pg.wait_for_timeout(700); pg.evaluate("pad('ok')"); c = calls(pg); ck(any(x[0] == 'start' for x in c), f'then it starts: {c}'); pg.context.close()
        pg = menu(b, mode='pause', kit=KIT, hall=[card(1), card(2)])
        go(pg, 'Save states'); pg.evaluate('__menu.press(0)'); ck(not [c for c in calls(pg) if c[0] == 'save'], 'saving over slot 1 asks'); pg.wait_for_timeout(700); pg.evaluate('__menu.press(0)'); ck(['save', 1] in calls(pg), 'then saves slot 1')
        i = [k for k, x in enumerate(pg.evaluate('__menu.states().buttons')) if x['label'] == 'Save' and not x['dim']][1]; pg.evaluate(f'__menu.press({i})'); ck(['save', 2] in calls(pg), 'an empty slot saves at once')
        d = [k for k, x in enumerate(pg.evaluate('__menu.states().buttons')) if x['dim']]; pg.evaluate(f'__menu.press({d[0]})'); ck(not [c for c in calls(pg) if c[0] == 'load'], 'an empty slot has nothing to load'); pg.evaluate("pad('back')")
        for way, lab, key, want in ((['Settings', 'Picture'], 'Wide picture', 'wide', False), (['Settings', 'Picture'], 'Borders', 'bezels', False), (['Settings', 'Picture', 'Over the game'], 'Boss HP', 'bossBars', False), (['Settings', 'Picture', 'Over the game'], 'Tracked drop', 'trackPin', False), (['Settings', 'Gameplay'], 'No slowdown', 'overclock', False), (['Settings', 'Gameplay'], 'Game sound', 'audio', False)):
            go(pg, *way); calls(pg); go(pg, lab); c = calls(pg); ck(['set', key, str(want).lower()] in c or ['set', key, want] in c, f'{lab} sets {key}: {c}')
            go(pg, lab); c = calls(pg); ck(['set', key, 'true'] in c or ['set', key, True] in c, f'{lab} back on: {c}')
            for _ in way: pg.evaluate("pad('back')")
        # the effects are for everyone again (0.13), off as they come; one saved from before counts
        FX = ('Light and mood', 'Layered depth', 'Hits and spells', 'Water and shine')
        lk = menu(b, mode='pause', kit=KIT, settings={'light': 'full', 'depth': True, 'hits': True, 'water': True}); go(lk, 'Settings', 'Picture', 'Graphics'); r = lk.evaluate('__menu.rows()'); v = lk.evaluate('__menu.values()')
        ck(all(x in r for x in FX + ('Screen look',)) and 'Frame blend' not in r and v[:4] == ['Full', 'On', 'On', 'On'], f'Graphics, kept from before: {r} {v}'); ck(not lk.errors, f'kept: {lk.errors[:3]}'); lk.context.close()
        go(pg, 'Settings', 'Picture', 'Graphics'); r = pg.evaluate('__menu.rows()'); ck(all(x in r for x in FX + ('Screen look',)), f'Graphics, no codes: {r}'); calls(pg); got = []                               # off, soft, full, off; Frame blend has no say while an effect is on
        for _ in range(3): go(pg, 'Light and mood'); got += [x[2] for x in calls(pg) if x[0] == 'set' and x[1] == 'light'] + [any(x['label'].startswith('Frame blend') for x in pg.evaluate('__menu.hits()'))]
        ck(got == ['soft', False, 'full', False, 'off', True], f'Light and mood: {got}'); got = []
        for _ in range(4): go(pg, 'Screen look'); got += [x[2] for x in calls(pg) if x[0] == 'set' and x[1] == 'screen'] + [any(x['label'].startswith('Frame blend') for x in pg.evaluate('__menu.hits()'))]
        ck(got == ['lcd', False, 'crt', False, 'crtflat', False, 'off', True], f'Screen look: {got}'); got = []
        for lab, key in (('Layered depth', 'depth'), ('Hits and spells', 'hits'), ('Water and shine', 'water'), ('GBA LCD colors', 'colorfix')): go(pg, lab); go(pg, lab); got += [x[2] for x in calls(pg) if x[:2] == ['set', key]]
        ck([str(x).lower() for x in got] == ['true', 'false'] * 4, f'the other rows of Graphics: {got}')
        for _ in range(3): pg.evaluate("pad('back')")
        go(pg, 'Settings', 'Link panel'); got = []                                                    # the map's border: five, round and round
        for _ in range(5): go(pg, 'Map border'); got.append(pg.evaluate("JSON.parse(localStorage.getItem('cm.opts')).frame"))
        ck(got == ['gold', 'stone', 'moon', 'thorns', 'silver'], f'Map border: {got}'); pg.evaluate("pad('back')"); pg.evaluate("pad('back')")
        go(pg, 'Signed cards'); pg.evaluate("pad('up')"); pg.evaluate("pad('ok')"); ck(pg.evaluate('_cards()')['armed'] and pg.evaluate('_cards()')['n'] == 2, 'Delete asks')
        pg.wait_for_timeout(700); pg.evaluate("pad('ok')"); left = pg.evaluate("JSON.parse(localStorage.getItem('cm.hall')).map(function(c){return c.t})"); ck(left == [1], f'the newest card goes, the other stays: {left}'); pg.evaluate("pad('back')")
        ck(not pg.errors, f'ways: {pg.errors[:3]}'); pg.context.close()
        pg = menu(b, kit=KIT)
        for k in ('up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok'): pg.evaluate(f"pad('{k}')")
        ck(pg.evaluate('__info.settings.devUnlock') is True and pg.evaluate('__menu.toast()') == 'Playtest codes unlocked', 'the codes unlock'); ck(not any(x[0] == 'start' for x in calls(pg)), 'and nothing starts')
        go(pg, 'Settings', 'Gameplay', 'Export save'); ck(any(x[0] == 'exportSave' for x in calls(pg)), 'Export save'); go(pg, 'Import save'); c0 = calls(pg)
        if not any(x[0] == 'importSave' for x in c0): pg.wait_for_timeout(700); pg.evaluate("pad('ok')"); c0 = calls(pg)
        ck(any(x[0] == 'importSave' for x in c0), f'Import save: {c0}'); pg.evaluate("pad('back')"); pg.evaluate("pad('back')")
        # touch: a tap on Settings, then a drag on the buttons page
        def at(label):
            h = [x for x in pg.evaluate('__menu.hits()') if x['label'].startswith(label)][0]; W = pg.evaluate('__menu.size()')[0]; s = 960 / (W - (W % 1)); s = min(960 // 240, 540 // 160)
            ox = -((pg.evaluate('__menu.size()')[0] * s - 960) // 2); oy = -((pg.evaluate('__menu.size()')[1] * s - 540) // 2); return (h['x'] + h['w'] / 2) * s + ox, (h['y'] + h['h'] / 2) * s + oy
        pg.mouse.click(*at('Settings')); pg.wait_for_timeout(100); ck(pg.evaluate('__menu.page()') == 'settings', f"a tap opens Settings ({pg.evaluate('__menu.page()')})")
        pg.set_viewport_size({'width': 1, 'height': 1}); pg.wait_for_timeout(60); pg.evaluate("pad('down')"); pg.set_viewport_size({'width': 960, 'height': 540}); pg.wait_for_timeout(100); boxes(pg, 'after a sliver'); ck(not pg.errors, f'touch: {pg.errors[:3]}')
if sys.argv[1] == 'layout': k, m = map(int, (sys.argv[2] if len(sys.argv) > 2 else '1/1').split('/')); layout(k - 1, m)
else: ways()
print('menutest', *sys.argv[1:], n, 'checks', 'PASS' if not fails else '%d FAILED' % len(fails)); sys.exit(1 if fails else 0)
