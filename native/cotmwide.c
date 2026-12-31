/* cotmwide.c - WIDE: Circle of the Moon at 284 x 160 (16:9) instead of 240 x 160.
 *
 * Nothing in the game changes. mGBA calls wide_line() for every scanline, just before it draws its own 240 pixels, and
 * this file draws the same line a second time, wider, from the same registers, tiles, sprites and colours. What lies
 * past the GBA's screen comes from the game's own room maps (block maps in work RAM, blocks in the ROM), because the
 * tile map in video memory only holds what the 240 pixels need.
 *
 * The view stays inside the room: near a room's end the picture stops where the room does (S below), as the game's own
 * camera does. A room only one screen (256 px) wide is centred, and the 14 px either side show its edge mirrored and
 * darkened. The HUD (BG0) keeps to the picture's corners. Screens that aren't a room (titles, menus, the map) are left at 240 x 160.
 *
 * "wide_check": the middle of the wide line is drawn by this file too, so it can be compared with mGBA's own picture
 * (drive.c "wcheck", tests/wide). RAM addresses: RAM-MAP.md. */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "cotmwide.h"

#define EW(a) (ew + ((a) & 0x3FFFF))
static inline unsigned r16(const uint8_t *p) { return p[0] | p[1] << 8; }
static inline uint32_t r32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }

static int wide_w = 0;                  /* the width asked for; 0 = off */
static uint16_t out[160 * WIDE_MAX];
static int frame_ok, lines_ok, out_ok, hud_spread;
static int dbg_mis, dbg_n;             /* block map against video memory, entries that differ / looked at */

typedef struct {
  int world;                           /* drawn from the room's block map */
  int x0, y0;                          /* world position of screen pixel 0,0 */
  int s;                               /* this layer's shift: column c shows screen x = c - e + s */
  int bw, bh;                          /* room size in 32 px blocks */
  const uint8_t *map, *tab, *coll;     /* coll: its solidity, 16 cells a block (ROM), or NULL */
} Lay;
static Lay lay[4];
static int main_s, room_w, main_n;
static struct { int x[4], sh[4]; } hist[4];   /* the layer positions of the last frames, to match a scroll register to */
static int hist_n;

/* ---- LOOKS (0.7): what each layer is to the room, so light and depth can treat it by what it stands for */
#define MG 8                             /* columns drawn past each side of the picture, for the wall's shift */
#define PAD MG                           /* the line buffers' index of column 0 */
#define LINE (WIDE_MAX + 2 * PAD)
#define LOOK_PLANE (160 * LINE)
static int look_on, mg, play_n, role[4], look_x, look_y, look_area, look_room, look_n; static long look_sum;
enum { R_NONE, R_FAR, R_WALL, R_PLAY, R_FRONT, R_WATER };         /* skies; the wall behind; the layer Nathan stands on; in front of him; the Waterway's water, thinly over all */
static uint16_t look_px[3 * LOOK_PLANE]; static uint8_t look_cl[3 * LOOK_PLANE];
static uint8_t fdist[LINE], wdist[LINE], wat[LINE];               /* how far under a floor's top, under the water's surface; this line's water */
static uint8_t frn[LINE], frs[LINE];                              /* this line's stone: drawn there and solid; solid, whatever is drawn */
static uint32_t und[LINE];                                        /* the play layer without its stone, the wall drawn on a little behind it */
/* The layers behind that are open sky (or what stands against it), by their blocks' address: every back layer of the 257 rooms was looked at. The others are walls. */
static const uint32_t SKY[] = { 0x0851E5E4, 0x085608C8, 0x08563664, 0x08566864, 0x0856F9D4, 0x08581BC8, 0x0858B3D0, 0x085E50B8, 0x085E91BC, 0x085EC3BC, 0x085F7874, 0x085FA878, 0x08602DAC, 0x08606F78 };
/* The solidity code of this point of the room. The game has every code's shape as 8 x 8 values (080C98D0): 0x40 in one says stone */
static unsigned code_at(const Lay *L, int wx, int wy) {
  int bx = wx >> 5, by = wy >> 5; if (!L->coll || wx < 0 || wy < 0 || bx >= L->bw || by >= L->bh) return 0;
  return L->coll[(uint32_t)r16(L->map + (by * L->bw + bx) * 2) * 16 + (wy >> 3 & 3) * 4 + (wx >> 3 & 3)];
}
static int cell_front(const uint8_t *rom, unsigned k, int wx, int wy) { return k < 32 && r16(rom + 0xC98D0 + k * 128 + (wy & 7) * 16 + (wx & 7) * 2) >> 6 & 1; }
static int cell_water(unsigned k) { return k == 0x0A || k == 0x16 || k == 0x17; }

void wide_set(int w) { if (w > WIDE_MAX) w = WIDE_MAX; if (w && w < 240) w = 240; wide_w = w & ~1; if (!w) out_ok = 0; }
int wide_get(void) { return wide_w; }
const uint16_t *wide_frame(int *w) { if (!wide_w || !out_ok) return NULL; *w = wide_w; return out; }
void wide_debug(int *o) { o[0] = dbg_mis; o[1] = dbg_n; o[2] = main_s; o[3] = room_w; o[4] = main_n; o[5] = lay[1].s; o[6] = lay[2].s; o[7] = lay[3].s; }

static int near512(int reg, int want) { int d = (reg - want) & 511; if (d > 255) d -= 512; return want + d; }
static int clampi(int v, int a, int b) { return v < a ? a : v > b ? b : v; }
static int rnd16(uint32_t v) { return (int)(int32_t)(v + 0x8000) >> 16; }

