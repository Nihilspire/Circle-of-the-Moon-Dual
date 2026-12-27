# Every room with the effects on

What washes out, what is too bright or too dark, and which part does it. From Harmony of Dissonance Dual's, which is from Aria of Sorrow Dual's. Work: `~/cotm-work/pass24` (game art, WSL only). In order:
`ps_cap.py` (every screen of every room, 1,625 pictures, a minute), `ps_run.py ref` (the game's picture with the wall slid as Layered depth slides it), `ps_run.py NAME` (draw and measure; 3 to 7 minutes each, `JOBS=` how many at once),
`ps_abl.py nobase nolamp noshadow noedge noglow nofog` and `ps_cause.py` (causes; they want `m_now.json`), `ps_sheet.py out.png up 24 now app`, `ps_hit.py` (the bursts), `ps_report.py` (sheets, CSV, the list of rooms).
`now` is 0.10, drawn from the copy of its `LookRenderer.java` in the work folder (`LookRenderer_010.java`; also in the 0.10 source zip). `app` is the app's own code as it is today: run it after any change of strength. `grid` is the LCD grid alone. The other names in `ps_var.py` are patches on 0.10.

**After the grid's mend (0.15, Dec 24):** with everything on and the LCD grid, 4 of 257 rooms go over a limit (10 with the old grid, 4 with none). With the grid alone none does (19 with the old one: it gave about 5% more light, and pale places came out near white). Worked out from the saved pictures and both grids' grey ramps, and checked against 25 drawn by the mended app.
