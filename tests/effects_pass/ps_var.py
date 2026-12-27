"""The copies: each a list of (text in 0.10's LookRenderer.java, what it becomes). 'now' is 0.10; 'app' whatever the app has today; 'hod' Harmony of Dissonance Dual 0.7's strengths."""
import cm
SRC = {'app': __file__.replace('\\', '/').rsplit('/tests/', 1)[0] + '/app/src/com/jack/cotmdual/LookRenderer.java'}
OPTS = {'noshine': ('fx', 'lcd'), 'nofx': ('water', 'lcd'), 'grid': ('lcd',)}
FOGL = "lit = mix(lit, lit * .55 + uTint * .16 + e * .35, fog) + e1;"; LAMP = "e = e2 * .55 + e3 * .85 + e4 * .9;"; SHADOW = ".12 + .62 * smoothstep(.0, .75, ms.r)"; EDGE = "lit *= 1. - .22 * smoothstep(.55, 1.9, dot(c, c));"
WANT = "Math.max(.52f, Math.min(.95f, .27f / Math.max(mean, .05f)))"; TINT = "tint[i] += (to[i] - tint[i])"
HALO = "c * smoothstep(.35, .85, mx) * .8)"; COOL = "max(warm * smoothstep(.75, .95, c.r), cool) * .22"
def mix(lo=.92, aim=.46, mood=.4, lamp=1.3, spr=.3, ceil=2., cool=.2, edge=.10, shade=.45):
    return [(WANT, "Math.max(%sf, Math.min(1f, %sf / Math.max(mean, .05f)))" % (lo, aim)), (TINT, "tint[i] += (1 + (to[i] - 1) * %sf - tint[i])" % mood), ("mix(2.3, .8, spr)", "mix(%s, %s, spr)" % (lamp, spr)),
        (LAMP, LAMP + " e /= 1. + %s * max(e.r, max(e.g, e.b));" % ceil), (HALO, "c * smoothstep(.35, .85, mx) * (.12 + .33 * smoothstep(.55, .8, c.r)))"), (COOL, "max(warm * smoothstep(.75, .95, c.r), cool * %s) * .22" % cool),
        (EDGE, EDGE.replace('.22', str(edge))), (SHADOW, SHADOW.replace('.62', str(shade)))]
ROLL = "vec3 roll(vec3 lit){ float x = max(lit.r, max(lit.g, lit.b)); if (x > .8) { float y = .8 + .2 * (1. - exp(-(x - .8) * 1.6));"
KNEE = [(ROLL, "vec3 roll(vec3 lit, vec3 raw){ float x = max(lit.r, max(lit.g, lit.b)), k = clamp(max(raw.r, max(raw.g, raw.b)), .8, .99); if (x > k) { float y = k + (1. - k) * (1. - exp(-(x - k) * .32 / (1. - k)));"), ("vec3 lit = roll(col);", "vec3 lit = roll(col, raw);")]   # presses only what the light adds over the pixel's own brightness
V = {    'now': [], 'app': [], 'grid': [], 'noshine': [], 'nofx': [],
    'hod': mix(),
    'knee': mix() + KNEE,
    'v11': mix(mood=.25) + KNEE + [("amb * (.86 * wall + 1.12 *", "amb * (.92 * wall + 1.04 *"), ("wall * (.12 + 0.45", "wall * (.08 + 0.45")],     # 0.11: the wall behind and the stone in front closer to each other
    'nolamp': [(LAMP, "e = vec3(0.);")],                                                             # what shines lights nothing round it
    'noglow': [(FOGL, FOGL.replace(' + e1;', ';'))],                                                 # no glow laid over it
    'nofog': [(FOGL, "lit += e1;")],                                                                 # no mist
    'nobase': [("vec3 amb = uTint * uLevel;", "vec3 amb = vec3(1.);"), ("amb = amb * (.86 * wall + 1.12 *", "amb = amb * (1. * wall + 1. *")],  # the stone as light as the game has it
    'noedge': [(EDGE, "")],                                                                          # no dark corners
    'noshadow': [("col *= 1. - uDepth * wall * (.12 + .62 * smoothstep(.0, .75, ms.r) + .38 * ms.g * (1. - ms.r));", "")],
}