/* What does this 8 x 8 cell of the layer hold? 0 nothing, 1 one colour all over, 2 something drawn */
static int cell_full(const WideSrc *g, const Lay *L, int n, int tx, int ty) {
  unsigned en = r16(L->tab + (uint32_t)r16(L->map + ((ty >> 2) * L->bw + (tx >> 2)) * 2) * 32 + (ty & 3) * 8 + (tx & 3) * 2);
  const uint8_t *t = g->vram + (r16(g->io + 8 + n * 2) >> 2 & 3) * 0x4000 + (en & 1023) * 32;
  if (t[0] >> 4 != (t[0] & 15)) return 2;
  for (int i = 1; i < 32; i++) if (t[i] != t[0]) return 2;
  return t[0] != 0;
}
/* In a one-screen room the game never shows the last 16 px (its camera stays at 0), and in a few rooms the wall was not
 * drawn there. True when a layer stops at column 29 in 8 rows or more (the opening shaft: 20), or nothing is drawn in
 * those two columns at all, or (0.21; the shaft 0/1, 220 rows of 224) the room's own layer is one plain colour there beside a
 * drawn column 29 in more than half its rows: the room then counts as 240 wide. With no layer to ask nothing says the edge is blank: 256. Looked at again when the room changes, and until
 * it has been in play for 8 frames (setup only comes here in play), so nothing seen while a room loads is kept. */
static int blank_edge(const WideSrc *g) {
  static uint32_t key[4]; static int ans, settled;
  uint32_t k[4]; for (int n = 0; n < 4; n++) k[n] = (lay[n].world ? (uint32_t)(lay[n].tab - g->rom) * 31 + lay[n].bh * 7 + r16(lay[n].map) : 0) + (uint32_t)(r16(g->ewram + 0x253FC) << 8);
  if (memcmp(k, key, sizeof k)) settled = 0; else if (settled >= 8) return ans; else settled++;
  memcpy(key, k, sizeof k); int any = 0, asked = 0; ans = 0;
  for (int n = 0; n < 4; n++) { const Lay *L = &lay[n]; int stops = 0, plain = 0;
    if (!L->world || L->bw < 8 || !(r16(g->io) >> (8 + n) & 1)) continue;
    asked = 1;
    for (int ty = 0; ty < L->bh * 4; ty++) {
      int c30 = cell_full(g, L, n, 30, ty), c31 = cell_full(g, L, n, 31, ty), c29 = L->bw == 8 ? cell_full(g, L, n, 29, ty) : 0;
      if (c30 || c31) any = 1; else if (c29) stops++;
      if (c30 < 2 && c31 < 2 && c29 == 2) plain++;
    }
    if (stops >= 8 || (n == main_n && plain * 2 > L->bh * 4)) ans = 1;
  }
  if (asked && !any) ans = 1;
  return ans;
}

/* The wide picture's left and right edge as screen x, from the game's memory alone (gbacore.c moves the start of the enemies that fly in from the side past them, 0.23).
 * 0: not in a room that is wider than the picture. */
int wide_sides(const uint8_t *ew, int *l, int *r) {
  int n = EW(0x02027898)[0]; if (wide_w <= 240 || EW(0x02025858)[0] != 1 || n > 2) return 0;
  int rw = EW(0x020278A0 + n * 4)[1] * 256, bw = (int16_t)r16(EW(0x020230F0 + (n + 1) * 0x40 + 0x10)) * 32, cam = (int16_t)(rnd16(r32(EW(0x02027760))));
  if (rw < 256 || rw > bw) rw = bw;
  if (rw < wide_w || cam < 0 || cam > rw - 240) return 0;
  int left = clampi(cam - (wide_w - 240) / 2, 0, rw - wide_w); *l = left - cam; *r = *l + wide_w; return 1;
}

/* Sprites that give no light (0.23). Gold armour, orange wings, straw and leaves have the colours of fire, and lit the room. The game keeps up to four kinds of enemy at hand (their
 * ids at 020279F0): colour row 8 + k, their drawings from tile 512 + 64 k on (RAM-MAP.md). So a creature's own pieces are known, and which of them are its fire: the ranges here
 * still shine. Later enemies that use the same drawings (the Battle Arena's) go by the first one's line. An enemy without a line is as before. */
static const struct { uint8_t id, a0, a1, b0, b1; } DULL[] = {
  {1}, {3}, {4}, {5}, {7,43,63}, {8,29,31,45,63}, {10}, {13,30,63}, {14}, {15}, {20}, {21,71,84,127,191}, {22,135,191}, {23,57,99,151,191}, {24,71,110,153,191}, {25,113,191},
  {26}, {27}, {28}, {29,105,191}, {30,104,191}, {31,105,191}, {32,135,191}, {33,105,191}, {34,135,191}, {35}, {37}, {39}, {42}, {43}, {45}, {46}, {48,79,124}, {49,79,110}, {51}, {55}, {56},
  {57}, {58}, {59}, {61}, {62}, {63,30,63}, {64}, {65}, {67}, {69,95,115}, {70,95,115}, {71,95,115}, {74,50,93}, {75,50,126}, {77,48,56}, {81,35,52}, {83}, {85,112,191}, {86,60,63}, {88,93,121},
  {91}, {92}, {93}, {96}, {105} };
