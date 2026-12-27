#!/bin/bash
# save.sh FILES... - Import save's reader on real .sps / .sav files, then each one booted: the game must list it at DATA SELECT.
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); O=$(mktemp -d); trap 'rm -rf "$O"' EXIT
python3 - "$ROOT" "$O" <<'P'
import sys
s=open(sys.argv[1]+'/app/src/com/jack/cotmdual/MainActivity.java',encoding='utf-8').read(); a=s.index('    static byte[] cartSave('); b=s.index('    void saveIo(')
open(sys.argv[2]+'/SaveTest.java','w').write(open(sys.argv[1]+'/tests/save/SaveTest.java').read().replace('// METHODS',s[a:b]))
P
javac -d "$O" "$O/SaveTest.java" && java -Dout="$O" -cp "$O" SaveTest "$@" || exit 1
cd "$ROOT/tests" && python3 - "$O" <<'P'
import cm, glob, sys
from concurrent.futures import ThreadPoolExecutor
def boot(f):
    o = cm.run(['run 400', 'tap T', 'run 60', 'tap T', 'run 60', 'tap A', 'run 90'] + ['tap A', 'run 120'] * 3 + ['run 120', 'peek 02025858 1', 'peek 02025664 1', 'peek 020253FC 2'], sav=f)
    return f.split('/')[-1], ' | '.join(l for l in o.splitlines() if l.startswith('0202'))
with ThreadPoolExecutor(4) as ex:
    r = list(ex.map(boot, sorted(glob.glob(sys.argv[1] + '/*.sav'))))
for x in r: print(*x)
print('in play from', sum('02025858: 01' in x[1] for x in r), 'of', len(r))
P
