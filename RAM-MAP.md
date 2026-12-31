# Circle of the Moon (USA): RAM and ROM map

ROM: `DRACULA AGB1`, AAME rev 0, 8 MB, CRC32 `1CC059A4`, MD5 `50a1089600603a94e15ecf287f8d5a1f`. Save: 32 KB SRAM beginning `DRACULA AGB`.

How each line was established:
- **RA**: from RetroAchievements' code notes. RA address to GBA: `0x0000-0x7FFF` is IWRAM `0x03000000+`; `0x8000` and up is `0x02000000 + (note - 0x8000)`.
- **code**: read in the ROM's own code or tables (`tools/cotmdis.py`).
- **run**: seen to behave so in the emulator on this ROM (test saves, warps, dumps).

## Game state
| Address | What | How |
|---|---|---|
| `02000036`, `0200003A` | Nathan's X, Y in the room, pixels | run |
| `020253F4` | mode: 0 Vampire Killer, 1 shooter, 2 magician, 3 fighter, 4 thief | RA, run |
| `020253F8` | play time, frames (u32) | RA, run |
| `020253FC`, `020253FD` | area, room | run |
| `02025858` | 1 in play; stays 1 in the game's START menus | run |
| `02025846` | 1 in talks and story scenes | run |
| `02025FFA` | 1 in the attract demo | run |
| `02025FFC` | noted as title screen; never seen set | RA only |

## Nathan
| Address | What | How |
|---|---|---|
| `0202562E`, `02025632` | HP, max HP (u16) | RA, run |
| `02025636`, `0202563A` | MP, max MP | RA, run |
| `0202563C`, `0202563E` | hearts, max hearts | RA, run |
| `02025640` | sub-weapon | RA |
| `02025648`, `4E`, `5A`, `60` | STR, DEF, INT, LCK | RA, run |
| `02025664`, `02025668` | level, EXP (u32, stops at 99,999,999) | RA, run |
| `0202566C`, `0202566D` | DSS attribute and action set | RA, run |
| `0202566E`, `6F`, `70` | body, left arm, right arm | RA, run |
| `02025674` | cards owned: 10 attribute, then 10 action | RA, run |
| `020256ED` | item counts (54) | RA, run |
| `0202572F` | relics owned (9 bytes) | RA, run |
| `020274F6` | last item dropped | code |
| `02027808` | 1 while a DSS spell is on | run: five card pairs, each switched on and off twice; the only bytes that followed every pair were this, `0202782D` and the next two |
| `020274DF` (and `020274DD`) | the pair in use: low digit the attribute card, high digit the action card, 1-10 each; written a frame after `02027808` | run, same |
| `0202566C`, `6D` values | 1-10 in the order of the cards owned: Salamander, Serpent, Mandragora, Golem, Cockatrice, Manticore, Griffin, Thunderbird, Unicorn, Black Dog; Mercury to Pluto. 0 is none | run (a pair of 0 and 0 does nothing); order also in cotm-randomizer |

