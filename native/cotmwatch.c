/* cotmwatch.c - see cotmwatch.h. Addresses: RAM-MAP.md.
 * An enemy is a slot of the object pool whose private struct points at a hit box that points back at the slot's own sprite,
 * with an id and HP the ROM's enemy table allows. The game gives an enemy's EXP in the frame it dies, so an EXP rise counts
 * the enemies whose HP just ran out (or that just left their slot) and whose table EXP adds up to it. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include "gbacore.h"
#include "cotmwatch.h"

#define POOL 0x02004460u
#define SLOT 0xBCu
#define SLOTS 160
#define POOL_END 0x02025B78u
#define TABLE 0x080CB2B8u                  /* 20 bytes: element, HP, offense, defense, u32 EXP, item, chance, item, chance */
#define EXPA 0x02025668u
#define PLAY 0x02025858u
#define EXP_CAP 99999999u                  /* at it the game gives no more: a kill is then an enemy seen at 0 HP */
#define KEEP 40                            /* frames a fallen enemy waits for its EXP */

typedef struct { int id, hp, full; uint32_t e; int fell, age, seen, x, y; } Foe;    /* x, y: the middle of its picture on the screen, as last seen */
static Foe foe[SLOTS];
static uint32_t exp0;
static int exp_ok, skip, room0 = -1, last_id = -1, last_seq, dirty;
static uint32_t kills[CW_IDS];
static struct { int w, h, tries, ink; uint16_t *px; } pics[CW_IDS];
static struct { int enemy, item, kills, held, got; } tg = { 0, 0, 0, 0, -1 };

/* the emulation thread runs cw_frame; the Link page asks from another */
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
void cw_lock(void) { pthread_mutex_lock(&mu); }
void cw_unlock(void) { pthread_mutex_unlock(&mu); }

