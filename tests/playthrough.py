"""playthrough.py [log] - the game's bosses and relics one after another in the running game, and what the Link page's Next says at each.
Nathan is put into the room before a boss, or the relic's own (rooms.enter), with only the flags of the steps before, and walks into the boss's by its door (the two Draculas:
put straight there). Relics are taken by standing in them. Bosses are really fought: his health
is kept up, the boss's is lowered to 1 and he whips it, and the game itself sets the flag. The order is the test's own, from the castle:
  Adramelech, then the switch behind it (flag 2A: stood on, all four iron maidens fall): two of them close both ways into the Gallery, where the Twin Dragons are.
  the doors beside a boss (entity 1F4) carry its flag and stay shut until it's beaten, and the relic lies in a dead end behind: boss, then relic.
Checks at every step: Next names this step, in its area, on a cell of its room; and after it, the game's flags are exactly one more."""
import json, os, re, struct, sys
import cm, rooms
W = cm.W; D = W + '/play'; os.makedirs(D, exist_ok=True); log = 'log' in sys.argv
STEPS = [('Dash Boots', 0xA8, 1, 7), ('Cerberus', 0xB3, 1, 5), ('Double', 0xA9, 1, 22), ('Necromancer', 0xB4, 3, 11), ('Tackle', 0xAA, 3, 8), ('Iron Golem', 0xB5, 5, 1), ('Kick Boots', 0xAB, 5, 2),
         ('Adramelech', 0xB6, 7, 3), ('Iron maiden switch', 0x2A, 7, 23), ('Twin Dragons', 0xB7, 9, 3), ('Heavy Ring', 0xAC, 9, 0), ('Death', 0xB8, 8, 19), ('Cleansing', 0xAE, 8, 21), ('Camilla', 0xB9, 10, 13), ('Roc Wing', 0xAF, 10, 15),
         ('Hugh', 0xBA, 12, 1), ('Last Key', 0xB0, 12, 0), ('Dracula', 0xBB, 13, 1), ('Dracula, last form', 0xBC, 0, 2)]
ALL = [s[1] for s in STEPS]; FL = 0x02025374
bit = lambda b, f: b[f >> 3] >> (f & 7) & 1
flags = lambda d: {f for f in [0x2A, *range(0xA8, 0xBD)] if bit(d.mem(FL, 24), f) and f not in (0xB1, 0xB2)}
start = [f'poke {FL + i:08X} 00' for i in range(24)] + [f'poke {0x0202572F + i:08X} 00' for i in range(9)]
def carry(have):
    b = bytearray(24); L = []
    for f in have: b[f >> 3] |= 1 << (f & 7)
    L += [f'poke {FL + i:08X} {v:02X}' for i, v in enumerate(b)]
    return L + [f'poke {0x0202572F + f - 0xA8:08X} 01' for f in have if 0xA8 <= f <= 0xB0]
# the way into a boss's room by its own door: the room before it, where he starts there, which way he walks. (Put straight into the room he can walk past: only coming in by the door shuts the far one.)
WAY = {0xB3: (1, 3, 40, 60, 'L'), 0xB4: (3, 12, 40, 300, 'L'), 0xB5: (5, 0, 470, 300, 'R'), 0xB6: (7, 21, 216, 60, 'R'), 0xB7: (9, 5, 40, 60, 'L'), 0xB8: (8, 20, 40, 60, 'L'), 0xB9: (10, 14, 216, 60, 'R'), 0xBA: (12, 2, 40, 60, 'L')}
HP = ['poke 0202562E E7', 'poke 0202562F 03']
wide = {}                                                   # each fight drawn wide: looks, wide ones, the middle not mGBA's own, block map not video memory's
def foes(d, ids):
    """[(address of its health, health, x, y)] of the boss's objects"""
    out = []; end = d.u32(0x02025B78); s = 0x02004460
    while s < end and s < 0x02004460 + 160 * 0xBC:
        e = d.u32(s + 0x3C)
        if 0x80 <= d.u16(s) < 0x1D8 and 0x02000000 <= e < 0x02030000 and d.u16(e + 0x1C) in ids: out.append((e + 0x18, d.s16(e + 0x18), d.s16(e + 0x0A), d.s16(e + 0x0E)))
        s += 0xBC
    return out
BOSS = {0xB3: 68, 0xB4: 76, 0xB5: 84, 0xB6: 89, 0xB7: 95, 0xB8: 100, 0xB9: 101, 0xBA: 102, 0xBB: 103, 0xBC: 104}
def enter(a, q, have, pos=None, settle=60):
    L = rooms.enter(a, q, pos=pos, settle=settle); return L[:1] + start + carry(have) + L[1:]
def put(x, y): return ['poke %08X %02X' % (0x02000034 + k, v) for k, v in enumerate(struct.pack('<hh', 0, x) + struct.pack('<hh', 0, y))]
def relic(n, f, a, q, have):
    e = next(x for x in rooms.entities(a, q) if (x[2] == 0x1E8 and x[4] == f) or (f == 0x2A and x[2] == 0x1F0))
    cm.run(enter(a, q, have, pos=(e[0] - 40 if e[0] > 60 else e[0] + 40, e[1]), settle=30) + [f'dump {D}/before.bin'] + put(e[0], e[1] - 4) + ['run 90', 'tap A', 'run 60', 'tap A', 'run 60', f'dump {D}/{f:02X}.bin'])
    return cm.Dump(f'{D}/before.bin'), cm.Dump(f'{D}/{f:02X}.bin'), 'taken'
def way_in(f, a, q, have, more=()):
    """driver lines: in by the door, on into the room"""
    fa, fq, x, y, w = WAY[f]; L = enter(fa, fq, have, pos=(x, y), settle=20)
    for k in range(230 if f in (0xB5, 0xB6) else 140): L += HP + ['run 4 ' + w + ('A' if k % 9 < 3 else '')]
    return L
