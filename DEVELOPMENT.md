# Circle of the Moon Dual

One APK: *Castlevania: Circle of the Moon* (USA) drawn wide on one screen, with the whole castle map and a companion on the other. Self-contained (mGBA inside). Forked from Fusion Dual 0.22; the Link screen follows Order of Ecclesia Dual 0.26's layout.

- **Emulator:** mGBA, libretro fork (MPL-2.0, github.com/libretro/mgba @ 7a12d6d) plus `native/mgba-dual.patch` (NO SLOWDOWN, a vblank-wait counter, trace hooks for desktop builds). `libretro.c` is compiled into `native/gbacore.c` and linked into `libcotmdual.so` with the JNI layer (`gbajni.c`) and the first-start capture (`extract.c`). HLE BIOS built in.
- **Nothing from the game ships in the APK.** You pick your ROM on first launch: USA, game code AAME, CRC32 `1CC059A4`, MD5 `50a1089600603a94e15ecf287f8d5a1f`. All art, names and tables come from it at run time.
- **Battery save:** `game.sav` in the app's files, written when it changes, on pause, quit and leaving the app. Import takes a 32 KB `.sav` or a GameShark `.sps`.
- **Loading a state never touches the battery save (0.9).** The game first gets the frames it needs to finish a save it has just made (`save_settle` in `native/gbacore.c`), also when the game is left or reset. Not covered: leaving with HOME within a quarter of a second of saving when Android then closes the app; the new save is then only in the state CONTINUE loads, until the game saves again.
- **RetroAchievements:** softcore only, off until turned on. Only the token RA returns is kept. rcheevos 12.3.0 (MIT), unmodified, in `native/rcheevos`. Not affiliated with RetroAchievements.org.
- **RAM / ROM map:** [RAM-MAP.md](RAM-MAP.md), with how each address was established.

## WIDE (`native/cotmwide.c`)
On by default; SETTINGS > PICTURE > PICTURE SHAPE. The picture is 284x160 (16:9) instead of 240x160. It isn't stretched: a second compositor draws every scanline from the live registers, palettes and sprites, and takes the 22 columns each side from the room's own block maps in memory.

- The view stays inside the room. A one-screen room shows 256 columns between stone borders, or 240 if the game never drew the last 16. The title, menus and story scenes stay 240 wide.
- The last fight's room (area 0 room 2) has no block maps: a floor and a ceiling turned line by line (video mode 1), with an ordinary picture between them (mode 0). Since 0.8 it's drawn 284 wide and scrolls like any other room (it is 512 wide), from the layers in video memory, which stay whole during the fight. START's pages and the map screen are told from it by layer 2's control value and flags.
- The game hides sprites that leave its own 240-wide screen. The test that does so is widened in work RAM while WIDE is on, and put back when it's off.
- Off, the picture and memory are the same as without the feature.
- **Enemies coming in at the sides (0.23):** the game makes a room's enemies 64 pixels outside its own screen, beyond the wide picture, but starts Gremlins, waves of Gargoyles and Medusa Heads only 16 to 26 pixels out, which is inside it. While WIDE draws a room wider than the game's screen, `wide_starts()` in `native/gbacore.c` moves those five start points just past the picture's own edges, in the copy of the game in memory; the ROM file is untouched and the game's numbers return when WIDE is off. So these enemies fly in from a little further away with WIDE on. Still seen now and then: a large enemy at a room's end, where the picture reaches 44 pixels one way, can show its first few pixels as it is made.

## Graphics effects (0.7: `LookView`, `LookRenderer`, `LookFx`)
SETTINGS > PICTURE > GRAPHICS, each its own setting, all off as they come. From 0.10 to 0.12 the four effects (all but Screen look) waited behind the playtest codes; since 0.13 they're ordinary settings again, and a choice saved before counts again. Brought over from Aria of Sorrow Dual 0.6. While all are off, the app draws the picture the way it always did.