static struct { int size, a0, a1, b0, b1; } dull[4];                /* size: tiles in its sheet, 0: none of the above */
static void dull_look(const WideSrc *g) {
  const uint8_t *ew = g->ewram, *t = g->rom + 0xCDAA8;
  for (int k = 0; k < 4; k++) {
    int id = (int16_t)r16(EW(0x020279F0 + k * 2)); dull[k].size = 0; if (id < 0 || id > 130) continue;
    uint32_t at = r32(t + id * 16 + 4); if (at < 0x08000000 || at >= 0x08800000) continue;
    for (unsigned i = 0; i < sizeof DULL / sizeof *DULL; i++) if (r32(t + DULL[i].id * 16 + 4) == at) {
      dull[k].size = (int)(r32(g->rom + (at - 0x08000000)) >> 13); dull[k].a0 = DULL[i].a0; dull[k].a1 = DULL[i].a1; dull[k].b0 = DULL[i].b0; dull[k].b1 = DULL[i].b1; break; }
  }
}
static int is_dull(int row, int tile) {
  if (row < 8 || row > 11 || !dull[row - 8].size) return 0;
  int k = row - 8, t = tile - 512 - k * 64; if (t < 0 || t >= dull[k].size) return 0;
  return !(dull[k].a1 && t >= dull[k].a0 && t <= dull[k].a1) && !(dull[k].b1 && t >= dull[k].b0 && t <= dull[k].b1);
}

/* Once a frame, at line 0: is this a room, where is the camera, how far may the view move. */
static void setup(const WideSrc *g) {
  const uint8_t *ew = g->ewram, *io = g->io;
  frame_ok = 0; lines_ok = 0; dbg_mis = dbg_n = 0; mg = 0;
  int e = (wide_w - 240) / 2;
  unsigned dc = r16(io);
  if ((dc & 7) > 1 || !wide_w) return;                                      /* mode 1: 5/1's gear, and the last fight's floor */
  if (EW(0x02025858)[0] != 1) return;                                       /* not in play */
  hist_n = (hist_n + 1) & 3;
  for (int n = 0; n < 4; n++) {
    const uint8_t *l = EW(0x020230F0 + n * 0x40);
    hist[hist_n].x[n] = rnd16(r32(l + 0x18)); hist[hist_n].sh[n] = (int16_t)r16(l + 0x24);
  }
  main_n = EW(0x02027898)[0] + 1;
  if (main_n < 1 || main_n > 3) return;
  int ratio = (int32_t)r32(EW(0x0202789C));
  for (int n = 0; n < 4; n++) {
    const uint8_t *l = EW(0x020230F0 + n * 0x40); Lay *L = &lay[n];
    unsigned fl = r16(l), cnt = r16(l + 2), io_cnt = r16(io + 8 + n * 2);
    int hofs = r16(io + 0x10 + n * 4) & 511, vofs = r16(io + 0x12 + n * 4) & 511;
    memset(L, 0, sizeof *L);
    if ((dc & 7) == 1 && n >= 2) continue;
    L->x0 = hofs; L->y0 = vofs;
    uint32_t tab = r32(l + 4), map = r32(l + 0xC);
    /* the part of BGxCNT that says where the picture is; priority and mosaic may move */
    if ((fl & 0xD100) != 0xC000 || ((cnt ^ io_cnt) & 0xFF8C) || (cnt >> 14) != 3 || (cnt & 0x80)) continue;
    if (tab < 0x08000000 || tab >= 0x08800000 || map < 0x02000000 || map >= 0x02040000) continue;
    int bw = (int16_t)r16(l + 0x10), bh = (int16_t)r16(l + 0x12);
    if (bw < 1 || bh < 1 || bw * bh > 0x4000) continue;
    int k, xs = hist[hist_n].x[n];
    for (k = 0; k < 4; k++) { int j = (hist_n - k) & 3; if (((hist[j].x[n] - hist[j].sh[n]) & 511) == hofs) { xs = hist[j].x[n] - hist[j].sh[n]; break; } }
    L->x0 = near512(hofs, xs);
    L->y0 = near512(vofs, rnd16(r32(l + 0x1C)) - (int16_t)r16(l + 0x26));
    L->bw = bw; L->bh = bh; L->map = EW(map); L->tab = g->rom + (tab - 0x08000000); L->world = 1;
    uint32_t col = r32(l + 8); if (col >= 0x08000000 && col < 0x08800000 - 0x10000) L->coll = g->rom + (col - 0x08000000);
  }
  Lay *M = &lay[main_n];
  if (!M->world) {
    /* The last fight's room (0/2) has no block maps: its layer 2 is a floor (and a ceiling) drawn in mode 1, with a common picture in mode 0 between them, so
     * the top line can be in either. Its maps stay in video memory whole, and all of it repeats, so the wider picture is there to be drawn. The room is as wide as
     * the layer's own record says (512). START's pages give the layer another control value, the map screen (SELECT) other flags: only while layer 2 is still the room's, at the camera's place. */
    const uint8_t *l = EW(0x02023170); int cam = rnd16(r32(EW(0x02027760))), hofs = r16(io + 0x18) & 511;
    if (main_n != 2 || EW(0x020253FC)[0] != 0 || EW(0x020253FD)[0] != 2 || (r16(l) & 0xC900) != 0xC100 || r16(l + 2) != 0xA88F || ((r16(io + 0xC) ^ 0xA88F) & 0xFFBC)) return;
    M->x0 = near512(hofs, cam); M->bw = (int16_t)r16(l + 0x10);
    if (abs(M->x0 - cam) > 8 || M->bw < 8 || M->bw > 64) return;
  }
  room_w = EW(0x020278A0 + (main_n - 1) * 4)[1] * 256;
  if (room_w < 256 || room_w > M->bw * 32) room_w = M->bw * 32;
  if (room_w == 256 && blank_edge(g)) room_w = 240;
  int left = room_w >= wide_w ? clampi(M->x0 - e, 0, room_w - wide_w) : (room_w - wide_w) / 2;
  if (room_w < wide_w && abs(M->x0) > 32) return;                          /* a narrow room whose camera is somewhere else */
  main_s = left - (M->x0 - e);
  if (abs(main_s) > e + 16) return;                                        /* the camera is outside the room: a scene */
  for (int n = 0; n < 4; n++) {
    Lay *L = &lay[n];
    L->s = main_s;
    if (n == main_n || !L->world || room_w < wide_w || g->check) continue;
    int rt = EW(0x020278A0 + (n - 1) * 4)[0] & 0x80 ? 0 : ratio;
    if (rt == 0x10000 || L->x0 == M->x0) continue;                          /* moves with the room */
    int w = L->bw * 32, f = L->x0 + (int)(((int64_t)main_s * rt) >> 16);
    if (w >= wide_w) f = clampi(f, e, w - wide_w + e); else f = w / 2 - 120;
    L->s = f - L->x0;
  }
  if (!M->world && !g->check) lay[3].s = ((M->x0 + main_s) >> 2) - (M->x0 >> 2);   /* 0/2: its sky goes a quarter as far as the camera */
  hud_spread = !g->check;
  frame_ok = 1;
  if (look_on && !g->check) {
    int pr[4], bc = r16(io + 0x50); for (int n = 0; n < 4; n++) pr[n] = r16(io + 8 + n * 2) & 3;
    mg = MG; play_n = main_n;
    for (int n = 0; n < 4; n++) {
      int before = pr[n] < pr[play_n] || (pr[n] == pr[play_n] && n < play_n), sky = 0;
      for (unsigned i = 0; i < sizeof SKY / sizeof *SKY; i++) if (lay[n].world && lay[n].tab == g->rom + (SKY[i] - 0x08000000)) sky = 1;
      if (n && !M->world) { role[n] = R_FAR; continue; }   /* the last fight (0/2): no room at all, everything behind it is sky. (5/1's big gear has no map either: a wall) */
      role[n] = !n ? (lay[n].world ? R_FRONT : R_NONE) : n == play_n ? R_PLAY : before ? ((bc >> n & 1) && (bc & 0xC0) == 0x40 ? R_WATER : R_FRONT) : sky ? R_FAR : R_WALL;
    }
    look_x = M->x0 - e + main_s; look_y = M->y0; look_area = EW(0x020253FC)[0]; look_room = EW(0x020253FD)[0]; look_sum = look_n = 0;
    memset(fdist, 0, sizeof fdist); memset(wdist, 0, sizeof wdist);
  }
}

