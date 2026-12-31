package com.jack.cotmdual;

import android.opengl.GLES20;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

/**
 * LOOKS (0.7, from Aria of Sorrow Dual 0.6): the top screen drawn with OpenGL, for "Light and mood", "Layered depth", "Hits and spells", "Water and shine" and
 * "Screen look". The game isn't touched: native/cotmwide.c hands over each frame as three pictures (the picture, the wall alone, the far picture alone) and what
 * every pixel is, and this lights them. Nothing is placed by hand: what is bright and coloured in the picture gives the light, so candles, fire and spells work in
 * every room. Sparks and rings are LookFx, trails TRAIL, water and floors in FINAL; the screen look (SCREEN), an LCD's grid or a CRT, goes over the finished
 * picture, every frame, rooms or not.
 *
 * One frame: what shines (EMIT) is spread by four blurs, each half the size of the last (near glow to room light); what stands in front (MASK) is blurred for the
 * shadows on the wall; FINAL puts it together at the screen's own size, the game's pixels kept sharp. A frame that isn't a room is shown as it is.
 * No Android code but GLES20, so tests/looks_draw.py runs this very class on the desktop.
 */
final class LookRenderer implements android.opengl.GLSurfaceView.Renderer {
    /** native/gbacore.h's LOOK_HEAD, LOOK_MAGIC and LOOK_MAX: a header of int32, three pictures (one when it isn't a room). */
    static final int HEAD_BYTES = 512, MAGIC = 0x4C544F43, MAX_W = 336, BYTES = HEAD_BYTES + MAX_W * 160 * 12;
    /** Light and mood 0..1, layered depth 0..1 (how far the wall slides, 1 = 5 pixels at the picture's sides), the picture's shape as GameView has it. */
    volatile float light = 1, depth = 1;
    volatile boolean stretch, integer;
    /** Hits and spells (LookFx, and what glows leaves a trail), water and shine. */
    volatile boolean fx = true, water = true;
    /** The screen look: 0 off, 1 LCD grid, 2 CRT with curved glass, 3 CRT, flat. The Link and the menus have the same from assets/link/screen.js. */
    volatile int screen = 0;
    /** Why this device can't draw it, or null. */
    volatile String failed;
    interface Host { void again(); void failed(String why); }
    Host host;

    private final FrameQueue queue = new FrameQueue(BYTES);
    int w, h, texW, pad, camX, camY, area = -1, room = -1, tick;
    private int inRoom;                                       // frames since coming in
    private int trailX, trailY, trailRoom = -1;
    private boolean have, isRoom, stepped;
    private final Target whole = new Target();               // the finished picture, as large as it stands on the screen, for SCREEN
    private int pScreen, uSS, uSK;
    private final LookFx sparks = new LookFx();
    private int sparkN;
    boolean wet;                                              // there is water in the picture
    private float mean; float level = .6f;                          // the room's brightness, and the light it is given, eased
    final float[] tint = { 1, 1, 1 };

    /** What gba_look wrote, and how many bytes of it. */
    void submit(ByteBuffer b, int bytes) {
        synchronized (queue) { queue.put(b, bytes / 2, 1); }
    }
    void clear() { synchronized (queue) { queue.clear(); } have = false; }

