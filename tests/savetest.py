"""savetest.py - loading a state must never touch the game's own save (game.sav), whenever it comes (0.9; from Harmony of Dissonance Dual's, first Zero
Mission Dual's). DRIVE= tries another driver; it fails on 0.8's core.
mGBA writes a changed save out about 15 frames after the game's last write. A state loaded inside that time left the write waiting: what got written then was
the save inside the state, or what the game had just saved was dropped. The player's save here is 17666 (st/w1 stands in its save room), the slot is another
player's (st/new, 34902)."""
import os, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import cm
DRIVE = os.environ.get('DRIVE') or cm.DRIVE; W = tempfile.mkdtemp(prefix='savet_', dir=cm.W); rd = lambda p: open(p, 'rb').read()
SAV = cm.W + '/saves/castlevania-circle-of-the-moon.%s.sav'; SLOT, WRITER = cm.W + '/st/new.st', cm.W + '/st/w1.st'
real = rd(SAV % 17666)[:0x8000]; other = rd(SAV % 34902)[:0x8000]; bad = []; n = 0
STAND = ['poke %08X %02X' % (0x02000034 + k, v) for k, v in enumerate(struct.pack('<hhhh', 0, 120, 0, 127))]   # onto the save point
START = ['load ' + WRITER, 'run 5'] + STAND; AGAIN = ['run 200', 'run 200 L', 'run 100', 'run 150 R', 'run 100'] + STAND       # it saves once a visit: out by the left door and back
KEYS = [(60, ''), (12, 'U'), (60, ''), (6, 'A'), (400, '')]                                    # up, then Yes
def check(ok, what):
    global n; n += 1
    if not ok: bad.append(what); print('FAIL', what)
def go(j):
    """Runs a script on its own copy of the save. Its game.sav afterwards, what it printed, the files it wrote."""
    name, lines = j; d = W + '/' + name; os.makedirs(d); open(d + '/game.sav', 'wb').write(real); open(d + '/s.txt', 'w').write('\n'.join(lines).replace('@', d) + '\n')
    r = subprocess.run([DRIVE, cm.ROM, d + '/s.txt', d], cwd=d, capture_output=True, text=True, errors='replace'); assert r.returncode == 0, r.stderr[-300:]
    s = rd(d + '/game.sav')[:0x8000]; x = {f: rd(d + '/' + f) for f in os.listdir(d) if f[-4:] in ('.bin', '.log')}; shutil.rmtree(d); return s, r.stdout, x
def many(jobs):
    with ThreadPoolExecutor(8) as ex: return list(ex.map(go, jobs))
def writes(lines, more):
    """the frames, counted from the end of `lines`, in which the game writes to its save during `more`"""
    o = go(('trace', lines + ['lag', 'trace E000000 E010000 9999999 @/w.log'] + more + ['trace off'])); t0 = int([l for l in o[1].splitlines() if l.startswith('frame ')][-1].split()[1])
    return sorted({int(l.split()[0]) - t0 for l in o[2]['w.log'].decode().splitlines()})
def route(upto):
    L, t = [], 0
    for f, b in KEYS + [(10 ** 6, '')]:
        f = min(f, upto - t)
        if f <= 0: break
        L.append('run %d %s' % (f, b)); t += f
    return L
def whose(s): return 'the old save is' if s == real else 'the slot\'s save is' if s == other else 'something else is'
try:
    assert real in rd(WRITER) and other in rd(SLOT) and real != other, 'the test states hold other saves than expected'
    # 1: a slot loaded N frames after the ROM, as the launcher and a quick load at the start do
    w = writes([], ['run 700']); print('starting up, the game writes in', len(w), 'frames', w[:1], w[-1:]); boot = go(('boot', ['run 700']))[0]
    N = [0, 1, 2, 3, 5, 8, 12, 15, 18, 20, 25, 30, 40, 60, 90, 120, 240, 600]
    for f, (s, o, x) in zip(N, many([('b%d' % f, (['run %d' % f] if f else []) + ['load ' + SLOT, 'run 600']) for f in N])):
        check('load 1' in o, 'boot + %d: the slot loads' % f); check(s == (boot if w and f > w[0] else real), 'boot + %d: %s there' % (f, whose(s)))
    want = go(('want', ['load ' + SLOT, 'dump @/a.bin']))[2]['a.bin']
    for f in (10, 300): check(go(('m', ['run %d' % f, 'load ' + SLOT, 'dump @/a.bin']))[2]['a.bin'] == want, 'boot + %d: the game is exactly the slot\'s after the load' % f)
    # 2: the game saves, then a state is loaded, or the app is left, or the game reset: what it saved must be there
    w = writes(START, route(500)); check(w, 'the save point saves')
    if w:
        print('at the save point the game writes in frames', w[0], 'to', w[-1]); first = START + route(w[-1] + 120); saved = go(('saved', first))[0]
        check(saved not in (real, other), 'and its save changes'); check(go(('sk', START + route(w[-1] + 120) + ['load ' + SLOT, 'dump @/a.bin']))[2]['a.bin'] == want, 'after a save too, the game is exactly the slot\'s')
        T = [w[0] - 2, w[0]] + [w[-1] + k for k in (1, 2, 4, 6, 8, 10, 13, 15, 16, 17, 20, 30, 45, 60, 120)]
        def after(tag, before, tail, old, new, what, W=w):
            """The save made, then `tail` at moments round its last write. The player's file must be `old` until the game has written, `new` from then on."""
            for t, (s, o, x) in zip(T, many([('%s%d' % (tag, t), before + route(t + W[0] - w[0]) + tail) for t in T])): check(s == (old if t <= w[0] else new), '%s %+d frames from the write: %s there' % (what, t - w[-1], whose(s)))
        after('k', START, ['load ' + SLOT, 'run 600'], real, saved, 'a slot loaded')
        after('q', START, ['flush', 'quit'], real, saved, 'left')
        after('z', START, ['reset', 'run 600'], real, saved, 'reset')
        # a second save after coming back in: the first one is out, so the core now writes to the real save itself, not to the state's copy
        first += AGAIN; w2 = writes(first, route(500)); check(w2, 'the save point saves again')
        if w2:
            twice = go(('twice', first + route(w2[-1] + 120)))[0]; check(twice != saved, 'and its save changes again')
            after('r', first, ['load ' + SLOT, 'run 600'], saved, twice, 'saved twice, a slot loaded', w2); after('p', first, ['flush', 'quit'], saved, twice, 'saved twice, left', w2)
    # 3: a load on its own changes nothing on disk, and one that fails neither
    check(go(('idle', ['run 300', 'flush', 'load ' + SLOT, 'run 30']))[0] == go(('idle2', ['run 300', 'flush']))[0], 'a load on its own leaves the save as it was')
    s, o, x = go(('bad', ['run 10', 'load ' + SAV % 17666, 'run 600'])); check('load 0' in o and s == boot, 'a file that is no state is refused, and the save stays')
finally: shutil.rmtree(W)
print('savetest', n, 'checks', 'PASS' if not bad else '%d FAILED' % len(bad)); sys.exit(bool(bad))
