"""cm.py - shared helpers for the desktop driver (out/host/drive).
Test material lives in ~/cotm-work (COTM_WORK): rom.gba, saves/*.sav, st/*.st. Nothing from the game is kept in the project."""
import os, shutil, subprocess, struct, tempfile
W = os.environ.get('COTM_WORK', os.path.expanduser('~/cotm-work'))
DRIVE = os.path.expanduser('~/.cache/cotm-dual-build/out/host/drive')
ROM = W + '/rom.gba'
# drive.c's dump layout
IW, EW, IO, PAL, VRAM, OAM = 0, 0x8000, 0x48000, 0x48400, 0x48800, 0x60800

def run(lines, sav=None, tag=None):
    """Runs driver lines; sav = a battery save to start from. Returns stdout."""
    d = tempfile.mkdtemp(prefix='cm_', dir=W)
    try:
        if sav: shutil.copy(sav, d + '/game.sav')
        with open(d + '/s.txt', 'w') as f: f.write('\n'.join(lines) + '\n')
        r = subprocess.run([DRIVE, ROM, d + '/s.txt', d], capture_output=True, text=True, errors='replace')
        if r.returncode: raise SystemExit('driver %d: %s' % (r.returncode, r.stderr[-800:]))
        return r.stdout
    finally: shutil.rmtree(d, ignore_errors=True)

class Dump:
    def __init__(s, path): s.b = open(path, 'rb').read()
    def off(s, a):
        r = a >> 24
        return {2: EW + (a & 0x3FFFF), 3: IW + (a & 0x7FFF), 4: IO + (a & 0x3FF), 5: PAL + (a & 0x3FF),
                6: VRAM + (a & 0x1FFFF), 7: OAM + (a & 0x3FF)}[r]
    def u8(s, a): return s.b[s.off(a)]
    def u16(s, a): return struct.unpack_from('<H', s.b, s.off(a))[0]
    def s16(s, a): return struct.unpack_from('<h', s.b, s.off(a))[0]
    def u32(s, a): return struct.unpack_from('<I', s.b, s.off(a))[0]
    def mem(s, a, n): o = s.off(a); return s.b[o:o + n]

def png(ppm, scale=1):
    from PIL import Image
    im = Image.open(ppm)
    return im.resize((im.width * scale, im.height * scale), 0) if scale > 1 else im

def sheet(files, out, cols=4, scale=1):
    from PIL import Image
    ims = [png(f, scale) for f in files]; w = max(i.width for i in ims); h = max(i.height for i in ims)
    rows = (len(ims) + cols - 1) // cols
    s = Image.new('RGB', (cols * (w + 4), rows * (h + 4)), (60, 0, 60))
    for k, i in enumerate(ims): s.paste(i, ((k % cols) * (w + 4), (k // cols) * (h + 4)))
    s.save(out)
