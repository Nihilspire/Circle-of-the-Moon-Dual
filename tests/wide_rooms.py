"""wide_rooms.py [1/2 | 2/2 | p1of8] [area/room ...] - WIDE in every room of the castle, Nathan walking and jumping about: the
middle of the wide picture against mGBA's own, to the bit, and the room's block map against video memory (what the side
strips are drawn from). Prints the frames that differ. Run the parts side by side: 1/2 and 2/2."""
import sys, cm, rooms, re
from concurrent.futures import ThreadPoolExecutor
W = cm.W
MOVES = ['R', 'RA', 'R', 'L', 'LA', 'L', 'L', 'RA', 'D', 'LA']
def one(aq):
    a, q = aq
    L = rooms.enter(a, q)[:-1] + ['wide 284', 'run 80', 'wcheck %d/%d' % aq]
    for k in range(10): L += ['run %d %s' % (17 + k % 3, MOVES[(k + q) % 10]), 'wcheck %d/%d' % aq]
    return aq, cm.run(L + ['peek 020253FC 2', 'peek 02025858 1', 'peek 04000000 2', 'shot %s/t/R%d_%d.ppm' % (W, a, q)])
todo = [(a, q) for a, n in enumerate(rooms.AREAS) for q in range(n)]
args = sys.argv[1:]
if args and args[0] in ('1/2', '2/2'): k = int(args.pop(0)[0]) - 1; todo = todo[k::2]
if args and args[0][0] == 'p': k, m = map(int, args.pop(0)[1:].split('of')); todo = todo[k - 1::m]
if args: todo = [tuple(map(int, x.split('/'))) for x in args]
tot = wide = bad = blk = 0
with ThreadPoolExecutor(2) as ex:
    for aq, o in ex.map(one, todo):
        said = 0
        for l in o.splitlines():
            m = re.match(r'wcheck \S+ w (\d+) s (-?\d+) room (\d+) main (\d+) bad (\d+) at (\S+) blk (\d+)/(\d+)', l)
            if not m: continue
            tot += 1; w = int(m[1]); wide += w > 240; bad += int(m[5]) > 0; blk += int(m[7]) > 0
            if w <= 240 or int(m[5]) or int(m[7]):
                if not said: print(l, '|', ' '.join(o.splitlines()[-3:]))
                said = 1
print('checks', tot, 'wide', wide, 'picture differs', bad, 'block map differs', blk)
sys.exit(bool(bad or blk or not tot))
