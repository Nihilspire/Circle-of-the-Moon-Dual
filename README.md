# Circle of the Moon Dual 0.24

*Castlevania: Circle of the Moon* (Game Boy Advance, USA) on two screens: the game drawn wide on the main screen, and the
whole castle map on the other (the Link screen). A panel slides in over the map with every enemy's drops at your real
chance, the relics and bosses in order, what each pair of DSS cards does, and your stats. Mainly for dual-screen handhelds,
but it works on single-screen ones too, with the Link screen sliding in over the game.

![Circle of the Moon Dual, for Castlevania: Circle of the Moon on the Game Boy Advance. A mod by nihilspire](social-preview.png)

## AI assisted?
- Feel free to skip if you feel strongly about the topic. Initial RAM mapping and code was done with assistance of Claude's `Opus 5.5` and `Opus 5.6` models. Code is open source so feel free to human it up if you want to.

An unofficial fan project for Android. You need your own copy of the game: nothing from the game comes with the app.

## Design Philosophy
The goal of these projects is to take the most common complaints of a game and see if they can be mitigated through more information. Old reviews, internet forums, and videos are researched beforehand to see where extra information can help.

## What it does
- **Wide picture:** more of each room at both sides, at 16:9 instead of the GBA's 3:2. It isn't stretched: the extra
  columns are drawn from the room itself. Rooms one screen wide get stone borders, and the title, menus and story scenes
  keep the GBA's shape.

  ![The original picture opens out to the wide one](gifs/01-see-more-of-the-castle.gif)

- **The whole castle on the second screen:** the map fills in as you explore and follows Nathan. Red rooms save, orange
  rooms warp, and small squares are max-ups you left behind. Tap to zoom, drag to look around. **Next** names the next
  relic or boss, and stays hidden until you tap it. If its room is off the edge of the map, an arrow points the way.

  ![Nathan goes through a door, and the map follows](gifs/02-mini-map-that-follows.gif)

- **The Link panel:** tap the tab at the map's right edge to slide in **Drops**, **Quest**, **Cards** and **Status**, and
  again to put it away.

  ![The Link panel slides in over the map, then its four tabs](gifs/03-drops-quests-cards-and-stats.gif)

- **Track a drop:** the panel lists the enemies of the area you're in and what they drop. The last one you beat gets a large card with its picture, HP, EXP, and both drops with the chance at
  your current LCK. Tap **Track** and the app counts your kills until one drops, shown over the game. The map lights the
  rooms where that enemy lives.

  ![A tap on Track, and the app counts the kills until the Cotton Clothes drop](gifs/04-drop-hunting-tracker.gif)

- **DSS cards explained:** tap an action and an attribute to read what the pair does, and which enemies drop a card you're
  missing, with the chance.
- **Boss HP:** a bar over the game for the boss you're fighting.
- **Graphics effects:** flames and spells light the room (**Light and mood**), walls sit further back and catch shadows
  (**Layered depth**), hits throw sparks and glowing things leave trails (**Hits and spells**), and water moves and floors
  reflect (**Water and shine**). Each has its own switch, all off at first.
  Experimental: they have been checked on a computer more than on a handheld.

  ![The graphics effects in a torchlit corridor and in the waterway](gifs/05-optional-lighting-effects.gif)

- **Screen look:** an LCD grid, or an old television with curved or flat glass, on both screens and the menus.

  ![The screen looks, LCD and CRT, on both screens](gifs/06-lcd-or-crt-on-both-screens.gif)

- **Four map borders:** Chain, Scrolls, Bats and Pewter, all drawn for this app.

  ![The four map borders, one after another](gifs/07-map-borders.gif)

- **Save states:** four slots, each with a picture, plus a quick save and **Continue**.
- **Rewind:** hold L3 and X to go back.
- **No slowdown:** extra speed in the busy rooms where the GBA slowed down.
- **Fast-forward:** press L3, or L3 + R1; again for normal speed.
- **Your own buttons:** every function on any button, plus combos with one combo key.
- **Saves in and out:** bring in a save from another emulator or a GameShark file, or take yours out.
- **End card:** at the ending, the Link screen shows your time, mode, level, map, max-ups and cards. Sign it with your
  finger and it's kept under **Signed cards**.
- **Menu music:** the launcher plays the game's own title theme, which the app records from your game file.
- **Tours:** the launcher and the Link screen each show a short tour the first time.
- **RetroAchievements (softcore):** log in with your RetroAchievements.org account and earn the game's achievements as you
  play. **Achievements** lists the whole set, with what you have and how far along the counted ones are. Off at first.

## What you need
- **Android 6.0 or newer**, 64-bit (arm64-v8a).
- **Two screens or one.** Two show the full layout. On one, the Link screen slides in over the game (see Screens). Played
  on the Retroid Pocket Duo.
