"""watch.py - cotmwatch.c on the driver: kills counted, the tracked drop, the pictures. watch.py [sheet.png]"""
import cm, json, struct, sys, rooms
W = cm.W; rom = rooms.rom
def J(out): return [json.loads(l[6:]) for l in out.splitlines() if l.startswith('watch ')]
def pics(path):
    b = open(path, 'rb').read(); o = 4 + 141 * 4 + (20 if b[:4] == b'CWK2' else 0); r = {}
    while o < len(b):
        i, w, h, t = b[o:o + 4]; o += 4; r[i] = (w, h, struct.unpack_from('<%dH' % (w * h), b, o)); o += w * h * 2
    return r
def image(p):
    from PIL import Image
    w, h, d = p; im = Image.new('RGBA', (w, h)); im.putdata([((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8, 255) if c >> 15 else (0, 0, 0, 0) for c in d]); return im