- **Light and mood** (Off, Soft, Full): what is bright and coloured in the picture (candles, fire, spells) lights the room round it. Each of the 15 areas has its own shade, at a quarter strength since 0.11 (`MOOD`). Strengths were set by measuring every room (`tests/effects_pass`): run `ps_run.py app` there after changing any.
- **Layered depth:** the wall lies a little further back than the stone and slides as you walk; stone and people throw shadows on it.
- **Hits and spells:** sparks and rings where an enemy is hit or beaten, when Nathan is hurt, when MP is spent and when HP, MP, hearts, a card, a relic or a level is gained; a DSS spell starts in its attribute card's colour. What glows leaves a trail (fire, not plain red: since 0.12 a bat's red wings leave none). **Light and mood** goes by colour, so since 0.23 the bodies of 62 kinds of enemy in fire's colours (Harpy, Myconid, the gold and bronze armours) are marked by hand in `DULL[]` (`native/cotmwide.c`) and give no light, while their fire and lightning still do.
- **Water and shine:** the Underground Waterway's water moves and reflects; floors reflect a little, marble more than rock.
- **Screen look** (off, a flat or curved CRT, an LCD grid), on both screens: game, Link page and menus (`link/screen.js` has the same shader). **Since 0.15 (Dec 24)** every dark line of the grid is as strong as the next at any size, since a screen pixel takes the share of the line that lies in it; and a CRT's scanline, wider where the picture is bright, no longer carries more light there.

How: `look_frame` in `cotmwide.c` hands over each frame of a room as three pictures (the picture, the wall alone, the far picture alone), 8 px wider on each side, with what every pixel is: sky, wall, stone, sprite, see-through sprite, HUD. What is stone comes from the game's own solidity (RAM-MAP.md, Room layers). `cw_events` in `cotmwatch.c` says what happened and where. The game's memory isn't touched. Title, menus and story scenes get only the screen look. FRAME BLEND is hidden while an effect is on. If the device can't draw them, the app says so and goes back to the plain picture.

Aria's 3D view was left out: it is benched there.

## Link screen (`app/assets/link`)
The castle map is the whole screen, dressed as the DS Castlevanias' map screens are (`mapart.js`): plum rooms, white walls, red saves, orange warps, a thin frame, and a dark cloth with the castle before the moon in it. The frame, cloth and pull tab are drawn by the app; the frame comes in four styles (0.19, SETTINGS > LINK PANEL > MAP BORDER: Chain, Scrolls, Bats, Pewter), thin openwork like the DS games' in motifs of its own, drawn as tapering wire lit from the top left (`DRESS` in `mapart.js`), its dark bed under the map. When NEXT's room is off the edge or under a corner, an arrow points to it; the castle is the game's own story picture, read from the ROM.

Everything else is in the **LINK panel**. The leather tab on the right edge (or the LINK PANEL button, F6 until you bind a pad button; where the Link has its own screen LINK MAP, R3 / F4, does it too) slides it in over the map in 260 ms, and out again. There is no FF button on this screen at all (0.3): it's on the L3 button and a combo.

**The border** (0.3) is one dark stone frame with a gold line, after the DS Castlevania Duals' STONE, drawn in code (`wide_stone` in `native/cotmwide.c`): beside rooms one screen wide, and round screens the game draws 240 wide (Game Over, menus, title). Settings > Picture > Borders turns off the one round the picture.

**Controller buttons** (0.3): a row waits 3 seconds for its button, counting down; none pressed, it's left with none. Back keeps what it had. A cleared button still moves the app's own menus, and Back always opens the pause menu. Outside play the dimmed logo takes the whole bottom screen, map and panel both.

