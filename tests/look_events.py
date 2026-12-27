"""look_events.py - what the picture's effects are told (native/cotmwatch.c cw_events): Nathan fights in rooms of many areas, and every event must stand where it happened:
an enemy's on a sprite, Nathan's at Nathan's feet; hits, kills and wounds in each kind of room; a card, a level, a DSS spell with its card's number, MP spent; and nothing of a
state just loaded, nor the Battle Arena's own drain of MP."""
import collections, re, sys, cm, rooms
from concurrent.futures import ThreadPoolExecutor
FULL = ['poke 0202562E E7', 'poke 0202562F 03']; bad = []
def ck(ok, what, more=''): print('ok  ' if ok else 'FAIL', what, more); bad.append(not ok)
def ev(L): return [tuple(map(int, re.findall(r'-?\d+', l))) for l in cm.run(['wide 284', 'look 1'] + L).splitlines() if l.startswith('event ')]   # frame, kind, x, y, v, Nathan x, y, camera x, y
def fight(aq):
    L = rooms.enter(*aq, settle=60) + ['poke 02025640 FF', 'poke 02025641 01', 'events 30']
    for k in range(40): L += FULL + ['events 4 B', 'events 14 ' + ('R' if k % 8 < 4 else 'L'), 'events 4 ' + ('RA' if k % 8 < 4 else 'LA')]
    return aq, ev(L)
if __name__ == '__main__':
    c = collections.Counter(); far = 0; off = 0
    with ThreadPoolExecutor(6) as ex:
        for aq, e in ex.map(fight, [(1, 16), (5, 3), (12, 12), (14, 13), (1, 2), (4, 1), (7, 8), (10, 3), (11, 1), (12, 9), (8, 3), (9, 8), (6, 1), (2, 3)]):
            c.update(x[1] for x in e); far += sum(abs(x[2] - x[7] - 150) > 230 or not -40 < x[3] - x[8] < 200 for x in e if x[1] < 3); off += sum((x[2], x[3]) != (x[5], x[6]) for x in e if x[1] > 2 and abs(x[2] - x[5]) + abs(x[3] - x[6]) > 60)
            if aq[0] == 14: ck(not any(x[1] == 5 for x in e), "the Battle Arena's drain isn't shown")
    ck(c[1] > 8 and c[2] > 8 and c[3] > 5, 'hits, kills and wounds', dict(c)); ck(not far, 'enemies are near the picture', far); ck(not off, "Nathan's are at Nathan's feet", off)
    B = rooms.enter(3, 5) + ['poke %08X 01' % (0x02025674 + i) for i in range(20)] + ['poke 02025636 E7', 'poke 02025637 03', 'poke 0202563A E7', 'poke 0202563B 03'] + FULL; k = lambda e: [(x[1], x[4]) for x in e]
    for a, b in ((4, 2), (10, 10), (1, 9)): e = ev(B + ['poke 0202566C %02X' % a, 'poke 0202566D %02X' % b, 'run 30', 'events 6 Q', 'events 120']); ck(k(e) == [(6, a)], 'a DSS spell, card %d' % a, k(e))
    e = ev(B + ['poke 0202566C 01', 'poke 0202566D 01', 'run 30', 'events 6 Q', 'events 100', 'events 4 B', 'events 40']); ck((6, 1) in k(e) and any(x[1] == 5 for x in e), 'MP spent', k(e))
    e = ev(B + ['poke 02025674 00', 'run 20', 'events 3', 'poke 02025674 01', 'events 5']); ck(k(e) == [(4, 3)], 'a card', k(e))
    e = ev(B + ['poke 02025664 05', 'run 20', 'events 3', 'poke 02025664 08', 'events 5']); ck(k(e) == [(4, 4)], 'a level', k(e))
    for n, a, q, ty in (('Dracula', 0, 2, 0x1D1), ('Camilla', 10, 13, 0x1B7)):              # drawn as a layer, not a sprite: a hit is where the game has their hit box
        E = rooms.enter(a, q, settle=2); st = cm.W + '/t/evboss'; L = E[:1] + ['poke 0202538A 00', 'poke 0202538B 00'] + E[1:]
        for i in range(24): L += FULL + ['run 30']
        cm.run(L + ['save ' + st + '.st', 'dump ' + st + '.bin']); d = cm.Dump(st + '.bin'); s = next(s for s in range(0x02004460, d.u32(0x02025B78) + 0xBC, 0xBC) if d.u16(s) == ty); p = d.u32(s + 0x3C); box = d.u32(p + 0x28); hp = d.u16(p + 0x18) - 5
        o = cm.run(['wide 284', 'look 1', 'load ' + st + '.st', 'events 3', 'poke %08X %02X' % (p + 0x18, hp & 255), 'poke %08X %02X' % (p + 0x19, hp >> 8), 'events 1', 'peek %08X 2' % (box + 0x1A), 'peek 02027762 2'])
        e = [tuple(map(int, re.findall(r'-?\d+', l))) for l in o.splitlines() if l.startswith('event ')]; x, cam = [int(v + u, 16) for u, v in re.findall(r'^0[0-9A-F]{7}: (\w\w) (\w\w)', o, re.M)]; x -= (x > 32767) * 65536
        ck([v[1] for v in e] == [1] and abs(e[0][2] - (x + cam)) < 10 and 20 < e[0][3] - e[0][8] < 150, 'a hit on ' + n, (e, 'hit box at', x + cam))
    print('events', 'PASS' if not any(bad) else 'FAILED'); sys.exit(any(bad))
