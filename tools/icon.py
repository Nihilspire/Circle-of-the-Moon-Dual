# Draws the launcher icon, no game art: a round gold frame with the full moon and a castle in it, DUAL across its foot, on rings of violet (the look the other Dual apps share).
# Adaptive (Android 8+: background, foreground, monochrome for themed icons) and one plain rounded square for older ones.   python3 tools/icon.py [preview.png]
import os, sys
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 54                                                                       # the 108 dp layer in cells of 2 dp; what is always seen is a circle of 16.5 cells round the middle
RINGS = (7, (26, 16, 44)), (13, (40, 26, 66)), (20, (56, 37, 90)), (26, (72, 49, 114)), (99, (89, 62, 138))
INK, HI, GOLD, LOW = (24, 20, 37), (254, 231, 97), (254, 174, 52), (190, 122, 43)
NIGHT, NIGHT2, MOON, SEA, RIM, WIN = (20, 18, 52), (38, 34, 84), (255, 246, 214), (226, 208, 166), (240, 226, 188), (254, 174, 52)
DUAL = '####..#...#..###..#....', '#...#.#...#.#...#.#....', '#...#.#...#.#...#.#....', '#...#.#...#.#####.#....', '#...#.#...#.#...#.#....', '#...#.#...#.#...#.#....', '####...###..#...#.#####'
CX, CY = 27, 26
def dist(x, y, cx=CX, cy=CY): return ((x - cx) ** 2 + (y - cy) ** 2) ** .5
# the castle: for each column from the frame's left to its right, how many cells high it stands (row 37 is the lowest seen; the word covers rows 31 to 37)
CASTLE = dict(zip(range(-11, 12), (8, 11, 9, 8, 12, 16, 12, 9, 9, 14, 17, 21, 17, 14, 9, 9, 11, 14, 11, 8, 9, 10, 8)))
WINDOWS = (0, 15), (0, 11), (-6, 11), (6, 10), (-10, 8)

def layers():
    bg = Image.new('RGB', (N, N)); fg = Image.new('RGBA', (N, N)); mono = Image.new('RGBA', (N, N)); W = (255, 255, 255, 255)
    for y in range(N):
        for x in range(N):
            bg.putpixel((x, y), next(c for r, c in RINGS if dist(x + .5, y + .5, 27, 27) < r)); d = dist(x, y); c = None
            if d < 11.7:
                m = dist(x, y, 27, 25); c = NIGHT2 if m < 11.2 else NIGHT
                if m < 10.2: c = RIM if m > 9.3 else SEA if dist(x, y, 22, 20) < 2.3 or dist(x, y, 24, 23) < 1.5 or dist(x, y, 32, 21) < 2 or dist(x, y, 30, 17) < 1.2 or dist(x, y, 34, 26) < 1.5 else MOON
                up = 38 - y; dark = up <= CASTLE.get(x - CX, 0)
                if dark: c = WIN if (x - CX, up) in WINDOWS else INK
                if m < 10.2 and not dark: mono.putpixel((x, y), W)
            elif d < 12.5: c = INK
            elif d < 14.7:
                c = HI if d < 13.6 and y - CY > 0 or d >= 13.6 and x + y < CX + CY else LOW if d >= 13.6 and x + y > CX + CY + 9 else GOLD
                if d >= 12.9: mono.putpixel((x, y), W)
            elif d < 15.6: c = INK
            if c: fg.putpixel((x, y), c + (255,))
    for y in range(31, 38):                                                  # no gold between the letters
        for x in range(17, 35): fg.putpixel((x, y), INK + (255,)); mono.putpixel((x, y), (0, 0, 0, 0))
    for y, row in enumerate(DUAL):                                           # a dark edge under and beside the letters, then the letters
        for x, k in enumerate(row):
            if k == '#':
                for dx, dy in ((0, 1), (-1, 0), (1, 0), (0, -1)): fg.putpixel((16 + x + dx, 31 + y + dy), INK + (255,)); mono.putpixel((16 + x + dx, 31 + y + dy), (0, 0, 0, 0))
    for y, row in enumerate(DUAL):
        for x, k in enumerate(row):
            if k == '#': fg.putpixel((16 + x, 31 + y), W); mono.putpixel((16 + x, 31 + y), W)
    return bg, fg, mono

def main():
    bg, fg, mono = layers(); far = max(dist(x, y, 26.5, 26.5) for x in range(N) for y in range(N) if mono.getpixel((x, y))[3]); print('furthest cell from the middle %.1f of 16.5' % far); assert far <= 16.5
    whole = bg.convert('RGBA'); whole.alpha_composite(fg); big = whole.crop((7, 6, 47, 46)).resize((960, 960), 0); mask = Image.new('L', (960, 960)); ImageDraw.Draw(mask).rounded_rectangle((0, 0, 959, 959), 190, 255); big.putalpha(mask)
    for dpi, k in ('mdpi', 2), ('hdpi', 3), ('xhdpi', 4), ('xxhdpi', 6), ('xxxhdpi', 8):
        d = f'{ROOT}/app/res/mipmap-{dpi}'; os.makedirs(d, exist_ok=True)
        for n, im in ('background', bg), ('foreground', fg), ('monochrome', mono): im.resize((N * k, N * k), 0).save(f'{d}/ic_launcher_{n}.png', optimize=True)
        big.resize((24 * k, 24 * k), Image.LANCZOS).save(f'{d}/ic_launcher.png', optimize=True)
    d = f'{ROOT}/app/res/mipmap-anydpi-v26'; os.makedirs(d, exist_ok=True)
    open(f'{d}/ic_launcher.xml', 'w', newline='\n').write('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n' + ''.join(f'    <{n} android:drawable="@mipmap/ic_launcher_{n}"/>\n' for n in ('background', 'foreground', 'monochrome')) + '</adaptive-icon>\n')
    if len(sys.argv) > 1:                                                    # as a launcher cuts it: round, square, themed, and small
        s = Image.new('RGB', (1240, 460), (50, 54, 60)); seen = whole.crop((9, 9, 45, 45)).resize((432, 432), 0); m = Image.new('L', (432, 432)); ImageDraw.Draw(m).ellipse((0, 0, 431, 431), 255); s.paste(seen, (10, 14), m); s.paste(big.resize((300, 300)), (460, 14), big.resize((300, 300)))
        t = Image.new('RGBA', (N, N), (42, 58, 92, 255)); t.paste((200, 216, 255), (0, 0), mono); t = t.crop((9, 9, 45, 45)).resize((288, 288), 0); s.paste(t, (780, 14), m.resize((288, 288)))
        for x, z in (460, 108), (590, 72), (690, 48): s.paste(seen.resize((z, z), Image.LANCZOS), (x, 335), m.resize((z, z)))
        s.save(sys.argv[1])
    print('icons written')
main()
