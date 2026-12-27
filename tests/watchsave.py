"""watchsave.py - the kill counts, the tracked drop and the pictures kept on disk (CWK2): saved, loaded in a new run, and a broken file refused."""
import cm, json, os, sys
W = cm.W; f = W + '/t/ws.bin'; g = W + '/t/ws2.bin'; J = lambda o: [json.loads(l[6:]) for l in o.splitlines() if l.startswith('watch ')]
src = sys.argv[1] if len(sys.argv) > 1 else W + '/t/all.pic'
o = cm.run(['wload ' + src, 'target 20 1', 'load %s/st/w1.st' % W, 'run 30', 'watch', 'wsave ' + f]); a = J(o)[-1]
o = cm.run(['wload ' + f, 'load %s/st/w1.st' % W, 'run 30', 'watch', 'wsave ' + g]); b = J(o)[-1]
same = a == b and open(f, 'rb').read() == open(g, 'rb').read(); print(o.splitlines()[0], '| target', a.get('target'), b.get('target'), '| the same', a == b, '| file the same', open(f, 'rb').read() == open(g, 'rb').read(), open(f, 'rb').read()[:4])
d = open(f, 'rb').read()
for n in (0, 3, 100, len(d) // 2, len(d) - 1):
    open(g, 'wb').write(d[:n]); print('cut at', n, cm.run(['wload ' + g, 'load %s/st/w1.st' % W, 'run 5', 'watch']).splitlines()[0])
os.remove(f); os.remove(g); print('watchsave', 'PASS' if same else 'FAILED'); sys.exit(not same)