/* The standard border (0.3), the same everywhere: beside rooms narrower than the picture here, round the whole picture in GameView. After the DS
 * Castlevania Duals' STONE (por-dual wide_border, style 1): a gold line against the picture, then dark stone; here laid in blocks. No game art. */
uint32_t wide_stone(int d, int x, int y) {
  static const uint32_t line[4] = { 0x4A3414, 0x8E6A2C, 0x8E6A2C, 0x2A1C0C };
  if (d >= 0 && d < 4) return line[d];
  int gy = y + 0x4000, row = gy >> 4, v = gy & 15, gx = x + 0x4000 + (row & 1) * 12, col = gx / 24, u = gx % 24;
  uint32_t h = (uint32_t)(row * 73856093) ^ (uint32_t)(col * 19349663); h ^= h >> 13; h *= 0x5BD1E995u; h ^= h >> 15;
  uint32_t n = (uint32_t)(gx * 374761393) ^ (uint32_t)(gy * 668265263); n ^= n >> 13; n *= 0x5BD1E995u; n ^= n >> 15;
  int l = 36 + (int)(h % 9) - 4 + (int)(n % 5) - 2;                          /* the block's own tone, a little grain */
  if (v == 15 || u == 23) l = 14;                                           /* the joints */
  else if (v == 0 || u == 0) l += 11;                                       /* lit from the top left */
  else if (v == 14 || u == 22) l -= 9;
  else if (n % 37 == 0) l -= 8;                                             /* a chip */
  return (uint32_t)(l + 1) << 16 | (uint32_t)l << 8 | (uint32_t)(l + 5);
}

static inline unsigned c565(unsigned v) { return (v & 0x1F) << 11 | (v & 0x3E0) << 1 | (v & 0x7C00) >> 10; }
/* mGBA's own sums, so the middle comes out the same to the bit */
static unsigned mix(int wa, unsigned ca, int wb, unsigned cb) {
  unsigned a = (ca & 0xF81F) | (ca & 0x7C0) << 16, b = (cb & 0xF81F) | (cb & 0x7C0) << 16, c = (a * wa + b * wb) / 16;
  if (c & 0x08000000) c = (c & ~0x0FC00000) | 0x07C00000;
  if (c & 0x0020) c = (c & ~0x003F) | 0x001F;
  if (c & 0x10000) c = (c & ~0x1F800) | 0xF800;
  return (c & 0xF81F) | ((c >> 16) & 0x07C0);
}
static unsigned lighter(unsigned c, int y) {
  unsigned a = c & 0x1F, o = (a + ((0x1F - a) * y) / 16) & 0x1F;
  a = c & 0x7C0; o |= (a + ((0x7C0 - a) * y) / 16) & 0x7C0;
  a = c & 0xF800; return o | ((a + ((0xF800 - a) * y) / 16) & 0xF800);
}
static unsigned darker(unsigned c, int y) {
  unsigned a = c & 0x1F, o = (a - (a * y) / 16) & 0x1F;
  a = c & 0x7C0; o |= (a - (a * y) / 16) & 0x7C0;
  a = c & 0xF800; return o | ((a - (a * y) / 16) & 0xF800);
}

#define SOLID 0x10000u
static uint32_t bgl[4][LINE], obl[LINE];   /* index: column + PAD. a layer's colour | SOLID; sprites: + priority << 20, semi << 24 */
static uint8_t objw[LINE];

