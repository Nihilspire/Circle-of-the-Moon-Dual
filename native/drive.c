/* drive.c - desktop test driver (Circle of the Moon Dual). Usage: drive rom script
 * script lines:  run N [buttons]   (buttons: U D L R A B T(start) E(select) Q(L) W(R))
 *                tap buttons (6 frames down, 6 up) | shot out.ppm | dump out.bin (see DUMP layout) | save f | load f
 *                poke addr val | peek addr [n] | oc 0/1 | lag (prints lag frames so far) | find hexbytes (searches RAM)
 * REWIND (0.12, rewind.c; tests/rewind/rewind.sh): rw ON MB EVERY | walk N SEED [START] (N frames of a made-up walk, its
 * buttons from SEED and the frame's number, each state's hash kept) | back K (K steps back as the app takes them: a step,
 * then a frame with no buttons; each rebuilt state checked against the hash kept) | step1 (one step back, no frame) |
 * ramhash TAG (a hash of the memory and the picture) | rwinfo */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gbacore.h"
#include "titlemusic.h"
#include <pthread.h>
#include <unistd.h>
#include "cotmwide.h"
#include "cotmwatch.h"
#include "libretro.h"
void gba_log(const char *m) { fputs(m, stderr); }
/* DUMP layout: IWRAM 0x8000 | EWRAM 0x40000 | IO 0x400 | PAL 0x400 | VRAM 0x18000 | OAM 0x400 */
static const struct { uint32_t a, n; } DUMP[] = { {0x03000000,0x8000},{0x02000000,0x40000},{0x04000000,0x400},
  {0x05000000,0x400},{0x06000000,0x18000},{0x07000000,0x400} };
static unsigned parse(const char *s) {
  unsigned b = 0;
  for (; s && *s; s++) switch (*s) {
    case 'U': b |= 1 << RETRO_DEVICE_ID_JOYPAD_UP; break;   case 'D': b |= 1 << RETRO_DEVICE_ID_JOYPAD_DOWN; break;
    case 'L': b |= 1 << RETRO_DEVICE_ID_JOYPAD_LEFT; break; case 'R': b |= 1 << RETRO_DEVICE_ID_JOYPAD_RIGHT; break;
    case 'A': b |= 1 << RETRO_DEVICE_ID_JOYPAD_A; break;    case 'B': b |= 1 << RETRO_DEVICE_ID_JOYPAD_B; break;
    case 'T': b |= 1 << RETRO_DEVICE_ID_JOYPAD_START; break; case 'E': b |= 1 << RETRO_DEVICE_ID_JOYPAD_SELECT; break;
    case 'Q': b |= 1 << RETRO_DEVICE_ID_JOYPAD_L; break;    case 'W': b |= 1 << RETRO_DEVICE_ID_JOYPAD_R; break; }
  return b;
}
static long frames; static int16_t tmp[16384];
/* trace lo hi max file: log every CPU write in [lo,hi) (frame, addr, size, value, pc, lr). "trace off" stops. */
extern void (*gbx_trace_hook)(uint32_t, uint32_t, int, uint32_t, uint32_t);
static FILE *tf; static uint32_t tlo, thi; static long tmax, tn;
extern void (*gbx_read_hook)(uint32_t, int, uint32_t, uint32_t);
static FILE *rf; static uint32_t rlo, rhi; static long rmax, rn;
static void rhook(uint32_t a, int s, uint32_t pc, uint32_t lr) {
  if (a + s <= rlo || a >= rhi || rn >= rmax) return;
  fprintf(rf, "%ld %08X %d %08X %08X\n", frames, a, s, pc, lr); rn++;
}
static void thook(uint32_t a, uint32_t v, int s, uint32_t pc, uint32_t lr) {
  if (a + s <= tlo || a >= thi || tn >= tmax) return;
  fprintf(tf, "%ld %08X %d %08X %08X %08X\n", frames, a, s, s == 1 ? v & 0xFF : s == 2 ? v & 0xFFFF : v, pc, lr); tn++;
}
static void step(int n) { for (int i = 0; i < n; i++) { gba_run(); gba_audio(tmp, 16384); frames++; } }

