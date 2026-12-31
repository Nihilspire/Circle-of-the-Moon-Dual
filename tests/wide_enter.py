"""wide_enter.py [log] [area/room ...] - rooms one screen wide, walked into with WIDE already on, as in play. How wide the room is taken to be (256, or 240
where the game never drew its edge) must be the same as when a state saved there is loaded in a new run: an answer worked out while the room loads can be
wrong, and a fresh run hides it. log: also prints every frame of the way in where the width or the game's own state changes."""
import os, re, sys
import cm, rooms
from concurrent.futures import ThreadPoolExecutor
W = cm.W; D = W + '/enter'; os.makedirs(D, exist_ok=True)
LOOK = ['peek 020253FC 2', 'peek 02025858 1', 'peek 02025846 1', 'peek 03000830 2', 'wcheck x']
def parse(o):
    """[(area, room, in play, scene, display register, picture width, room width)] a look"""
    r = re.findall(r'020253FC: (\w+) (\w+)\n02025858: (\w+)\n02025846: (\w+)\n03000830: (\w+) (\w+)\nwcheck \S+ w (\d+) s \S+ room (\d+)', o)
    return [(int(a, 16), int(q, 16), int(p, 16), int(s, 16), int(h + l, 16), int(w), int(m)) for a, q, p, s, l, h, w, m in r]
def one(aq):
    a, q = aq; st = '%s/%d_%d.st' % (D, a, q); E = rooms.enter(a, q)
    way = next(i for i, l in enumerate(E) if l == 'run 221 L')
    L = E[:1] + ['wide 284'] + E[1:way] + ['run 1 L'] + LOOK * 220 + E[way + 1:-1] + LOOK * 100    # every frame of the way in, then 100 there
    A = parse(cm.run(L + ['save ' + st] + LOOK * 40))
    B = parse(cm.run(['load ' + st, 'wide 284'] + LOOK * 40))
    return aq, A, B
if __name__ == '__main__':
    args = sys.argv[1:]; log = 'log' in args; args = [x for x in args if x != 'log']
    todo = [tuple(map(int, x.split('/'))) for x in args] or [(a, n) for a, k in enumerate(rooms.AREAS) for n in range(k)]
    n = bad = narrow = away = nopic = flash = 0
    with ThreadPoolExecutor(16) as ex:
        for aq, A, B in ex.map(one, todo):
            if log:
                was = None
                for i, x in enumerate(A):
                    if x != was: print('%d/%d frame %d: in %d/%d play %d scene %d dispcnt %04X picture %d room %d' % (aq + (i,) + x))
                    was = x
            # 0.22: from one room's wide picture to the next no frame may drop to 240 (the stone border flashed up at the sides at every door)
            w = [x[5] for x in A]; drop = [i for i, v in enumerate(w[:-1]) if v == 240 and max(w[:i], default=0) > 240 and max(w[i:]) > 240]
            if drop: flash += 1; print('FAIL %d/%d: %d frames at 240 between two rooms, from frame %d' % (aq + (len(drop), drop[0])))
            there = lambda x: x[:2] == aq and x[5] > 240
            a, b = [x[6] for x in A[-40:] if there(x)], [x[6] for x in B if there(x)]
            if A[-41][:2] != aq: away += 1; continue
            if not a or not b: nopic += 1; print('no wide picture %d/%d: played on %d, loaded %d of 40' % (aq + (len(a), len(b)))); continue
            if aq == (0, 2) and set(a + b) != {512}: bad += 1; print('FAIL 0/2 (the last fight, 512 wide; wide_last.py) is', sorted(set(a + b)), 'wide'); continue
            if max(a + b) > 256: continue                    # wider than one screen: its edge is never asked about
            n += 1; narrow += b[-1] == 240
            if set(a) != set(b): bad += 1; print('FAIL %d/%d played on %s, loaded in a new run %s' % (aq + (sorted(set(a)), sorted(set(b)))))
    print('wide_enter: of', len(todo), 'rooms', n, 'one-screen rooms compared,', narrow, 'are 240 wide,', away, 'left at once,', nopic, 'without a wide picture,', flash, 'with a flash of the border:', 'FAILED %d' % (bad + flash) if bad or flash or not n else 'PASS')
    sys.exit(bad + flash > 0 or not n)
