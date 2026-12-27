"""menupage.py - the launcher and pause menu in headless Chromium with a stand-in Host.
    with browser() as b:  pg = menu(b, mode='launcher', size=(960, 540), rom=True, kit=path, settings={...}, **info)
Shots hold the game's letters and logo, so they stay on this computer. Run by itself: a shot of every page into the folder given."""
import base64, contextlib, json, os, sys
from playwright.sync_api import sync_playwright
import cm
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b64 = lambda b: base64.b64encode(b).decode()
BINDS = [{'name': n, 'keys': k} for n, k in (('Up', ['D-pad up']), ('Down', ['D-pad down']), ('Left', ['D-pad left']), ('Right', ['D-pad right']), ('B', ['B', 'Key Z']), ('A', ['A', 'Key X']),
         ('SELECT', ['SELECT', 'Right shift']), ('START', ['START', 'Enter']), ('Turbo B', ['Y']), ('Turbo A', ['X']), ('Pause menu', ['Mode', 'ESC']), ('Fast-forward', ['L3', 'Tab']), ('Quick save', ['L2', 'F5']),
         ('Quick load', ['R2', 'F7']), ('L', ['L1', 'Key A']), ('R', ['R1', 'Key S']), ('Link panel', ['R3', 'F4']), ('Rewind', []))] + [{'name': 'Combo key', 'head': 'Combos', 'keys': ['L3']},
         {'name': 'Save slot 1', 'keys': ['L3 & L1']}, {'name': 'Load slot 1', 'keys': ['L3 & L2']}, {'name': 'Rewind', 'keys': ['L3 & X']}, {'name': 'Fast forward', 'keys': ['L3 & R1']}]
RA = {'on': True, 'user': 'Somebody', 'points': '1234', 'saved': 'Somebody', 'state': 'in', 'err': '', 'game': 'Castlevania: Circle of the Moon', 'unlocked': '3', 'total': '99'}
ACH = {'title': 'Castlevania: Circle of the Moon', 'icon': '', 'unlocked': 1, 'total': 3, 'points': 5, 'pointsTotal': 40, 'unsupported': 0, 'list': [
    {'b': 1, 'id': 1, 'pts': 10, 'title': 'Made-up one', 'desc': 'A line that says what to do, long enough to need two lines on a small screen, as many of them do', 'prog': '3/10', 'pct': 30, 'time': 0, 'type': 1, 'rarity': 20, 'badge': ''},
    {'b': 1, 'id': 2, 'pts': 25, 'title': 'Another made-up one', 'desc': 'Short', 'prog': '', 'pct': 0, 'time': 0, 'type': 0, 'rarity': 2, 'badge': ''},
    {'b': 2, 'id': 3, 'pts': 5, 'title': 'Got this one', 'desc': 'Done already', 'prog': '', 'pct': 0, 'time': 1762000000, 'type': 2, 'rarity': 61.5, 'badge': ''}]}
_rom = None

@contextlib.contextmanager
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
        yield b
        b.close()