/* ---- REWIND checks */
const uint8_t *rw_newest(size_t *n);
static uint64_t fnv(uint64_t h, const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h; }
static uint64_t raw_hash(void) {
  static uint8_t *b; static size_t bn; size_t n = gba_raw_state_size();
  if (bn < n) { free(b); b = calloc(1, n); bn = n; }
  gba_raw_state_save(b); return fnv(1469598103934665603ULL, b, n);
}
static uint64_t ram_hash(void) {
  uint8_t *buf = malloc(0x40000); uint64_t h = 1469598103934665603ULL;
  for (int k = 0; k < 6; k++) { gba_read(DUMP[k].a, buf, DUMP[k].n); h = fnv(h, buf, DUMP[k].n); }
  int w, hh, f; const uint16_t *p = gba_frame(&w, &hh, &f); h = fnv(h, (const uint8_t *)p, (size_t)w * hh * 2);
  free(buf); return h;
}
static uint64_t hstack[40000]; static int hn;      /* the hash of each state REWIND took, newest last */
static unsigned walk_pad(int seed, int a) {        /* a made-up walk: a move every 12 frames */
  static const char *moves[] = { "R", "R", "RA", "L", "LA", "B", "RB", "D", "U", "", "LB", "RW" };
  unsigned x = (unsigned)seed * 2654435761u ^ (unsigned)(a / 12) * 40503u; x ^= x >> 13; x *= 1274126177u; x ^= x >> 16;
  return parse(moves[x % 12]);
}
static int bad_rebuilt, bad_roundtrip, steps_back, at_oldest, just_stepped;   /* just_stepped: REWIND takes no state after a step */
static void back1(int frame_after) {
  int r = rw_step();
  if (r < 0) { printf("rw_step -1\n"); return; }
  if (r == 1 && hn > 1) hn--;
  if (r == 0) at_oldest++;
  steps_back++;
  size_t n; const uint8_t *cur = rw_newest(&n);
  uint64_t hc = fnv(1469598103934665603ULL, cur, n);
  if (hc != hstack[hn - 1]) bad_rebuilt++;
  if (raw_hash() != hc) bad_roundtrip++;
  if (frame_after) { gba_set_pad(0); step(1); } else just_stepped = 1;
}
/* foes file N : runs N frames (Nathan kept alive) and appends every pose each enemy on screen shows, once it has been held 2 frames. A record: id, type,
 * sprite's +00, how many frames it was up, the piece list's address, then the palette row's 32 bytes, the count of tiles, and each piece's 8 bytes + tiles */