static unsigned vram_entry(const uint8_t *vr, unsigned cnt, int wx, int wy) {
  int size = cnt >> 14, tx = wx >> 3, ty = wy >> 3;
  unsigned base = (cnt >> 8 & 31) * 0x800, sc = 0;
  if (size & 1) sc += tx >> 5 & 1;
  if (size & 2) sc += (ty >> 5 & 1) * (size == 3 ? 2 : 1);
  return r16(vr + ((base + sc * 0x800 + (ty & 31) * 64 + (tx & 31) * 2) & 0xFFFF));
}
static inline unsigned tile_px(const uint8_t *vr, const uint16_t *pal, unsigned cnt, unsigned en, int wx, int wy) {
  int px = wx & 7, py = wy & 7; unsigned cb = (cnt >> 2 & 3) * 0x4000;
  if (en & 0x400) px = 7 - px;
  if (en & 0x800) py = 7 - py;
  if (cnt & 0x80) { unsigned a = cb + (en & 1023) * 64 + py * 8 + px; if (a >= 0x10000) return 0; unsigned v = vr[a]; return v ? c565(pal[v]) | SOLID : 0; }
  unsigned a = cb + (en & 1023) * 32 + py * 4 + (px >> 1); if (a >= 0x10000) return 0;
  unsigned v = vr[a] >> ((px & 1) * 4) & 15;
  return v ? c565(pal[(en >> 12) * 16 + v]) | SOLID : 0;
}

static void draw_bg(const WideSrc *g, int n, int y, int e) {
  const uint8_t *vr = g->vram; unsigned cnt = r16(g->io + 8 + n * 2); Lay *L = &lay[n];
  int hofs = r16(g->io + 0x10 + n * 4) & 511, vofs = r16(g->io + 0x12 + n * 4) & 511;
  unsigned mos = cnt & 0x40 ? r16(g->io + 0x4C) : 0; int mh = (mos & 15) + 1, mv = (mos >> 4 & 15) + 1;
  int yy = y - y % mv, x0 = near512(hofs, L->x0), y0 = near512(vofs, L->y0);
  uint32_t *o = bgl[n] + PAD; int fr = mg && n == play_n && L->world;
  int hud = n == 0 && !L->world, wins = r16(g->io) & 0xE000;
  for (int c = -mg; c < wide_w + mg; c++) {
    int sx, past = 0;
    if (hud) {                                                              /* the HUD keeps to the corners */
      if (!wins && hud_spread && y < 40) sx = c < 142 ? c : c < 142 + 2 * e ? -1 : c - 2 * e;
      else if (!wins && hud_spread && y >= 136) sx = c - 2 * e;
      else sx = c - e + (wins || g->check ? main_s : 0);
      if (sx < 0 || sx >= 240) { o[c] = 0; continue; }
    } else {
      sx = c - e + L->s;
      if (L->world) {
        int w = n == main_n || room_w < wide_w ? room_w : L->bw * 32, x = x0 + sx;
        if (x < 0) { x = -1 - x; past = 1; } else if (x >= w) { x = 2 * w - 1 - x; past = 1; }
        sx = x - x0;
      }
    }
    if (mh > 1 && sx >= 0) sx -= sx % mh;
    unsigned en; int wx = x0 + sx, wy = y0 + yy;
    if (!L->world || (sx >= 0 && sx < 240)) {
      en = vram_entry(vr, cnt, wx, wy);
    } else {
      int bx = wx >> 5, by = wy >> 5;
      if (bx < 0 || by < 0 || bx >= L->bw || by >= L->bh) en = 0;
      else en = r16(L->tab + (uint32_t)r16(L->map + (by * L->bw + bx) * 2) * 32 + (wy >> 3 & 3) * 8 + (wx >> 3 & 3) * 2);
    }
    if (g->check && L->world && !past && sx >= 0 && sx < 240 && !(wx & 7) && !(wy & 7)) {
      int bx = wx >> 5, by = wy >> 5; unsigned e2 = 0;
      if (bx >= 0 && by >= 0 && bx < L->bw && by < L->bh)
        e2 = r16(L->tab + (uint32_t)r16(L->map + (by * L->bw + bx) * 2) * 32 + (wy >> 3 & 3) * 8 + (wx >> 3 & 3) * 2);
      dbg_n++; dbg_mis += e2 != en;
    }
    o[c] = tile_px(vr, g->pal, cnt, en, wx, wy);
    if (fr) { unsigned k = code_at(L, wx, wy); frs[c + PAD] = cell_front(g->rom, k, wx, wy); frn[c + PAD] = o[c] && frs[c + PAD]; wat[c + PAD] = cell_water(k); }
  }
}

/* mode 1's BG2: turned and scaled as a whole, so the wider picture is simply more of the same line */
static void draw_affine(const WideSrc *g, int y, int e) {
  const uint8_t *vr = g->vram; unsigned cnt = r16(g->io + 0xC); int pa = (int16_t)r16(g->io + 0x20), pc = (int16_t)r16(g->io + 0x24);
  int size = 128 << (cnt >> 14), wrap = cnt & 0x2000; uint32_t mb = (cnt >> 8 & 31) * 0x800, cb = (cnt >> 2 & 3) * 0x4000;
  uint32_t *o = bgl[2] + PAD;
  for (int c = -mg; c < wide_w + mg; c++) {
    int sx = c - e + lay[2].s, tx = (g->bg2x + pa * sx) >> 8, ty = (g->bg2y + pc * sx) >> 8;
    o[c] = 0;
    if (wrap) { tx &= size - 1; ty &= size - 1; } else if (tx < 0 || ty < 0 || tx >= size || ty >= size) continue;
    uint32_t a = cb + vr[(mb + (ty >> 3) * (size >> 3) + (tx >> 3)) & 0xFFFF] * 64 + (ty & 7) * 8 + (tx & 7);
    unsigned v = a < 0x10000 ? vr[a] : 0;
    if (v) o[c] = c565(g->pal[v]) | SOLID;
  }
}