    // ------------------------------------------------------------------ the shaders
    static final String HEAD = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n"
            + "varying vec2 vUv;\nuniform vec2 uT;\n";
    static final String VS = "attribute vec2 aPos;\nvarying vec2 vUv;\nvoid main(){ vUv = aPos * .5 + .5; gl_Position = vec4(aPos, 0., 1.); }\n";
    /** What shines, as its square root (8 bits go further). Class: 0 far, 1 wall, 2 front, 3 sprite, 4 see-through sprite, 5 mist, 6 flat. dull (0.23): a creature's own body, which only has the colours of fire (LF_DULL). */
    static final String EMIT = HEAD + "uniform sampler2D uA;\n"
            + "void main(){ vec4 a = texture2D(uA, vUv); float k = floor(a.a * 7.97 + .01); vec3 c = a.rgb; vec3 e = vec3(0.);\n"
            + " float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b)), l = dot(c, vec3(.3, .55, .15));\n"
            + " float warm = smoothstep(.62, .85, c.r) * smoothstep(.30, .50, c.r - c.b) * smoothstep(.18, .42, c.g);\n"
            + " float cool = smoothstep(.65, .9, mx) * smoothstep(.5, .7, c.g) * smoothstep(.2, .4, mx - mn) * (1. - step(.72, c.r));\n"
            + " if (k > 2.5 && k < 4.5) { e = c * max(warm, cool); if (k > 3.5) e = max(e, c * smoothstep(.35, .85, mx) * (.12 + .33 * smoothstep(.55, .8, c.r))); float dull = step(7.5, mod(floor(a.a * 255. + .5), 16.)); e *= 1. - dull; }\n"
            + " else if (k > .5 && k < 2.5) e = c * max(warm * smoothstep(.75, .95, c.r), cool * .2) * .22;\n"
            + " else if (k < .5) e = c * smoothstep(.25, .8, l) * .022;\n"
            + " gl_FragColor = vec4(sqrt(e), 1.); }\n";
    /** r: stone in front, g: sprites. */
    static final String MASK = HEAD + "uniform sampler2D uA;\n"
            + "void main(){ float k = floor(texture2D(uA, vUv).a * 7.97 + .01); gl_FragColor = vec4(k > 1.5 && k < 2.5 ? 1. : 0., k > 2.5 && k < 3.5 ? 1. : 0., 0., 1.); }\n";
    static final String BLUR = HEAD + "uniform sampler2D uA;\nuniform vec2 uStep;\nuniform float uGain;\n"
            + "vec3 g(float i){ vec3 c = texture2D(uA, vUv + uStep * i).rgb; return c * c; }\n"
            + "void main(){ vec3 s = g(0.) * .1995 + (g(1.) + g(-1.)) * .1760 + (g(2.) + g(-2.)) * .1210 + (g(3.) + g(-3.)) * .0648 + (g(4.) + g(-4.)) * .0270 + (g(5.) + g(-5.)) * .0114;\n"
            + " gl_FragColor = vec4(sqrt(min(s * uGain, 1.)), 1.); }\n";
    /** FINAL's own functions: what a pixel is, noise, and the light on it. shade(): raw as the game has it, n its slope, wall / spr / far 0 or 1. */
    static final String LIT = "uniform sampler2D uM, uL1, uL2, uL3, uL4;\nuniform vec3 uTint;\nuniform float uLight, uLevel, uTick;\n"
            + "vec2 what(float al){ float v = floor(al * 255. + .5), k = floor(v / 32.); return vec2(k, v - k * 32.); }\n"
            + "float hash(vec2 p){ p = fract(p * vec2(.1031, .1130)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }\n"
            + "float noise(vec2 p){ vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y); }\n"
            + "vec3 sq(vec3 c){ return c * c; }\n"
            + "float lum(vec3 c){ return dot(c, vec3(.3, .55, .15)); }\n"
            + "float caustic(vec2 p){ float t = uTick * .02; p *= vec2(.13, .21); float d = noise(p + vec2(t, t * .6)) - noise(p * 1.35 + vec2(7. - t * .8, t * .7)); d = 1. - abs(d) * 4.; return d > 0. ? d * d * d * (.3 + .7 * noise(p * .4 + 9.)) : 0.; }\n"
            + "vec2 sway(vec2 p){ float t = uTick * .06; return vec2(sin(p.y * .30 + t * 1.3) + .6 * sin(p.y * .13 - t + p.x * .05), 0.); }\n"
            + "vec3 e1, e;\n"
            + "vec3 shade(vec3 col, vec3 raw, vec2 u, vec2 one, vec2 n, float wall, float spr, float far){\n"
            + " e1 = sq(texture2D(uL1, u).rgb); vec3 e2 = sq(texture2D(uL2, u).rgb), e3 = sq(texture2D(uL3, u).rgb), e4 = sq(texture2D(uL4, u).rgb);\n"
            + " e = e2 * .55 + e3 * .85 + e4 * .9; e /= 1. + 2. * max(e.r, max(e.g, e.b)); vec2 o = 9. * one;\n"
            + " vec2 g = vec2(lum(texture2D(uL3, u + vec2(o.x, 0.)).rgb) - lum(texture2D(uL3, u - vec2(o.x, 0.)).rgb), lum(texture2D(uL3, u + vec2(0., o.y)).rgb) - lum(texture2D(uL3, u - vec2(0., o.y)).rgb));\n"
            + " float f = clamp(1. + dot(n, g / (length(g) + .03)) * 2.6, .25, 2.1);\n"         // stone lit from the side the light is on
            + " vec3 amb = uTint * uLevel; amb = amb * (.92 * wall + 1.04 * (1. - wall) * (1. - far) * (1. - spr)) + mix(amb, vec3(1.), .42) * spr + (vec3(.84) + .10 * uTint) * far;\n"
            + " vec3 lit = col * (amb + e * f * mix(1.3, .3, spr) * (1. - far * .85));\n"
            + " float self = spr * clamp(lum(e1) * 1.2, 0., 1.) * smoothstep(.6, .9, max(raw.r, max(raw.g, raw.b)));\n"
            + " lit = mix(lit, raw * 1.08, self); e1 = e1 * .16 + e2 * .14; e1 = e1 * (1. - spr * .55) + e3 * .05; return lit; }\n"   // what shines isn't in the shade; e1: the glow over it
            // presses together only what the light adds over the pixel's own brightness: white marble keeps its veins (tests/effects_pass)
            + "vec3 roll(vec3 lit, vec3 raw){ float x = max(lit.r, max(lit.g, lit.b)), k = clamp(max(raw.r, max(raw.g, raw.b)), .8, .99); if (x > k) { float y = k + (1. - k) * (1. - exp(-(x - k) * .32 / (1. - k))); lit *= y / x; lit += (1. - lit) * clamp((x - 1.6) * .25, 0., .5); } return lit; }\n";
    static final String FINAL = HEAD + LIT
            + "uniform sampler2D uA, uB, uC;\nuniform vec4 uView;\nuniform float uDepth, uWater, uShine;\nuniform vec2 uCam;\n"
            + "void main(){\n"
            + " vec2 p = uView.xy + vec2(vUv.x, 1. - vUv.y) * uView.zw, q = (floor(p) + .5) / uT, u = p / uT, one = 1. / uT, w = p + uCam;\n"
            + " vec4 a = texture2D(uA, q); vec2 kf = what(a.a); float k = kf.x; vec3 col = a.rgb;\n"
            + " if (k > 5.5) { gl_FragColor = vec4(col, 1.); return; }\n"
            + " float wet = mod(kf.y, 2.) * uWater, slide = 0., d0 = what(texture2D(uC, q).a).y;\n"
            + " if (wet > .5) { slide = sway(w).x * min(1., .35 + d0 * .1 + step(d0, .5)); vec2 s = vec2((floor(p.x + slide) + .5) * one.x, q.y); vec4 b = texture2D(uA, s); vec2 kb = what(b.a);\n"
            + "  if (mod(kb.y, 2.) > .5 && kb.x < 5.5) { q = s; a = b; k = kb.x; col = a.rgb; } else slide = 0.; }\n"      // under water it all sways
            + " float far = 0., wall = 0., spr = k > 2.5 ? 1. : 0.; vec2 n = vec2(0.);\n"
            + " if (k < 1.5) {\n"                                                            // the sky or the wall: the wall lies a little further back, so it draws in towards the middle
            + "  float cx = uView.x + uView.z * .5; vec2 s = vec2(cx + (p.x + slide - cx) * (1. + .035 * uDepth), p.y); s = (floor(s) + .5) / uT;\n"
            + "  vec4 b = texture2D(uB, s), c = texture2D(uC, q); vec2 kc = what(c.a); if (b.a < .06 && kc.x > .5 && kc.x < 1.5 && k > .5) { s = q; b = texture2D(uB, s); }\n"   // never uncovers what the game leaves empty
            + "  if (b.a > .06) { wall = 1.; col = b.rgb; float l = lum(col); vec4 r = texture2D(uB, s + vec2(one.x, 0.)), d = texture2D(uB, s + vec2(0., one.y));\n"
            + "   n = vec2(r.a > .06 ? l - lum(r.rgb) : 0., d.a > .06 ? l - lum(d.rgb) : 0.); }\n"
            + "  else { far = 1.; col = c.rgb; }\n"
            + " } else { float l = lum(col); vec4 r = texture2D(uA, q + vec2(one.x, 0.)), d = texture2D(uA, q + vec2(0., one.y));\n"
            + "  n = vec2(abs(r.a - a.a) < .06 ? l - lum(r.rgb) : 0., abs(d.a - a.a) < .06 ? l - lum(d.rgb) : 0.) * (1. - .6 * spr); }\n"
            + " vec3 raw = col; vec2 m0 = texture2D(uM, u).rg; m0 *= m0;\n"
            + " if (uDepth > 0.) {\n"                                                        // shadows on the wall, from the stone and from who stands before it
            + "  vec2 ms = texture2D(uM, u - vec2(1.6, 3.) * one).rg; ms *= ms;\n"
            + "  col *= 1. - uDepth * wall * (.08 + .45 * smoothstep(.0, .75, ms.r) + .38 * ms.g * (1. - ms.r));\n"
            + "  col = mix(col, vec3(lum(col)) * vec3(.95, .95, 1.1), .10 * far * uDepth);\n"
            + " }\n"
            + " float bright = 1.; e = vec3(0.);\n"
            + " if (uLight > 0.) {\n"
            + "  vec3 lit = shade(col, raw, u, one, n, wall, spr, far);\n"
            + "  vec2 fp = w * vec2(.034, .085); float fog = noise(fp + vec2(uTick * .0016, 0.)) * .65 + noise(fp * 2.3 - vec2(uTick * .0023, 0.)) * .35;\n"
            + "  vec2 mf = texture2D(uM, u + vec2(0., 5.) * one).rg; fog = smoothstep(.35, .85, fog) * mf.r * mf.r * (1. - m0.r) * (1. - spr * .6) * .55 * (1. - wet);\n"
            + "  lit = mix(lit, lit * .55 + uTint * .16 + e * .35, fog) + e1;\n"               // mist along the ground, in the light's colour
            + "  bright = mix(1., uLevel, uLight); col = mix(col, lit, uLight);\n"
            + " }\n"
            + " if (wet > .5) {\n"                                                            // light that plays on what is under water; the surface, and what lies above in it
            + "  col += (col * .9 + .04) * caustic(w) * (1. - spr * .7) * vec3(.8, 1., 1.1) * (.24 + e);\n"
            + "  if (d0 > .5) { float r = d0 - .5, o = sin(r * 1.2 - uTick * .11 + w.x * .09) * (.4 + r * .16); vec2 s = vec2((floor(p.x + o) + .5) * one.x, q.y - (2. * d0 - 1.) * one.y); vec4 m = texture2D(uA, s); vec2 km = what(m.a);\n"
            + "   if (km.x < 5.5 && mod(km.y, 2.) < .5 && s.y > 0.) col = mix(col, m.rgb * bright * vec3(.85, .97, 1.1) + e * .2, .55 * (1. - d0 / 16.));\n"
            + "   if (d0 < 2.5) col += vec3(.30, .42, .50) * (d0 < 1.5 ? .55 + .6 * noise(vec2(w.x * .16 + uTick * .05, uTick * .04)) : .22 * noise(vec2(w.x * .2 - uTick * .06, 3.))) * (.6 + uLevel * .5); }\n"
            + " } else if (k > 1.5 && k < 2.5 && uShine > 0. && d0 > .5) {\n"                  // a polished floor
            + "  vec2 s = vec2(q.x, q.y - (2. * d0 - 1.) * one.y); vec4 m = texture2D(uA, s); vec2 km = what(m.a);\n"
            + "  if (s.y > 0. && km.x < 5.5 && (km.x < 1.5 || km.x > 2.5) && mod(km.y, 2.) < .5) { float f = uShine * (1. - d0 / 16.); col = mix(col, m.rgb * (km.x > 2.5 ? mix(1., bright, .5) : bright) + e * .25, f * (.30 + .45 * lum(m.rgb))); } }\n"
            + " if (uLight > 0.) { vec3 lit = roll(col, raw); vec2 c = (p - uView.xy) / uView.zw * 2. - 1.; lit *= 1. - .10 * smoothstep(.55, 1.9, dot(c, c)); col = mix(col, lit, uLight) + (hash(gl_FragCoord.xy + fract(uTick * .37) * 61.) - .5) / 255.; }\n"
            + " gl_FragColor = vec4(col, 1.);\n}\n";
    /** HITS AND SPELLS. What glows and moves leaves a trail: last frame's, moved with the room and fading, and this frame's sprites (as its square root).
     *  Plain red isn't fire (EMIT's own rule): till 0.11 the red lining of a bat's wings left a glow behind it. */
    static final String TRAIL = HEAD + "uniform sampler2D uA, uP;\nuniform vec2 uShift;\nuniform float uKeep;\n"
            + "void main(){ vec2 s = vUv + uShift / uT, o = .4 / uT; vec3 t = vec3(0.); if (s.x > 0. && s.x < 1. && s.y > 0. && s.y < 1.) t = max((texture2D(uP, s + o).rgb + texture2D(uP, s - o).rgb) * .5 * uKeep - .012, 0.);\n"
            + " vec4 a = texture2D(uA, vUv); float k = floor(a.a * 7.97 + .01); vec3 c = a.rgb, n = vec3(0.); if (k > 2.5 && k < 4.5) { float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));\n"
            + "  float warm = smoothstep(.7, .9, c.r) * smoothstep(.34, .55, c.r - c.b) * smoothstep(.18, .42, c.g), cool = smoothstep(.7, .9, mx) * smoothstep(.55, .75, c.g) * smoothstep(.25, .45, mx - mn); n = c * max(warm, cool); if (k > 3.5) n = max(n, c * smoothstep(.45, .9, mx) * .7); float dull = step(7.5, mod(floor(a.a * 255. + .5), 16.)); n *= 1. - dull; }\n"
            + " gl_FragColor = vec4(max(t, sqrt(n * .8)), 1.); }\n";
    /** Everything drawn into a scene: a picture's columns and rows (from the visible corner), and how deep it lies, through one matrix. */
    static final String VS_SPARK = "attribute vec4 aPos;\nattribute vec4 aCol;\nuniform mat4 uW;\nuniform vec3 uAt;\nvarying vec4 vP, vC;\nvarying vec2 vA;\n"
            + "void main(){ vP = aPos; vC = aCol; vA = aPos.xy; gl_Position = uW * vec4(aPos.x - uAt.x, 80. - aPos.y, uAt.y, 1.); }\n";
    static final String SPARK = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\nvarying vec4 vP, vC;\nvarying vec2 vA;\nuniform sampler2D uA;\nuniform vec2 uT;\nuniform vec2 uRoot;\n"
            + "void main(){ if (uRoot.y > .5 && texture2D(uA, (floor(vA) + .5) / uT).a > .74) discard; float r = dot(vP.zw, vP.zw), f; if (r > 1.) discard;\n"     // not over the HUD
            + " if (vC.a < .5) f = (1. - r) * (1. - r) * 1.5; else if (vC.a < 1.5) { r = sqrt(r); f = smoothstep(.80, .95, r) * smoothstep(1., .96, r) * .62; } else f = (1. - r) * (1. - r) * .26;\n"
            + " vec3 c = vC.rgb * f; gl_FragColor = vec4(uRoot.x > .5 ? sqrt(c * .16) : c, 0.); }\n";
    /** The trail over the picture, or into what shines (uRoot.x). */
    static final String GLOW = HEAD + "uniform sampler2D uA, uP;\nuniform vec4 uView;\nuniform vec2 uRoot;\n"
            + "void main(){ vec2 p = uRoot.x > .5 ? vUv * uT : uView.xy + vec2(vUv.x, 1. - vUv.y) * uView.zw; float k = floor(texture2D(uA, (floor(p) + .5) / uT).a * 7.97 + .01); vec3 t = texture2D(uP, p / uT).rgb;\n"
            + " if (uRoot.x > .5) gl_FragColor = vec4(k > 2.5 && k < 4.5 ? vec3(0.) : t * .35, 0.); else gl_FragColor = vec4(k > 5.5 ? vec3(0.) : t * t * (k > 2.5 ? .12 : .75), 0.); }\n";

