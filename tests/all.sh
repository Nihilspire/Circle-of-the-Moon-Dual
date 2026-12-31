#!/bin/bash
# all.sh - every test, eight at a time (JOBS=n for another number: more only slows the timed page tests), each one's log in ~/cotm-work/log. Exit code 1 if any fails.
# Needs ~/cotm-work: rom.gba, saves/*.sav, st/*.st, t/L1.bin, L1.json, L2.bin, all.pic, t.kit (README.md, Tests).   all.sh quick: without the slow rounds of the rooms
T=$(cd "$(dirname "$0")" && pwd); L=$HOME/cotm-work/log; rm -rf "$L"; mkdir -p "$L"; cd "$T"
S=$HOME/cotm-work/saves; B=$HOME/.cache/cotm-dual-build; export NOBUILD=1
make -C $B/native ROOT=$B TARGET=host MGBA=$HOME/src/mgba-cotm -j8 host > "$L/build.log" 2>&1 || { tail -n 5 "$L/build.log"; exit 1; }
{ for x in door drops tabs frames following drawer night end panel tour; do echo "link_$x|python3 linktest.py $x"; done
  for k in 1 2 3 4 5 6; do echo "menu_$k|python3 menutest.py layout $k/6"; done; echo "menu_ways|python3 menutest.py ways"
  for x in java native page; do echo "music_$x|python3 titlemusic.py $x"; done
  echo "apilevel|python3 apilevel.py"; echo "watchsave|python3 watchsave.py"; echo "savetest|python3 savetest.py"; echo "events|python3 look_events.py"; echo "looks_draw|python3 looks_draw.py test"; echo "looks_fx|python3 looks_draw.py testfx"
  for x in top link menu even; do echo "screen_$x|python3 screen_look.py $x"; done
  echo "keymap|bash keymap/keymap.sh"; echo "stability|python3 stability/run.py"; echo "rewind|bash rewind/rewind.sh"; echo "save|bash save/save.sh $S/*.sav"; echo "ra|bash ra/jvm/jvm.sh"
  echo 'panel|O=$(mktemp -d); javac -d $O ../app/src/com/jack/cotmdual/LayoutPick.java ../app/src/com/jack/cotmdual/PanelGeom.java panel/*.java && for c in LayoutPickTest PanelGeomTest; do java -ea -cp $O com.jack.cotmdual.$c || exit 1; done'
  [ "$1" = quick ] || { for x in menus new doors off; do echo "play_$x|python3 wide_play.py $x"; done; echo "names|python3 wide_names.py"; echo "enter|python3 wide_enter.py"; echo "edge|python3 wide_edge.py"; echo "last|python3 wide_last.py"; echo "playthrough|python3 playthrough.py"; for k in 1 2 3 4; do echo "sweep_$k|python3 wide_sweep.py p${k}of4"; done; echo "foes|python3 foes.py log && python3 foes.py check"
    for k in 1 2 3; do echo "dull_$k|python3 looks_dull.py p${k}of3"; done; echo "pops|python3 pops.py 1/3 2/0 5/5 5/9 5/15 5/18"
    for k in 1 2 3 4 5 6 7 8; do echo "looks_$k|python3 looks_rooms.py p${k}of8"; echo "rooms_$k|python3 wide_rooms.py p${k}of8"; done; }
} | tr '\n' '\0' | xargs -0 -P "${JOBS:-8}" -I{} bash -c 'l="$1"; n="${l%%|*}"; s=$(date +%s); timeout "${LIMIT:-900}" bash -c "${l#*|}" > "$2/$n.log" 2>&1; r=$?
  [ $r = 0 ] && grep -qE "FAIL|Traceback" "$2/$n.log" && r=text; echo "$([ $r = 0 ] && echo ok || echo "FAIL $r") $n $(( $(date +%s) - s ))s: $(tail -n 1 "$2/$n.log" | cut -c1-150)"' _ {} "$L" | tee "$L/summary"
! grep -q '^FAIL' "$L/summary"