static unsigned r8(uint32_t a) { return (unsigned)gba_peek(a) & 255; }
static unsigned r16(uint32_t a) { uint8_t b[2]; gba_read(a, b, 2); return b[0] | b[1] << 8; }
static int s16(uint32_t a) { return (int16_t)r16(a); }
static uint32_t r32(uint32_t a) { uint8_t b[4]; gba_read(a, b, 4); return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static int is_boss(int id) {
  static const uint8_t B[] = { 68, 76, 84, 89, 95, 100, 101, 102, 103, 104 };
  for (size_t i = 0; i < sizeof B; i++) if (B[i] == id) return 1;
  return 0;
}

int cw_held(int item) {
  if (item >= 1 && item <= 54) {                                                         /* what is worn isn't in the count */
    int n = (int)r8(0x020256ED + item - 1);
    if (item <= 40) for (uint32_t a = 0x0202566E; a <= 0x02025670; a++) n += (int)r8(a) == item;
    return n;
  }
  if (item >= 55 && item <= 74) return (int)r8(0x02025674 + item - 55) ? 1 : 0;
  return 0;
}

/* a slot's enemy: its private struct's address, or 0 */
static uint32_t enemy_at(uint32_t s, int *id, int *hp) {
  uint8_t o[0x40], p[0x2C];
  gba_read(s, o, sizeof o);
  int type = o[0] | o[1] << 8;
  if (type < 0x80 || type >= 0x1D8) return 0;                                              /* the enemies' object types; items, doors, candles come after */
  uint32_t e = o[0x3C] | o[0x3D] << 8 | o[0x3E] << 16 | (uint32_t)o[0x3F] << 24, spr = o[0x38] | o[0x39] << 8 | o[0x3A] << 16 | (uint32_t)o[0x3B] << 24;
  if (e < 0x02000000 || e >= POOL - 0x30) return 0;
  gba_read(e, p, sizeof p);
  uint32_t box = p[0x28] | p[0x29] << 8 | p[0x2A] << 16 | (uint32_t)p[0x2B] << 24;
  if (box < 0x02010000 || box >= 0x02026000 || (box & 3) || r32(box + 0x10) != spr) return 0;
  *id = (int16_t)(p[0x1C] | p[0x1D] << 8); *hp = (int16_t)(p[0x18] | p[0x19] << 8);
  if (*id < 0 || *id >= CW_IDS) return 0;
  return e;
}

/* ---- for the picture's effects (0.7) */
static int ev[24][5], nev, tick; static struct { int ok, hp, mp, top[3], level, cards, dss; } me;
static void event(int k, int x, int y, int v) {
  if (nev == 24) { memmove(ev, ev + 1, 23 * sizeof *ev); nev = 23; }
  int *e = ev[nev++]; e[0] = k; e[1] = x; e[2] = y; e[3] = v; e[4] = tick;
}
int cw_events(int (*out)[4], int max) {
  cw_lock(); int n = 0;
  for (int i = 0; i < nev; i++) if (tick - ev[i][4] < 8 && n < max) memcpy(out[n++], ev[i], 4 * sizeof(int));
  nev = 0; cw_unlock(); return n;
}
void cw_nathan(int *x, int *y) { *x = s16(0x02000036) - s16(0x02027762); *y = s16(0x0200003A) - s16(0x02027766); }
static void nathan_events(void) {
  int x, y, hp = s16(0x0202562E), mp = s16(0x02025636), top[3] = { s16(0x02025632), s16(0x0202563A), s16(0x0202563E) }, level = (int)r8(0x02025664), cards = 0, dss = r8(0x02027808) == 1 ? (int)r8(0x020274DF) : -1;
  uint8_t b[20]; gba_read(0x02025674, b, 20); for (int i = 0; i < 20; i++) cards += b[i] != 0;
  gba_read(0x0202572F, b, 9); for (int i = 0; i < 9; i++) cards += b[i] != 0;
  if (dss == 0 && me.dss < 1) dss = -1;                                                  /* the pair in use is written a frame after the flag */
  if (me.ok) {
    cw_nathan(&x, &y);
    if (hp < me.hp) event(3, x, y, me.hp - hp);
    if (mp + 4 < me.mp && r8(0x020253FC) != 14) event(5, x, y, me.mp - mp);              /* the slow drain of some spells isn't shown, nor the Battle Arena's */
    if (level > me.level) event(4, x, y, 4);
    else for (int i = 0; i < 3; i++) if (top[i] > me.top[i]) { event(4, x, y, i); break; }
    if (cards == me.cards + 1) event(4, x, y, 3);
    if (dss > 0 && me.dss < 0) event(6, x, y, dss & 15);
  }
  me.ok = 1; me.hp = hp; me.mp = mp; me.level = level; me.cards = cards; me.dss = dss; memcpy(me.top, top, sizeof top);
}
/* where an enemy's picture is: the box round its sprite's pieces */
static void foe_place(Foe *f, uint32_t s) {
  static const uint8_t PH[3][4] = { {8,16,32,64}, {8,8,16,32}, {16,32,32,64} };
  uint8_t o[0x2C]; uint32_t sp = r32(s + 0x38); if (sp < 0x03000000 || sp > 0x03007F00) return;
  gba_read(sp, o, sizeof o);
  if ((o[0x2A] & 0xC0) == 0x80 && is_boss(f->id)) {                                      /* Camilla and the last Dracula are drawn as a background layer: their sprite only waits at the screen's middle. Their own record has their place in the room */
    f->x = s16(f->e + 0x0A) - s16(0x02027762); f->y = s16(f->e + 0x0E) - s16(0x02027766); return;
  }
  if ((o[0x2A] & 0xC0) != 0xC0) return;                                                  /* not on the screen */
  uint32_t list = (o[0x24] | o[0x25] << 8 | o[0x26] << 16 | (uint32_t)o[0x27] << 24) + (o[0x28] | o[0x29] << 8) * 8u; int top = 999, end = -999;
  for (int k = 0; k < 64 && list >= 0x08000000 && list < 0x087FFFF8; k++, list += 8) {
    uint8_t p[8]; gba_read(list, p, 8); int dy = (int16_t)(p[2] | p[3] << 8), fl = p[6] | p[7] << 8; if (fl >> 14 == 3) break;
    if (dy < top) top = dy; dy += PH[fl >> 14][fl >> 6 & 3]; if (dy > end) end = dy;
    if (fl & 1) break;
  }
  f->x = (int16_t)(o[0x20] | o[0x21] << 8); f->y = (int16_t)(o[0x22] | o[0x23] << 8) + (end > top ? (top + end) / 2 : -16);
}

/* A boss's picture (0.4: the others' come from the ROM, link/cotmgfx.js FG.enemy): the fullest the game has drawn, looked at twice a second.
 * The sprite's piece list from the ROM (8 bytes: dx, dy, tile, flags), its tiles and colours as they are in video memory */
#define PMAX 128
static void take_pic(uint32_t s, int id) {
  uint32_t sp = r32(s + 0x38);
  if (sp < 0x03000000 || sp > 0x03007F00 || (r8(sp + 0x2A) & 0xC0) != 0xC0) return;      /* not in use, or not on the screen */
  uint32_t list = r32(sp + 0x24) + r16(sp + 0x28) * 8u;
  unsigned base = r16(sp);
  if (list < 0x08000000 || list >= 0x08800000) return;
  static uint16_t cv[256 * 256]; static uint8_t tiles[0x8000]; uint8_t pal[0x200];
  memset(cv, 0, sizeof cv); gba_read(0x06010000, tiles, sizeof tiles); gba_read(0x05000200, pal, sizeof pal);
  int oned = r16(0x04000000) & 0x40, x0 = 256, y0 = 256, x1 = -1, y1 = -1, ink = 0;
  static const uint8_t WH[3][4][2] = { {{8,8},{16,16},{32,32},{64,64}}, {{16,8},{32,8},{32,16},{64,32}}, {{8,16},{8,32},{16,32},{32,64}} };
  for (int k = 0; k < 64; k++, list += 8) {
    int dx = s16(list), dy = s16(list + 2); unsigned t = r16(list + 4), f = r16(list + 6);
    unsigned a2 = (f & 4 ? base + t : (base & 0xFC00) + t) & 0xFFFF, shape = f >> 14, size = f >> 6 & 3, big = f & 0x2000;
    if (shape == 3) return;
    int w = WH[shape][size][0], h = WH[shape][size][1], hf = f & 0x10, vf = f & 0x20;
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
      int px = 128 + dx + x, py = 128 + dy + y;
      if (px < 0 || py < 0 || px > 255 || py > 255 || cv[py * 256 + px]) continue;       /* the first piece is in front */
      int sx = hf ? w - 1 - x : x, sy = vf ? h - 1 - y : y, step = big ? 2 : 1;
      unsigned tn = (a2 & 0x3FF) + (oned ? (unsigned)((sy >> 3) * (w >> 3) * step) : (unsigned)((sy >> 3) * 32)) + (unsigned)((sx >> 3) * step);
      unsigned v;
      if (big) v = tiles[(tn * 32 + (sy & 7) * 8 + (sx & 7)) & 0x7FFF];
      else { v = tiles[(tn * 32 + (sy & 7) * 4 + ((sx & 7) >> 1)) & 0x7FFF]; v = sx & 1 ? v >> 4 : v & 15; if (v) v += (a2 >> 12) * 16; }
      if (!v) continue;
      cv[py * 256 + px] = (uint16_t)(0x8000 | pal[v * 2] | (pal[v * 2 + 1] & 0x7F) << 8);
      ink++; if (px < x0) x0 = px; if (px > x1) x1 = px; if (py < y0) y0 = py; if (py > y1) y1 = py;
    }
    if (f & 1) break;
  }
  if (ink < 24 || (pics[id].px && ink <= pics[id].ink)) return;
  int w = x1 - x0 + 1, h = y1 - y0 + 1;
  if (w > PMAX) { x0 += (w - PMAX) / 2; w = PMAX; }
  if (h > PMAX) h = PMAX;
  uint16_t *n = malloc((size_t)w * h * 2);
  if (!n) return;
  for (int y = 0; y < h; y++) memcpy(n + y * w, cv + (y0 + y) * 256 + x0, (size_t)w * 2);
  free(pics[id].px); pics[id].px = n; pics[id].w = w; pics[id].h = h; pics[id].ink = ink; pics[id].tries++; dirty = 1;
}