static const uint8_t OBW[3][4] = {{8,16,32,64},{16,32,32,64},{8,8,16,32}}, OBH[3][4] = {{8,16,32,64},{8,8,16,32},{16,32,32,64}};
static void draw_obj(const WideSrc *g, int y, int e) {
  const uint8_t *oam = g->oam, *vr = g->vram; unsigned dc = r16(g->io), mos = r16(g->io + 0x4C);
  memset(obl, 0, sizeof obl); memset(objw, 0, sizeof objw);
  if (!(dc & 0x1000)) return;
  int one_d = dc & 0x40, off = e - main_s;
  for (int i = 0; i < 128; i++) {
    unsigned a0 = r16(oam + i * 8), a1 = r16(oam + i * 8 + 2), a2 = r16(oam + i * 8 + 4);
    int aff = a0 & 0x100, mode = a0 >> 10 & 3, sh = a0 >> 14, sz = a1 >> 14;
    if (!aff && (a0 & 0x200)) continue;
    if (sh == 3 || mode == 3) continue;
    int w = OBW[sh][sz], h = OBH[sh][sz], bw = w, bh = h;
    if (aff && (a0 & 0x200)) { bw *= 2; bh *= 2; }
    int oy = a0 & 255; if (oy + bh > 256) oy -= 256;
    int ly = y - oy; if (ly < 0 || ly >= bh) continue;
    int ox = a1 & 511; if (ox >= 340) ox -= 512;                            /* up to 284 is the wide picture's right side */
    int pr = a2 >> 10 & 3, tile = a2 & 1023, c8 = a0 & 0x2000, dl = mg && !c8 && is_dull(a2 >> 12, tile);
    int mh = a0 & 0x1000 ? (mos >> 8 & 15) + 1 : 1, mv = a0 & 0x1000 ? (mos >> 12 & 15) + 1 : 1;
    if (mv > 1) { ly = (y - y % mv) - oy; if (ly < 0) ly = 0; }
    int pa = 256, pb = 0, pc = 0, pd = 256;
    if (aff) { const uint8_t *m = oam + (a1 >> 9 & 31) * 32; pa = (int16_t)r16(m + 6); pb = (int16_t)r16(m + 14); pc = (int16_t)r16(m + 22); pd = (int16_t)r16(m + 30); }
    for (int x = 0; x < bw; x++) {
      int c = ox + x + off; if (c < -mg || c >= wide_w + mg) continue;
      c += PAD;
      int px = x, py = ly;
      if (mh > 1) { int scr = ox + x; px = scr >= 0 ? (scr - scr % mh) - ox : x; if (px < 0) px = 0; }
      if (aff) {
        int dx = px - bw / 2, dy = ly - bh / 2;
        px = ((pa * dx + pb * dy) >> 8) + w / 2; py = ((pc * dx + pd * dy) >> 8) + h / 2;
        if (px < 0 || py < 0 || px >= w || py >= h) continue;
      } else { if (a1 & 0x1000) px = w - 1 - px; if (a1 & 0x2000) py = h - 1 - py; }
      unsigned t = tile, v;
      if (c8) { t = (one_d ? t + (py >> 3) * (w >> 3) * 2 : (t & ~1) + (py >> 3) * 32) + (px >> 3) * 2; v = vr[0x10000 + ((t * 32 + (py & 7) * 8 + (px & 7)) & 0x7FFF)]; }
      else { t += (one_d ? (py >> 3) * (w >> 3) : (py >> 3) * 32) + (px >> 3); v = vr[0x10000 + ((t * 32 + (py & 7) * 4 + ((px & 7) >> 1)) & 0x7FFF)] >> ((px & 1) * 4) & 15; }
      if (!v) continue;
      if (mode == 2) { objw[c] = 1; continue; }
      if (obl[c] && (int)(obl[c] >> 20 & 3) <= pr) continue;
      obl[c] = c565(g->pal[256 + (c8 ? v : (a2 >> 12) * 16 + v)]) | SOLID | (unsigned)pr << 20 | (mode == 1) << 24 | (unsigned)dl << 25;
    }
  }
}

static int in_range(unsigned r, int v, int max) { int a = r >> 8, b = r & 255; if (b > max || b < a) { if (b > max) b = max; if (a > b) return a > (int)(r & 255) ? v >= a || v < (int)(r & 255) : 0; } return v >= a && v < b; }

/* One pixel of the line, from the layers and sprites drawn: mGBA's own order and sums. way 0: the picture. LOOKS: 1 the wall alone (no sprites but those
 * behind the room, nothing that stands in front, no HUD); 2 the far picture alone. cl: what is on top. */
