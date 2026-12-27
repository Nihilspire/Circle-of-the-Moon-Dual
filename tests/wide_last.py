"""wide_last.py - the last fight's room (0/2) with WIDE on. It has no block maps: a floor and a ceiling turned line by line (mode 1) and a common picture between them
(mode 0), so its top line can be in either. From the fall in, along the floor to both ends of the room: 284 wide all the time, the middle mGBA's own, the effects'
pictures agree with it (lcheck). START's pages and the map screen are not the room: 240, and 284 again after. Four parts, run at the same time."""
import re, sys, cm, rooms
from concurrent.futures import ThreadPoolExecutor
HP = ['poke 0202562E E7', 'poke 0202562F 03']; IN = lambda x: ['wide 284'] + rooms.enter(0, 2, pos=(x, 60), settle=0)
def walk(way, x):
    L = IN(x) + ['look 1']
    for k in range(260): L += HP + ['run 7 ' + (way if k > 30 else ''), 'lcheck a', 'wcheck play:%d' % k, 'peek 02027760 4']
    return L
def menus():
    L = IN(128)
    for k in range(16): L += HP + ['run 30']
    for b, n in (('T', 'start'), ('D', 'start'), ('A', 'start'), ('B', 'start'), ('T', 'play'), ('E', 'map'), ('E', 'play')):
        L += ['tap ' + b, 'run 45']
        for k in range(20): L += ['run 1', 'wcheck %s:%d' % (n, k)]
    return L
def warp():                                                    # another room after it: nothing of this one stays
    L = IN(128) + ['run 300', 'wcheck play:0'] + ['wide 284'] + rooms.enter(3, 5)
    return L + [x for k in range(20) for x in ('run 5', 'wcheck other:%d' % k)]
jobs = {'left': walk('L', 230), 'right': walk('R', 250), 'menus': menus(), 'after': warp()}; bad = 0
with ThreadPoolExecutor(4) as ex: got = dict(zip(jobs, ex.map(cm.run, jobs.values())))
for n, o in got.items():
    r = re.findall(r'wcheck (\w+):\d+ w (\d+) s (-?\d+) room (\d+) main \d+ bad (\d+)', o); cam = [int(b + a, 16) for a, b in re.findall(r'^02027760: \w\w \w\w (\w\w) (\w\w)', o, re.M)]
    f = [x for x in r if (x[0] == 'play' and (x[1] != '284' or x[3] != '512')) or (x[0] in ('start', 'map') and x[1] != '240') or x[4] != '0']
    lk = re.findall(r'^lcheck a (.*)', o, re.M); f += [x for x in lk if not re.search(r'picture 0 plates 0 ', x)]
    if n in ('left', 'right') and not (cam and (min(cam) == 0 if n == 'left' else max(cam) == 272) and max(cam) - min(cam) > 60 and len(lk) == 260): f.append('camera %s, %d looks' % (cam and (min(cam), max(cam)), len(lk)))
    if n == 'menus' and {x[0] for x in r} != {'start', 'map', 'play'}: f.append('pages')
    bad += bool(f) or not r; print(n, len(r), 'checks', 'camera %d-%d' % (min(cam), max(cam)) if cam else '', 'FAIL %s' % f[:3] if f else 'ok')
print('wide_last', 'FAILED' if bad else 'PASS'); sys.exit(bool(bad))