static void killed(int id) {
  kills[id]++; dirty = 1; last_id = id; last_seq++;
  if (tg.item && tg.enemy == id && tg.got < 0) tg.kills++;
}

/* which of the fallen the EXP rise d is for: the largest set that adds up to it exactly */
static void explain(uint32_t d) {
  int c[12], n = 0;
  for (int i = 0; i < SLOTS && n < 12; i++) if (foe[i].fell && r32(TABLE + foe[i].id * 20u + 8)) c[n++] = i;
  int best = 0, bits = 0;
  for (int m = 1; m < 1 << n; m++) {
    uint32_t sum = 0; int k = 0;
    for (int i = 0; i < n; i++) if (m >> i & 1) { sum += r32(TABLE + foe[c[i]].id * 20u + 8); k++; }
    if (sum == d && k > bits) { best = m; bits = k; }
  }
  for (int i = 0; i < n; i++) if (best >> i & 1) { event(2, foe[c[i]].x, foe[c[i]].y, foe[c[i]].id); killed(foe[c[i]].id); foe[c[i]].fell = 0; foe[c[i]].hp = 0; foe[c[i]].seen = 0; }
}

void cw_begin(void) { memset(foe, 0, sizeof foe); exp_ok = 0; skip = 2; room0 = -1; last_id = -1; me.ok = nev = 0; }
void cw_loaded(void) { memset(foe, 0, sizeof foe); exp_ok = 0; skip = 1; me.ok = nev = 0; }

