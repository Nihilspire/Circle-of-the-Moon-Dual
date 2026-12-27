"""linkpage.py - the Link page in headless Chromium with a stand-in Native fed from drive.c dumps.
page(dump, watch=json, pics=path, size=(w, h), dpr=1) opens it; shots hold game art, so they stay on this computer."""
import base64, contextlib, json, os
from playwright.sync_api import sync_playwright
import cm, watch as w_
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b64 = lambda b: base64.b64encode(b).decode()
NOWATCH = {'last': [-1, 0], 't': [0, 0, 0, 0, -1], 'held': 0, 'boss': [], 'here': [], 'kills': [0] * 141, 'pics': '0' * 141}
INIT = """
try { if (!%(tour)s) { localStorage.setItem('cm.tour', '1'); localStorage.setItem('cm.menuTour', '1'); } } catch (e) {}
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__iw=__u('%(iw)s'); window.__ew=__u('%(ew)s'); window.__watch=%(watch)s; window.__pics=%(pics)s; window.__run=true; window.__calls=[]; window.__ff=0; window.__over=false; window.__paused=false;
window.Native = {
  dual: function(){return true;}, version: function(){return 'test';}, screen: function(){return '%(look)s';}, running: function(){return __run;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var r=(a+i)>>>24, v=r===3?__iw[(a+i)&0x7FFF]:r===2?__ew[(a+i)&0x3FFFF]:0; o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  watch: function(){ return JSON.stringify(__watch); }, pic: function(i){ return __pics[i]||''; }, target: function(e,i){ __calls.push(['target',e,i]); __watch.t=[e,i,0,0,-1]; },
  kit: function(){ return '%(kit)s'; }, devUsed: function(){return false;}, overlay: function(){return __over;}, paused: function(){return __paused;}, panelOn: function(){return false;}, close: function(){__calls.push(['close']);},
  ff: function(n){ if(n===2) __ff^=1; else if(n>=0) __ff=n; return !!__ff; }
};
"""
@contextlib.contextmanager
def page(dump, watch=None, pics=None, size=(675, 776), dpr=1, tour=False, kit=None, look='off', init=''):
    d = open(dump, 'rb').read(); rom = open(cm.ROM, 'rb').read(); P = {}
    if pics:
        import struct
        for k, (w, h, px) in w_.pics(pics).items(): P[k] = b64(bytes([w, h]) + struct.pack('<%dH' % len(px), *px))
    init = init + INIT % dict(look=look, tour='true' if tour else 'false', iw=b64(d[:0x8000]), ew=b64(d[0x8000:0x48000]), watch=json.dumps(watch or NOWATCH), pics=json.dumps(P), kit=b64(open(kit, 'rb').read()) if kit else '')
    def route(r):
        u = r.request.url.split('/'); o, n = int(u[3]), int(u[4])
        r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[o:o + n]))
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
        pg = b.new_page(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=dpr)
        pg.route('http://rom.local/**', route); pg.add_init_script(init); pg.errors = []
        pg.on('console', lambda m: pg.errors.append(m.text)); pg.on('pageerror', lambda e: pg.errors.append('ERR ' + str(e)))
        pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_function('window.__cm && __cm.ram() !== undefined'); pg.wait_for_timeout(500)
        yield pg
        b.close()
