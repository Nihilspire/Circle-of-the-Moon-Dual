"""looks_rooms.py [p1of4] [area/room ...] - LOOKS (native/cotmwide.c look_frame) in every room, Nathan walking and jumping about: the picture handed over is WIDE's own to
the bit, and wherever the wall or the sky is on top, the pictures without sprites show the same; and once 240 wide, for WIDE off. Run the parts side by side.
KEEP=1 keeps each room's last frame in ~/cotm-work/looks (looks_draw.py draws them)."""
import os, re, sys, cm, rooms
from concurrent.futures import ThreadPoolExecutor
MOVES = ['R', 'RA', 'R', 'L', 'LA', 'D']; HP = ['poke 0202562E E7', 'poke 0202562F 03']; KEEP = cm.W + '/looks'
def one(aq):
    L = rooms.enter(*aq, settle=10) + HP + ['wide 284', 'look 1', 'run 70']
    for k in range(6): L += HP + ['run %d %s' % (17 + k % 3, MOVES[(k + aq[1]) % 6]), 'lcheck %d/%d' % aq]
    L += ['wide 240', 'run 4', 'lcheck %d/%d' % aq, 'wide 284', 'run 4']            # WIDE off: the looks still get their pictures
    return aq, cm.run(L + (['lookshot %s/%d_%d.look' % ((KEEP,) + aq)] if os.environ.get('KEEP') else []))
if __name__ == '__main__':
    os.makedirs(KEEP, exist_ok=True)
    todo = [(a, q) for a, n in enumerate(rooms.AREAS) for q in range(n)]; args = sys.argv[1:]
    if args and args[0][0] == 'p': k, n = map(int, args.pop(0)[1:].split('of')); todo = todo[k - 1::n]
    if args: todo = [tuple(map(int, x.split('/'))) for x in args]
    tot = flat = bad = plate = other = 0; cls = {}
    with ThreadPoolExecutor(2) as ex:
        for aq, o in ex.map(one, todo):
            said = 0
            for l in o.splitlines():
                if not l.startswith('lcheck'): continue
                m = re.match(r'lcheck \S+ w \d+ at \S+ room (\S+) mean (-?\d+) picture (\d+) plates (\d+) (.*) nathan ', l)
                if not m: flat += 1; continue
                tot += 1; bad += int(m[3]) > 0; plate += int(m[4]) > 0; other += m[1] != '%d/%d' % aq
                for k, v in re.findall(r'(\w+) (\d+)', m[5]): cls[k] = cls.get(k, 0) + int(v)
                if (int(m[3]) or int(m[4])) and not said: print(l); said = 1
    s = sum(cls.values()) or 1; print('frames', tot, 'not a room', flat, 'picture differs', bad, 'wall or sky differs', plate, 'after a door', other, ' '.join('%s %d%%' % (k, v * 100 // s) for k, v in cls.items()))
    sys.exit(bool(bad or plate or not tot or flat > tot // 5))