static void frame_(void);
void cw_frame(void) { cw_lock(); frame_(); cw_unlock(); }
static void frame_(void) {
  tick++;
  if (skip > 0) { skip--; exp_ok = 0; return; }
  if (r32(PLAY) != 1) { exp_ok = 0; memset(foe, 0, sizeof foe); me.ok = 0; return; }
  nathan_events();
  int room = (int)r16(0x020253FC);
  if (room != room0) { room0 = room; memset(foe, 0, sizeof foe); }
  uint32_t end = r32(POOL_END), now = r32(EXPA); int n = SLOTS;
  if (end > POOL && end <= POOL + SLOTS * SLOT) n = (int)((end - POOL) / SLOT);
  for (int i = 0; i < SLOTS; i++) {
    Foe *f = &foe[i]; int id = 0, hp = 0; uint32_t s = POOL + i * SLOT, e = i < n ? enemy_at(s, &id, &hp) : 0;
    if (f->fell && --f->fell == 0) f->hp = 0;
    if (e && f->hp > 0 && f->e == e && f->id == id && hp > 0) {                          /* still standing */
      foe_place(f, s); if (hp < f->hp) event(1, f->x, f->y, f->hp - hp);
      f->hp = hp; if (hp > f->full) f->full = hp;
      if (f->seen < 9999) f->seen++;                                                       /* 9999 % 30 is not 10: no picture every frame in a long fight */
      if (f->seen % 30 == 10 && is_boss(id)) take_pic(s, id);
      continue;
    }
    if (f->hp > 0 && !f->fell) {                                                         /* at 0 HP, or gone from its slot */
      int down = e && f->e == e && f->id == id;
      if (down) { foe_place(f, s); event(1, f->x, f->y, f->hp - hp); }
      f->fell = KEEP; f->hp = 1;
      if (down && (now >= EXP_CAP || !r32(TABLE + id * 20u + 8))) { event(2, f->x, f->y, id); killed(id); f->hp = 0; f->fell = 0; f->seen = 0; }
      continue;
    }
    if (f->fell) continue;
    if (e && hp > 0) {                                                                   /* a new one: HP the table allows */
      int most = (int)r16(TABLE + id * 20u + 2);
      if (!most || (hp > most && !is_boss(id))) continue;
      f->id = id; f->hp = hp; f->full = hp > most ? hp : most; f->e = e; f->fell = 0; f->seen = 0; foe_place(f, s);
    }
  }
  if (exp_ok && now > exp0) explain(now - exp0);
  exp0 = now; exp_ok = 1;
  if (tg.item && tg.got < 0) {
    int h = cw_held(tg.item);
    if (h > tg.held) tg.got = tg.kills; else if (h < tg.held) tg.held = h;
  } else if (tg.item && tg.got >= 0 && cw_held(tg.item) <= tg.held) tg.got = -1;         /* gone again: counting goes on */
}

int cw_bosses(int *out, int max) {
  int n = 0;
  if (r32(PLAY) != 1) return 0;
  for (int i = 0; i < SLOTS && n < max; i++) {
    Foe *f = &foe[i];
    if (!f->id || !is_boss(f->id) || (f->hp <= 0 && !f->fell)) continue;
    out[n * 3] = f->id; out[n * 3 + 1] = f->fell ? 0 : f->hp; out[n * 3 + 2] = f->full; n++;
  }
  return n;
}

void cw_target(int enemy, int item) { cw_target_set(enemy, item, 0, cw_held(item), -1); }
void cw_target_set(int enemy, int item, int k, int held, int got) {
  if (enemy < 0 || enemy >= CW_IDS || item < 0 || item >= CW_ITEMS) item = 0;
  tg.enemy = item ? enemy : 0; tg.item = item; tg.kills = k; tg.held = held; tg.got = got; dirty = 1;
}
void cw_target_get(int o[5]) { o[0] = tg.enemy; o[1] = tg.item; o[2] = tg.kills; o[3] = tg.held; o[4] = tg.got; }