- **Your own *Castlevania: Circle of the Moon* (USA) game file:** a plain `.gba` file, not zipped, 8 MB. CRC32 `1CC059A4`,
  SHA-1 `d661b01eb94186435723ac03344792c11c20c522`. The app checks the file when you pick it and takes only this one: other
  regions and changed ROMs (hacks, randomizers) are refused.
- **For RetroAchievements:** an internet connection and a RetroAchievements.org account.
- Nothing else. The first time, the app reads the title screen from your game file and records the title theme in the
  background. Your save isn't touched.

## Install
1. Get `Circle.of.the.Moon.Dual.0.24.apk`. No version is published here yet: once one is, it will be under **Releases** on this page.
2. Open it on the device. The first time, Android asks you to allow installs from the app you opened it with (your browser
   or file manager).
3. Start **Circle of the Moon Dual** and choose **Pick ROM**, then pick your game file. The app keeps its own copy, so the
   file can stay where it is.
4. Choose **Start game**.

**Updating:** install the new APK over the old one. Your saves stay.

**Uninstalling deletes your saves, save states and signed cards.** Take your save out first with Settings > Gameplay >
Export save, from the launcher.

## Screens
Settings > Picture > Screen layout. Auto is the default, and picks by the screens it finds.

| Screen layout | Main screen | Second screen |
|---|---|---|
| **Auto** | The game | The Link screen. With no second screen, the same as Single screen |
| **Second screen** | The game | The Link screen |
| **Single screen** | The game fills it; the Link screen slides in over it (the arrow at the edge, R3, or the pause menu's Link panel) | Not used |

With Auto or Second screen, **Two-screen options** on the same page has the rest:
- **Split** (Auto, Off, Side by side, Top + bottom) and **Hinge gap** divide one tall or spanned screen in two.
- **Swap screens** puts the game on the other screen.
- **Link side panel** puts the Link screen beside the game on one wide screen.
- **Second display** (on at first) puts the Link screen on a second display when one is connected.

**To play without the Link screen,** turn **Link panel** off in Settings > Link panel.

## Controls
Face buttons are named by position, as on a Nintendo-style pad: B is the bottom one, A the right, Y the left, X the top.

| Button | Does |
|---|---|
| D-pad | D-pad |
| B / A | B / A |
| Y / X | Turbo B / turbo A |
| L1 / R1 | L / R |
| Select, Start | Select, Start |
| L2 / R2 | Quick save / quick load |
| L3 | Fast-forward on or off, and the combo key while held |
| L3 + L1 / L3 + L2 | Save slot 1 / load slot 1 |
| L3 + X (hold) | Rewind |
| L3 + R1 | Fast-forward on or off |
| R3 | Link map: the Link screen in or out on one screen, the Link panel in or out on two |
| Mode, Back, or Select + Start | Pause menu. Back closes what's open over the game first |

**Link panel** is a button of its own that goes straight to the panel. It has no pad button until you give it one.

Change any of them in Settings > Controller buttons: pick a row, then press its new button within 3 seconds. A button
already in use swaps with it. Press nothing and the row is left empty; Back leaves it as it was. Back itself can't be
changed. **Back to defaults** puts the table above back.

**Touch:** without a controller, on-screen buttons appear (Settings > Touch pad: Auto, On or Off, and Pad opacity).

**Keyboard:** Z / X are B / A, A / S are L / R, Enter is Start, right Shift is Select, Esc the pause menu, Tab fast-forward,
F5 / F7 quick save / load, F4 Link map, F6 Link panel.

## The Link screen
- **The map:** the area and how much of the castle you've seen are at the top, Next at the bottom.
- **Drops:** the enemies of the area you're in: one on a large card, the rest in rows with their pictures and chances. Tap a
  row to put that enemy on the card. **Filter** keeps only those with a drop you don't have yet.
- **Quest:** relics and bosses in order, ticked off as you go. The ones ahead stay hidden; tap Next to see it. Max-ups by
  area are below.
- **Cards:** the 20 DSS cards, which you have, which are set, and what a pair does.
- **Status:** HP, MP, hearts, stats, what you wear, and how much you've found.

Outside play, the Link screen shows the game's logo, dimmed.

## Default settings
- **Picture:** Screen layout (Auto), Wide picture (On), Picture shape (Square, or Fill), Integer scale (Off), Borders (On).
- **Picture > Graphics:** Light and mood (Off; Soft, Full), Layered depth (Off), Hits and spells (Off), Water and shine
  (Off), Screen look (Off; LCD grid, CRT curved, CRT flat), GBA LCD colors (Off), Frame blend (Off; hidden while an effect
  or Screen look is on).
- **Picture > Over the game:** Boss HP (On), Tracked drop (On), Show FPS (Off).
- **Gameplay:** No slowdown (On), Rewind (On), Game sound (On), Menu music (Title theme), Skip launcher (Off). From the
  launcher also App tour, Import save, Export save and Capture title again; in a game, Reset game.
- **Link panel:** Link panel (On), Tab size (Normal; Large, Larger), Map border (Chain; Scrolls, Bats, Pewter), Guide (On: where to go next), Map
  marks (On), All rooms (Off: shows the whole map, unseen too), Map zoom (X1). In a game also Link tour.
- **Touch pad:** Touch pad (Auto), Pad opacity (70%).
- **Controller buttons:** see Controls.
- **RetroAchievements** (Off): On or Off, Log in or Log out, and Achievements once the set is loaded.
- **Signed cards** (once you've signed one; in a game it's in the pause menu): your end cards. **Delete** removes one.

A line under the buttons says what the one under the cursor does.

## Saves
- **The game's own save** is kept in the app, and written as it changes and when you pause, quit or leave the app.
- **Continue** starts where you left off: the app keeps your place when you leave the game. **Start game** then asks first,
  since that place is left behind; your game's own saves stay.
- **Save states** (the launcher and the pause menu): four slots, each with a picture. Loading one doesn't change the game's
  own save.
- **Quick save and load** (L2 / R2) use a separate slot. L3 + L1 and L3 + L2 save and load slot 1.
- **Import save** (Settings > Gameplay, from the launcher) takes a `.sav` or `.srm` from another emulator, or a GameShark
  `.sps`, and refuses a file that isn't a save of this game. It replaces the save in the app: export yours first if you want
  to keep it.
- **Export save** (the same page): your save as a `.sav` for other emulators.
- **Pause menu:** Resume, Link panel (when the Link screen isn't on a screen of its own), Save states, Achievements (while a
  set is loaded), Signed cards (once there's one), Settings, Quit to title.

## RetroAchievements and your data
- **Softcore only.** Save states, rewind and fast-forward all stay usable; hardcore isn't offered.
- **Your password** is typed into the app's own box and sent once, over HTTPS, to retroachievements.org. The app keeps only
  the login token it gets back. Log out forgets it.
- **What's sent to retroachievements.org:** your user name and token, the game's fingerprint (a hash of the ROM, not the
  ROM), each achievement you unlock, and every couple of minutes while you play, what you're doing in the game (rich
  presence). Nothing is sent while RetroAchievements is off.
- **Pictures:** the first time the set loads, each badge and the game's icon are downloaded from
  media.retroachievements.org and kept on the device.
- An unlock made offline still shows, and is sent when the connection comes back.

## Known issues
- **Played through on a Retroid Pocket Duo** by a script, through every goal Next names to the ending, with versions 0.18 to 0.20.
  Nathan's level was raised for it. The two faults it found in the wide picture (a black strip in one room, and the stone
  border flashing at doors) are fixed in 0.22, and those fixes have been checked on a computer only.