def menu(b, mode='launcher', size=(960, 540), rom=True, kit=None, settings=None, tour=False, hall=None, ach=None, dpr=1, **more):
    global _rom
    if _rom is None: _rom = open(cm.ROM, 'rb').read()
    s = {'aspect': '3:2', 'bezels': True, 'audio': True, 'split': 'auto', 'layout': 'auto', 'linkOn': True, 'wide': True, 'hasSave': True, 'overclock': True, 'touch': 'auto', 'padOpacity': 70}
    s.update(settings or {})
    info = {'version': '0.1', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': '1cc059a4', 'name': 'rom.gba'} if rom else {'present': False}, 'kit': 'ready' if kit else 'none', 'auto': rom,
            'settings': s, 'slots': [{'n': 1, 'time': 1762000000000 if rom else 0}] + [{'n': n, 'time': 0} for n in (2, 3, 4)], 'screens': {'how': 'external', 'two': True}, 'linkShown': True, 'controller': True, 'ra': dict(RA, on=False, game=None, user='', state='none')}
    info.update(more)
    init = """
    try { if (!%s) { localStorage.setItem('cm.tour', '1'); localStorage.setItem('cm.menuTour', '1'); } var h = %s; if (h) localStorage.setItem('cm.hall', JSON.stringify(h)); } catch (e) {}
    window.__info = %s; window.__calls = [];
    window.Host = { info: function(){ return JSON.stringify(__info); }, kit: function(){ return '%s'; }, binds: function(){ return %s; }, thumb: function(){ return ''; }, raList: function(){ return %s; },
      set: function(k,v){ __calls.push(['set',k,v]); __info.settings[k] = v === 'true' ? true : v === 'false' ? false : v; }, tellLink: function(j){ __calls.push(['tellLink', j]); },
      dev: function(w){ __calls.push(['dev', w]); return 'Refilled'; }, crashSeen: function(){ __info.crash = null; },
      rom: function(o,l){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+o+'/'+l,false); x.send(); return x.responseText; } };
    ['start','resume','reset','quit','exit','pickRom','showLink','rebuildKit','raOn','raLogin','raLogout','rebind','cancelRebind','resetBinds','importSave','exportSave'].forEach(function (n) { Host[n] = function (a) { __calls.push(a === undefined ? [n] : [n, a]); }; });
    ['save','load'].forEach(function (n) { Host[n] = function (a) { __calls.push([n, a]); return true; }; });
    """ % ('true' if tour else 'false', json.dumps(hall), json.dumps(info), b64(open(kit, 'rb').read()) if kit else '', json.dumps(json.dumps(BINDS)), json.dumps(json.dumps(ach)))
    c = b.new_context(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=dpr)
    pg = c.new_page(); pg.errors = []
    def route(r):
        u = r.request.url.split('/'); o, n = int(u[3]), int(u[4])
        r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(_rom[o:o + n]))
    pg.route('http://rom.local/**', route); pg.add_init_script(init)
    pg.on('console', lambda m: None if 'GPU stall' in m.text else pg.errors.append(m.text)); pg.on('pageerror', lambda e: pg.errors.append('ERR ' + str(e)))
    pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_function('window.__menu'); pg.wait_for_timeout(120)
    return pg

def go(pg, *labels):
    """Opens rows by their names, with the pad."""
    for l in labels:
        rows = pg.evaluate('__menu.rows()')
        assert l in rows, (l, rows)
        for i in range(60):
            if pg.evaluate('__menu.rows()[__menu.sel()]') == l: break
            pg.evaluate("pad('down')")
        pg.evaluate("pad('ok')")

if __name__ == '__main__':
    out, kit = sys.argv[1], cm.W + '/t/t.kit'
    sizes = {'thor': (960, 540), 'gba': (240, 160), 'tall': (540, 960)}
    if len(sys.argv) > 2: sizes = {k: v for k, v in sizes.items() if k in sys.argv[2:]}
    HALL = [{'date': '2026-12-22', 'clock': '20:15', 'time': '9:12:44', 't': 1, 'mode': 'Magician', 'level': 57, 'map': 98.4, 'ups': 101, 'cards': 18, 'sig': ''}]
    with browser() as b:
        for sn, size in sizes.items():
            for name, kw, way in (('launcher', {}, []), ('norom', dict(rom=False, kit=None), []), ('nokit', dict(kit=None), []), ('tour', dict(tour=True), []), ('pause', dict(mode='pause', ra=RA, hall=HALL), []),
                                  ('states', dict(mode='pause'), ['Save states']), ('settings', dict(mode='pause'), ['Settings']), ('picture', {}, ['Settings', 'Picture']), ('gameplay', {}, ['Settings', 'Gameplay']),
                                  ('panel', dict(mode='pause'), ['Settings', 'Link panel']), ('buttons', {}, ['Settings', 'Controller buttons']), ('ra', dict(ra=RA, mode='pause'), ['Settings', 'RetroAchievements']),
                                  ('ach', dict(ra=RA, mode='pause', ach=ACH), ['Achievements']), ('cards', dict(mode='pause', hall=HALL), ['Signed cards']),
                                  ('crash', dict(crash=['The last run stopped', 'SIGSEGV at lib+0x1234', 'while game: play', 'Native crash, 2026-12-22'], crashFile=True), [])):
                kw = dict(dict(kit=kit), **kw)
                pg = menu(b, size=size, **kw); go(pg, *way); pg.wait_for_timeout(150)
                pg.screenshot(path=f'{out}/{sn}_{name}.png')
                if pg.errors: print(sn, name, pg.errors[:3])
                pg.context.close()
    print('done')