int cw_json(char *o, size_t cap) {
  int n = snprintf(o, cap, "{\"last\":[%d,%d],\"t\":[%d,%d,%d,%d,%d],\"held\":%d,\"boss\":[", last_id, last_seq, tg.enemy, tg.item, tg.kills, tg.held, tg.got, tg.item ? cw_held(tg.item) : 0);
  int b[12], nb = cw_bosses(b, 4);
  for (int i = 0; i < nb; i++) n += snprintf(o + n, cap - n, "%s[%d,%d,%d]", i ? "," : "", b[i * 3], b[i * 3 + 1], b[i * 3 + 2]);
  n += snprintf(o + n, cap - n, "],\"here\":[");
  int c = 0;
  for (int i = 0; i < SLOTS; i++) if (foe[i].hp > 0 && !foe[i].fell) n += snprintf(o + n, cap - n, "%s%d", c++ ? "," : "", foe[i].id);
  n += snprintf(o + n, cap - n, "],\"kills\":[");
  for (int i = 0; i < CW_IDS; i++) n += snprintf(o + n, cap - n, "%s%u", i ? "," : "", kills[i]);
  n += snprintf(o + n, cap - n, "],\"pics\":\"");
  for (int i = 0; i < CW_IDS; i++) n += snprintf(o + n, cap - n, "%d", pics[i].px ? pics[i].tries % 9 + 1 : 0);
  n += snprintf(o + n, cap - n, "\"}");
  return n;
}

const uint16_t *cw_pic(int id, int *w, int *h) {
  *w = *h = 0;
  if (id < 0 || id >= CW_IDS || !pics[id].px) return NULL;
  *w = pics[id].w; *h = pics[id].h; return pics[id].px;
}

int cw_dirty(void) { return dirty; }
int cw_save(const char *path) {
  char tmp[600]; snprintf(tmp, sizeof tmp, "%s.tmp", path);
  FILE *f = fopen(tmp, "wb"); if (!f) return -1;
  int ok = fwrite("CWK2", 1, 4, f) == 4 && fwrite(kills, 4, CW_IDS, f) == CW_IDS && fwrite(&tg, 4, 5, f) == 5;
  for (int i = 0; ok && i < CW_IDS; i++) if (pics[i].px) {
    uint8_t h[4] = { (uint8_t)i, (uint8_t)pics[i].w, (uint8_t)pics[i].h, (uint8_t)(pics[i].tries & 255) }; size_t n = (size_t)pics[i].w * pics[i].h;
    ok = fwrite(h, 1, 4, f) == 4 && fwrite(pics[i].px, 2, n, f) == n;
  }
  if (fclose(f)) ok = 0;
  if (!ok || rename(tmp, path)) { remove(tmp); return -2; }
  dirty = 0; return 0;
}
int cw_load(const char *path) {
  FILE *f = fopen(path, "rb"); if (!f) return -1;
  char m[4]; uint8_t h[4]; uint32_t k[CW_IDS]; int r = -2;
  if (fread(m, 1, 4, f) == 4 && !memcmp(m, "CWK", 3) && fread(k, 4, CW_IDS, f) == CW_IDS) {
    int t[5] = { 0, 0, 0, 0, -1 };
    if (m[3] == '2' && fread(t, 4, 5, f) != 5) { fclose(f); return -2; }
    cw_target_set(t[0], t[1], t[2], t[3], t[4]); dirty = 0;
    memcpy(kills, k, sizeof kills); r = 0;
    while (fread(h, 1, 4, f) == 4) {
      size_t n = (size_t)h[1] * h[2]; if (h[0] >= CW_IDS || !n || h[1] > PMAX || h[2] > PMAX) break;
      uint16_t *p = malloc(n * 2); if (!p || fread(p, 2, n, f) != n) { free(p); break; }
      free(pics[h[0]].px); pics[h[0]].px = p; pics[h[0]].w = h[1]; pics[h[0]].h = h[2]; pics[h[0]].tries = h[3]; pics[h[0]].ink = 0; for (size_t q = 0; q < n; q++) pics[h[0]].ink += p[q] >> 15;
    }
  }
  fclose(f); return r;
}
