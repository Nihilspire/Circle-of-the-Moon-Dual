"""wide_edge.py [area/room ...] - the right edge of every one-screen room. Its last 16 px (columns 240-255) are never shown on a GBA, and in a few rooms the wall
isn't drawn there: the room must then count as 240 wide (cotmwide.c blank_edge), or a black strip stands between the wall and the border, as in the shaft 0/1
up to 0.20. A strip that is black from top to bottom beside a wall that isn't fails; and the rooms counted as 240 must be the ones looked at by eye (NARROW)."""
import os, re, sys
import cm, rooms
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
NARROW = {(0, 0), (0, 1), (0, 3), (9, 12), (9, 14), (12, 3), (13, 1)}
O = cm.W + '/edge'; os.makedirs(O, exist_ok=True)
def dark(im, a, b): return sum(max(max(im.getpixel((x, y))) for x in range(a, b)) < 20 for y in range(im.height))
def one(aq):
    f = '%s/e%d_%d' % (O, *aq); o = cm.run(rooms.enter(*aq)[:-1] + ['wide 284', 'run 80', 'wcheck s', 'peek 020253FC 2', 'shot %s.ppm' % f])
    m = re.search(r'wcheck \S+ w (\d+) s (-?\d+) room (\d+) main (\d+)', o); im = Image.open(f + '.ppm').convert('RGB'); os.remove(f + '.ppm')
    if not m or '020253FC: %02X %02X' % aq not in o.upper().replace('020253FC', '020253FC') or int(m[3]) > 256 or im.width != 284: return aq, None
    w = int(m[3]); x = (284 - w) // 2 + w             # x: the border's first column
    return aq, (w, dark(im, x - 14, x - 2), dark(im, x - 30, x - 18))
if __name__ == '__main__':
    todo = [tuple(map(int, x.split('/'))) for x in sys.argv[1:]] or [(a, q) for a, n in enumerate(rooms.AREAS) for q in range(n) if (a, q) != (0, 2)]
    with ThreadPoolExecutor(6) as ex: got = {aq: r for aq, r in ex.map(one, todo) if r}
    bad = ['%d/%d: a black edge, %d rows (%d beside it), counted %d' % (*aq, r[1], r[2], r[0]) for aq, r in got.items() if r[1] > 100 and r[2] < 60]
    bad += ['%d/%d counted %d' % (*aq, r[0]) for aq, r in got.items() if (r[0] == 240) != (aq in NARROW)]
    for b in bad: print('FAIL', b)
    print('wide_edge: %d one-screen rooms of %d, %d counted 240, %d wrong' % (len(got), len(todo), sum(r[0] == 240 for r in got.values()), len(bad))); sys.exit(bool(bad or not got))