    // ------------------------------------------------------------------ GL
    private static final class Target { int tex, fb, w, h; }
    private final Target mask0 = new Target(), mask1 = new Target(), mask2 = new Target(), emit = new Target();
    private final Target[] across = new Target[4], down = new Target[4];
    { for (int i = 0; i < 4; i++) { across[i] = new Target(); down[i] = new Target(); } }
    private final int[] pics = new int[3];
    private final Target[] trail = { new Target(), new Target() };
    private int trailAt;
    private int pEmit, pMask, pBlur, pFinal, pTrail, pSpark, pGlow, quad, sparkBuf, targetsFor;
    int index;                                                // the corners of quads, six to each
    private final FloatBuffer sparkV = ByteBuffer.allocateDirect(LookFx.MAX * 4 * LookFx.FLOATS * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    private final float[] sparkA = new float[LookFx.MAX * 4 * LookFx.FLOATS], flatM = new float[16];
    private int uET, uEA, uMT, uMA, uBT, uBA, uBStep, uBGain, uFT, uFView, uFTint, uFLight, uFDepth, uFLevel, uFTick, uFCam, uFWater, uFShine;
    private int uTT, uTShift, uTKeep, uSW, uSAt, uST, uSRoot, uGT, uGView, uGRoot;
    private static final String[] SAMPLERS = { "uA", "uB", "uC", "uM", "uL1", "uL2", "uL3", "uL4" };
    private static final float[] GAIN = { 5f, 1.7f, 2.0f, 2.2f };
    private final int[] one = new int[1];
    private boolean ok;

    /** How each area feels: the shade's colour, about 1 in all. RAM-MAP.md has the areas' order. */
    private static final float MOOD = .25f;                    // how much of it gets into the light: at full strength (till 0.10) pale stone turned blue or brown
    private static final float[][] MOODS = {
        { 1.02f, .84f, 1.22f },  // Sealed Room: violet
        { 1.08f, 1.00f, .86f },  // Catacomb: earth
        { .94f, .98f, 1.08f },   // Abyss Stairway: its cream stone goes grey under more
        { 1.00f, .92f, 1.12f },  // Audience Room
        { 1.09f, .93f, 1.02f },  // Triumph Hallway: rose
        { 1.10f, .98f, .88f },   // Machine Tower: brass
        { .86f, .90f, 1.30f },   // Eternal Corridor
        { .84f, .90f, 1.32f },   // Chapel Tower: moonlight
        { 1.14f, .98f, .84f },   // Underground Warehouse: lamp-lit brown
        { .94f, 1.06f, .98f },   // Underground Gallery: moss
        { .82f, 1.02f, 1.16f },  // Underground Waterway: water
        { .96f, .86f, 1.26f },   // Outer Wall: open air
        { .84f, .94f, 1.28f },   // Observation Tower
        { 1.08f, .84f, 1.16f },  // Ceremonial Room
        { 1.16f, .90f, .90f },   // Battle Arena
    };

    /** How much a floor shines, by area: marble and lacquer more than rock and earth. */
    private static final float[] SHINE = { .8f, .3f, .4f, 1, 1, .5f, .8f, .7f, .4f, .3f, .6f, .3f, .8f, .9f, .6f };
    float shine() { return water && area >= 0 && area < SHINE.length ? SHINE[area] : 0; }

    /** uA the finished picture; uS its size in the game's pixels and on the screen; uK: 1 LCD or 2 CRT, the glass's curve, how strong. In light, not in colour values: a
     *  pattern that averages 1 keeps the picture as bright as it was, but for its brightest. The same text as screen.js's BODY (tests/screen_look.py).
     *  Each screen pixel gets the share of the LCD's dark line that falls inside it (dark: the line's sum up to there). Asking only whether the pixel's middle lies in
     *  the line loses lines wherever the scale isn't a whole number. As cells near 3 screen pixels the line moves half a screen pixel into its cell, or two pixels would
     *  share it and it would pale. A CRT's line is wider where the picture is bright but carries no more light for that (.42 / w), or pale patches glare and dark ones
     *  sink. "screen_look.py even" measures both, patch by patch and line by line. */
    static final String SCREEN = HEAD + "uniform sampler2D uA;\nuniform vec4 uS;\nuniform vec3 uK;\n"
            + "vec3 row(vec2 g){ float x = floor(g.x), p = g.x - x - .5, y = (floor(g.y) + .5) / uS.y; vec3 w = exp(-4.3 * vec3((p + 1.) * (p + 1.), p * p, (p - 1.) * (p - 1.)));\n"
            + " vec3 a = texture2D(uA, vec2((x - .5) / uS.x, y)).rgb, b = texture2D(uA, vec2((x + .5) / uS.x, y)).rgb, c = texture2D(uA, vec2((x + 1.5) / uS.x, y)).rgb; return (a * a * w.x + b * b * w.y + c * c * w.z) / (w.x + w.y + w.z); }\n"
            + "vec2 dark(vec2 e){ vec2 m = min(abs(e), vec2(.16667)); return sign(e) * (m - 3. * m * m); }\n"
            + "vec3 beam(vec3 c, float p){ float w = .30 + .22 * sqrt(dot(c, vec3(.3, .59, .11))); return c * exp(-p * p / (w * w)) * (.42 / w); }\n"
            + "void main(){ vec2 c = vUv * 2. - 1., b = c * (1. + uK.y * vec2(.028, .045) * c.yx * c.yx), g = (b * .5 + .5) * uS.xy, f = fract(g); vec3 d;\n"
            + " if (uK.x < 1.5) { d = texture2D(uA, vUv).rgb; d *= d; vec2 h = uS.xy / uS.zw, e = f - h * .5 * clamp((h - .2) * 10., 0., 1.), l; e -= step(.5, e); l = (dark(e + h * .5) - dark(e - h * .5)) / h;\n"
            + "  float k = 17.4 / (1. + 2.9 * h.x * h.x); vec3 s = abs(f.x - vec3(.1667, .5, .8333)); s = min(s, 1. - s); s = sqrt(k / 17.4) * exp(-s * s * k);\n"
            + "  d *= mix(vec3(1.), (.64 + .86 * s) * (1. - .38 * l.x) * (1. - .55 * l.y) * 1.17, uK.z);\n"
            + " } else { vec3 a = row(g); float p = f.y - .5, q = p < 0. ? -1. : 1.; vec3 t = beam(a, p) + beam(row(g + vec2(0., q)), p - q);\n"
            + "  float m = mod(floor(vUv.x * uS.z * .5), 3.); t *= (vec3(.78) + .52 * vec3(m < .5, m > .5 && m < 1.5, m > 1.5)) * 1.41; d = mix(a, t, uK.z);\n"
            + "  d *= 1. - .24 * clamp(dot(c, c) - .6, 0., 1.) * uK.y; vec2 o = abs(b); d *= step(max(o.x, o.y), 1.); }\n"
            + " gl_FragColor = vec4(sqrt(min(d, 1.)), 1.); }\n";

    @Override public void onSurfaceCreated(GL10 g, EGLConfig c) {
        ok = false; pScreen = 0; whole.tex = whole.fb = 0; targetsFor = 0; have = false; trailRoom = -1;
        for (Target t : trail) t.tex = t.fb = 0;
        for (Target t : new Target[] { mask0, mask1, mask2, emit }) t.tex = t.fb = 0;
        for (int i = 0; i < 4; i++) across[i].tex = across[i].fb = down[i].tex = down[i].fb = 0;
        pEmit = program(EMIT); pMask = program(MASK); pBlur = program(BLUR); pFinal = program(FINAL);
        pTrail = program(TRAIL); pGlow = program(GLOW); pSpark = program(VS_SPARK, SPARK, "aCol");
        if (pEmit == 0 || pMask == 0 || pBlur == 0 || pFinal == 0 || pTrail == 0 || pGlow == 0 || pSpark == 0) return;
        uET = at(pEmit, "uT"); uEA = at(pEmit, "uA"); uMT = at(pMask, "uT"); uMA = at(pMask, "uA");
        uBT = at(pBlur, "uT"); uBA = at(pBlur, "uA"); uBStep = at(pBlur, "uStep"); uBGain = at(pBlur, "uGain");
        uFT = at(pFinal, "uT"); uFView = at(pFinal, "uView"); uFTint = at(pFinal, "uTint"); uFLight = at(pFinal, "uLight"); uFDepth = at(pFinal, "uDepth");
        uFLevel = at(pFinal, "uLevel"); uFTick = at(pFinal, "uTick"); uFCam = at(pFinal, "uCam");
        uFWater = at(pFinal, "uWater"); uFShine = at(pFinal, "uShine");
        uTT = at(pTrail, "uT"); uTShift = at(pTrail, "uShift"); uTKeep = at(pTrail, "uKeep"); uSW = at(pSpark, "uW"); uSAt = at(pSpark, "uAt"); uST = at(pSpark, "uT"); uSRoot = at(pSpark, "uRoot");
        uGT = at(pGlow, "uT"); uGView = at(pGlow, "uView"); uGRoot = at(pGlow, "uRoot");
        GLES20.glUseProgram(pTrail); GLES20.glUniform1i(at(pTrail, "uA"), 0); GLES20.glUniform1i(at(pTrail, "uP"), 1);
        GLES20.glUseProgram(pGlow); GLES20.glUniform1i(at(pGlow, "uA"), 0); GLES20.glUniform1i(at(pGlow, "uP"), 1);
        GLES20.glUseProgram(pSpark); GLES20.glUniform1i(at(pSpark, "uA"), 0);
        GLES20.glUseProgram(pFinal);
        for (int i = 0; i < SAMPLERS.length; i++) GLES20.glUniform1i(at(pFinal, SAMPLERS[i]), i);
        FloatBuffer v = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
        v.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }); v.position(0);
        GLES20.glGenBuffers(1, one, 0); quad = one[0];
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, quad);
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, 32, v, GLES20.GL_STATIC_DRAW);
        GLES20.glEnableVertexAttribArray(0);
        GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, 0);
        GLES20.glGenBuffers(1, one, 0); sparkBuf = one[0];
        GLES20.glGenBuffers(1, one, 0); index = one[0];
        java.nio.ShortBuffer ix = ByteBuffer.allocateDirect(LookFx.MAX * 12).order(ByteOrder.nativeOrder()).asShortBuffer();
        for (int i = 0; i < LookFx.MAX; i++) { int k = i * 4; ix.put((short) k).put((short) (k + 1)).put((short) (k + 2)).put((short) (k + 2)).put((short) (k + 1)).put((short) (k + 3)); }
        ix.position(0); GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, index); GLES20.glBufferData(GLES20.GL_ELEMENT_ARRAY_BUFFER, LookFx.MAX * 12, ix, GLES20.GL_STATIC_DRAW);
        GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDisable(GLES20.GL_DEPTH_TEST);
        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 4);
        ok = true;
    }
    @Override public void onSurfaceChanged(GL10 g, int width, int height) { w = width; h = height; }

    int at(int p, String n) { return GLES20.glGetUniformLocation(p, n); }
    private void fail(String why) { if (failed == null) { failed = why; if (host != null) host.failed(why); } }
    private int shader(int type, String src) {
        int s = GLES20.glCreateShader(type);
        GLES20.glShaderSource(s, src); GLES20.glCompileShader(s);
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, one, 0);
        if (one[0] == 0) { fail("shader: " + GLES20.glGetShaderInfoLog(s)); return 0; }
        return s;
    }
    private int program(String fs) { return program(VS, fs, null); }
    int program(String vs, String fs, String second) {
        int v = shader(GLES20.GL_VERTEX_SHADER, vs), f = shader(GLES20.GL_FRAGMENT_SHADER, fs);
        if (v == 0 || f == 0) return 0;
        int p = GLES20.glCreateProgram();
        GLES20.glAttachShader(p, v); GLES20.glAttachShader(p, f);
        GLES20.glBindAttribLocation(p, 0, "aPos"); if (second != null) GLES20.glBindAttribLocation(p, 1, second);
        GLES20.glLinkProgram(p);
        GLES20.glGetProgramiv(p, GLES20.GL_LINK_STATUS, one, 0);
        if (one[0] == 0) { fail("link: " + GLES20.glGetProgramInfoLog(p)); return 0; }
        return p;
    }
    /** The light's textures, in units 3 to 7. */
    private void lightBind() { bind(3, mask2.tex); for (int i = 0; i < 4; i++) bind(4 + i, down[i].tex); }
    int texture(int tw, int th, int filter) {
        GLES20.glGenTextures(1, one, 0); int t = one[0];
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, t);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, filter);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, filter);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, tw, th, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
        return t;
    }
    private void drop(Target t) {
        if (t.tex != 0) { one[0] = t.tex; GLES20.glDeleteTextures(1, one, 0); }
        if (t.fb != 0) { one[0] = t.fb; GLES20.glDeleteFramebuffers(1, one, 0); }
        t.tex = t.fb = 0;
    }
    private void make(Target t, int tw, int th) {
        t.w = tw; t.h = th; t.tex = texture(tw, th, GLES20.GL_LINEAR);
        GLES20.glGenFramebuffers(1, one, 0); t.fb = one[0];
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb);
        GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, t.tex, 0);
        if (GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER) != GLES20.GL_FRAMEBUFFER_COMPLETE) fail("framebuffer");
    }
    /** Everything the size of the game's picture (it changes between a room, 300 wide, and a menu, 240). */
    private void targets(int tw) {
        if (targetsFor != 0) { GLES20.glDeleteTextures(3, pics, 0); for (Target t : new Target[] { mask0, mask1, mask2, emit }) drop(t); for (int i = 0; i < 4; i++) { drop(across[i]); drop(down[i]); } drop(trail[0]); drop(trail[1]); }
        targetsFor = tw; trailRoom = -1; make(trail[0], tw, 160); make(trail[1], tw, 160);
        for (int i = 0; i < 3; i++) pics[i] = texture(tw, 160, GLES20.GL_NEAREST);
        make(mask0, tw, 160); make(mask1, tw, 160); make(mask2, tw, 160); make(emit, tw, 160);
        for (int i = 0; i < 4; i++) { int d = 2 << i; make(across[i], (tw + d - 1) / d, 160 / d); make(down[i], (tw + d - 1) / d, 160 / d); }
    }
    private void into(Target t) { GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb); GLES20.glViewport(0, 0, t.w, t.h); }
    void bind(int unit, int tex) { GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + unit); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex); }
    void draw() { GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4); }
    private void blur(Target from, Target a, Target b, float gain) {
        into(a); bind(0, from.tex); GLES20.glUniform2f(uBStep, 1f / a.w, 0); GLES20.glUniform1f(uBGain, 1); draw();
        into(b); bind(0, a.tex); GLES20.glUniform2f(uBStep, 0, 1f / b.h); GLES20.glUniform1f(uBGain, gain); draw();
    }

    /** The unit square for the programs that fill a rectangle; the others set their own and call this after. */
    void square() { GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, quad); GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, 0); }

    /** Under the queue's lock: the next frame's pictures to the GPU. */
    private boolean take() {
        synchronized (queue) {
            FrameQueue.Slot q = queue.take();
            if (q == null) return false;
            ByteBuffer b = q.pic; b.clear();
            if (b.getInt(0) != MAGIC) return queue.waiting();
            int tw = b.getInt(4), at = HEAD_BYTES;
            if (tw != targetsFor) targets(tw);
            texW = tw; pad = b.getInt(8); camX = b.getInt(12); camY = b.getInt(16); isRoom = b.getInt(32) != 0;
            for (int i = 0; i < (isRoom ? 3 : 1); i++) { bind(0, pics[i]); at = upload(b, at, tw, 160); }
            int was = area * 1000 + room;
            if (isRoom) mood(b.getInt(20), b.getInt(24), b.getInt(28) / 255f);
            if (!isRoom || was != area * 1000 + room) sparks.clear();
            wet = false; if (isRoom && water) for (int y = 4; y < 160 && !wet; y += 8) for (int x = 4; x < tw; x += 8) { int v = b.get(HEAD_BYTES + (y * tw + x) * 4 + 3); if ((v & 1) != 0 && (v & 0xE0) != 0xC0) { wet = true; break; } }
            float sx = b.getInt(64), sy = b.getInt(68);
            if (isRoom && fx) for (int i = 0, n = Math.min(24, b.getInt(72)); i < n; i++) sparks.event(b.getInt(80 + i * 16), b.getInt(84 + i * 16), b.getInt(88 + i * 16), b.getInt(92 + i * 16), sx, sy);
            sparks.step(sx, sy); if (!fx) sparks.clear();
            have = stepped = true;
            return queue.waiting();
        }
    }
    /** The bound texture's next picture, tw x th RGBA at byte at; returns where the one after it starts. */
    int upload(ByteBuffer b, int at, int tw, int th) {
        b.clear(); b.limit(at + tw * th * 4); b.position(at);
        GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, tw, th, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, b);
        b.clear(); return at + tw * th * 4;
    }
    /** The sparks through a matrix, added to what is there. root: into what shines. */
    private void sparks(float[] m, boolean root, boolean hud) {
        if (sparkN == 0) return;
        GLES20.glUseProgram(pSpark); GLES20.glUniformMatrix4fv(uSW, 1, false, m, 0); GLES20.glUniform3f(uSAt, texW / 2f, 0, 0); GLES20.glUniform2f(uST, texW, 160); GLES20.glUniform2f(uSRoot, root ? 1 : 0, hud ? 1 : 0);
        bind(0, pics[0]);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, sparkBuf); GLES20.glEnableVertexAttribArray(1);
        GLES20.glVertexAttribPointer(0, 4, GLES20.GL_FLOAT, false, LookFx.FLOATS * 4, 0); GLES20.glVertexAttribPointer(1, 4, GLES20.GL_FLOAT, false, LookFx.FLOATS * 4, 16);
        GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, index); GLES20.glDrawElements(GLES20.GL_TRIANGLES, sparkN * 6, GLES20.GL_UNSIGNED_SHORT, 0);
        GLES20.glDisableVertexAttribArray(1); square();
    }
    static void scale(float[] m, float x, float y) { java.util.Arrays.fill(m, 0); m[0] = x; m[5] = y; m[15] = 1; }
    private void trails() {
        boolean same = trailRoom == area * 1000 + room && Math.abs(camX - trailX) <= 32 && Math.abs(camY - trailY) <= 32;
        GLES20.glUseProgram(pTrail); GLES20.glUniform2f(uTT, texW, 160); GLES20.glUniform2f(uTShift, same ? camX - trailX : 0, same ? camY - trailY : 0); GLES20.glUniform1f(uTKeep, same ? .93f : 0);
        int to = 1 - trailAt; into(trail[to]); bind(0, pics[0]); bind(1, trail[trailAt].tex); draw(); trailAt = to;
        trailX = camX; trailY = camY; trailRoom = area * 1000 + room;
    }
    /** The room's light: a bright room is darkened more than a dark one, so every room ends up about as light. The brightest the stone has been since coming in
     *  counts, or a fade to black would be lit up again; after the way in it rises slowly, or a flash would leave the room darker till he goes. */
    private void mood(int a, int r, float m) {
        boolean first = area < 0;
        if (a != area || r != room) { area = a; room = r; mean = 0; inRoom = 0; }
        if (m > mean) mean += (m - mean) * (inRoom++ < 40 ? 1 : .02f); else inRoom++;
        float want = Math.max(.92f, Math.min(1f, .46f / Math.max(mean, .05f)));
        level += (want - level) * (first ? 1 : .08f);
        float[] to = MOODS[a >= 0 && a < MOODS.length ? a : 0];
        for (int i = 0; i < 3; i++) tint[i] += (1 + (to[i] - 1) * MOOD - tint[i]) * (first ? 1 : .08f);
    }

    @Override public void onDrawFrame(GL10 g) {
        if (!ok || failed != null) { black(); return; }
        stepped = false;
        boolean more = take();
        if (!have || w <= 0 || h <= 0) { black(); return; }
        tick++;
        boolean glow = isRoom && fx;
        GLES20.glDisable(GLES20.GL_BLEND);
        square();
        if (isRoom) {
            if (glow && stepped) {
                trails();
                sparkN = sparks.fill(sparkA, camX - pad, camY);
                if (sparkN > 0) { sparkV.clear(); sparkV.put(sparkA, 0, sparkN * 4 * LookFx.FLOATS); sparkV.flip(); GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, sparkBuf); GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, sparkN * 16 * LookFx.FLOATS, sparkV, GLES20.GL_DYNAMIC_DRAW); square(); }
            }
            if (!glow) { sparkN = 0; trailRoom = -1; }
            GLES20.glUseProgram(pMask); GLES20.glUniform1i(uMA, 0); GLES20.glUniform2f(uMT, texW, 160);
            into(mask0); bind(0, pics[0]); draw();
            if (light > 0) {
                GLES20.glUseProgram(pEmit); GLES20.glUniform1i(uEA, 0); GLES20.glUniform2f(uET, texW, 160); into(emit); bind(0, pics[0]); draw();
                if (glow) {                                   // the trails and sparks light the room too
                    GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_ONE);
                    trailOver(true, 0); scale(flatM, 2f / texW, -1 / 80f); sparks(flatM, true, false);
                    GLES20.glDisable(GLES20.GL_BLEND);
                }
            }
            GLES20.glUseProgram(pBlur); GLES20.glUniform1i(uBA, 0); GLES20.glUniform2f(uBT, texW, 160);
            blur(mask0, mask1, mask2, 1);
            if (light > 0) for (int i = 0; i < 4; i++) blur(i == 0 ? emit : down[i - 1], across[i], down[i], GAIN[i]);
        }
        int pw = texW - 2 * pad, look = screen; int[] d = place(w, h, pw, 160, stretch, integer);
        if (look > 0 && pScreen == 0) {
            pScreen = program(SCREEN); if (pScreen == 0) { black(); return; }
            GLES20.glUseProgram(pScreen); GLES20.glUniform1i(at(pScreen, "uA"), 0); uSS = at(pScreen, "uS"); uSK = at(pScreen, "uK");
        }
        if (whole.tex != 0 && (look == 0 || whole.w != d[2] || whole.h != d[3])) drop(whole);
        if (look > 0) { if (whole.tex == 0) make(whole, d[2], d[3]); into(whole); }
        else {
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0);
            black();
            GLES20.glViewport(d[0], h - d[1] - d[3], d[2], d[3]);
        }
        GLES20.glUseProgram(pFinal);
        GLES20.glUniform2f(uFT, texW, 160); GLES20.glUniform4f(uFView, pad, 0, pw, 160);
        GLES20.glUniform3f(uFTint, tint[0], tint[1], tint[2]);
        GLES20.glUniform1f(uFLight, isRoom ? light : 0); GLES20.glUniform1f(uFDepth, isRoom ? depth : 0); GLES20.glUniform1f(uFLevel, level); GLES20.glUniform1f(uFTick, tick % 100000);
        GLES20.glUniform1f(uFWater, isRoom && water ? 1 : 0); GLES20.glUniform1f(uFShine, isRoom ? shine() : 0);
        GLES20.glUniform2f(uFCam, camX, camY);
        for (int i = 0; i < 3; i++) bind(i, pics[i]);
        lightBind();
        draw();
        if (glow) {
            GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_ONE);
            trailOver(false, pw); scale(flatM, 2f / pw, 1 / 80f); sparks(flatM, false, true);
            GLES20.glDisable(GLES20.GL_BLEND);
        }
        if (look > 0) {
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0);
            black();
            GLES20.glViewport(d[0], h - d[1] - d[3], d[2], d[3]);
            GLES20.glUseProgram(pScreen); GLES20.glUniform4f(uSS, pw, 160, d[2], d[3]);
            GLES20.glUniform3f(uSK, Math.min(look, 2), look == 2 ? 1 : 0, Math.max(0, Math.min(1, (Math.min(d[2] / (float) pw, d[3] / 160f) - 1.5f) / 1.5f)));
            bind(0, whole.tex); draw();
        }
        if (more && host != null) host.again();
    }
    private void trailOver(boolean root, int pw) {
        GLES20.glUseProgram(pGlow); GLES20.glUniform2f(uGT, texW, 160); GLES20.glUniform4f(uGView, pad, 0, pw, 160); GLES20.glUniform2f(uGRoot, root ? 1 : 0, 0);
        bind(0, pics[0]); bind(1, trail[trailAt].tex); draw();
    }
    private void black() { GLES20.glViewport(0, 0, w, h); GLES20.glClearColor(0, 0, 0, 1); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT); }

    /** Where a pw x ph picture goes on a W x H screen: left, top, width, height. GameView.layoutGame's own sums, so its border and this fit. */
    static int[] place(int W, int H, int pw, int ph, boolean stretch, boolean integer) {
        if (stretch) return new int[] { 0, 0, W, H };
        float s = Math.min(W / (float) pw, H / (float) ph);
        if (integer && s >= 1) s = (float) Math.floor(s);
        float gw = pw * s, gh = ph * s, x = (W - gw) / 2f, y = (H - gh) / 2f;
        int l = Math.round(x), t = Math.round(y);
        return new int[] { l, t, Math.round(x + gw) - l, Math.round(y + gh) - t };
    }
}
