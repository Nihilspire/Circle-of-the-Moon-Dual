# Draws the launcher icon: a castle before a full moon, drawn here, no game art. python3 tools/icon.py
import os
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 48
im = Image.new('RGB', (N, N)); p = im.load()
c5 = lambda *c: tuple(v << 3 | v >> 2 for v in c)
for y in range(N):
    for x in range(N):
        d = ((x - 24) ** 2 + (y - 20) ** 2) ** .5
        sea = ((x - 18) ** 2 + (y - 14) ** 2 < 14) or ((x - 31) ** 2 + (y - 12) ** 2 < 7) or ((x - 15) ** 2 + (y - 23) ** 2 < 6)
        p[x, y] = c5(27, 25, 19) if d < 15.5 and (sea or d > 14.5) else c5(31, 30, 24) if d < 15.5 else c5(9, 8, 17) if d < 19 else c5(5, 5, 14) if d < 24 else c5(2, 2, 9)
def tower(x, hw, wall, tip, c):
    for i in range(-hw, hw + 1):
        for y in range(42 - wall, 44): p[x + i, y] = c
    for i in range(-hw - 1, hw + 2):
        top = 42 - wall - round((tip - wall) * (1 - abs(i) / (hw + 1.6)) ** 1.6)
        for y in range(max(0, top), 43 - wall): p[x + i, y] = c
far, near = c5(3, 3, 10), c5(1, 1, 5)
for t in ((16, 1, 17, 24), (32, 2, 18, 27)): tower(*t, far)
for t in ((24, 2, 25, 38), (12, 2, 10, 17), (37, 2, 11, 19), (19, 2, 13, 13), (29, 2, 14, 14)): tower(*t, near)
for x in range(N):
    for y in range(38 + (abs(x - 24) > 15) * min(6, (abs(x - 24) - 15) // 2), N): p[x, y] = near
for x, y in ((24, 21), (24, 26), (32, 27), (12, 35), (29, 33), (37, 34)): p[x, y] = p[x, y + 1] = c5(31, 24, 8)
for dpi, size in (('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)):
    d = f'{ROOT}/app/res/mipmap-{dpi}'
    os.makedirs(d, exist_ok=True)
    im.resize((size, size), Image.NEAREST).save(f'{d}/ic_launcher.png')
print('icons written')