static struct { int order[4], prio[4], no, ea, eb, ey, fx, hud_far, play_pr, bare, wet, dull; unsigned bc, backdrop; } cx;   /* bare: comp met nothing but the backdrop; wet: water on top, thinly */
static unsigned comp(int c, unsigned ctl, int way, int *hud, int *cl) {
  unsigned top = cx.backdrop, tl = 5, bot = cx.backdrop, bl = 5, bc = cx.bc; int got = 0, semi = 0, k = 0; cx.dull = 0;
  uint32_t ob = ctl & 16 ? obl[c] : 0; int op = ob >> 20 & 3, far_ob = mg && op > cx.play_pr;            /* behind the room's own layer. (That is at 3 in 36 rooms, and Nathan with it) */
  if (way && !far_ob) ob = 0;
  while (got < 2) {
    unsigned col, id; uint32_t px = 0;
    for (; k < cx.no; k++) {
      int n = cx.order[k]; if (!(ctl >> n & 1)) continue;
      px = bgl[n][c];
      if (way) { int r = role[n]; if (r == R_NONE || r == R_FRONT) px = 0; else if (r == R_PLAY) px = way == 2 ? 0 : und[c]; else if (way == 2 && r != R_FAR) px = 0; }
      if (px) break;
    }
    int bp = k < cx.no ? cx.prio[k] : 4;
    if (ob && op <= bp) { col = ob & 0xFFFF; id = 4; if (!got) { semi = ob >> 24 & 1; cx.dull = ob >> 25 & 1; } ob = 0; }
    else if (k < cx.no) { col = px & 0xFFFF; id = cx.order[k]; k++; }
    else break;
    if (!got) { top = col; tl = id; } else { bot = col; bl = id; }
    got++;
  }
  unsigned v = top; int mixed = 0; cx.bare = tl == 5; *hud = cx.hud_far && tl == 0;
  int t2 = bc >> (8 + bl) & 1; if (tl == 5) t2 = 0;
  if (semi && t2) { v = mix(cx.ea, top, cx.eb, bot); mixed = 1; }
  else if ((ctl & 32) && (bc >> tl & 1)) {
    if (cx.fx == 1) { if (t2) { v = mix(cx.ea, top, cx.eb, bot); mixed = 1; } }
    else if (cx.fx == 2) v = lighter(top, cx.ey);
    else if (cx.fx == 3) v = darker(top, cx.ey);
  }
  if (mg) {
    int r = tl < 4 ? role[tl] : 0; cx.wet = r == R_WATER && mixed;
    *cl = *hud || (tl == 0 && r == R_NONE) ? LK_FLAT : tl == 5 || r == R_FAR ? LK_FAR : tl == 4 ? (far_ob ? LK_FAR : semi && mixed ? LK_GLOW : LK_NEAR)
        : r == R_FRONT || ((r == R_PLAY || r == R_WATER) && !way && frn[c]) ? LK_FRONT : LK_WALL;
    if (mixed && tl < 4 && bl == 4 && !far_ob) *cl = LK_VEIL;              /* a layer thinly over a sprite */
  }
  return v;
}
/* The wall behind what stands in front: the play layer without its stone, and the wall beside that mirrored 8 px in behind it. */
/* An arch's curve or a slanted ceiling is drawn past the stone's own cells: up to 16 px of the play layer between its stone and an open place belong to the stone,
 * or the wall's shade would show the cells' steps. */
static void trims(void) {
  const uint32_t *p = bgl[play_n]; int n = wide_w + 2 * MG;
  for (int c = 0; c < n;) {
    if (!p[c] || frn[c]) { c++; continue; }
    int a = c; while (c < n && p[c] && !frn[c]) c++;
    if (c - a <= 16 && a > 0 && c < n && ((frn[a - 1] && !p[c]) || (frn[c] && !p[a - 1]))) memset(frn + a, 1, c - a);
  }
}
static void under_solids(void) {
  const uint32_t *p = bgl[play_n]; int n = wide_w + 2 * MG;
  if (role[play_n] != R_PLAY) { memset(und, 0, sizeof und); return; }
  for (int c = 0; c < n; c++) und[c] = frn[c] ? 0 : p[c];
  for (int c = 0; c < n;) {
    if (!frn[c]) { c++; continue; }
    int a = c; while (c < n && frn[c]) c++;
    for (int i = 0; i < MG && a + i < c; i++) if (a - 1 - i >= 0 && !frn[a - 1 - i]) und[a + i] = p[a - 1 - i]; else break;
    for (int i = 0; i < MG && c - 1 - i >= a; i++) if (c + i < n && !frn[c + i]) { if (!und[c - 1 - i]) und[c - 1 - i] = p[c + i]; } else break;
  }
}