## Flags: `02025374`, one bit each (code, run)
| Bits | What |
|---|---|
| `35-A7` | the 115 max-ups (43 HP, 36 MP, 36 Heart) |
| `A8-B0` | relics: Dash Boots, Double, Tackle, Kick Boots, Heavy Ring, Map, Cleansing, Roc Wing, Last Key |
| `B1`, `B2` | first card, Shining Armor ("Shinning Armor" is the game's spelling) |
| `B3-BC` | bosses: Cerberus, Necromancer, Iron Golem, Adramelech, Twin Dragons, Death, Camilla, Hugh, Dracula, Dracula's last form |

The end card waits for `BC` to be set while the page watches, then for the first scene after it. Played through on the PC (0.8, from a state with Dracula's health lowered): `BC` at the last hit, area 13 room 1 for the talk with `02025846` still 0, then area 0 room 3 (the castle falling) with it at 1. So the card's condition is first met at the castle's picture. The card itself wasn't watched there.
- `2A`: the iron maidens' switch (0.18). Entity type `1F0` with value 1, room 7/23 at 112,111, behind Adramelech. Standing on it sets the flag and all four maidens (type `1F3`: rooms 7/23, 9/14, 9/15, 10/16) fall to pieces. (run: each flag 0-34 and B1-FF set alone, only this one opens them; `playthrough.py`)
- `BD`: set in all eight real saves where Adramelech is beaten and in no other. Alone it opens nothing. Meaning not worked out.
- Entity type `1F4` with a boss's flag: the doors beside that boss, shut while he's unbeaten once Nathan comes in by the door. (run: `playthrough.py`) Put straight into the room, he can walk past.
- The map relic (`AD`) stands in no room's entity list and is in no real save.

## Castle map
| Address | What | How |
|---|---|---|
| ROM `080D9B3C` | 64x42 cells. High nibble: 1 room, 2 save, 3 warp. Low: bits 0-1 bottom edge, 2-3 right edge (0 open, 1 wall, 2 door, 3 secret) | code, run |
| `02025428` | visited bits | run |
| `02025414` | cells visited; map % = n x 1000 / 980 | code, run |
| ROM `080DAB3C`, RAM `02025418` | 39 secret walls, and their opened bits | code |
| ROM `0866EB08[area]` | each room's place on the map | code, run |

## Rooms and what's in them (code, run in 257 rooms)
- Room records: `[0866F840 + 4 x area] + room x 0x60`; `+5C` is the exit list: 8 bytes each (area, room, side, 0, s16 dx, dy), ending where the next room's begins (read off the ROM; the doors `playthrough.py` walks through agree). Rooms per area: 6, 26, 8, 25, 4, 26, 9, 28, 26, 24, 20, 6, 21, 3, 25.
- Entity lists: `[080D9A40 + 4 x area] + room x 0x1C`: list pointer, then 8 halfwords with the room's enemy ids. Entries are 12 bytes. Types: `1E4` max-up, `1E6` card, `1E7` Shining Armor, `1E8` relic.

- Area 0 room 2 (the last fight, enemy 104) has no block maps. It is 512x512; the camera goes 0-272 across. BG2 is a ceiling (top) and a floor (bottom) turned and scaled line by line (mode 1), and a common 256-wide picture between them (mode 0): the game changes mode partway down every frame (`080BF6DC`, `080BF732`), so the top line can be in either. BG1 is Dracula's body, BG3 the sky (scroll 102 + camera / 4). All three maps stayed the same in video memory through the fight. Its layer 2 record: flags `C100` or `D100`, control value `A88F`; START's pages write `0C00` there, the map screen other flags. (run)

## Room layers (0.7; run in 257 rooms, one dump each)
- Layer struct `020230F0 + layer x 0x40`: `+04` the blocks' tiles (ROM, 32 bytes a block), `+08` the blocks' solidity (ROM), `+0C` the block map (work RAM), `+10`, `+12` size in blocks of 32x32, `+18`, `+1C` place.
- **Solidity** (`+08`, the main layer only): 16 bytes a block, one for each 8x8 cell. Read by `08004740` (the code at a point) and `08007B3C` (its shape). (code)
- **Shapes**, ROM `080C98D0`: 128 bytes a code, 8x8 halfwords. Bit `40` is solid at that pixel; bit 15 without it is water; 0 is open. (code; laid over 8 drawn rooms it matched the stone, slopes, ledges, spikes and water)
- Codes: `00` open, `01` stone, `02`, `03` 45-degree slopes, `04-07` slopes over two cells, `08` ledge, `09` spikes, `0A` water, `16`, `17` the water's surface or shallows (all three only in area 10), `0C` breakable stone and door pillars, `10`, `12-15` stone under slopes, `11` a special floor, `18-1F` door zones, not solid.
- Nearly every room is two layers: the main one and one behind, at the room's pace or slower. 25 rooms have a still BG1 in front of a main BG2. In 7 rooms of area 10 (1, 3, 5, 6, 9, 10, 11) BG1 is the water, blended over everything.
- The 14 layers behind that are open sky are listed by their tiles' address in `cotmwide.c` (`SKY`); all 114 different ones were drawn and looked at.
- Area names (seen on their banners): 0 Sealed Room, 1 Catacomb, 2 Abyss Stairway, 3 Audience Room, 4 Triumph Hallway, 5 Machine Tower, 6 Eternal Corridor, 7 Chapel Tower, 8 Underground Warehouse, 9 Underground Gallery, 10 Underground Waterway, 11 Outer Wall, 12 Observation Tower, 13 Ceremonial Room, 14 Battle Arena.
- Area 0 room 2 is two screens tall and Nathan's floor in it is at y 479. (run)

## Enemies
- Table `080CB2B8`, 20 bytes each: element, HP, attack, defence (u16), EXP (u32), item 1, chance 1, item 2, chance 2 (of 10,000). (code)
- Items: 1-40 gear, 41-54 consumables, 55-64 attribute cards, 65-74 action cards.
- Drop chance (`08013CF4`): `rate + rate x (LCK - 100) / 200`, at most 5000 for the first item and 2500 for the second. (code)
- Objects: `02004460`, 0xBC each, end pointer `02025B78`. `+00` type (enemies `80-1D7`), `+38` sprite struct, `+3C` private struct with HP at `+18` and enemy id at `+1C`, its place in the room at `+0A`, `+0E` (whole pixels), hit box pointer at `+28`. The last Dracula (type `1D1`) and Camilla (`1B7`) are drawn as BG1: their sprite is flagged `80`, not drawn, and always says 120, 72. (code, run: `+0A`/`+0E` followed BG1's scroll to the pixel in 24 looks at Dracula, and the hit box's own screen x for both)
- Sprites `080CDAA8`, 16 bytes per enemy id (0-140): palette pointer (raw, 16 colours a row), tiles pointer (LZ77), two words not worked out. (run: tiles and colours equal to video memory in 1,003 of 1,004 logged poses of 92 enemies; the other is the Gargoyle asleep, which the game draws as grey stone from another palette)
- Frames `080CD404`, 12 bytes per enemy id: pointer to its piece lists, 0, a pointer not worked out. A piece is 8 bytes: dx, dy (s16), tile (bits 12-15 palette row), flags (bit 0 last, `10` h-flip, `20` v-flip, bits 6-7 size, `2000` 256 colours, bits 14-15 shape). Frames follow each other; the first is the enemy standing or walking, except for the ids in `POSE` (`cotmgfx.js`). (run, same check; the other ids by eye)
- The ten bosses' entries there hold only effects and the palette pointer isn't theirs. Where their bodies are is not worked out.
- **When enemies are made (0.23):** each frame `0805F7BC`, on entering a room `0805F590`, from the active list `02020BD8` (8 bytes each: flags, entity pointer): made while their spot is -64 to +304 across and -64 to +288 down from the camera; `0805F9B4` takes them away outside -65 to +305 and +289. (code; 509 sweeps past the enemies of every room)
- **Where flying enemies start (0.23):** 16.16 numbers, pixels from the camera, each read by one instruction. `080495E4` (-23.5) and `08049644` (+264.5) in the wave maker `080494B8`: type `12F` makes Gremlins (`12E`, id 58; 1/3, 2/0), `12C` makes Gargoyles (`12A`, id 46; 5/5, 2/0). `0802929C` and `080292D4` (-15.5), `0802933C` (+256.5) in the Medusa Head maker `0802918C` (`B7`, id 0, made by `B8`; 5/9, 5/15, 5/18). The camera they use: `02021E90 + 1278 + (layer + 1) * 40` (all hex but 1278). (code, run: moved further out, 24 heads and gremlins made in plain sight became 1)
- **The room's loaded enemy kinds (0.23):** `020279F0`, four u16 enemy ids. Kind k uses sprite colour row 8 + k and drawings from tile 512 + 64k. (code, run: logged poses)
- Boss ids: Cerberus 68, Necromancer 76, Iron Golem 84, Adramelech 89, Twin Dragons 95, Death 100, Camilla 101, Hugh 102, Dracula 103 and 104.

## Text and picture
| Address | What | How |
|---|---|---|
| ROM `086707D8` | 595 string pointers. Items 182+id, areas from 291, relics 317-325, DSS help 391 + action x 10 + attribute, item notes 514+id | code, run |
| ROM `0865B220`, `0865B280`, `0865C6DC`, `0865D8D4`, `0865E1D4` | the story's castle before the moon, 240x288: 3 palettes (rows 8-10), two LZ77 tile sheets (tiles `100` on), blocks of 4x4 tiles, a map 8 blocks wide | run: equal to video memory, pixel for pixel |
| ROM `08639F0C`, `0863B158`, `0863D4CC` | the statue behind the file select: two tile sheets and its map (LZ77). Not used | run |
| ROM `086711E8` | small font, 8x8 1-bit, pixel pairs swapped | code |
| `03000830` | display register shadow | code, run |
| `020230F0` | layer structs, 0x40 each | code, run |
| `02027898`, `0202789C` | main layer (0-2; its layer struct is number + 1, struct 0 is the text), scroll ratios | code, run |
| `02027760`, `64` | camera X, Y | run |
| `020278A0` | room widths | code, run |
| `03002930` | OAM shadow | code |
| ROM `080C4048`, copied to `0300069C` | the off-screen sprite test that WIDE widens | code, run |

An enemy's place on the screen is its sprite struct's `+20/22` (object `+38` points at it); its feet or its middle, by enemy, so `cotmwatch.c` takes the middle of its pieces. Nathan's own struct is `03000C90`. (run, 257 rooms)

Sprite struct (0x2C, IWRAM): `+00` attribute 2, `+20/22` screen x/y, `+24` piece list, `+28` first tile index, `+2A` flags (drawn when `C0`). Pieces are 8 bytes: dx, dy, tile, flags.

## Not found
What the element values mean, EXP to the next level, sub-weapon names, and a flag for the credits.

## From the scripted playthrough (Dec 30)

- Moving platforms: entity 505 goes sideways, entity 506 up and down. The pointer at object `+3C` leads to a struct: x `+0A`, y `+0E`, high half of the speed `+12` / `+16`. Nathan stands 7 to 8 px above its y. (run: followed frame by frame while he stood on them)
- Entity 502: small grey hanging platforms, 32 x 16, solid like 501. (run: the shaft of room (9,4) is climbed on them)
- Level word `02025664` drives the stats; the 15 stat words are `02025644` to `02025660`. HP is not refilled when the level is raised. (run: written in a test state)

### From the playthrough on the Retroid Pocket Duo (Dec 30 and 31)
All from the Duo's own save states, read on the PC while the scripts looked for a way ("run": seen to change in play).
- **Entity types:** 104 the last Dracula (3,000 HP; only the eye in the chest can be hurt), 103 the first form, 217, 279, 317 and 484 enemies, 310 a pickup or its pedestal, 479 a candle, 490 a heavy crate, 491 stone broken by Tackle, 492 a door, 493 a lever, 494 a stair block, 495 something at doors (not sure), 500 a boss gate (run).
- **Waterway stairs:** all stair blocks in a room move together, either lever toggles them, and the state is shared between the Waterway's rooms (run). Live block records in EWRAM are `0x64` apart, x then y 4 bytes on: (10,5) x at `02000932`, (10,9) x at `020008EA`, (10,10) x at `02000A5E` and y at `02000A62` (compared before and after a lever).
- **Crate rooms, solved layout kept in flags:** 43 (8,0), 44 (8,2), 45 (8,5), 46 (8,9) (set as each was solved).
- **Frame counters:** `020253F8` and `03002ECC`, up by one a frame (run).
- **After Dracula's first form:** his speech, then a pillar of light at the left of (13,1) leads to (0,2). Flag `BC` is set by the last blow; the ending starts by itself.
- **Super jump (Roc Wing, flag `AF`):** Up + R standing, 356 px in the last room against 107 for a double jump; R alone does nothing (tried input by input).