- **Map:** drawn from the ROM's own cells: visited, save and warp rooms, doors, secrets, max-ups, cards, relics and bosses left. Tap for x2, drag to pan. NEXT is hidden until tapped.
- **DROPS:** a large card for the last enemy beaten (picture, read from the ROM in a standing pose since 0.4: `FG.enemy` in `cotmgfx.js`; a boss's is what the game drew, HP, EXP, kills, both drops with the chance at your current LCK), TRACK on either drop. Since 0.17 (Dec 25, the DS Duals' layout) the page lists only the area you're in: its name at the top, one large card (the enemy picked, else the one tracked, else the last one beaten, if it lives here), and a row for every other enemy with its picture and each drop's chance. No boss leaves anything, so none is listed. One FILTER button: only enemies with a drop you have never held. ALL and HERE are gone. A drop tracked from another area keeps a line with STOP. A tracked drop is pinned over the game with the kills since you began.
- **QUEST:** relics and bosses in order, and max-ups by area. Since 0.18 a relic behind a boss comes after him (the Heavy Ring after the Twin Dragons, Cleansing after Death), and the switch that opens the iron maidens, behind Adramelech, has its own row: without it the Underground Gallery stays closed.
- **CARDS:** the 20 DSS cards, which are set, and what the pair does in the game's own words.
- **STATUS:** stats, equipment, items.
- **End card:** when the last Dracula falls and the ending begins. Tap the field to sign over the whole screen; SAVE keeps it under SIGNED CARDS. On a single screen it then shrinks to a small box.

## Menu music (0.13; `native/titlemusic.c`, `TitleMusic.java`)
The launcher plays the game's own title theme, recorded from your ROM: it plays once on the title, 15.7 seconds. It's made once, in the background, the first time the launcher is up with a ROM, right after the title's picture; Start game, leaving the app or picking another ROM stops it at once, and it's then made the next time. It boots the game with an empty, throwaway save folder; your save is never opened. The WAV stays in the app's private files.

- **SETTINGS > GAMEPLAY > MENU MUSIC** (on as it comes): off is silent. It never plays in the pause menu or during the game, and starts again from the beginning 2 seconds after it ends.
- **SETTINGS > GAMEPLAY > CAPTURE TITLE AGAIN** does the logo and the music again, and asks first.
- A recording that fails isn't tried again by itself; the row's line says so.

## Screens
| Setup | What happens |
|---|---|
| Surface Duo, app spanned | Game on one screen, Link on the other, split at the hinge |
| Second display (AYN Thor style, HDMI) | Link on the second display |
| One screen | The game fills it; the arrow, LINK MAP (R3, F4) or the pause menu slides Link in over it. LINK PANEL (0.14; F6, no pad button until you bind one) brings it with the panel already open, or opens the panel over the map |
| Split by hand | PICTURE > TWO-SCREEN OPTIONS |

## Controls
Touch pad (AUTO hides it when a controller connects) and controllers with remapping, combos (L3 with a button), rewind, turbo, fast-forward, four save-state slots. BACK and PAUSE MENU go one step a press: signing field, panel, pause menu.

## Build
```
bash tools/setup_toolchain.sh      # once: sysroot, compiler-rt
bash tools/build_apk.sh            # out/Circle of the Moon Dual X.Y.apk
python3 tools/make_source_zip.py   # the source zip, checked for keys
```
Needs mGBA @ 7a12d6d with the patch at `~/src/mgba-cotm`. The signing key is `tools/cotmdual.keystore` with its `.pass`: never in git or a zip.

## Tests (desktop; none of them runs Android)
The ROM, states and pictures live in `~/cotm-work`, outside this repo. `tests/all.sh` (0.7) runs everything below but `watch_rooms.py`, eight at a time, and exits 1 if anything fails. On a very busy PC `linktest.py drawer`, `menutest.py ways` and `keymap` can fail, as they time a slide, a double tap and a countdown: run them again alone.