void wide_line(const WideSrc *g, int y) {
  if (!wide_w) return;
  if (y == 0) { out_ok = 0; setup(g); if (mg) dull_look(g); }
  if (!frame_ok) return;
  const uint8_t *io = g->io; unsigned dc = r16(io);
  uint16_t *row = out + y * wide_w;
  int e = (wide_w - 240) / 2, W = wide_w + 2 * MG;
  if ((dc & 7) > 1) { frame_ok = 0; return; }
  lines_ok++;
  if (y == 159 && lines_ok == 160) out_ok = 1;
  if (dc & 0x80) {
    memset(row, 0xFF, wide_w * 2);
    if (mg) for (int p = 0; p < 3; p++) { int at = p * LOOK_PLANE + y * W; memset(look_px + at, 0xFF, W * 2); memset(look_cl + at, LK_FLAT << 5, W); }
    return;
  }
  if (mg) { memset(frn, 0, sizeof frn); memset(frs, 0, sizeof frs); memset(wat, 0, sizeof wat); }
  int on[4]; for (int n = 0; n < 4; n++) {
    on[n] = dc >> (8 + n) & 1;
    if ((dc & 7) == 1 && n == 3) on[n] = 0;
    if (on[n]) { if ((dc & 7) == 1 && n == 2) draw_affine(g, y, e); else draw_bg(g, n, y, e); }
  }
  draw_obj(g, y, e);
  unsigned bc = r16(io + 0x50), al = r16(io + 0x52); int ey = r16(io + 0x54) & 31, ea = al & 31, eb = al >> 8 & 31;
  if (ey > 16) ey = 16; if (ea > 16) ea = 16; if (eb > 16) eb = 16;
  int fx = bc >> 6 & 3, wins = dc & 0xE000, w0 = 0, w1 = 0;
  if (dc & 0x2000) w0 = in_range(r16(io + 0x44), y, 228);
  if (dc & 0x4000) w1 = in_range(r16(io + 0x46), y, 228);
  unsigned wi = r16(io + 0x48), wo = r16(io + 0x4A);
  cx.no = 0;
  for (int p = 0; p < 4; p++) for (int n = 0; n < 4; n++) if (on[n] && (int)(r16(io + 8 + n * 2) & 3) == p) { cx.prio[cx.no] = p; cx.order[cx.no++] = n; }
  cx.bc = bc; cx.ea = ea; cx.eb = eb; cx.ey = ey; cx.fx = fx; cx.backdrop = c565(g->pal[0]); cx.hud_far = on[0] && !lay[0].world; cx.play_pr = r16(io + 8 + main_n * 2) & 3;
  const uint32_t *wl = NULL;                               /* the water's layer */
  if (mg) {
    if (!on[play_n]) memset(bgl[play_n], 0, sizeof bgl[play_n]);
    if (role[play_n] == R_PLAY) trims();
    under_solids();
    for (int n = 1; n < 4; n++) if (on[n] && role[n] == R_WATER) wl = bgl[n];
    if (y == 0) for (int i = 0; i < W; i++) {              /* what the picture's top row lies under: not known, so nothing */
      wdist[i] = fdist[i] = 16;
    }
  }
  uint16_t *lk = look_px + y * W; uint8_t *lc = look_cl + y * W;
  for (int c = -mg; c < wide_w + mg; c++) {
    unsigned ctl = 0x3F; int i = c + PAD;
    if (wins) {
      int sx = clampi(c - e + main_s, 0, 239);                              /* a window's side pixels go on past the old edges */
      if (w0 && in_range(r16(io + 0x40), sx, 240)) ctl = wi & 63;
      else if (w1 && in_range(r16(io + 0x42), sx, 240)) ctl = wi >> 8 & 63;
      else if ((dc & 0x8000) && objw[i]) ctl = wo >> 8 & 63;
      else ctl = wo & 63;
    }
    int hud, cl = 0, edge = 0, fl = 0; unsigned v = comp(i, ctl, 0, &hud, &cl); int wet = cx.wet; if (cx.dull && (cl == LK_NEAR || cl == LK_GLOW)) fl = LF_DULL;
    if (room_w < wide_w && !hud) {                         /* past a one-screen room: the stone, fading to black with the room */
      int d = (wide_w - room_w) / 2, q = c < d ? d - c : c >= wide_w - d ? c - (wide_w - d) + 1 : 0;
      if (q) {
        uint32_t s = wide_stone(q - 1, c, y);
        v = (s >> 8 & 0xF800) | (s >> 5 & 0x7E0) | (s >> 3 & 0x1F); cl = LK_FLAT; edge = 1; fl = LF_BORDER;
        if (fx == 3 && (bc >> main_n & 1)) v = darker(v, ey);
      }
    }
    if (c >= 0 && c < wide_w) row[c] = v;
    if (!mg) continue;
    /* LOOKS: the picture and what each pixel is; the wall alone; the far picture alone */
    int h2, c2, stone = frn[i] && !edge, water = !edge && (wat[i] || (wl && wl[i] && frs[i])); const int P = LOOK_PLANE;   /* the pools stand in front of the stone they lie in */
    lk[i] = v;
    fdist[i] = stone ? fdist[i] < 16 ? fdist[i] + 1 : 16 : 0; wdist[i] = water ? wdist[i] < 16 ? wdist[i] + 1 : 16 : 0;
    if (wet && cl != LK_FLAT) fl |= LF_WATER;
    int under = water ? wdist[i] : stone ? fdist[i] : 0; if (under > 15) under = 0;
    lc[i] = cl << 5 | fl;
    lk[P + i] = comp(i, ctl, 1, &h2, &c2); lc[P + i] = c2 << 5;
    lk[2 * P + i] = comp(i, ctl, 2, &h2, &c2); lc[2 * P + i] = (cx.bare ? LK_WALL : LK_FAR) << 5 | under;   /* WALL: nothing drawn there, so the wall's shift mustn't uncover it */
    frs[i] = cl == LK_FRONT || edge;                       /* from here on: what hides the wall (frn is still asked by the next columns' comp) */
    if (cl == LK_WALL || cl == LK_FRONT) { look_sum += (v >> 11) * 2 + (v >> 5 & 63) * 3 + (v & 31); look_n++; }
  }
  if (mg) {                                                /* a wall of another layer can end behind the stone too: the finished wall goes on 8 px in behind it */
    uint16_t *p = lk + LOOK_PLANE; uint8_t *q = lc + LOOK_PLANE;
    for (int c = 0; c < W;) {
      const int W_ = LK_WALL << 5; if (!frs[c]) { c++; continue; }
      int a = c; while (c < W && frs[c]) c++;
      for (int i = 0; i < MG && a + i < c && a - 1 - i >= 0 && !frs[a - 1 - i]; i++) if (q[a + i] != W_ && q[a - 1 - i] == W_) { p[a + i] = p[a - 1 - i]; q[a + i] = W_; }
      for (int i = 0; i < MG && c - 1 - i >= a && c + i < W && !frs[c + i]; i++) if (q[c - 1 - i] != W_ && q[c + i] == W_) { p[c - 1 - i] = p[c + i]; q[c - 1 - i] = W_; }
    }
  }
}

/* LOOKS (0.7): the same frame as three pictures for the light and depth (LookRenderer.java), 8 px wider on each side. w, the margin, the camera, the room;
 * mean: the stone's mean brightness, 0-255. 0: this frame isn't a room. */
void look_set(int on) { look_on = on; }
int look_frame(LookInfo *o) {
  if (!look_on || !mg || !wide_w || !out_ok) return 0;
  o->w = wide_w + 2 * MG; o->pad = MG; o->plane = LOOK_PLANE; o->px = look_px; o->cl = look_cl;
  o->x = look_x; o->y = look_y; o->area = look_area; o->room = look_room;
  o->mean = look_n ? (int)(look_sum * 255 / ((long)look_n * (31 * 2 + 63 * 3 + 31))) : 0;
  return 1;
}