typedef struct { int id, type; uint32_t list; unsigned base; int held, n; uint8_t *b; } Pose;
static unsigned p16(uint32_t a) { return gba_peek(a) | gba_peek(a + 1) << 8; }
static uint32_t p32(uint32_t a) { return p16(a) | (uint32_t)p16(a + 2) << 16; }
static void foes(const char *file, int N) {
  static Pose ps[2000]; int np = 0; static uint32_t was[160]; static int run_[160]; memset(was, 0, sizeof was); memset(run_, 0, sizeof run_);
  static const uint8_t WH[3][4][2] = { {{8,8},{16,16},{32,32},{64,64}}, {{16,8},{32,8},{32,16},{64,32}}, {{8,16},{8,32},{16,32},{32,64}} };
  for (int f = 0; f < N; f++) {
    gba_poke(0x0202562E, gba_peek(0x02025632)); gba_poke(0x0202562F, gba_peek(0x02025633));
    step(1);
    uint32_t end = p32(0x02025B78);
    for (int i = 0; i < 160; i++) {
      uint32_t s = 0x02004460u + i * 0xBCu; if (s >= end) break;
      int type = (int)p16(s); uint32_t e = p32(s + 0x3C), sp = p32(s + 0x38);
      if (type < 0x80 || type >= 0x1D8 || e < 0x02000000 || e >= 0x02004430) { was[i] = 0; continue; }
      uint32_t box = p32(e + 0x28); if (box < 0x02010000 || box >= 0x02026000 || (box & 3) || p32(box + 0x10) != sp || sp < 0x03000000 || sp > 0x03007F00) { was[i] = 0; continue; }
      if ((gba_peek(sp + 0x2A) & 0xC0) != 0xC0) { was[i] = 0; continue; }
      uint32_t list = p32(sp + 0x24) + p16(sp + 0x28) * 8u; int id = (int)p16(e + 0x1C); unsigned base = p16(sp);
      if (list < 0x08000000 || list >= 0x08800000 || id > 140) continue;
      if (was[i] == list) run_[i]++; else { was[i] = list; run_[i] = 1; }
      if (run_[i] < 2) continue;
      int k; for (k = 0; k < np; k++) if (ps[k].id == id && ps[k].list == list) break;
      if (k < np) { ps[k].held++; continue; }
      if (np == 2000) continue;
      uint8_t *b = malloc(0x9000); int n = 0; gba_read(0x05000200 + (base >> 12) * 32, b, 32); n = 32; int oned = p16(0x04000000) & 0x40;
      for (int q = 0; q < 64; q++) {
        uint32_t l = list + q * 8; unsigned tl = p16(l + 4), fl = p16(l + 6), shape = fl >> 14, size = fl >> 6 & 3; if (shape == 3) break;
        unsigned a2 = (fl & 4 ? base + tl : (base & 0xFC00) + tl) & 0xFFFF; int w = WH[shape][size][0] / 8, h = WH[shape][size][1] / 8, big = fl & 0x2000 ? 2 : 1;
        gba_read(l, b + n, 8); b[n + 8] = a2; b[n + 9] = a2 >> 8; n += 10;
        for (int y = 0; y < h; y++) for (int x = 0; x < w * big; x++) { unsigned tn = (a2 & 0x3FF) + (oned ? y * w * big : y * 32) + x; if (n < 0x8F00) { gba_read(0x06010000 + (tn * 32 & 0x7FFF), b + n, 32); n += 32; } }
        if (fl & 1) break;
      }
      ps[np++] = (Pose){ id, type, list, base, run_[i], n, b };
    }
  }
  FILE *o = fopen(file, "ab"); for (int k = 0; k < np; k++) { uint32_t h[6] = { ps[k].id, ps[k].type, ps[k].list, ps[k].base, ps[k].held, ps[k].n }; fwrite(h, 4, 6, o); fwrite(ps[k].b, 1, ps[k].n, o); free(ps[k].b); }
  fclose(o); printf("foes %d\n", np);
}
/* pops N x y vx : N frames, Nathan held at x + vx * frame, y (vx 0: left alone). Prints every enemy that comes or goes inside the wide picture rather than over its edge:
 * "pop F in|out type id slot spot x0 x1 y0 y1 view l r" (GBA screen x; l r the wide picture's edges there). side 1: wholly outside the GBA's own 240 columns, so
 * only WIDE shows it. "miss": the game means to draw it inside the picture, but no piece of it is in the sprite list for 3 frames (mid: inside the 240 columns too, so the game's own doing). */