def shut(f, a, q, have):
    """unbeaten, he walks on for 40 s by three rhythms of jumps: how far he gets, and whether he gets out"""
    w = WAY[f][4]; far = []
    for r in range(3):
        L = way_in(f, a, q, have)
        for k in range(360): L += HP + ['run 4 ' + w + ('A' if [k % 9 < 3, 0, k % 14 < 4][r] else ''), 'run 2 ' + w] + (['tap A'] if k % 12 == 5 else []) + ['peek 020253FC 2']
        far += [tuple(int(x, 16) for x in l.split()[1:]) for l in cm.run(L).splitlines() if l.startswith('020253FC')]
    return all(x in ((a, q), WAY[f][:2]) for x in far) and (a, q) in far
def boss(n, f, a, q, have):
    st = D + '/f.st'
    if f in WAY: L = way_in(f, a, q, have)
    else: L = enter(a, q, have, pos=None if f == 0xBC else (120, 119), settle=30)
    wide[f] = [0, 0, 0, 0]; cm.run(L + [f'dump {D}/before.bin', f'save {st}']); b = cm.Dump(f'{D}/before.bin')
    if tuple(b.mem(0x020253FC, 2)) != (a, q): return b, b, 'NOT IN THE ROOM %s' % list(b.mem(0x020253FC, 2))
    for k in range(260):
        d = cm.Dump(f'{D}/f.bin') if k else b
        if bit(d.mem(FL, 24), f): return b, d, f'beaten after {k} rounds'
        L = [f'load {st}', 'wide 284'] + HP; fs = [x for x in foes(d, (BOSS[f],)) if x[1] > 0]
        for ad, hp, x, y in fs:
            if hp > 1 and k > 30: L += [f'poke {ad:08X} 01', f'poke {ad + 1:08X} 00']
        if log and k % 70 == 14: print('   ', n, k, 'room', d.mem(0x020253FC, 2).hex(), 'Nathan', d.s16(0x02000036), d.s16(0x0200003A), 'boss', fs[:2])
        t = fs[k // 2 % len(fs)] if fs else None; w = 'L'
        if t and k > 30:
            side = -1 if k // 2 % 2 else 1; x = t[2] + (36, 50, 24)[k // 12 % 3] * side; w = 'L' if side > 0 else 'R'
            if 24 < x and k % 2 == 0: L += put(x, max(40, t[3] - 6 + (0, -40, 30, -70)[k // 4 % 4]))
        L += ['run 2 ' + w, 'run 3 B', 'run 12', *HP, 'run 3 A', 'run 6', 'run 3 B', 'run 12', 'wcheck x', 'run 1'] + ([f'shot {D}/w{f:02X}_{k:03d}.ppm'] if k % 6 == 0 else []) + ['wcheck x'] + [f'dump {D}/f.bin', f'save {st}']
        for m in re.finditer(r'wcheck x w (\d+) s \S+ room \d+ main \d+ bad (\d+) at \S+ blk (\d+)/', cm.run(L)): v = wide[f]; v[0] += 1; v[1] += int(m[1]) > 240; v[2] += int(m[2]) > 0; v[3] += int(m[3]) > 0
    return b, cm.Dump(f'{D}/f.bin'), 'NOT BEATEN'
if __name__ == '__main__':
    import linkpage
    bad = 0; have = []; pages = []
    for n, f, a, q in STEPS:
        b, d, how = (relic if f < 0xB3 else boss)(n, f, a, q, have); new = sorted(flags(d) - set(have)); ok = new == [f] and flags(b) == set(have)
        bad += not ok; print('%-19s %d/%-3d %s, the game set %s%s' % (n, a, q, how, [hex(x) for x in new], '' if ok else '  <-- FAIL'), flush=True)
        if f in WAY:
            h = shut(f, a, q, have); bad += not h; print('    unbeaten, the far door', 'holds him' if h else 'LETS HIM OUT  <-- FAIL', flush=True)
        if f in wide: v = wide[f]; bad += v[2] > 0 or not v[1]; print('    drawn wide: %d looks, %d wide, middle differs %d, block map differs %d' % tuple(v), flush=True)
        have.append(f); pages.append((n, f, a, q, b, d))
    with linkpage.page(f'{D}/before.bin', None, None, (675, 776), 1) as pg:
        def nxt(b):
            pg.evaluate("(u)=>{for(var i=0;i<u.length;i++)__ew[0x25374+i]=u[i];}", list(b)); pg.wait_for_timeout(700)
            return pg.evaluate("""()=>{var s=__cm.next(),w=__cm.world();if(!s)return null;var c=s.x===null?-1:w.room[s.y*64+s.x];return {f:s.f,name:s.name,a:s.a,room:c<0?null:[w.rooms[c].a,w.rooms[c].q]};}""")
        for i, (n, f, a, q, b, d) in enumerate(pages):
            fl = bytearray(24)
            for x in ALL[:i]: fl[x >> 3] |= 1 << (x & 7)
            s = nxt(fl); ok = s and s['f'] == f and s['name'] == n and s['a'] == a and (s['room'] == [a, q] or f == 0xBC and s['room'] is None)
            bad += not ok; print('Next before %-19s %s%s' % (n, s, '' if ok else '  <-- FAIL'), flush=True)
        fl = bytearray(24)
        for x in ALL: fl[x >> 3] |= 1 << (x & 7)
        s = nxt(fl); bad += s is not None; print('Next after it all:', s)
    print('playthrough', 'FAILED %d' % bad if bad else 'PASS'); sys.exit(bool(bad))