- **Checked on a computer only so far:** signing the end card, menu music, the Link panel button, import and export, and
  Screen look as it is in this version.
- **Speed with the graphics effects or Screen look on** hasn't been measured on a handheld. If play feels slow, turn them
  off in Settings > Picture > Graphics.
- **Wide picture:** at the far end of a room, a few large enemies can still show their first few pixels at the side as they
  appear. With Wide on, Gremlins, Gargoyles and Medusa Heads fly in from a little further away than in the original game.
- **Bosses** show a picture on their card only once the app has caught one in the fight, else "No picture".
- **Leaving with HOME right after saving:** if you press it within about a quarter of a second of saving and Android then
  closes the app, the game's own save can be the older one. Choose Continue, which has the new one, and save again.
- **RetroAchievements:** unlocks made offline wait in memory; if the app is closed before the connection comes back, they
  aren't sent.

Found a problem? Message on discord or put a note on the github. If the app closed by itself, its next start shows why. The
whole report is `last-crash.txt` in `Android/data/com.jack.cotmdual/files`: please send that with it.

## Source and licence
This repository is the source of Circle of the Moon Dual 0.24. `DEVELOPMENT.md` says how it works and how to build it. The app is built on mGBA, which is under the Mozilla Public License 2.0 (`LICENSE`). `CREDITS.md` lists every third-party part and its licence.

## Credits
- **Emulation:** mGBA by Vicki Pfau (endrift) and contributors, libretro port (MPL-2.0,
  <https://github.com/libretro/mgba>), with this project's patch for No slowdown.
- **Wide picture, Link screen, effects and map borders:** this project's own work, from the game's ROM and RAM.
- **Memory addresses:** some were first found in calm-palm's cotm-randomizer notes (Apache-2.0), LiquidCat64's Archipelago
  work and RetroAchievements' code notes, then checked against the game.
- **RetroAchievements:** rcheevos by the RetroAchievements team (MIT, <https://github.com/RetroAchievements/rcheevos>); the
  achievement set and its pictures come from retroachievements.org. This app isn't affiliated with RetroAchievements.org.

*Castlevania* is a trademark of Konami. This project isn't affiliated with or endorsed by Konami or Nintendo.
