/* cotmwatch.h - what the Link page's DROPS and the bars over the game need to know, read from the game's memory after each
 * frame: enemies killed, the drop being tracked, bosses' HP, and each enemy's picture as the game drew it. Reads only. */
#ifndef COTMWATCH_H
#define COTMWATCH_H
#include <stddef.h>
#include <stdint.h>
#define CW_IDS 141                         /* the enemy table's rows */
#define CW_ITEMS 75                        /* 1-40 gear, 41-54 consumables, 55-64 attribute cards, 65-74 action cards */
void cw_begin(void);                       /* a game started: nothing in the room is known yet (the counts stay) */
void cw_loaded(void);                      /* a state loaded or a step back: nothing that changed across it counts */
void cw_frame(void);                       /* after every frame the game ran */
int  cw_json(char *out, size_t cap);       /* the Link page's poll */
void cw_target(int enemy, int item);       /* track an item from an enemy, from 0 kills; item 0 = nothing */
void cw_target_set(int enemy, int item, int kills, int held, int got);   /* as kept from the last run */
void cw_target_get(int out[5]);            /* enemy, item, kills, held at the start, kills when one came (or -1) */
int  cw_held(int item);
int  cw_bosses(int *out, int max);         /* id, hp, full hp, for each boss being fought */
/* an enemy's picture: w, h (0 = none yet) and w*h BGR555 pixels, bit 15 = drawn */
const uint16_t *cw_pic(int id, int *w, int *h);
int  cw_dirty(void);
int  cw_save(const char *path);            /* kills, the tracked drop and pictures; 0 = written */
int  cw_load(const char *path);
void cw_lock(void);                        /* around anything but cw_frame, from another thread than the game's */
void cw_unlock(void);
/* What the picture's effects show (0.7): since the last call and no older than 8 frames, {kind, x, y on the GBA's own screen, how much or which}.
 * 1 an enemy hit, 2 an enemy beaten (x, y: the middle of its picture), 3 Nathan hurt, 4 something gained (0 HP, 1 MP, 2 hearts, 3 a card or relic, 4 a level),
 * 5 MP spent, 6 a DSS spell begun (the attribute card, 1-10); 3 to 6: Nathan's feet */
int cw_events(int (*out)[4], int max);
void cw_nathan(int *x, int *y);
#endif
