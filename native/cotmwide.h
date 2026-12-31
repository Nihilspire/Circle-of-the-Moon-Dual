/* cotmwide.h - WIDE, the wider picture (cotmwide.c). */
#ifndef COTMWIDE_H
#define COTMWIDE_H
#include <stdint.h>
#define WIDE_MAX 320
typedef struct { const uint8_t *io, *vram, *oam, *ewram, *rom; const uint16_t *pal; int check;
  int32_t bg2x, bg2y;                       /* a rotating BG2: where this line starts in its picture, 24.8 */
} WideSrc;
void wide_set(int w);                       /* the picture's width in pixels (284 = 16:9); 0 = the GBA's own 240 */
int wide_get(void);
void wide_line(const WideSrc *g, int y);    /* before mGBA draws line y */
const uint16_t *wide_frame(int *w);         /* the frame just finished, RGB565, 160 lines; NULL: show the GBA's own */
uint32_t wide_stone(int d, int x, int y);   /* the border: 0xRRGGBB, d pixels out from the picture (0 touches it), at x, y of the screen */
void wide_debug(int *o);                    /* tests */
/* LOOKS (0.7, from Aria of Sorrow Dual 0.6): what a pixel of the picture is */
enum { LK_FAR, LK_WALL, LK_FRONT, LK_NEAR, LK_GLOW, LK_VEIL, LK_FLAT };   /* sky; the wall behind; stone that stands in front; sprites; see-through sprites; water over a sprite; HUD, names, borders */
/* cl: the class << 5, and below it in the picture 1 water, 2 the border beside a narrow room; in the far picture the class is LK_WALL where nothing is
 * drawn, and 0-15: how far under a floor's top or the water's surface the pixel lies (0: neither, or further). */
enum { LF_WATER = 1, LF_BORDER = 2, LF_DULL = 8 };   /* DULL (0.23): a sprite that gives no light, whatever its colours */
int wide_sides(const uint8_t *ewram, int *l, int *r);
typedef struct { int w, pad, plane, x, y, area, room, mean; const uint16_t *px; const uint8_t *cl; } LookInfo;   /* 3 planes of w x 160: the picture, the wall alone, the far picture alone */
void look_set(int on);
int look_frame(LookInfo *o);                /* 1: the frame just finished is a room */
#endif