| Test | Covers |
|---|---|
| `wide_rooms.py`, `wide_play.py` | WIDE's middle 240 columns against mGBA's own picture, in 257 rooms, menus, a new game, doors; off = unchanged |
| `wide_enter.py` | rooms one screen wide (109), walked into with WIDE already on: as wide as after loading a state there in a new run, and the last fight's room 512 |
| `wide_last.py` | the last fight's room: 284 wide from the fall in to both ends, menus and map 240, the effects' pictures agree |
| `wide_sweep.py` | WIDE over the whole of 256 rooms: Nathan carried along every row of each, the side strips' block maps against video memory and the middle against mGBA's picture every 6 frames (about 23,700 looks) |
| `playthrough.py` | the ten bosses, eight relics and the maidens' switch in order: bosses fought by script and drawn wide, their far doors shut while unbeaten, the game's own flag set each time, and what Next says before every step |
| `looks_rooms.py` | the effects' pictures in 257 rooms: the picture is WIDE's own to the bit, and wall and sky agree with it; also 240 wide |
| `effects_pass/` | every screen of every room with all effects and the LCD grid, measured against the game's picture: too bright, too dark, washed out, detail lost. Not in `all.sh` (7 minutes) |
| `looks_dull.py [p1of3]` | the enemies that must give no light: each one's body is marked in a room it stands in, and real fire (bomb, breath, burning sword) still shines |
| `pops.py [area or room ...]` | enemies that come or go inside the wide picture, sweeping past every one of them both ways. `POPS_OLD=1`: with the game's own start points. It lists, and fails only on a driver error |
| `looks_draw.py test, testfx`, `looks/` | `LookRenderer`'s own code on the desktop, drawn in WebGL: off is the game's picture to the bit, HUD and pause screen untouched, each event shows where it happened |
| `look_events.py` | hits, kills and wounds in 14 rooms, a card, a level, spells and MP, each at its place; hits on Camilla and the last Dracula, who are drawn as a layer |
| `screen_look.py top, link, menu, even` | the LCD and CRT looks on both screens: as bright as without, taps on curved glass, no WebGL. `even` (`look_even.py`, the same file in every Dual with this shader): a made-up card at every size the app draws at, each patch as bright as without the look and each dark line like the next. 0.14's shader fails it |
| `wide_names.py` | an enemy's name stays in the corner while the room scrolls and at its ends |
| `linktest.py tabs, frames, following, drawer, night, end, panel, tour` | the map, its four borders at five sizes, the mark on NEXT's room for every target, the LINK panel sliding, the castle picture against the emulator's memory, the end card and signing field with real touches, the slide-in panel, the tour |
| `menutest.py`, `menupage.py`, `keymap/` | menu layout and use, controller buttons, the LINK MAP and LINK PANEL keys |
| `foes.py log`, `foes.py check` | the enemies' ROM pictures against 1,004 poses of 92 enemies logged from the emulator, pixel for pixel (the sleeping Gargoyle, grey stone in the game, by shape); every enemy with a drop has one |
| `watch_rooms.py`, `watchsave.py` | kills, boss pictures and drops, and their save file |
| `titlemusic.py java, native, page` | the menu music: when it records, stops, gives up and plays; the recording stopped by another thread and made again, the same to the byte; which screens ask for it |
| `savetest.py` | a slot loaded, the game left or reset, at any moment round a save: `game.sav` is always the player's newest. Fails on 0.8 |
| `apilevel.py` | no class, method or field newer than Android 6 (the manifest's minSdkVersion) is used without asking the version first. Fails on 0.15 (Export save) |
| `save/save.sh`, `rewind/rewind.sh`, `stability/run.py`, `ra/jvm/jvm.sh`, `panel/` | save import, rewind, threads and file faults, RetroAchievements against a mock server, panel sizes |

## Credits
mGBA (MPL-2.0), rcheevos (MIT). Some addresses were first found in calm-palm's cotm-randomizer notes (Apache-2.0), LiquidCat64's Archipelago work and RetroAchievements' code notes, then checked on this ROM. Castlevania belongs to Konami; this is a fan project.
