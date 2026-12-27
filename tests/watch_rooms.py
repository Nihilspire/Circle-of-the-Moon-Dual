"""watch_rooms.py K/N out.json out.bin - walks into every room (bosses unbeaten) and records what cotmwatch.c takes for enemies:
object type, id, HP. For checking that nothing else counts, and that every enemy gets its picture."""
import cm, rooms, watch, json, sys
W = cm.W
if __name__ == '__main__':
    k, n = map(int, sys.argv[1].split('/')); out = []
    allr = [(a, q) for a in range(15) for q in range(rooms.AREAS[a])][k - 1::n]
    binf = sys.argv[3]; first = True
    for i in range(0, len(allr), 12):
        L = [] if first else ['wload ' + binf]
        for a, q in allr[i:i + 12]:
            e = rooms.enter(a, q); L += e[:1] + ['poke 0202538A 00', 'poke 0202538B 00'] + e[1:]
            f = W + '/t/wr%d_%d_%d.bin' % (k, a, q); L += ['watch', 'run 60', 'watch', 'dump ' + f]
        L.append('wsave ' + binf); first = False
        js = watch.J(cm.run(L))
        for j, (a, q) in enumerate(allr[i:i + 12]):
            f = W + '/t/wr%d_%d_%d.bin' % (k, a, q); d = cm.Dump(f); r = []
            for s in range(0x02004460, 0x02004460 + 0xBC * 100, 0xBC):
                if s >= d.u32(0x02025B78): break
                E = d.u32(s + 0x3C)
                if not d.u16(s) or not 0x02000000 <= E < 0x02004400: continue
                S = d.u32(E + 0x28)
                if not 0x02010000 <= S < 0x02026000 or S & 3 or d.u32(S + 0x10) != d.u32(s + 0x38): continue
                r.append((d.u16(s), d.s16(E + 0x1C), d.s16(E + 0x18)))
            out.append((a, q, d.u8(0x020253FC), d.u8(0x020253FD), js[2 * j + 1]['here'], js[2 * j + 1]['boss'], r))
            __import__('os').remove(f)
    json.dump(out, open(sys.argv[2], 'w'))
