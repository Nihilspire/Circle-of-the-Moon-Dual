"""wide_play.py menus|new|doors|off - WIDE by playing: the game's own menus, a new game from boot (title, story, first room), doors both ways,
and turning it off. Every shot's middle is checked against mGBA's own picture (wcheck). Shots go to ~/cotm-work/pshots."""
import os, re, sys, cm
fail = 0
W = cm.W; out = W + '/pshots'; os.makedirs(out, exist_ok=True)
def chk(o, tag):
    global fail
    n = w = b = 0; odd = []
    for m in re.finditer(r'wcheck (\S+) w (\d+) s (-?\d+) room (\d+) main (\d+) bad (\d+) at (\S+) blk (\d+)/(\d+)', o):
        n += 1; w += int(m[2]) > 240
        if int(m[6]): b += 1; odd.append((m[1], m[6]))
    fail += b > 0 or not n; print(tag, 'checks', n, 'wide', w, 'middle differs', b, odd[:6])
which = sys.argv[1]
if which == 'menus':
    for st in ('w1', 'new2'):
        L = ['load %s/st/%s.st' % (W, st), 'wide 284', 'run 60']; k = 0
        def step(b, n, L=L):
            global k
            if b: L.append('tap ' + b)
            for i in range(4): L.extend(['run %d' % (n // 4), 'wcheck %s%d' % (st, k)])
            L.append('shot %s/%s_%02d.ppm' % (out, st, k)); k += 1
        for b, n in (('', 20), ('T', 8), ('', 60), ('D', 30), ('A', 80), ('B', 80), ('T', 80), ('', 60), ('E', 8), ('', 60), ('D', 40), ('E', 80), ('', 60), ('W', 60), ('Q', 60), ('', 60)): step(b, n)
        chk(cm.run(L), st)
elif which == 'new':
    L = ['wide 284', 'run 200']
    for i in range(60): L += ['run %d %s' % (20, 'T' if i % 3 == 0 else 'A' if i % 3 == 1 else ''), 'run 30', 'wcheck f%d' % i] + (['shot %s/new_%02d.ppm' % (out, i)] if i % 3 == 0 else [])
    o = cm.run(L); chk(o, 'new game')
elif which == 'doors':
    L = ['load %s/st/w1.st' % W, 'wide 284', 'run 100 L']
    for i in range(80): L += ['run 3 L', 'wcheck d%d' % i] + (['shot %s/door_%02d.ppm' % (out, i // 5)] if i % 5 == 0 else [])
    L += ['run 60']
    for i in range(80): L += ['run 3 R', 'wcheck b%d' % i]
    chk(cm.run(L), 'doors')
elif which == 'off':
    walk = ['run 23 R', 'run 11 RA', 'run 30 LA', 'run 9 B', 'run 40 L', 'tap T', 'run 60', 'tap T', 'run 90 R']
    a = cm.run(['load %s/st/w1.st' % W, 'run 40'] + walk * 3 + ['ramhash x', 'shot %s/off_a.ppm' % out])
    b = cm.run(['load %s/st/w1.st' % W, 'wide 284', 'run 40', 'wide 0'] + ['run 0'] + walk * 3 + ['ramhash x', 'shot %s/off_b.ppm' % out])
    h = [re.search(r'ramhash x (\w+)', o)[1] for o in (a, b)]
    fail += h[0] != h[1]; print('off after on: memory and picture', 'the same' if h[0] == h[1] else 'DIFFER', h)
    # on all the way: the game's own state (EWRAM, and the save-relevant values) goes the same way
    for t, w in (('n', 0), ('w', 284)): cm.run(['load %s/st/w1.st' % W, 'wide %d' % w, 'run 40'] + walk * 3 + ['dump %s/off_%s.bin' % (out, t)])
    d = [cm.Dump('%s/off_%s.bin' % (out, t)) for t in 'nw']
    e = [x.mem(0x02000000, 0x40000) for x in d]; df = [i for i in range(0x40000) if e[0][i] != e[1][i]]
    fail += bool(df); print('on all the way: work RAM bytes that differ', len(df), [hex(0x02000000 + i) for i in df[:8]])
sys.exit(bool(fail))