static int pops_box(uint32_t sp, int *b, int *first) {
  static const uint8_t WH[3][4][2] = { {{8,8},{16,16},{32,32},{64,64}}, {{16,8},{32,8},{32,16},{64,32}}, {{8,16},{8,32},{16,32},{32,64}} };
  uint32_t list = p32(sp + 0x24) + p16(sp + 0x28) * 8u; int x = (int16_t)p16(sp + 0x20), y = (int16_t)p16(sp + 0x22), at1 = (int)p16(sp + 2);   /* the whole of it can stand mirrored */
  if (list < 0x08000000 || list >= 0x08800000) return 0;
  b[0] = b[2] = 9999; b[1] = b[3] = -9999; *first = 0;
  for (int q = 0; q < 64; q++) { uint32_t l = list + q * 8; int dx = (int16_t)p16(l), dy = (int16_t)p16(l + 2); unsigned fl = p16(l + 6), sh = fl >> 14, sz = fl >> 6 & 3; if (sh == 3) break;
    int w = WH[sh][sz][0], h = WH[sh][sz][1]; if (at1 & 0x1000) dx = -dx - w; if (at1 & 0x2000) dy = -dy - h; if (x + dx < b[0]) b[0] = x + dx; if (x + dx + w > b[1]) b[1] = x + dx + w; if (y + dy < b[2]) b[2] = y + dy; if (y + dy + h > b[3]) b[3] = y + dy + h; if (fl & 1) break; }
  return b[1] > b[0];
}
static void pops(int N, int nx, int ny, int vx) {
  static struct { int type, on, gone, box[4]; uint32_t spot; } was[160], now; memset(was, 0, sizeof was); int wl = 0, wr = 0;
  for (int f = 0; f < N; f++) {
    gba_poke(0x0202562E, gba_peek(0x02025632)); gba_poke(0x0202562F, gba_peek(0x02025633));
    if (vx) { int x = nx + vx * f, rw = (int)p16(0x020230F0 + (gba_peek(0x02027898) + 1) * 0x40 + 0x10) * 32; if (rw >= 240 && x > rw - 24) x = rw - 24; if (x < 24) x = 24; uint32_t v[2] = { (uint32_t)x << 16, (uint32_t)ny << 16 }; for (int k = 0; k < 8; k++) gba_poke(0x02000034 + k, v[k >> 2] >> (k & 3) * 8 & 255); }
    step(1); int d[8], w, h, fr; wide_debug(d); gba_frame(&w, &h, &fr); int e = w > 240 ? (w - 240) / 2 : 0, l = d[2] - e, r = l + (w > 240 ? w : 240);
    if (w <= 240) l = 0; if (w <= 240) r = 240;
    if (d[3] < w) { l = -d[3] / 2 + 120; r = 120 + d[3] / 2; }
    uint32_t end = p32(0x02025B78);
    for (int i = 0; i < 160; i++) {
      uint32_t s = 0x02004460u + i * 0xBCu; memset(&now, 0, sizeof now);
      if (s < end) { int type = (int)p16(s); uint32_t sp = p32(s + 0x38);
        if (type >= 0x80 && type < 0x1D8 && sp >= 0x03000000 && sp <= 0x03007F00) { int one; now.type = type; now.spot = p32(s + 0xAC);
          now.on = (gba_peek(sp + 0x2A) & 0xC0) == 0xC0 && pops_box(sp, now.box, &one); } }
      int same = now.type == was[i].type && now.spot == was[i].spot; int *b = now.on ? now.box : was[i].box; int L = now.on ? l : wl, R = now.on ? r : wr;
      int in = b[1] - 4 > L && b[0] + 4 < R && b[3] > 0 && b[2] < 160 && f > 1;
      if (in && (now.on != was[i].on || !same) && (now.on || was[i].on)) {
        uint32_t en = p32(s + 0x3C); int id = en >= 0x02000000 && en < 0x02040000 ? (int)p16(en + 0x1C) : -1;
        printf("pop %d %s type %X id %d slot %d new %d box %d %d %d %d view %d %d side %d\n", f, now.on ? "in" : "out", now.on ? now.type : was[i].type, id, i, !same, b[0], b[1], b[2], b[3], L, R, b[1] <= 0 || b[0] >= 240); }
      if (now.on && b[1] - 4 > L && b[0] + 4 < R && b[3] > 8 && b[2] < 152) {      /* is any of it in the sprite list? */
        int hit = 0; for (int k = 0; k < 128 && !hit; k++) { unsigned a0 = p16(0x03002930 + k * 8), a1 = p16(0x03002932 + k * 8); if ((a0 & 0x300) == 0x200) continue; int ox = a1 & 511, oy = a0 & 255; if (ox >= 340) ox -= 512; if (oy >= 160) oy -= 256; hit = ox >= b[0] - 6 && ox < b[1] + 6 && oy >= b[2] - 6 && oy < b[3] + 6; }
        now.gone = hit || !same ? 0 : was[i].gone + 1;      /* three frames running: not a blink */
        if (now.gone == 3) printf("miss %d type %X slot %d %s box %d %d %d %d view %d %d\n", f, now.type, i, b[0] >= 0 && b[1] <= 240 ? "mid" : b[1] <= 0 || b[0] >= 240 ? "side" : "edge", b[0], b[1], b[2], b[3], L, R); }
      was[i].type = now.type; was[i].on = now.on; was[i].spot = now.spot; was[i].gone = now.gone; memcpy(was[i].box, now.box, sizeof now.box);
    }
    wl = l; wr = r;
  }
  printf("pops done\n");
}
static void *music_stopper(void *ms) { usleep(*(int *)ms * 1000); title_music_stop = 1; return 0; }
int main(int argc, char **argv) {
  gba_init(".", argc > 3 ? argv[3] : ".");
  if (gba_load(argv[1])) { fprintf(stderr, "load failed\n"); return 1; }
  gba_set_overclock(1);   /* as the app runs by default; "oc 0" for real speed, "oc 2" forces it on everywhere */
  fprintf(stderr, "fps %.4f rate %.0f state %zu\n", gba_fps(), gba_rate(), gba_state_size());
  FILE *sc = fopen(argv[2], "r"); char line[512];
  while (fgets(line, sizeof line, sc)) {
    char cmd[32] = "", a[400] = "", b[64] = ""; if (sscanf(line, "%31s %399s %63s", cmd, a, b) < 1 || cmd[0] == '#') continue;
    if (!strcmp(cmd, "run")) { gba_set_pad(parse(b)); step(atoi(a)); }
    else if (!strcmp(cmd, "tap")) { gba_set_pad(parse(a)); step(6); gba_set_pad(0); step(6); }
    else if (!strcmp(cmd, "shot")) { int w, h, f; const uint16_t *p = gba_frame(&w, &h, &f); FILE *o = fopen(a, "wb");
      fprintf(o, "P6 %d %d 255\n", w, h);
      for (int i = 0; i < w * h; i++) { uint16_t c = p[i]; fputc((c >> 11) << 3, o); fputc(((c >> 5) & 63) << 2, o); fputc((c & 31) << 3, o); }
      fclose(o); }
    else if (!strcmp(cmd, "dump")) { FILE *o = fopen(a, "wb"); uint8_t *buf = malloc(0x40000);
      for (int k = 0; k < 6; k++) { gba_read(DUMP[k].a, buf, DUMP[k].n); fwrite(buf, 1, DUMP[k].n, o); }
      free(buf); fclose(o); }
    else if (!strcmp(cmd, "save")) { size_t n = gba_state_size(); void *buf = malloc(n); gba_state_save(buf, n); FILE *o = fopen(a, "wb"); fwrite(buf, 1, n, o); fclose(o); free(buf); }
    else if (!strcmp(cmd, "load")) { FILE *i = fopen(a, "rb"); fseek(i, 0, SEEK_END); size_t n = ftell(i); rewind(i); void *buf = malloc(n); fread(buf, 1, n, i); fclose(i); printf("load %d\n", gba_state_load(buf, n)); free(buf); }
    else if (!strcmp(cmd, "poke")) { gba_poke(strtoul(a, 0, 16), strtoul(b, 0, 16)); }
    else if (!strcmp(cmd, "peek")) { uint32_t ad = strtoul(a, 0, 16); int n = b[0] ? atoi(b) : 1; printf("%08X:", ad); for (int i = 0; i < n; i++) printf(" %02X", gba_peek(ad + i)); printf("\n"); }
    else if (!strcmp(cmd, "trace")) {
      if (!strcmp(a, "off")) { gbx_trace_hook = NULL; if (tf) fclose(tf); tf = NULL; }
      else { char c[64], lo[32], hi[32], mx[32], fn[256]; sscanf(line, "%63s %31s %31s %31s %255s", c, lo, hi, mx, fn);
        tlo = strtoul(lo, 0, 16); thi = strtoul(hi, 0, 16); tmax = atol(mx); tn = 0; tf = fopen(fn, "w"); gbx_trace_hook = thook; } }
    else if (!strcmp(cmd, "rec")) {   /* rec N buttons file: run N frames, append IWRAM (32 KB) after each */
      char c[16], n[16], bt[64], fn[256]; sscanf(line, "%15s %15s %63s %255s", c, n, bt, fn);
      FILE *o = fopen(fn, "ab"); uint8_t *buf = malloc(0x8000); gba_set_pad(parse(bt[0] == '-' ? "" : bt));
      for (int i = 0; i < atoi(n); i++) { step(1); gba_read(0x03000000, buf, 0x8000); fwrite(buf, 1, 0x8000, o); }
      free(buf); fclose(o); }
    else if (!strcmp(cmd, "rtrace")) {   /* rtrace lo hi max file: log every CPU read in [lo,hi) */
      if (!strcmp(a, "off")) { gbx_read_hook = NULL; if (rf) fclose(rf); rf = NULL; }
      else { char c[64], lo[32], hi[32], mx[32], fn[256]; sscanf(line, "%63s %31s %31s %31s %255s", c, lo, hi, mx, fn);
        rlo = strtoul(lo, 0, 16); rhi = strtoul(hi, 0, 16); rmax = atol(mx); rn = 0; rf = fopen(fn, "w"); gbx_read_hook = rhook; } }
    else if (!strcmp(cmd, "rpoke")) { extern void gba_rom_poke(uint32_t, unsigned); gba_rom_poke(strtoul(a, 0, 16), strtoul(b, 0, 16)); }
    else if (!strcmp(cmd, "wide")) gba_set_wide(atoi(a));
    else if (!strcmp(cmd, "foes")) foes(a, atoi(b));
    else if (!strcmp(cmd, "pops")) { int n = 0, x = 0, y = 0, v = 0; sscanf(line, "%*s %d %d %d %d", &n, &x, &y, &v); pops(n, x, y, v); }
    else if (!strcmp(cmd, "look")) gba_set_look(atoi(a));
    else if (!strcmp(cmd, "lookshot")) {   /* the last frame as LookRenderer gets it */
      static uint8_t lb[LOOK_MAX]; int n = gba_look(lb, sizeof lb); FILE *o = fopen(a, "wb"); fwrite(lb, 1, n, o); fclose(o); }
    else if (!strcmp(cmd, "events")) {   /* events N [buttons] : N frames, each one's events printed */
      static uint8_t lb[LOOK_MAX]; const int32_t *t = (const int32_t *)lb; gba_set_pad(parse(b));
      for (int i = 0; i < atoi(a); i++) { step(1); if (gba_look(lb, sizeof lb)) for (int k = 0; k < t[18]; k++) printf("event %ld kind %d at %d,%d v %d nathan %d,%d camera %d,%d\n", frames, t[20 + k * 4], t[21 + k * 4], t[22 + k * 4], t[23 + k * 4], t[16], t[17], t[3], t[4]); } }
    else if (!strcmp(cmd, "lbench")) {   /* lbench N : N frames, each packed */
      static uint8_t lb[LOOK_MAX]; for (int i = 0; i < atoi(a); i++) { step(1); gba_look(lb, sizeof lb); } }
    else if (!strcmp(cmd, "lcheck")) {   /* lcheck [tag] : LOOKS' pictures against each other: the picture's middle is WIDE's own; where the wall or the sky is on top, the pictures without sprites show the same */
      static uint8_t lb[LOOK_MAX]; int n0 = gba_look(lb, sizeof lb), fw, fh, f, m0 = 0, m1 = 0, n[8] = { 0 }, water = 0; const uint16_t *p = gba_frame(&fw, &fh, &f); const int32_t *t = (const int32_t *)lb; const uint32_t *q = (const uint32_t *)(lb + LOOK_HEAD); int w = t[1], pad = t[2];
      if (!n0 || !t[8]) { printf("lcheck %s flat\n", a); continue; }
      for (int y = 0; y < 160; y++) for (int x = 0; x < w; x++) { uint32_t v = q[y * w + x], b2 = q[160 * w + y * w + x], s = q[320 * w + y * w + x]; int k = v >> 29; n[k]++; water += v >> 24 & 1;
        if (x >= pad && x < w - pad) { unsigned c = p[y * fw + x - pad], r = c >> 11, g = c >> 5 & 63, l = c & 31; m0 += (v & 0xFFFFFF) != (r << 3 | r >> 2 | (g << 2 | g >> 4) << 8 | (l << 3 | l >> 2) << 16); }
        if (k == 0) m1 += ((b2 >> 29) != 0) || ((v ^ s) & 0xFFFFFF) || ((v ^ b2) & 0xFFFFFF); else if (k == 1) m1 += (b2 >> 29) != 1 || ((v ^ b2) & 0xFFFFFF); }
      printf("lcheck %s w %d at %d,%d room %d/%d mean %d picture %d plates %d far %d wall %d front %d near %d glow %d veil %d flat %d water %d nathan %d,%d\n", a, w, t[3], t[4], t[5], t[6], t[7], m0, m1, n[0], n[1], n[2], n[3], n[4], n[5], n[6], water, t[16], t[17]); }
    else if (!strcmp(cmd, "stone")) {   /* stone file w h px py pw ph : the border round a picture, as gbajni's stone draws it */
      int w, h, px, py, pw, ph; if (sscanf(line, "%*s %399s %d %d %d %d %d %d", a, &w, &h, &px, &py, &pw, &ph) != 7) continue;
      FILE *o = fopen(a, "wb"); fprintf(o, "P6 %d %d 255\n", w, h);
      for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int dx = x < px ? px - x : x >= px + pw ? x - px - pw + 1 : 0, dy = y < py ? py - y : y >= py + ph ? y - py - ph + 1 : 0, d = dx > dy ? dx : dy;
        uint32_t s = d ? wide_stone(d - 1, x - px, y - py) : 0; fputc(s >> 16, o); fputc(s >> 8 & 255, o); fputc(s & 255, o); }
      fclose(o); }
    else if (!strcmp(cmd, "watch")) { static char j[8192]; cw_json(j, sizeof j); printf("watch %s\n", j); }
    else if (!strcmp(cmd, "target")) cw_target(atoi(a), atoi(b));
    else if (!strcmp(cmd, "wsave")) printf("wsave %d\n", cw_save(a));
    else if (!strcmp(cmd, "wload")) printf("wload %d\n", cw_load(a));
    else if (!strcmp(cmd, "wcheck")) {   /* wcheck [tag] [buttons=none] : one frame, the middle of WIDE against mGBA's own picture */
      extern void wide_debug(int *); int d[8], w, h, f, st, bad = 0, x0 = -1, y0 = -1; gba_wide_check(1); step(1); gba_wide_check(0); wide_debug(d);
      const uint16_t *p = gba_frame(&w, &h, &f), *q = gba_native_frame(&st);
      if (w > 240) { int off = (w - 240) / 2 - d[2];
        for (int y = 0; y < 160; y++) for (int x = 0; x < 240; x++) { int c = x + off; if (c < 0 || c >= w) continue;
          if ((y < 40 || y >= 136) && 1) { } if (p[y * w + c] != q[y * st + x]) { if (!bad) { x0 = x; y0 = y; } bad++; } } }
      printf("wcheck %s w %d s %d room %d main %d bad %d at %d,%d blk %d/%d ls %d %d %d\n", a, w, d[2], d[3], d[4], bad, x0, y0, d[0], d[1], d[5], d[6], d[7]); }
    else if (!strcmp(cmd, "oc")) gba_set_overclock(atoi(a));
    else if (!strcmp(cmd, "lag")) printf("frame %ld lag %u\n", frames, gba_lag_frames());
    else if (!strcmp(cmd, "flush")) printf("flush %d\n", gba_save_flush());
    else if (!strcmp(cmd, "quit")) { gba_unload(); return 0; }   /* as QUIT TO TITLE does */
    else if (!strcmp(cmd, "reset")) gba_reset();
    else if (!strcmp(cmd, "music")) { gba_set_overclock(0); title_music_stop = 0;                                   /* music out.wav [ms]: from power-on; ms: stopped by another thread after that long, then done afresh with an empty save, as the app does */
      if (atoi(b)) { pthread_t th; int ms = atoi(b); pthread_create(&th, 0, music_stopper, &ms); printf("music stopped %d\n", title_music_record(a)); pthread_join(th, 0); title_music_stop = 0; gba_unload();
        char sv[600]; snprintf(sv, sizeof sv, "%s/game.sav", argc > 3 ? argv[3] : "."); remove(sv); if (gba_load(argv[1])) return 1; }
      printf("music %d\n", title_music_record(a)); }
    else if (!strcmp(cmd, "extract")) { size_t n = cotm_extract_size(); uint8_t *buf = malloc(n); int r = cotm_extract(buf, n);
      printf("extract %d\n", r); if (r > 0) { FILE *o = fopen(a, "wb"); fwrite(buf, 1, r, o); fclose(o); } free(buf); }
    else if (!strcmp(cmd, "rw")) { rw_set(atoi(a), atoi(b), 1); hn = 0; }
    else if (!strcmp(cmd, "walk")) { char c[16], n[16], sd[16], st[16] = "0"; sscanf(line, "%15s %15s %15s %15s", c, n, sd, st);
      int N = atoi(n), S = atoi(sd), A0 = atoi(st);
      for (int i = 0; i < N; i++) { gba_set_pad(walk_pad(S, A0 + i)); step(1); if (just_stepped) just_stepped = 0; else if (hn < 40000) hstack[hn++] = raw_hash(); } }
    else if (!strcmp(cmd, "back")) { int K = atoi(a); bad_rebuilt = bad_roundtrip = steps_back = at_oldest = 0;
      for (int i = 0; i < K; i++) back1(1);
      printf("back %d: rebuilt wrong %d, load-save differs %d, at oldest %d\n", steps_back, bad_rebuilt, bad_roundtrip, at_oldest); }
    else if (!strcmp(cmd, "load1")) { rw_step(); just_stepped = 1; }   /* a step, nothing checked (rwdiff after it) */
    else if (!strcmp(cmd, "step1")) { bad_rebuilt = bad_roundtrip = steps_back = at_oldest = 0; back1(0);
      printf("step1: rebuilt wrong %d, load-save differs %d\n", bad_rebuilt, bad_roundtrip); }
    else if (!strcmp(cmd, "ramhash")) printf("ramhash %s %016llx\n", a, (unsigned long long)ram_hash());
    else if (!strcmp(cmd, "rwdiff")) {   /* where the newest state REWIND kept and a fresh one differ */
      size_t n; const uint8_t *cur = rw_newest(&n); uint8_t *b2 = calloc(1, n); gba_raw_state_save(b2); int k = 0;
      printf("rwdiff:"); for (size_t i = 0; i < n; i++) if (cur[i] != b2[i]) { if (k++ < 24) printf(" %zx:%02x/%02x", i, cur[i], b2[i]); }
      printf(" (%d bytes)\n", k); free(b2); }
    else if (!strcmp(cmd, "rwinfo")) { int o[10]; rw_info(o);
      printf("rwinfo states %d history %d KB state %d B take %d us mean %d us step %d B budget %d MB on %d\n", o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7]); }
    else if (!strcmp(cmd, "echo")) printf("%s", line + 5);
  }
  gba_save_flush();
  fprintf(stderr, "frames %ld lag %u\n", frames, gba_lag_frames());
  return 0;
}
