/* link.js - Circle of the Moon Dual's Link screen: MAP (the whole castle), DROPS (each enemy's drops, chances and the one you're after),
 * QUEST (relics, bosses and max-ups), CARDS (the DSS pairs) and STATUS, with FF in the corner. Everything is read from the player's ROM
 * (cotmgfx.js) and the game's memory (RAM-MAP.md); the bosses' pictures are the ones the game has drawn so far (native/cotmwatch.c).
 * Draws at about the GBA's resolution and lets CSS scale it up with nearest-neighbour. */
(function () {
  'use strict';
  var G = FG;
  var DUAL = !!(window.Native && Native.dual);
  var cv = document.getElementById('c'), ctx = cv.getContext('2d');
  var W = 256, H = 240, layout = {}, tabs = ['drops', 'quest', 'cards', 'status'], tab = 'drops', MA = window.MapArt, buttons = [];
  var store = window.localStorage || { getItem: function () { return null; }, setItem: function () {} };
  function load(k, d) { try { var v = JSON.parse(store.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
  function save(k, v) { try { store.setItem(k, JSON.stringify(v)); } catch (e) {} }
  var OPTS = { reveal: false, marks: true, guide: true, zoom: 1, tabSize: 0, filter: 'here', frame: 'chain' }, opts = load('cm.opts', {});
  if (opts.filter !== 'missing') opts.filter = 'here';        // DROPS is the area's alone, as the DS Duals': ALL is gone
  for (var ok0 in OPTS) if (opts[ok0] == null) opts[ok0] = OPTS[ok0];
  tab = load('cm.tab', 'drops'); if (tabs.indexOf(tab) < 0) tab = 'drops';
  var tickN = 0, ram = null, watch = null, romOk = false, world = null, C = G.C;

  // RAM spec: name, address, bytes. Every address is in RAM-MAP.md.
  var FIELDS = [['pos', 0x2000034, 8], ['mode', 0x20253F4, 12], ['flags', 0x2025374, 24], ['secrets', 0x2025418, 5], ['vis', 0x2025428, 336], ['num', 0x202562E, 62], ['wear', 0x202566C, 6],
                ['cards', 0x2025674, 20], ['items', 0x20256ED, 54], ['relics', 0x202572F, 9], ['play', 0x2025858, 4], ['scene', 0x2025846, 1], ['demo', 0x2025FFA, 1], ['mapN', 0x2025414, 2]];
  var SPEC = FIELDS.map(function (f) { return '0' + f[1].toString(16) + ':' + f[2]; }).join(',');
  function parse(hex) {
    var o = 0, r = {};
    FIELDS.forEach(function (f) { var a = new Uint8Array(f[2]); for (var i = 0; i < f[2]; i++, o += 2) a[i] = parseInt(hex.substr(o, 2), 16); r[f[0]] = a; });
    var n = r.num, u = function (a) { return n[a - 0x2E] | n[a - 0x2D] << 8; };
    r.inPlay = r.play[0] === 1 && !r.play[1]; r.isScene = r.scene[0] !== 0; r.isDemo = r.demo[0] !== 0;
    r.area = r.mode[8]; r.room = r.mode[9]; r.gameMode = r.mode[0];
    r.frames = (r.mode[4] | r.mode[5] << 8 | r.mode[6] << 16 | r.mode[7] << 24) >>> 0;
    r.x = r.pos[2] | r.pos[3] << 8; r.y = r.pos[6] | r.pos[7] << 8; if (r.x & 0x8000) r.x -= 65536; if (r.y & 0x8000) r.y -= 65536;
    r.hp = u(0x2E); r.maxHp = u(0x32); r.mp = u(0x36); r.maxMp = u(0x3A); r.hearts = u(0x3C); r.maxHearts = u(0x3E);
    r.str = u(0x48); r.def = u(0x4E); r.int = u(0x5A); r.lck = u(0x60); if (r.lck & 0x8000) r.lck -= 65536; r.level = u(0x64);
    r.exp = (u(0x68) | u(0x6A) << 16) >>> 0;
    r.maps = r.mapN[0] | r.mapN[1] << 8;
    return r;
  }
  function flag(f) { return !!(ram && ram.flags[f >> 3] >> (f & 7) & 1); }
  function seen(x, y) { var o = y * 8 + (x >> 5) * 4 + ((x & 31) >> 3); return !!(ram.vis[o] >> (x & 7) & 1); }
  function held(id) { if (id >= 55) return ram.cards[id - 55] ? 1 : 0; var n = ram.items[id - 1]; if (id <= 40) for (var i = 2; i < 5; i++) if (ram.wear[i] === id) n++; return n; }
  function have(id) { return held(id) > 0; }
  function roomNow() { return world.rooms.filter(function (r) { return r.a === ram.area && r.q === ram.room; })[0] || null; }
  var lastCell = null, offSince = 0;
  function cellNow() {
    var r = roomNow(); if (!r || (r.a === 0 && r.q > 1)) return null;
    var c = [r.x + Math.max(0, ram.x >> 8), r.y + Math.max(0, ram.y >> 8)], k = c[1] * 64 + c[0];
    // at a door the game names the new room about 8 frames before it moves Nathan: until the place is one of the room's, the marker waits where it was (half a second at most)
    if (r.cells.length ? world.room[k] === r.id : world.cells[k] >> 4) { lastCell = c; offSince = 0; return c; }
    if (!offSince) offSince = Date.now();
    return lastCell && Date.now() - offSince < 500 ? lastCell : c;
  }

  // ------------------------------------------------------------------ ROM
  function loadRom() {
    if (!window.Native) return;
    if (G.init(function (o, l) { return Native.rom(o, l); })) { world = G.world(); romOk = true; }
  }
  window.onRom = function () { romOk = false; loadRom(); kitPic = undefined; pics = {}; mapKey = ''; MA.forget(); draw(); };
  window.onSession = function () { pics = {}; };
  window.onLayout = function () { resize(); };
  window.onDev = function () { draw(); };
  /** From the menus (menu.js setLink and LINK TOUR, through Host.tellLink): {opts: {name: value}} or {tour: true} */
  window.onMenu = function (m) {
    if (typeof m === 'string') { try { m = JSON.parse(m); } catch (e) { return; } }
    if (!m) return;
    if (m.opts) { for (var k in m.opts) if (k in OPTS) opts[k] = m.opts[k]; mapKey = ''; mapPan.x = mapPan.y = 0; save('cm.opts', opts); }
    if (m.tour && DUAL) { tourAsked = true; tourBegin(); }
    resize();
  };

  /** Settings, Picture, Graphics, Screen look (0.7; screen.js): this page has it too. */
  window.onScreen = function (k) { CotmScreen.set(k); draw(); };
  if (window.Native && Native.screen) CotmScreen.set(Native.screen());

  // ------------------------------------------------------------------ layout: the tabs at the foot, the pane above them
  function resize() {
    // the page's view is 0 x 0 while it's hidden: the size stays as it was, or the page's own to begin with
    var none = !(innerWidth >= 1 && innerHeight >= 1);
    if (none && layout.pane) return;
    var r = none ? 256 / 240 : Math.max(0.25, Math.min(8, innerWidth / innerHeight));
    var d = window.devicePixelRatio || 1, pw = Math.round(innerWidth * d), ph = Math.round(innerHeight * d), n = Math.floor(Math.min(ph / 240, pw / 256));
    if (!none && n >= 1) {                             // whole screen pixels per page pixel, so the letters stay even
      W = Math.floor(pw / n); H = Math.floor(ph / n);
      cv.style.width = (W * n / d) + 'px'; cv.style.height = (H * n / d) + 'px';
      cv.style.left = Math.floor((pw - W * n) / 2) / d + 'px'; cv.style.top = Math.floor((ph - H * n) / 2) / d + 'px';
    } else {
      cv.style.width = cv.style.height = cv.style.left = cv.style.top = '';
      if (r >= 256 / 240) { H = 240; W = Math.max(256, Math.round(240 * r)); } else { W = 256; H = Math.round(256 / r); }
    }
    cv.width = W; cv.height = H;
    ctx.imageSmoothingEnabled = false;
    var tabH = Math.round(14 * ([1, 1.4, 1.8][opts.tabSize] || 1));      // TAB SIZE, under SETTINGS > LINK PANEL
    layout = { tabY: H - tabH, tabH: tabH, pane: true };
    draw();
  }
  addEventListener('resize', resize);

  // ------------------------------------------------------------------ polling
  var bossWas = null, endSeen = false;
  function tick() {
    tickN++;
    if (!romOk && window.Native && tickN % 15 === 1) loadRom();
    var hex = window.Native && Native.running() ? Native.mem(SPEC) : '';
    ram = hex ? parse(hex) : null;
    if (ram && Native.watch) { try { watch = JSON.parse(Native.watch()); } catch (e) { watch = null; } } else if (!ram) watch = null;
    // the ending: the last Dracula beaten while the page watched; his flag is only ever set by that
    var b = ram && ram.inPlay && !ram.isDemo ? flag(0xBC) : null;
    if (b !== null) { if (b && bossWas === false) endSeen = true; if (!b) endSeen = false; bossWas = b; } else if (!ram) { bossWas = null; endSeen = false; }
    stepQuiet();
    if (watch && watch.last[1] !== lastSeq) { killedAt = lastSeq >= 0 ? hereKey() : null; lastSeq = watch.last[1]; if (watch.last[0] >= 0 && !(watch.t[1])) pickedEnemy = -1; }
    tourTick();
    draw();
  }

  // ------------------------------------------------------------------ the quiet screen (Dual Playbook 05)
  // Outside play the page is the title's logo, dimmed, on the wall, with the FF tab and nothing else: no game, the title, file select, the intro
  // and its scenes, the demo, talks. The game's own menus aren't: the page stays as it was.
  var quiet = true, quietRun = 99, QUIET_AFTER = 4, logoBox = null;
  function quietKind(r) { return !r ? 2 : !r.inPlay || r.isDemo || r.isScene || !r.maxHp ? 1 : 0; }
  function stepQuiet() {
    var k = quietKind(ram);
    quietRun = k === 0 ? 0 : quietRun + 1;
    quiet = k !== 0 && (k === 2 || quietRun >= QUIET_AFTER || (quiet && quietRun > 0));
  }

  // ------------------------------------------------------------------ drawing
  var lists = [];
  function draw() { drawPage(); CotmScreen.show(cv); }
  function drawPage() {
    if (!romOk) { ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); buttons = []; return; }
    buttons = []; lists = []; mapBox = null; sigBox = null; logoBox = null; tourBox = {}; tourShown = false;
    wall();
    var ending = endSeen && !!ram && (quiet || !!report);
    if (!endSeen) { report = null; reportClosed = false; if (endPad) setFull(false); if (endSmall) setSmall(false); }
    if (ending && !reportClosed) missionReport();
    else if (quiet) quietScreen();
    else {
      tourApply();
      drawMap();
      drawPanel();
    }
    if (tourLive()) drawTour();
    // the pause menu is up: the game isn't answering, so the last view stays at 40%
    if (DUAL && Native.paused && Native.paused()) { ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, H); }
  }
  function fill(x, y, w, h, c) { ctx.fillStyle = c; ctx.fillRect(x, y, w, h); }
  function quietScreen() {
    fill(0, 0, W, H, 'rgba(0,0,0,0.45)');
    titlePic();
    var K = window.CotmKit, L = K && K.logo ? K.logo() : null;
    ctx.save(); ctx.globalAlpha = 0.5;
    if (L) {
      var s = Math.max(1, Math.min(3, Math.floor(Math.min((W - 16) / L.w, (H - 16) / L.h))));
      var x = Math.round((W - L.w * s) / 2), y = Math.round((H - L.h * s) / 2);
      ctx.drawImage(L.cv, x, y, L.w * s, L.h * s);
      logoBox = { x: x, y: y, w: L.w * s, h: L.h * s, s: s, kit: true };
    } else {
      var nm = 'Circle of the Moon', tw = G.width(nm) * 2;
      G.textC(ctx, nm, W / 2, Math.round(H / 2 - 7), C.cyan, 2);
      logoBox = { x: Math.round((W - tw) / 2), y: Math.round(H / 2 - 7), w: tw, h: 14, s: 2, kit: false };
    }
    ctx.restore();
    if (endSeen && report && reportClosed) { var ew = G.width('End card') + 14; bigButton('End card', (W - ew) >> 1, layout.tabY - 22, ew, 16, false, function () { reportClosed = false; endAt = ms(); }); }
  }
  function tabBox(x, y, w, h, on) {
    fill(x + 1, y + 1, w - 2, h - 1, on ? C.blue : C.navy);
    ctx.fillStyle = on ? C.cyan : C.cyan4; ctx.fillRect(x + 1, y + 1, w - 2, 1); ctx.fillRect(x + 1, y + 1, 1, h - 1); ctx.fillRect(x + w - 2, y + 1, 1, h - 1);
  }
  /** The wall behind everything: night, a little lighter toward the ground. */
  var wallC = null;
  function wall() {
    if (!wallC || wallC.height !== H) {
      wallC = G.canvas(8, H); var x = wallC.getContext('2d');
      for (var y = 0; y < H; y++) { var t = y / H * 6, i = Math.floor(t), d = (t - i) > 0.75; for (var k = 0; k < 8; k++) { var v = i + (d && (k + y) & 1 ? 1 : 0); x.fillStyle = 'rgb(' + (v * 2) + ',' + (v * 2) + ',' + (16 + v * 8) + ')'; x.fillRect(k, y, 1, 1); } }
    }
    ctx.fillStyle = ctx.createPattern(wallC, 'repeat'); ctx.fillRect(0, 0, W, H);
  }
  /** A window in the game's menus' style: deep blue, a silver-blue edge with cut corners. */
  function panel(x, y, w, h) {
    fill(x + 1, y + 1, w - 2, h - 2, C.navy);
    ctx.fillStyle = C.cyan4; ctx.fillRect(x + 2, y, w - 4, 1); ctx.fillRect(x + 2, y + h - 1, w - 4, 1); ctx.fillRect(x, y + 2, 1, h - 4); ctx.fillRect(x + w - 1, y + 2, 1, h - 4);
    ctx.fillStyle = C.cyan; ctx.fillRect(x + 1, y + 1, 1, 1); ctx.fillRect(x + w - 2, y + 1, 1, 1); ctx.fillRect(x + 1, y + h - 2, 1, 1); ctx.fillRect(x + w - 2, y + h - 2, 1, 1); ctx.fillRect(x + 2, y, 8, 1); ctx.fillRect(x + w - 10, y + h - 1, 8, 1);
  }
  function headBar(x, y, w, left, right, col) {
    fill(x, y, w, 11, C.blue3); fill(x, y + 10, w, 1, C.cyan4);
    if (right) G.textR(ctx, right, x + w - 4, y + 2, C.white);
    G.text(ctx, G.fit(left, w - 12 - (right ? G.width(right) : 0)), x + 4, y + 2, col || C.yellow);
  }
  function pad(n, w) { n = String(n); while (n.length < w) n = '0' + n; return n; }
  function clock(f) { var s = Math.floor(f / 60); return Math.floor(s / 3600) + ':' + pad(Math.floor(s / 60) % 60, 2) + ':' + pad(s % 60, 2); }
  function small(label, x, y, w, on, fn) {
    fill(x, y, w, 11, on ? C.gold : C.cyan4); fill(x + 1, y + 1, w - 2, 9, on ? C.plum : C.navy);
    G.textC(ctx, label, x + w / 2, y + 2, on ? C.yellow : C.white);
    buttons.push({ x: x, y: y - 1, w: w, h: 13, fn: fn, label: label });
  }
  /** Rows that scroll by a drag: n rows of h pixels in a box; row(i, y) draws one. The list keeps its place in at[key]. */
  var at = {}, listDrag = null;
  function list(key, x, y, w, h, n, rh, row, tap) {
    var all = n * rh, top = at[key] = Math.max(0, Math.min(at[key] || 0, Math.max(0, all - h)));
    ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    for (var i = Math.floor(top / rh); i < n && i * rh < top + h; i++) row(i, y + i * rh - top);
    ctx.restore();
    if (all > h) { fill(x + w - 2, y, 2, h, C.blue3); fill(x + w - 2, y + Math.round(top / all * h), 2, Math.max(6, Math.round(h * h / all)), C.cyan4); }
    lists.push({ key: key, x: x, y: y, w: w, h: h, tap: tap ? function (yy) { var k = Math.floor((yy - y + top) / rh); if (k >= 0 && k < n) tap(k); } : null });
  }

  // ------------------------------------------------------------------ MAP: the whole castle, as the game's own map screen draws it
  var mapBox = null, mapPan = { x: 0, y: 0 }, mapDrag = null, mapKey = '', mapPic = null, EXT = null;
  function upsDone(a) { var n = [0, 0, 0], t = [0, 0, 0]; world.ups.forEach(function (u) { if (u.k > 2 || (a != null && u.a !== a)) return; t[u.k]++; if (flag(u.f)) n[u.k]++; }); return { n: n, t: t }; }
  function shown(x, y) { return x >= 0 && y >= 0 && x < 64 && y < 42 && world.cells[y * 64 + x] >> 4 && (opts.reveal || seen(x, y)); }
  /** The cells there are: x0, y0, w, h. */
  function ext() {
    if (EXT) return EXT;
    var x0 = 64, y0 = 42, x1 = 0, y1 = 0;
    for (var i = 0; i < 64 * 42; i++) if (world.cells[i] >> 4) { var x = i % 64, y = i >> 6; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    return (EXT = { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 });
  }
  /** The still map, n pixels a cell, made again only when what's on it changes: a cell's right and bottom lines are its walls. */
  function mapStill(n) {
    var k = n + ':' + opts.reveal + ':' + Array.prototype.join.call(ram.vis, '') + ':' + Array.prototype.join.call(ram.secrets, ','), x, y, E = ext(), t = n >= 10 ? 2 : 1, d0 = Math.max(1, Math.round((n - t) * 0.3));
    if (k === mapKey && mapPic) return mapPic;
    mapKey = k;
    var c = G.canvas(E.w * n + t, E.h * n + t), g = c.getContext('2d'), cl = world.cells;
    var secretOpen = {}; world.secrets.forEach(function (s, i) { if (ram.secrets[i >> 3] >> (i & 7) & 1) secretOpen[s.x + ',' + s.y] = 1; });
    var each = function (fn) { for (y = E.y ? E.y - 1 : 0; y < E.y + E.h; y++) for (x = E.x - 1; x < E.x + E.w; x++) fn(x < 0 ? 0 : cl[y * 64 + x], (x - E.x) * n + t, (y - E.y) * n + t); };
    each(function (v, px, py) {
      if (!shown(x, y)) return;
      var kind = v >> 4;
      var P = seen(x, y) ? MA.MAP : MA.MAP.dark; g.fillStyle = kind === 2 ? P.save : kind === 3 ? P.warp : P.room; g.fillRect(px, py, n, n);
    });
    g.fillStyle = MA.MAP.wall;
    var wallAt = function (e, bx, by, vert) {              // from the corner above or left of the edge, over its whole side; a door is a gap in it
      if (e === 3 && (secretOpen[x + ',' + y] || secretOpen[(x + (vert ? 1 : 0)) + ',' + (y + (vert ? 0 : 1))])) e = 2;
      var a = e === 2 ? t + d0 : n + t;
      if (vert) { g.fillRect(bx, by, t, a); if (e === 2) g.fillRect(bx, by + n + t - a, t, a); } else { g.fillRect(bx, by, a, t); if (e === 2) g.fillRect(bx + n + t - a, by, a, t); }
    };
    each(function (v, px, py) {
      var me = shown(x, y);
      if ((v >> 2 & 3) && (me || shown(x + 1, y))) wallAt(v >> 2 & 3, px + n - t, py - t, true);
      if ((v & 3) && (me || shown(x, y + 1))) wallAt(v & 3, px - t, py + n - t, false);
    });
    if (E.y === 0) for (y = 0, x = E.x; x < E.x + E.w; x++) if (shown(x, 0)) g.fillRect((x - E.x) * n, 0, n + t, t);     // the sky's edge
    return (mapPic = c);
  }
  var MARK = { 0: '#ff9cad', 1: '#ff5a5a', 2: '#63c6ff', 3: '#ffd64a' };
  /** What's still to get, on the cells the map shows: max-ups by colour, relics as gold diamonds, bosses as red skulls' boxes. */
  function marksNow() {
    var out = [];
    world.ups.forEach(function (u) { if (!flag(u.f) && shown(u.x, u.y)) out.push({ t: 'up', x: u.x, y: u.y, c: MARK[u.k] }); });
    for (var f in world.relics) { var r = world.relics[f]; if (!flag(+f) && shown(r.x, r.y)) out.push({ t: 'relic', x: r.x, y: r.y, c: C.yellow }); }
    world.bosses.forEach(function (b) { if (shown(b.x, b.y)) out.push({ t: 'boss', x: b.x, y: b.y, c: flag(b.f) ? C.grey : C.red, done: flag(b.f) }); });
    return out;
  }
  function trackedRooms() {
    if (!watch || !watch.t[1]) return null;
    return world.enemies[watch.t[0]].rooms;
  }
  var nextShown = -1;
  /** A line over the cloth: a dark edge round the letters */
  function over(s, x, y, col) { [[-1, 0], [1, 0], [0, -1], [0, 1], [1, 1]].forEach(function (d) { G.text(ctx, s, x + d[0], y + d[1], '#040810'); }); return G.text(ctx, s, x, y, col); }
  var nextMark = null;
  /** Where the map's next target lies off the map's edge or under a corner of the frame: a spot in the clear as near as can be, and the way from there to it (0.19). null: it can be seen */
  function outOfSight(mx, my, box) {
    var K = MA.CORNER, corner = function (x, y, m) { return (x < K + m || x > W - K - m) && (y < K + m || y > H - K - m); };
    if (mx > box.x + 1 && mx < box.x + box.w - 1 && my > box.y + 1 && my < box.y + box.h - 1 && !corner(mx, my, -6)) return null;
    var ax = Math.max(box.x + 12, Math.min(box.x + box.w - 13, mx)), ay = Math.max(box.y + 12, Math.min(box.y + box.h - 13, my)), tw = pullW(), th = Math.round(54 * layout.tabH / 14);
    if (corner(ax, ay, 9)) {
      var bx = ax < W / 2 ? K + 9 : W - K - 9, by = ay < H / 2 ? K + 9 : H - K - 9;
      if (Math.hypot(bx - mx, ay - my) <= Math.hypot(ax - mx, by - my)) ax = bx; else ay = by;
    }
    if (ax > W - tw - 13 && Math.abs(ay - H / 2) < th / 2 + 12) ax = W - tw - 13;                       // beside the pull tab
    return { x: Math.round(ax), y: Math.round(ay), a: Math.atan2(my - ay, mx - ax), far: true };
  }
  function arrow(p) {
    var c = Math.cos(p.a), s = Math.sin(p.a);
    [[12, -7.4, 2, C.ink], [9, -5.4, 3.6, C.yellow]].forEach(function (q) {            // a long point and a notched tail: an equal-sided one (0.19) could be read three ways
      for (var y = -12; y <= 12; y++) for (var x = -12; x <= 12; x++) { var f = x * c + y * s, v = Math.abs(y * c - x * s); if (f <= q[0] && f >= q[1] + Math.max(0, q[2] - v * 0.9) && v <= (q[0] - f) * 0.33) fill(p.x + x, p.y + y, 1, 1, q[3]); }
    });
  }
  /** The whole screen, as the DS Castlevanias' map screens are (0.2): cloth, frame, map; what it says stands inside the frame between the corners */
  function drawMap() {
    var here = cellNow(), E = ext(), pc = Math.min(100, Math.floor(ram.maps * 1000 / 980) / 10).toFixed(1) + '%', I = MA.INSET, K = MA.CORNER, fh = layout.tabH;
    ctx.drawImage(MA.cloth(W, H), 0, 0); ctx.drawImage(MA.shade(W, H, opts.frame), 0, 0);
    var top = I + 11, foot = I + fh + 1, box = { x: I, y: top, w: W - 2 * I, h: H - top - foot }, n = Math.max(4, Math.min(Math.floor((box.w - 1) / E.w), Math.floor((box.h - 1) / E.h)));
    if (opts.zoom === 2) n *= 2;
    var pic = mapStill(n), t = n >= 10 ? 2 : 1, mw = pic.width, mh = pic.height, ox = box.x + ((box.w - mw) >> 1), oy = box.y + ((box.h - mh) >> 1), pan = mw > box.w || mh > box.h;
    if (pan) {                                             // follows Nathan, as far as the map goes; a drag looks round
      if (mw > box.w) ox = Math.max(box.x + box.w - mw, Math.min(box.x, (here ? Math.round(box.w / 2 - (here[0] - E.x + 0.5) * n) : ox) + Math.round(mapPan.x)));
      if (mh > box.h) oy = Math.max(box.y + box.h - mh, Math.min(box.y, (here ? Math.round(box.y + box.h / 2 - (here[1] - E.y + 0.5) * n) : oy) + Math.round(mapPan.y)));
    }
    ctx.save(); ctx.beginPath(); ctx.rect(box.x, box.y, box.w, box.h); ctx.clip();
    ctx.drawImage(pic, ox, oy);
    var X = function (x) { return ox + (x - E.x) * n + t; }, Y = function (y) { return oy + (y - E.y) * n + t; }, blink = (tickN >> 2) % 2, u = n - t, q = Math.max(1, Math.round(u / 4));
    // the rooms the tracked enemy lives in
    var tr = trackedRooms();
    if (tr && opts.marks) tr.forEach(function (id) { world.rooms[id].cells.forEach(function (c) { if (shown(c[0], c[1])) fill(X(c[0]), Y(c[1]), u, u, (tickN >> 3) % 2 ? '#48c878' : '#2c8c60'); }); });
    if (opts.marks) marksNow().forEach(function (m) {
      var x = X(m.x), y = Y(m.y), i = u - 2 * q;
      if (m.t === 'up') { if (u <= 3) { fill(x, y, u, u, C.ink); fill(x, y, 2, 2, m.c); } else { fill(x + q - 1, y + q - 1, i + 2, i + 2, C.ink); fill(x + q, y + q, i, i, m.c); } }
      else if (m.t === 'relic') { fill(x, y, u, u, C.ink); fill(x + q, y, i, u, m.c); fill(x, y + q, u, i, m.c); fill(x + q, y + q, i, i, blink ? C.white : m.c); }
      else { fill(x, y, u, u, C.ink); fill(x, y, u, u - q, m.c); fill(x + q, y + u - q, i, q, m.c); fill(x + q - (q > 1 ? 1 : 0), y + q, q, q, C.ink); fill(x + u - 2 * q + (q > 1 ? 1 : 0), y + q, q, q, C.ink); }     // a skull
    });
    // what's next, once it's tapped open
    var nx = opts.guide ? nextStep() : null, open = nx && nextShown === nx.f;
    var far = open && nx.x != null ? outOfSight(X(nx.x) + u / 2, Y(nx.y) + u / 2, box) : null; nextMark = open && nx.x != null ? far || { x: X(nx.x) + u / 2, y: Y(nx.y) + u / 2 } : null;
    if (open && nx.x != null && !far && (tickN >> 2) % 2) { ctx.strokeStyle = C.yellow; ctx.lineWidth = 1; ctx.strokeRect(X(nx.x) - 2.5, Y(nx.y) - 2.5, u + 4, u + 4); }
    if (here) {                                            // the DS's white burst
      var hx = X(here[0]), hy = Y(here[1]);
      if (blink) { fill(hx - 2, hy, u + 4, u, C.white); fill(hx, hy - 2, u, u + 4, C.white); fill(hx - 1, hy - 1, u + 2, u + 2, C.white); }
      else { fill(hx - 1, hy - 1, u + 2, u + 2, C.ink); fill(hx, hy, u, u, C.white); }
    }
    ctx.restore();
    mapBox = { x: box.x, y: box.y, w: box.w, h: box.h, pan: pan, n: n, map: [ox, oy, mw, mh] };
    mark('map', box.x, box.y, box.w, box.h);
    ctx.drawImage(MA.frame(W, H, opts.frame), 0, 0);
    if (far && (tickN >> 2) % 2) arrow(far);
    var tx = K + 6, by = H - I - 1 - fh, bx = W - K - 5, fy = by + ((fh - 7) >> 1);
    over(G.fit(G.area(ram.area), W - 2 * K - 46), tx, I + 2, C.yellow); over(pc, W - K - 6 - G.width(pc), I + 2, C.white);
    mark('area', tx - 2, I, W - 2 * K - 8, 11);
    if (DUAL && Native.overlay && Native.overlay()) {          // over the game (LINK PANEL from the pause menu): BACK, to the game
      var bw = Math.round(BACK_W * fh / 14); bx -= bw; fill(bx, by, bw, fh, C.ink); tabBox(bx, by, bw, fh, false); G.textC(ctx, 'Back', bx + bw / 2, by + 2 + ((fh - 8) >> 1), C.white);
      buttons.push({ x: bx, y: by, w: bw, h: fh, fn: function () { Native.close(); }, label: 'BACK' });
    }
    var room = bx - 5 - tx;
    if (nx) {
      var ax = over('Next:', tx, fy, C.cyan) + 4;
      over(G.fit(open ? nx.name + (nx.a != null ? ' - ' + G.area(nx.a) : '') : 'tap to show', bx - 5 - ax), ax, fy, open ? C.yellow : C.white);
      buttons.push({ x: tx - 4, y: by - 2, w: room + 4, h: fh + 4, fn: function () { nextShown = nextShown === nx.f ? -1 : nx.f; }, label: 'NEXT' });
      mark('next', tx - 2, by, room + 2, fh);
    } else { u = upsDone(); over(G.fit('HP ' + u.n[1] + '/' + u.t[1] + '  MP ' + u.n[2] + '/' + u.t[2] + '  Hearts ' + u.n[0] + '/' + u.t[0], room), tx, fy, C.white); }
  }

  // ------------------------------------------------------------------ QUEST: relics and bosses in the game's own order, and the max-ups by area
  // A relic lies behind its boss, whose doors stay shut till it's beaten; 0x2A: the iron maidens' switch behind Adramelech, without which the Gallery is closed (tests/playthrough.py)
  var ORDER = [0xA8, 0xB3, 0xA9, 0xB4, 0xAA, 0xB5, 0xAB, 0xB6, 0x2A, 0xB7, 0xAC, 0xB8, 0xAE, 0xB9, 0xAF, 0xBA, 0xB0, 0xBB, 0xBC];
  function step(f) {
    if (f >= 0xB3) { var b = world.bosses.filter(function (v) { return v.f === f; })[0]; return { f: f, name: b.f === 0xBC ? 'Dracula, last form' : b.f === 0xB7 ? 'Twin Dragons' : world.enemies[b.id].name, a: b.a, x: f === 0xBC ? null : b.x, y: b.y, boss: true }; }
    var r = f === 0x2A ? world.maiden : world.relics[f]; return { f: f, name: f === 0x2A ? 'Iron maiden switch' : G.str(G.RELICS[f - 0xA8]), a: r ? r.a : null, x: r ? r.x : null, y: r ? r.y : null };
  }
  function nextStep() { for (var i = 0; i < ORDER.length; i++) if (!flag(ORDER[i])) return step(ORDER[i]); return null; }
  function drawQuest(p) {
    var rows = ORDER.map(step), nx = nextStep(), done = rows.filter(function (r) { return flag(r.f); }).length, u = upsDone();
    headBar(p.x, p.y, p.w, 'Relics and bosses', done + '/' + rows.length);
    var wide = p.w >= 420, half = Math.ceil(rows.length / (wide ? 2 : 1)), rh = 10, upH = 0, areas = [];
    for (var a = 0; a < 15; a++) { var q = upsDone(a), t = q.t[0] + q.t[1] + q.t[2]; if (t) areas.push([a, q.n[0] + q.n[1] + q.n[2], t]); }
    upH = 14 + Math.ceil(areas.length / (wide ? 4 : 2)) * 10;
    var ly = p.y + 13, lh = Math.max(40, p.h - 13 - upH - 3);
    mark('quest', p.x, ly, p.w, lh);
    var cw = wide ? (p.w >> 1) : p.w;
    list('quest', p.x, ly, p.w, lh, half, rh, function (i, y) {
      [i, i + half].forEach(function (k, c) {
        var r = rows[k]; if (!r || (c && !wide)) return;
        var x = p.x + c * cw, d = flag(r.f), isNext = nx && nx.f === r.f, open = d || (isNext && nextShown === r.f);
        fill(x + 1, y, cw - 5, rh - 1, isNext ? C.blue3 : (k & 1 ? '#0a0f38' : '#0d1444'));
        G.text(ctx, d ? '\x01' : r.boss ? '*' : '-', x + 4, y + 1, d ? C.green : r.boss ? C.red : C.cyan4);
        var nm = open ? r.name : isNext ? 'Next: tap to show' : '- - -';
        G.text(ctx, nm, x + 15, y + 1, d ? C.white : isNext ? C.yellow : C.grey);
        if (open && r.a != null) G.textR(ctx, G.fit(G.area(r.a), cw - 30 - G.width(nm)), x + cw - 8, y + 1, C.pale2);
      });
    }, function () { if (nx) nextShown = nextShown === nx.f ? -1 : nx.f; });
    var uy = p.y + p.h - upH;
    panel(p.x, uy, p.w, upH); mark('ups', p.x, uy, p.w, upH);
    G.text(ctx, 'Max-ups', p.x + 5, uy + 3, C.yellow);
    G.textR(ctx, 'HP ' + u.n[1] + '/' + u.t[1] + '  MP ' + u.n[2] + '/' + u.t[2] + '  Heart ' + u.n[0] + '/' + u.t[0], p.x + p.w - 5, uy + 3, C.white);
    var cols = wide ? 4 : 2, aw = Math.floor((p.w - 8) / cols), per = Math.ceil(areas.length / cols);
    areas.forEach(function (v, i) {
      var x = p.x + 5 + Math.floor(i / per) * aw, y = uy + 13 + (i % per) * 10, n = v[1] + '/' + v[2];
      G.text(ctx, G.fit(G.area(v[0]).replace('Underground', 'U.'), aw - 10 - G.width(n)), x, y, v[0] === ram.area ? C.yellow : C.pale2);
      G.textR(ctx, n, x + aw - 6, y, v[1] === v[2] ? C.green : C.white);
    });
  }

  // ------------------------------------------------------------------ DROPS: the area's enemies, one large, the rest in rows (the DS Duals' layout)
  var placeKey = null, killedAt = null, cardId = -1;
  var pickedEnemy = -1, lastSeq = -1, pics = {};
  /** An enemy's picture: from the ROM, standing (0.4; before, whatever the game drew as it appeared, often half way out of the ground or in an attack).
   *  A boss's: as the game has drawn it (Native.pic: w, h, then BGR555 with bit 15 = drawn), or null until it's been on screen. */
  function picOf(id) {
    var own = G.enemy(id); if (own) return own;
    var v = watch && watch.pics ? watch.pics[id] : '0', c = pics[id];
    if (v === '0') return null;
    if (c && c.v === v) return c.cv;
    var b = G.b64(Native.pic(id)); if (b.length < 6) return null;
    var w = b[0], h = b[1], cc = G.canvas(w, h), x = cc.getContext('2d'), im = x.createImageData(w, h);
    for (var i = 0; i < w * h; i++) {
      var q = b[2 + i * 2] | b[3 + i * 2] << 8; if (!(q & 0x8000)) continue;
      var r = q & 31, g = q >> 5 & 31, bl = q >> 10 & 31;
      im.data[i * 4] = r << 3 | r >> 2; im.data[i * 4 + 1] = g << 3 | g >> 2; im.data[i * 4 + 2] = bl << 3 | bl >> 2; im.data[i * 4 + 3] = 255;
    }
    x.putImageData(im, 0, 0); pics[id] = { v: v, cv: cc };
    return cc;
  }
  /** The chance the game works out for a drop at this luck: rate + rate * (luck - 100) / 200, at most 50% for the first, 25% for the second. */
  function chance(d) { var c = d[1] + Math.trunc(d[1] * (ram.lck - 100) / 200); return Math.max(0, Math.min(d[2] ? 2500 : 5000, c)) / 100; }
  function isCard(id) { return id >= 55; }
  function missing(e) { return e.drops.some(function (d) { return !have(d[0]); }); }
  /** The area you're in; -1: none known */
  function hereKey() { return ram && world ? ram.area : -1; }
  function roomKey(r) { return r.a; }
  /** The enemies of the area that leave something, and the one just beaten here whatever it leaves. A boss only once you've met it: beaten, or in this room */
  function dropList(any) {
    var key = hereKey(), rm = roomNow(), last = watch && killedAt === key ? watch.last[0] : -1;
    return world.enemies.filter(function (e) {
      var near = (rm && rm.enemies.indexOf(e.id) >= 0);
      if (e.id !== last) {
        if (!e.drops.length || !(near || e.rooms.some(function (r) { return roomKey(world.rooms[r]) === key; }))) return false;
        if (e.boss && !near && !(watch && watch.kills[e.id] > 0) && !flag(e.boss)) return false;
      }
      return any || opts.filter !== 'missing' || missing(e);
    });
  }
  /** A row's picture: the enemy's head and shoulders, or all of a small one */
  function mini(id, x, y, n) {
    fill(x, y, n, n, C.ink); var im = picOf(id); if (!im) return;
    var k = Math.min(1, n / Math.min(im.width, im.height)), w = Math.min(im.width, Math.round(n / k)), h = Math.min(im.height, Math.round(n / k)), dw = Math.min(n, Math.round(w * k)), dh = Math.min(n, Math.round(h * k));
    ctx.imageSmoothingEnabled = k < 1; ctx.drawImage(im, (im.width - w) >> 1, 0, w, h, x + ((n - dw) >> 1), y + ((n - dh) >> 1), dw, dh); ctx.imageSmoothingEnabled = false;
  }
  function areasOf(e) { var a = []; e.rooms.forEach(function (r) { var v = world.rooms[r].a; if (a.indexOf(v) < 0) a.push(v); }); return a.sort(function (x, y) { return x - y; }); }
  function tracking(e, id) { return !!(watch && watch.t[1] === id && watch.t[0] === e); }
  function drawDrops(p) {
    var key = hereKey(); if (key !== placeKey) { if (placeKey !== null) { pickedEnemy = -1; at.drops = 0; } placeKey = key; }      // a new area: from the top
    var ls = dropList(), T = watch ? watch.t : [0, 0, 0, 0, -1], ids = ls.map(function (q) { return q.id; }), y = p.y + 12;
    var id = [pickedEnemy, T[1] ? T[0] : -1, watch ? watch.last[0] : -1].concat(ids).filter(function (v) { return ids.indexOf(v) >= 0; })[0], only = opts.filter === 'missing';
    cardId = id == null ? -1 : id;
    headBar(p.x, p.y, p.w, G.area(ram.area), 'Luck ' + ram.lck);
    if (T[1] && world.enemies[T[0]] && ids.indexOf(T[0]) < 0) {                  // the drop you're after comes from an enemy that isn't listed: what it is, and STOP
      var got1 = T[4] >= 0 ? T[4] : T[2];
      fill(p.x, y, p.w, 13, C.plum); G.text(ctx, G.fit((T[4] >= 0 ? 'Got one: ' : 'Tracking: ') + G.item(T[1]) + ', ' + world.enemies[T[0]].name + ', ' + got1 + (got1 === 1 ? ' kill' : ' kills'), p.w - 48), p.x + 4, y + 3, T[4] >= 0 ? C.yellow : C.green);
      small('Stop', p.x + p.w - 38, y + 1, 36, false, function () { if (Native.target) Native.target(0, 0); }); y += 14;
    }
    function filterBar(fy) {
      var lab = only ? 'Missing' : 'Filter', fw = G.width(lab) + 12, fx = p.x + p.w - 3 - fw;
      small(lab, fx, fy, fw, only, function () { opts.filter = only ? 'here' : 'missing'; at.drops = 0; save('cm.opts', opts); });
      G.text(ctx, ls.length + (ls.length === 1 ? ' enemy' : ' enemies') + ' in this area', p.x + 3, fy + 2, C.pale2); mark('filter', fx, fy, fw, 11);
    }
    if (id == null) {
      filterBar(y + 3); G.textC(ctx, only && dropList(true).length ? 'Nothing is missing here' : 'No enemies in this area', p.x + p.w / 2, y + 34, C.grey); return;
    }
    var e = world.enemies[id], ch = 106, bw = 66, k = watch ? watch.kills[id] || 0 : 0, lastOne = watch && watch.last[0] === id && killedAt === key;
    panel(p.x, y, p.w, ch); mark('dropCard', p.x, y, p.w, ch);
    fill(p.x + 4, y + 4, bw, ch - 8, C.ink);
    var im = picOf(id);
    if (im) {
      var s = Math.min(2, Math.max(1, Math.floor(Math.min((bw - 4) / im.width, (ch - 12) / im.height)))), sw = Math.min(im.width, Math.floor(bw / s)), sh = Math.min(im.height, Math.floor((ch - 8) / s));
      ctx.drawImage(im, (im.width - sw) >> 1, im.height - sh, sw, sh, p.x + 4 + ((bw - sw * s) >> 1), y + ch - 6 - sh * s - Math.max(0, (ch - 12 - sh * s) >> 1), sw * s, sh * s);
    } else G.wrap(k ? 'No picture' : 'Not met yet', bw - 8).forEach(function (l, i) { G.textC(ctx, l, p.x + 4 + bw / 2, y + 38 + i * 9, C.grey); });
    var x = p.x + bw + 9, w = p.w - bw - 13;
    var tg = lastOne && w > G.width(e.name) + 46 ? 'Last kill' : ''; G.text(ctx, G.fit(e.name, w - 2), x, y + 5, e.boss ? C.yellow : C.white); if (tg) G.textR(ctx, tg, x + w - 1, y + 5, C.yellow);
    G.text(ctx, 'HP ' + e.hp, x, y + 15, C.pink); G.text(ctx, 'EXP ' + e.xp, x + (w >> 1), y + 15, C.cyan);
    G.text(ctx, 'Killed ' + k, x, y + 24, C.white);
    e.drops.forEach(function (d, i) {
      var yy = y + 34 + i * 24, on = tracking(id, d[0]), h = held(d[0]);
      fill(x, yy, w, 23, on ? C.plum : C.blue3); fill(x, yy, w, 1, on ? C.gold : C.cyan4);
      G.text(ctx, G.fit(G.item(d[0]), w - 48), x + 3, yy + 3, isCard(d[0]) ? C.yellow : C.white);
      G.text(ctx, chance(d).toFixed(2) + '%', x + 3, yy + 13, C.green);
      G.text(ctx, isCard(d[0]) ? (h ? 'Owned' : 'Missing') : 'Held ' + h, x + 45, yy + 13, h ? C.pale2 : C.pink);
      small(on ? 'Stop' : 'Track', x + w - 38, yy + 6, 36, on, function () { if (!Native.target) return; if (on) Native.target(0, 0); else { Native.target(id, d[0]); pickedEnemy = id; } });
      if (!i) mark('track', x, yy, w, 23);
    });
    var on = T[1] && T[0] === id, line = !e.drops.length ? 'Drops nothing' : on ? (T[4] >= 0 ? 'Got one after ' + T[4] + (T[4] === 1 ? ' kill' : ' kills') : 'Tracking: ' + T[2] + (T[2] === 1 ? ' kill' : ' kills')) : '';
    var ar = areasOf(e), wh = line || (ar.length ? 'In ' + ar.map(G.area).join(', ') : '');
    if (on) small('Reset', x + w - 38, y + ch - 14, 36, false, function () { Native.target(T[0], T[1]); });
    G.wrap(wh, w - (on ? 42 : 0), 2).forEach(function (l, i) { G.text(ctx, l, x, y + 84 + i * 9, line && T[4] >= 0 ? C.yellow : line ? C.green : C.pale2); });
    // every other enemy here: its picture, its name and what it leaves
    var fy = y + ch + 3, ly = fy + 14, rest = ls.filter(function (q) { return q.id !== id; }), mx = p.x + Math.floor(p.w * 0.45), end = p.x + p.w - 6;
    filterBar(fy); mark('dropList', p.x, ly, p.w, p.y + p.h - ly);
    list('drops', p.x, ly, p.w, p.y + p.h - ly, rest.length, 23, function (i, yy) {
      var q = rest[i]; fill(p.x, yy, p.w - 3, 22, i & 1 ? '#0a0f38' : '#0d1444'); mini(q.id, p.x, yy, 22);
      function drop(it, pc, ty) { G.textR(ctx, pc, end, ty, C.pale2); G.text(ctx, G.fit(G.item(it).replace(/ card$/, ''), end - mx - G.width(pc) - 5), mx, ty, tracking(q.id, it) ? C.green : have(it) ? C.grey : isCard(it) ? C.yellow : C.cyan); }
      var nm = G.wrap(q.name, mx - p.x - 30, 2); nm.forEach(function (l, j) { G.text(ctx, l, p.x + 27, yy + (nm.length > 1 ? j ? 12 : 2 : 7), q.boss ? C.yellow : C.white); });
      q.drops.forEach(function (d, j) { drop(d[0], chance(d).toFixed(2) + '%', yy + (q.drops.length > 1 ? j ? 12 : 2 : 7)); });
    }, function (i) { pickedEnemy = rest[i].id; });
  }

  // ------------------------------------------------------------------ CARDS: the DSS pairs and what each does
  var pickA = -1, pickB = -1;
  function drawCards(p) {
    var n = 0, i; for (i = 0; i < 20; i++) if (ram.cards[i]) n++;
    headBar(p.x, p.y, p.w, 'DSS cards', n + '/20');
    var A = pickA >= 0 ? pickA : Math.min(9, ram.wear[1]), B = pickB >= 0 ? pickB : Math.min(9, ram.wear[0]), cw = (p.w - 4) >> 1, y0 = p.y + 14, rh = Math.min(16, Math.max(11, Math.floor((p.h - 14 - 70) / 11)));
    [['Action', 10, A, function (k) { pickA = k; }, G.action, 1], ['Attribute', 0, B, function (k) { pickB = k; }, G.attribute, 0]].forEach(function (c, j) {
      var x = p.x + j * (cw + 4);
      G.text(ctx, c[0], x + 3, y0, C.cyan);
      for (var k = 0; k < 10; k++) (function (k) {
        var y = y0 + 10 + k * rh, own = ram.cards[c[1] + k], sel = c[2] === k, worn = ram.wear[c[5]] === k && own;
        fill(x, y, cw, rh - 1, sel ? C.gold : own ? C.cyan4 : C.blue3); fill(x + 1, y + 1, cw - 2, rh - 3, sel ? C.plum : C.navy);
        G.text(ctx, c[4](k), x + 5, y + ((rh - 8) >> 1), own ? (sel ? C.yellow : C.white) : C.grey);
        G.textR(ctx, worn ? 'Set' : own ? '\x01' : 'Missing', x + cw - 4, y + ((rh - 8) >> 1), worn ? C.yellow : own ? C.green : C.pink);
        buttons.push({ x: x, y: y, w: cw, h: rh, fn: function () { c[3](k); }, label: c[0] + k });
      })(k);
    });
    mark('cards', p.x, y0, p.w, 10 + rh * 10);
    var y = y0 + 12 + rh * 10, h = p.y + p.h - y;
    panel(p.x, y, p.w, h); mark('combo', p.x, y, p.w, h);
    G.text(ctx, G.action(A) + ' + ' + G.attribute(B), p.x + 6, y + 5, C.yellow);
    var lack = []; if (!ram.cards[10 + A]) lack.push(65 + A); if (!ram.cards[B]) lack.push(55 + B);
    var ls = G.wrap(G.combo(A, B), p.w - 12, 3), max = Math.floor((h - 16) / 9);
    ls.forEach(function (l, i) { if (i < max) G.text(ctx, l, p.x + 6, y + 15 + i * 9, C.white); });
    lack.forEach(function (it, i) {
      var from = [], who = []; world.enemies.forEach(function (e) { e.drops.forEach(function (d) { if (d[0] === it && who.indexOf(e.name) < 0) { who.push(e.name); from.push(e.name + ' ' + chance(d).toFixed(2) + '%'); } }); });
      if (ls.length + i < max) G.text(ctx, G.fit(G.item(it).replace(' card', '') + ': ' + from.join(', '), p.w - 12), p.x + 6, y + 15 + (ls.length + i) * 9, C.pink);
    });
  }

  // ------------------------------------------------------------------ STATUS
  var MODES = ['Vampire Killer', 'Magician', 'Fighter', 'Shooter', 'Thief'], MODE_AT = [0, 3, 1, 2, 4];     // the game's byte: 0 normal, 1 shooter, 2 magician, 3 fighter, 4 thief
  function progress() {
    var n = 0, u = upsDone(), r = 0, b = 0, i;
    for (i = 0; i < 20; i++) if (ram.cards[i]) n++;
    for (i = 0xA8; i <= 0xB0; i++) if (flag(i)) r++;
    for (i = 0xB3; i <= 0xBC; i++) if (flag(i)) b++;
    return { cards: n, ups: u.n[0] + u.n[1] + u.n[2], relics: r, bosses: b, map: Math.min(100, Math.floor(ram.maps * 1000 / 980) / 10), level: ram.level };
  }
  function bar(x, y, w, v, m, c) { fill(x, y, w, 5, C.ink); fill(x + 1, y + 1, Math.max(0, Math.round((w - 2) * Math.min(1, m ? v / m : 0))), 3, c); }
  function drawStatus(p) {
    var pr = progress(), low = ram.hp * 4 <= ram.maxHp;
    headBar(p.x, p.y, p.w, MODES[MODE_AT[ram.gameMode] || 0] + '  Level ' + ram.level, clock(ram.frames));
    var y = p.y + 13, w = p.w, x = p.x;
    panel(x, y, w, 46); mark('vitals', x, y, w, 46);
    [['HP', ram.hp, ram.maxHp, low && (tickN & 4) ? C.white : C.red], ['MP', ram.mp, ram.maxMp, C.cyan], ['Hearts', ram.hearts, ram.maxHearts, C.pink]].forEach(function (r, i) {
      var yy = y + 6 + i * 13; G.text(ctx, r[0], x + 6, yy, C.pale2); G.textR(ctx, r[1] + '/' + r[2], x + 92, yy, C.white); bar(x + 98, yy + 1, w - 106, r[1], r[2], r[3]);
    });
    y += 48; var hw = (w - 2) >> 1;
    panel(x, y, hw, 62); panel(x + hw + 2, y, w - hw - 2, 62); mark('stats', x, y, w, 62);
    [['STR', ram.str], ['DEF', ram.def], ['INT', ram.int], ['LCK', ram.lck], ['EXP', ram.exp]].forEach(function (r, i) { G.text(ctx, r[0], x + 6, y + 6 + i * 11, C.pale2); G.textR(ctx, r[1], x + hw - 6, y + 6 + i * 11, C.white); });
    var gx = x + hw + 8, gw = w - hw - 14;
    [['Body', ram.wear[2]], ['Arm', ram.wear[3]], ['Arm', ram.wear[4]]].forEach(function (r, i) { G.text(ctx, r[0], gx, y + 6 + i * 11, C.pale2); G.textR(ctx, r[1] ? G.fit(G.item(r[1]), gw - 26) : '-', gx + gw, y + 6 + i * 11, C.white); });
    var ca = ram.cards[10 + Math.min(9, ram.wear[1])], cb = ram.cards[Math.min(9, ram.wear[0])];
    G.text(ctx, 'DSS', gx, y + 39, C.pale2); G.textR(ctx, ca ? G.action(ram.wear[1]) : '-', gx + gw, y + 39, C.yellow); G.textR(ctx, cb ? G.attribute(ram.wear[0]) : '-', gx + gw, y + 50, C.yellow);
    y += 64; var h = p.y + p.h - y, rows = [['Map', pr.map.toFixed(1) + '%', pr.map / 100], ['Max-ups', pr.ups + '/115', pr.ups / 115], ['Cards', pr.cards + '/20', pr.cards / 20], ['Relics', pr.relics + '/9', pr.relics / 9], ['Bosses', pr.bosses + '/10', pr.bosses / 10]];
    panel(x, y, w, h); mark('found', x, y, w, h);
    var rh = Math.min(20, Math.floor((h - 8) / rows.length));
    rows.forEach(function (r, i) { var yy = y + 6 + i * rh; G.text(ctx, r[0], x + 6, yy, C.pale2); G.textR(ctx, r[1], x + 92, yy, r[2] >= 1 ? C.green : C.white); bar(x + 98, yy + 1, w - 106, r[2], 1, r[2] >= 1 ? C.green : C.gold); });
  }

  // ------------------------------------------------------------------ the end card
  // Comes up once the last Dracula is beaten and the ending begins. The date and time sit beside the signature with its buttons under them.
  // Tap to sign (Dual Playbook 05; after Portrait of Ruin Dual 0.57-0.59 and Fire Emblem Dual 0.74): the field on the card is a button; the big
  // field covers the whole screen this page is on (Native.panelFull). On a single screen SAVE leaves a small box (Native.panelCompact).
  var report = null, reportClosed = false, hall = load('cm.hall', []), sigBox = null, endPad = false, endSmall = false, endAt = -999, down = null, stroke = null, SWAP = 250;
  function ms() { return performance.now(); }
  function settled() { return ms() - endAt >= SWAP; }              // after a swap nothing counts for a moment: a double tap's second lands on what came up
  function setFull(on) { stroke = down = null; if (endPad === on) return; endPad = on; endAt = ms(); if (window.Native && Native.panelFull) Native.panelFull(on); }
  function setSmall(on) { down = null; if (endSmall === on) return; endSmall = on; endAt = ms(); if (window.Native && Native.panelCompact) Native.panelCompact(on); }
  window.onPadShut = function () { stroke = down = null; if (endPad) { endPad = false; endAt = ms(); } draw(); };
  window.onPanelShut = function () { down = null; if (endSmall) { endSmall = false; endAt = ms(); reportClosed = true; } draw(); };
  function dp(n) { return n * W / Math.max(1, cv.getBoundingClientRect().width); }
  function line(c, x0, y0, x1, y1, pen) {
    x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1);
    var dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1, err = dx + dy, o = pen >> 1;
    for (var n = 0; n < 4000; n++) {
      c.fillRect(x0 - o, y0 - o, pen, pen);
      if (x0 === x1 && y0 === y1) break;
      var e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += sx; }
      if (e2 <= dx) { err += dx; y0 += sy; }
    }
  }
  /** Strokes (points as shares of the big field's shorter side) drawn with one page pixel as unit u from (x, y) */
  function drawStrokes(c, ink, x, y, u, pen) {
    ink.forEach(function (s) { for (var i = 0; i < s.length; i += 2) line(c, x + s[Math.max(0, i - 2)] * u, y + s[Math.max(1, i - 1)] * u, x + s[i] * u, y + s[i + 1] * u, pen); });
  }
  /** The ink whole in a box, in its own proportions, in the middle; never so big that a dot isn't one */
  function fitInk(c, ink, x, y, w, h, pen) {
    var a = 1e9, b = 1e9, p = -1e9, q = -1e9;
    ink.forEach(function (s) { for (var i = 0; i < s.length; i += 2) { a = Math.min(a, s[i]); p = Math.max(p, s[i]); b = Math.min(b, s[i + 1]); q = Math.max(q, s[i + 1]); } });
    if (p < a) return;
    var u = Math.min(1.6 * w, (w - 8) / Math.max(0.001, p - a), (h - 8) / Math.max(0.001, q - b));
    c.fillStyle = C.white;
    drawStrokes(c, ink, x + w / 2 - (a + p) / 2 * u, y + h / 2 - (b + q) / 2 * u, u, pen);
  }
  function endSave() {
    var r = report; if (!r || !r.ink.length) return;
    var oc = G.canvas(320, 160); fitInk(oc.getContext('2d'), r.ink, 0, 0, 320, 160, 2);
    hall = load('cm.hall', []); if (!Array.isArray(hall)) hall = [];
    hall = hall.filter(function (c) { return !(c && c.t === r.t); });              // signed again: the same card
    hall.push({ dev: !!r.dev, sig: oc.toDataURL('image/png'), date: r.date, clock: r.clock, time: r.time, t: r.t, mode: r.mode, level: r.p.level, map: r.p.map, ups: r.p.ups, cards: r.p.cards });
    hall = hall.slice(-20); save('cm.hall', hall); r.saved = true; endAt = ms();
    if (DUAL && Native.panelOn && Native.panelOn()) { endPad = false; setSmall(true); } else setFull(false);
  }
  function endClose() { reportClosed = true; setFull(false); setSmall(false); endAt = ms(); }
  function missionReport() {
    if (!report) {
      var now = new Date(), p = progress();
      report = { date: now.getFullYear() + '-' + pad(now.getMonth() + 1, 2) + '-' + pad(now.getDate(), 2), clock: pad(now.getHours(), 2) + ':' + pad(now.getMinutes(), 2),
                 t: now.getTime(), time: clock(ram.frames), mode: MODES[MODE_AT[ram.gameMode] || 0], p: p, saved: false, ink: [] };
    }
    if (window.Native && Native.devUsed && Native.devUsed()) report.dev = true;
    fill(0, 0, W, H, C.navy);
    if (endPad) { drawPad(); return; }
    if (endSmall) { drawSmall(); return; }
    var r = report, cx = W / 2, y = 6;
    G.textC(ctx, 'The moon sets', cx, y, C.yellow, 2); y += 20;
    var rows = [['Time', r.time], ['Mode', r.mode], ['Level', String(r.p.level)], ['Map', r.p.map.toFixed(1) + '%'], ['Max-ups', r.p.ups + '/115'], ['Cards', r.p.cards + '/20']];
    var colW = Math.floor((W - 22) / 2), per = 3;
    rows.forEach(function (row, i) { var x0 = 8 + Math.floor(i / per) * (colW + 6), yy = y + (i % per) * 11; G.text(ctx, row[0], x0, yy, C.pale2); G.textR(ctx, row[1], x0 + colW, yy, C.white); });
    y += per * 11 + 4;
    if (r.dev) { G.textC(ctx, 'Playtest codes used', cx, y, C.red); y += 11; }
    var cw = Math.max(56, G.width(r.date) + 6, G.width('Sign again') + 10), bx = 8, bw = W - 16 - cw - 4, by = y, bh = Math.min(Math.round(bw * 0.9), Math.max(64, layout.tabY - 4 - y)), colX = W - 8 - cw;
    panel(bx, by, bw, bh); sigBox = { x: bx, y: by, w: bw, h: bh };
    if (r.ink.length) fitInk(ctx, r.ink, bx, by, bw, bh, 1); else G.textC(ctx, 'Tap to sign', bx + bw / 2, by + (bh >> 1) - 4, C.yellow);
    buttons.push({ x: bx, y: by, w: bw, h: bh, fn: function () { setFull(true); }, label: 'Signature' });
    G.textC(ctx, r.date, colX + cw / 2, by + 2, C.white); G.textC(ctx, r.clock, colX + cw / 2, by + 12, C.white);
    var ty = by + 24;
    bigButton(r.saved ? 'Sign again' : r.ink.length ? 'Save' : 'Sign', colX, ty, cw, 16, !r.saved, r.saved || !r.ink.length ? function () { setFull(true); } : endSave); ty += 19;
    bigButton('Close', colX, ty, cw, 16, false, endClose); ty += 19;
    if (r.saved) G.textC(ctx, 'Signed', colX + cw / 2, ty + 2, C.green);
  }
  /** The big field: a gold frame, a line to write along with an X at its start, and its buttons under it */
  function drawPad() {
    var r = report, m = 4, bh = Math.max(16, Math.min(Math.round(dp(48)), Math.round(H / 6))), fh = H - bh - 3 * m, fw = W - 2 * m, inked = r.ink.length > 0, k = Math.max(1, Math.min(3, Math.floor(Math.min(W / 200, H / 160))));
    sigBox = { x: m, y: m, w: fw, h: fh, u: Math.min(fw, fh) };
    fill(m, m, fw, fh, C.yellow); fill(m + 2, m + 2, fw - 4, fh - 4, '#04082c');
    var ly = m + Math.round(fh * 0.7); fill(m + 14 + 8 * k, ly, fw - 28 - 8 * k, 1, C.cyan4); G.text(ctx, 'x', m + 10, ly - 7 * k, C.cyan4, k);
    if (inked) { ctx.save(); ctx.beginPath(); ctx.rect(m + 2, m + 2, fw - 4, fh - 4); ctx.clip(); ctx.fillStyle = C.white; drawStrokes(ctx, r.ink, m, m, sigBox.u, Math.max(1, Math.round(dp(4)))); ctx.restore(); }
    else { G.textC(ctx, 'Sign your card', W / 2, m + Math.round(fh * 0.3), C.yellow, k); G.textC(ctx, 'Write anywhere in the box', W / 2, m + Math.round(fh * 0.3) + 11 * k, C.pale2); }
    var bw = Math.floor((fw - 2 * m) / 3), y = H - bh - m;
    [['Clear', function () { r.ink = []; r.saved = false; }, !inked], ['Back', function () { setFull(false); }, false], ['Save', endSave, !inked]].forEach(function (b, i) {
      ctx.save(); if (b[2]) ctx.globalAlpha = 0.4;
      bigButton(b[0], m + i * (bw + m), y, bw, bh, i === 2, b[2] ? function () {} : b[1]); ctx.restore();
    });
  }
  /** After SAVE on a single screen: the game has the screen back, the signed card is a small box; a tap brings the card */
  function drawSmall() {
    var r = report, k = Math.max(1, Math.floor(Math.min(W / 90, H / 80))), top = 4 + 10 * k;
    panel(0, 0, W, H); G.textC(ctx, 'Signed', W / 2, 4, C.green, k);
    fitInk(ctx, r.ink, 4, top, W - 8, H - top - 11 * k - 2, k); G.textC(ctx, r.date, W / 2, H - 9 * k - 2, C.pale2, k);
    buttons.push({ x: 0, y: 0, w: W, h: H, fn: function () { setSmall(false); }, label: 'Card' });
  }
  // page pixels under a touch; the canvas is smaller than the window in the SINGLE SCREEN panel
  function pageXY(e) { var b = cv.getBoundingClientRect(), p = CotmScreen.from((e.clientX - b.left) / Math.max(1, b.width), (e.clientY - b.top) / Math.max(1, b.height)); return [p[0] * W, p[1] * H]; }
  var sizeAt = '';
  function sizeSame() { var s = innerWidth + 'x' + innerHeight, same = s === sizeAt; sizeAt = s; if (!same) stroke = down = null; return same; }   // a stroke ends when the page's size changes
  function cardUp() { return !!report && !reportClosed && endSeen; }
  // the card and the field take every touch while up: buttons act as the finger lifts, one pointer draws, the first one down
  cv.addEventListener('pointerdown', function (e) {
    if (!cardUp()) return;
    e.stopImmediatePropagation(); sizeSame();
    if (!settled() || down || stroke) return;
    var p = pageXY(e), b = buttonAt(p[0], p[1]);
    try { cv.setPointerCapture(e.pointerId); } catch (err) {}
    if (b) { down = { id: e.pointerId, label: b.label }; return; }
    if (endPad && inBox(sigBox, p[0], p[1])) { stroke = { id: e.pointerId, s: [(p[0] - sigBox.x) / sigBox.u, (p[1] - sigBox.y) / sigBox.u] }; report.ink.push(stroke.s); report.saved = false; draw(); }
  }, true);
  cv.addEventListener('pointermove', function (e) {
    if (!stroke || e.pointerId !== stroke.id || !sizeSame() || !endPad || !sigBox) return;
    var p = pageXY(e); stroke.s.push((p[0] - sigBox.x) / sigBox.u, (p[1] - sigBox.y) / sigBox.u); draw();
  });
  cv.addEventListener('pointerup', function (e) {
    if (stroke && e.pointerId === stroke.id) { stroke = null; return; }
    if (!down || e.pointerId !== down.id) return;
    var h = down, p = pageXY(e), b = buttonAt(p[0], p[1]); down = null;
    if (cardUp() && b && b.label === h.label) press(b, p[0]);
  });
  cv.addEventListener('pointercancel', function (e) { if (stroke && e.pointerId === stroke.id) stroke = null; if (down && e.pointerId === down.id) down = null; });

  // ------------------------------------------------------------------ buttons
  function bigButton(label, x, y, w, h, hot, fn) {
    ctx.fillStyle = hot ? C.plum : C.blue3; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = hot ? C.pink : C.cyan; ctx.fillRect(x, y, w, 1); ctx.fillRect(x, y + h - 1, w, 1);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 7) / 2), C.white);
    buttons.push({ x: x, y: y, w: w, h: h, fn: fn, label: label });
  }
  function button(label, x, y, w, fn) { bigButton(label, x, y, w, 14, false, fn); }
  var kitPic;
  var kitAt = -999;
  /** The title capture, tried again every 5 s until there is one: it's made when a ROM is first picked, maybe after this page is up. */
  function titlePic() {
    if (kitPic === undefined || (kitPic === null && tickN - kitAt >= 75)) {
      kitPic = null; kitAt = tickN;
      var K = window.CotmKit;
      if (K && DUAL && Native.kit) { try { var s = Native.kit(); if (s) { K.load(G.b64(s)); kitPic = K.pic(); } } catch (e) { kitPic = null; } }
    }
    return kitPic;
  }

  // ------------------------------------------------------------------ tabs
  var TAB_NAMES = { drops: 'Drops', quest: 'Quest', cards: 'Cards', status: 'Status' }, BACK_W = 30;
  var TAB_PICS = {                                                           // drawn for this app
    drops: ['..#####..', '...###...', '..#####..', '.#..#..#.', '#...##..#', '#..##...#', '#...##..#', '.#..#..#.', '..#####..'],
    quest: ['##.......', '#######..', '########.', '########.', '#######..', '##.......', '##.......', '##.......', '##.......'],
    cards: ['..######.', '..#....#.', '#####..#.', '#...#..#.', '#.#.#..#.', '###.#..#.', '#.#.####.', '#...#....', '#####....'],
    status: ['.##...##.', '####.####', '#########', '#########', '#########', '.#######.', '..#####..', '...###...', '....#....'] };
  // ------------------------------------------------------------------ the LINK panel (0.2)
  // As the DS Castlevania Duals have it: the map is the screen, and a pull tab on its right edge (or the LINK PANEL button) slides everything else in
  // over it, 260 ms, slowing down. It starts shut. On a wide screen the map's left part stays in sight.
  var drawer = false, panelT = 0, slideFrom = 0, slideAt = -1, SLIDE = 260;
  function panelW() { return Math.min(W - pullW(), Math.max(240, Math.min(360, Math.round(W * 0.86)))); }
  function pullW() { return Math.round(15 * Math.sqrt(layout.tabH / 14)); }
  function setDrawer(on, now) {
    drawer = on;
    if (now) { panelT = on ? 1 : 0; slideAt = -1; return; }
    listDrag = mapDrag = null; slideFrom = panelT; slideAt = ms();
    requestAnimationFrame(function go() { if (slideAt < 0) return; draw(); if (slideAt >= 0) requestAnimationFrame(go); });
  }
  function slideNow() {
    if (slideAt < 0) return;
    var k = Math.min(1, (ms() - slideAt) / SLIDE);
    panelT = slideFrom + ((drawer ? 1 : 0) - slideFrom) * (1 - (1 - k) * (1 - k));
    if (k >= 1) { panelT = drawer ? 1 : 0; slideAt = -1; }
  }
  /** The LINK MAP button where the Link has a screen of its own (MainActivity.act) */
  function drawerFree() { return romOk && ram && !quiet && !cardUp() && !tourShown; }
  window.onDrawer = function () { if (drawerFree()) { setDrawer(!drawer); draw(); } };
  // The LINK PANEL button (0.14). Its own screen: as above. SINGLE SCREEN, the Link away (out: the app has just brought it): it comes with the panel already open,
  // and the next press puts both away (keyed); with the map up, only the panel comes and goes. The pull tab in between: the map stays, as if LINK MAP had brought it.
  var keyed = false;
  function keyDrawer(on) { if (tourSaved) tourSaved.open = on; else setDrawer(on, true); draw(); }                  // the tour gives the panel back as this leaves it
  window.onPanelKey = function (out) {
    if (out) { keyed = true; keyDrawer(true); }
    else if (keyed && Native.panelOn && Native.panelOn() && (drawer || !drawerFree())) Native.panel(false);         // open till the Link is out of sight: onLinkOut shuts it
    else window.onDrawer();
  };
  /** SINGLE SCREEN: the Link is brought out. LINK MAP: on its map. The arrow or the pause menu: as it was left, but for a panel LINK PANEL had opened */
  window.onLinkOut = function (map) { if (map || keyed) { keyed = false; keyDrawer(false); } };
  function drawPanel() {
    slideNow();
    var pw = panelW(), x = Math.round(W - pw * panelT), tw = pullW(), th = Math.round(54 * layout.tabH / 14), ty = (H - th) >> 1;
    if (panelT > 0) {
      // what the panel covers takes no taps
      buttons = buttons.filter(function (b) { return b.x + b.w / 2 < x - tw; });
      if (mapBox) { mapBox.w = Math.max(0, Math.min(mapBox.w, x - mapBox.x)); }
      fill(0, 0, x, H, 'rgba(0,0,0,' + (0.35 * panelT).toFixed(3) + ')');
      fill(x, 0, W - x, H, '#0a0d22'); fill(x, 0, 1, H, '#e2b95a'); fill(x + 1, 0, 1, H, '#2a140a'); fill(x + 2, 0, 1, H, '#9a7428');
      var h = layout.tabH, fy = h + 5, fx = x + 5, fw = pw - 7, fh = H - fy - 2;
      drawTabs(x + 5, 3, pw - 7);
      ctx.fillStyle = C.cyan4; ctx.fillRect(fx, fy, fw, 1); ctx.fillRect(fx, fy + fh - 1, fw, 1); ctx.fillRect(fx, fy, 1, fh); ctx.fillRect(fx + fw - 1, fy, 1, fh);
      [[fx, fy], [fx + fw - 1, fy], [fx, fy + fh - 1], [fx + fw - 1, fy + fh - 1]].forEach(function (c) { for (var i = -2; i <= 2; i++) fill(c[0] - (2 - Math.abs(i)), c[1] + i, 5 - 2 * Math.abs(i), 1, C.gold); });
      ({ drops: drawDrops, quest: drawQuest, cards: drawCards, status: drawStatus })[tab]({ x: fx + 3, y: fy + 3, w: fw - 6, h: fh - 6 });
    }
    ctx.drawImage(MA.tab(tw, th, drawer), x - tw, ty);
    var pad = Math.max(8, Math.round(dp(20)));
    var hx = Math.max(0, x - tw - pad); buttons.push({ x: hx, y: ty - pad, w: x + (panelT > 0 ? 4 : 0) - hx, h: th + 2 * pad, fn: function () { keyed = false; setDrawer(!drawer); }, label: 'PULL' });
    mark('pull', x - tw, ty, tw, th);
  }
  function drawTabs(x0, y, wAll) {
    var w = Math.floor(wAll / tabs.length), h = layout.tabH, ty = y + 2 + ((h - 8) >> 1);
    var pic = tabs.every(function (t) { return w >= G.width(TAB_NAMES[t]) + 15; });            // a narrow panel: the words alone, on every tab
    tabs.forEach(function (t, i) {
      var sel = t === tab, x = x0 + i * w;
      tabBox(x, y, w, h, sel);
      if (sel) { fill(x + 1, y + 1, w - 2, 1, C.gold); fill(x + 1, y + 1, 1, h - 1, C.gold); fill(x + w - 2, y + 1, 1, h - 1, C.gold); }
      var nw = G.width(TAB_NAMES[t]);
      if (pic) TAB_PICS[t].forEach(function (r, j) { for (var k = 0; k < 9; k++) if (r.charAt(k) === '#') fill(x + ((w - nw - 11) >> 1) + k, y + 1 + ((h - 9) >> 1) + j, 1, 1, sel ? C.yellow : C.cyan); });
      G.text(ctx, TAB_NAMES[t], x + ((w - nw + (pic ? 11 : 0)) >> 1), ty, sel ? C.yellow : C.pale2);
      buttons.push({ x: x, y: y - 3, w: w, h: h + 4, fn: function () { tab = t; save('cm.tab', t); }, label: TAB_NAMES[t] });
      mark('tab_' + t, x, y, w, h);
    });
    mark('tabs', x0, y, w * tabs.length, h);
  }

  function press(b, x) { b.fn(x - b.x < b.w / 3 ? -1 : 1); draw(); }
  function buttonAt(x, y) { for (var i = buttons.length - 1; i >= 0; i--) { var b = buttons[i]; if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) return b; } return null; }
  function tapAt(x, y) {
    var b = buttonAt(x, y); if (b) { press(b, x); return; }
    var l = listAt(x, y); if (l && l.tap) { l.tap(y); draw(); }
  }
  function inBox(b, x, y) { return b && x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h; }
  function listAt(x, y) { for (var i = 0; i < lists.length; i++) if (inBox(lists[i], x, y)) return lists[i]; return null; }
  cv.addEventListener('pointermove', function (e) {
    var q = pageXY(e), x = q[0], y = q[1];
    if (listDrag && e.pointerId === listDrag.id) {
      var d = y - listDrag.y;
      if (!listDrag.moved && Math.abs(d) > 5) listDrag.moved = true;
      if (listDrag.moved) { at[listDrag.key] = listDrag.top - d; draw(); }
      return;
    }
    if (!mapDrag || e.pointerId !== mapDrag.id) return;
    var dx = x - mapDrag.x, dy = y - mapDrag.y;
    if (!mapDrag.moved && Math.abs(dx) + Math.abs(dy) > 5) mapDrag.moved = true;
    if (mapDrag.moved && mapBox && mapBox.pan) { mapPan.x = mapDrag.px + dx; mapPan.y = mapDrag.py + dy; draw(); }
  });
  cv.addEventListener('pointerup', function (e) {
    if (listDrag && e.pointerId === listDrag.id) {
      var ld = listDrag; listDrag = null;
      if (!ld.moved && ld.tap) { ld.tap(ld.y); draw(); }
      return;
    }
    if (mapDrag && e.pointerId === mapDrag.id) {
      var md = mapDrag; mapDrag = null;
      if (!md.moved) { opts.zoom = opts.zoom === 2 ? 1 : 2; mapPan.x = mapPan.y = 0; save('cm.opts', opts); draw(); }
    }
  });
  cv.addEventListener('pointercancel', function () { listDrag = mapDrag = null; });
  cv.addEventListener('pointerdown', function (e) {
    var q = pageXY(e), x = q[0], y = q[1];
    if (tourShown) { var tb = buttonAt(x, y); if (tb) press(tb, x); return; }      // the tour's card takes every tap: no drags under it
    var b = buttonAt(x, y); if (b) { press(b, x); return; }
    if (report && !reportClosed) return;
    var l = listAt(x, y), cap = function () { try { cv.setPointerCapture(e.pointerId); } catch (err) {} };
    if (l) { listDrag = { id: e.pointerId, key: l.key, y: y, top: at[l.key] || 0, moved: false, tap: l.tap }; cap(); return; }
    if (inBox(mapBox, x, y)) { mapDrag = { id: e.pointerId, x: x, y: y, px: mapPan.x, py: mapPan.y, moved: false }; cap(); }
  });
  // ------------------------------------------------------------------ the Link screen's app tour (0.12, DUAL PLAYBOOK 14, after Shantae Dual 0.62)
  // Starts by itself once a game has played calmly for 3 s (in a room, not paused, no scene, no report), the first time; LINK TOUR, under SETTINGS >
  // LINK PANEL in the pause menu, shows it again (onMenu). Each step shows its tab, frames the part it's about in gold (recorded by mark() as the page draws it), dims the rest and says what
  // the part does. The game keeps running: a scene, the pause menu or the ending hides the tour, which comes back at the same step. At the end the
  // player's tab comes back. Dual only (DUAL): mark() stores nothing without it. Seen mark: 'cm.tour' (the launcher's is 'cm.menuTour').
  var TOUR_KEY = 'cm.tour', tourBox = {}, tourStep = -1, tourAsked = false, tourCalm = 0, tourShown = false, tourCard = null, tourSaved = null, TOUR_CALM = 45;
  function mark(k, x, y, w, h) { if (DUAL) tourBox[k] = { x: x, y: y, w: w, h: h }; }
  function tourSeen() { try { return !!store.getItem(TOUR_KEY); } catch (e) { return false; } }
  function tourMark() { try { store.setItem(TOUR_KEY, '1'); } catch (e) {} }
  function tourCalmNow() { return !!ram && !quiet && !report && !(Native.paused && Native.paused()); }
  function tourLive() { return DUAL && tourStep >= 0 && !!ram && !quiet && !(report && !reportClosed) && !(Native.paused && Native.paused()); }
  function tourTick() {
    if (!DUAL) return;
    tourCalm = tourCalmNow() ? tourCalm + 1 : 0;
    if (tourStep < 0 && !tourAsked && tourCalm >= TOUR_CALM && !tourSeen()) { tourAsked = true; tourBegin(); }
  }
  function tourBegin() { if (!tourSaved) tourSaved = { tab: tab, open: drawer }; tourStep = 0; }
  function tourEnd(seen) {
    tourStep = -1;
    if (tourSaved) { if (tabs.indexOf(tourSaved.tab) >= 0) tab = tourSaved.tab; setDrawer(tourSaved.open, true); tourSaved = null; }
    if (seen) tourMark();
  }
  /** [id, title, words, tab, parts] for each step: the first part that leaves room for the card is framed */
  function tourSteps() {
    var s = [['map', 'The castle', 'The whole castle, filled in as you explore. The flashing white square is Nathan. Red rooms save, orange rooms warp. Small squares are max-ups you left behind. Tap the map to zoom, and drag it to look around. The game keeps running during the tour.', 'map', ['map', 'area']]];
    if (opts.guide) s.push(['next', 'Next', 'The next relic or boss in the game\'s order. It stays hidden until you tap it.', 'map', ['next', 'tab_map']]);
    s.push(['pull', 'The Link panel', 'Tap this tab to slide the Link panel in over the map, and again to put it away. It has your drops, quest, cards and status.', 'map', ['pull']]);
    s.push(['tabs', 'Its pages', 'Tap a name at the top to change the page.', 'drops', ['tabs']]);
    s.push(['drops', 'Drops', 'The enemies of the area you are in. The large card is the last one you beat: what it drops, and the chance at your luck. Tap a row to see that enemy instead.', 'drops', ['dropCard', 'tab_drops']]);
    s.push(['track', 'Track a drop', 'Tap Track and the app counts your kills until one drops. The map lights the rooms where that enemy lives.', 'drops', ['track', 'tab_drops']]);
    s.push(['filter', 'Filter', 'Tap Filter for only the enemies here with a drop you do not have.', 'drops', ['filter', 'tab_drops']]);
    s.push(['quest', 'Quest', 'Relics and bosses, ticked off as you go, and the max-ups found in each area.', 'quest', ['quest', 'tab_quest']]);
    s.push(['cards', 'Cards', 'Tap an action and an attribute to read what the pair does, and who drops a card you are missing.', 'cards', ['combo', 'tab_cards']]);
    s.push(['status', 'Status', 'Your stats, what you wear and how much you have found.', 'status', ['found', 'tab_status']]);
    s.push(['menu', 'The pause menu', 'Save states and settings are in the pause menu: press Back, or Select and Start together. Settings, then Link panel, shows this tour again.', 'map', []]);
    return s;
  }
  /** Before anything is drawn: the step's tab (not saved) */
  function tourApply() {
    if (!tourLive()) return;
    var st = tourSteps()[tourStep];
    if (!st) { tourEnd(true); return; }
    if (tabs.indexOf(st[3]) >= 0) { tab = st[3]; setDrawer(true, true); } else setDrawer(false, true);
  }
  function tourGo(n) { var N = tourSteps().length; if (n < 0) tourEnd(false); else if (n >= N) tourEnd(true); else tourStep = n; }
  function tourWrap(s, w) {
    var lines = [''];
    String(s).split(' ').forEach(function (wd) { wd = G.fit(wd, w); var t = lines[lines.length - 1]; if (t && G.width(t + ' ' + wd) > w) lines.push(wd); else lines[lines.length - 1] = t ? t + ' ' + wd : wd; });
    return lines;
  }
  /** Where the card goes round part p (null: the middle): the bigger space above or below, else the other, else beside, the wider side first */
  function tourPlace(p, words) {
    var cw = Math.min(W - 16, 240), lines = tourWrap(words, cw - 20), ch = 29 + lines.length * 9 + 13;
    if (!p) return { x: (W - cw) >> 1, y: (H - ch) >> 1, w: cw, h: ch, lines: lines, where: 'middle' };
    var above = p.y - 4 - 2, below = H - (p.y + p.h + 4) - 2, fa = above >= ch + 2, fb = below >= ch + 2;
    if (fa && (above >= below || !fb)) return { x: (W - cw) >> 1, y: Math.max(2, Math.min(Math.round((p.y - 4 - ch) / 2), p.y - 6 - ch)), w: cw, h: ch, lines: lines, where: 'above' };
    if (fb) { var top = p.y + p.h + 4; return { x: (W - cw) >> 1, y: Math.max(top + 2, Math.min(top + Math.round((H - top - ch) / 2), H - 2 - ch)), w: cw, h: ch, lines: lines, where: 'below' }; }
    var left = p.x - 6, right = W - (p.x + p.w + 4) - 2, side = right >= left ? 'right' : 'left', room = Math.min(240, (side === 'right' ? right : left) - 2);
    if (room < 120) return null;
    lines = tourWrap(words, room - 20); ch = 29 + lines.length * 9 + 13;
    if (ch > H - 4) return null;
    return { x: side === 'right' ? p.x + p.w + 6 : p.x - 6 - room, y: Math.max(2, Math.min(H - 2 - ch, Math.round(p.y + p.h / 2 - ch / 2))), w: room, h: ch, lines: lines, where: side };
  }
  function tourPart(k) {
    var b = tourBox[k]; if (!b) return null;
    var x0 = Math.max(3, b.x), y0 = Math.max(3, b.y), x1 = Math.min(W - 3, b.x + b.w), y1 = Math.min(H - 3, b.y + b.h);
    return x1 > x0 && y1 > y0 ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0, key: k } : null;
  }
  /** Last in the draw: the dim, the frame, the catch-all, the card, its buttons */
  function drawTour() {
    var steps = tourSteps(), st = steps[tourStep];
    if (!st) return;
    var part = null, card = null;
    for (var i = 0; i < st[4].length && !card; i++) { part = tourPart(st[4][i]); if (part) card = tourPlace(part, st[2]); }
    if (!card) { part = null; card = tourPlace(null, st[2]); }        // a part not drawn yet (a map still being read): the card in the middle
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    if (part) {
      var hx = part.x - 3, hy = part.y - 3, hw = part.w + 6, hh = part.h + 6;
      ctx.fillRect(0, 0, W, hy); ctx.fillRect(0, hy + hh, W, H - hy - hh); ctx.fillRect(0, hy, hx, hh); ctx.fillRect(hx + hw, hy, W - hx - hw, hh);
      ctx.fillStyle = '#ffd23c';                                    // 2 px of gold just outside the part, inside the 3 px clamp
      ctx.fillRect(part.x - 3, part.y - 3, part.w + 6, 2); ctx.fillRect(part.x - 3, part.y + part.h + 1, part.w + 6, 2);
      ctx.fillRect(part.x - 3, part.y - 1, 2, part.h + 2); ctx.fillRect(part.x + part.w + 1, part.y - 1, 2, part.h + 2);
    } else ctx.fillRect(0, 0, W, H);
    buttons.push({ x: 0, y: 0, w: W, h: H, fn: function () {}, label: 'TOUR' });      // the catch-all, before the card's buttons
    panel(card.x, card.y, card.w, card.h);
    G.text(ctx, st[1], card.x + 10, card.y + 6, C.yellow);
    G.textR(ctx, (tourStep + 1) + '/' + steps.length, card.x + card.w - 10, card.y + 6, C.pale2);
    card.lines.forEach(function (l, j) { G.text(ctx, l, card.x + 10, card.y + 18 + j * 9, C.white); });
    var bh = 13, bw = 44, by = card.y + card.h - 7 - bh, first = tourStep === 0, last = tourStep === steps.length - 1;
    var bs = [{ x: card.x + 7, label: first ? 'Skip' : 'Back', fn: function () { if (first) tourEnd(true); else tourGo(tourStep - 1); } },
              { x: card.x + card.w - 7 - bw, label: last ? 'Done' : 'Next', fn: function () { tourGo(tourStep + 1); } }];
    bs.forEach(function (b, j) {
      ctx.fillStyle = j ? '#ffd23c' : C.teal; ctx.fillRect(b.x, by, bw, bh);
      ctx.fillStyle = j ? C.plum : C.navy; ctx.fillRect(b.x + 1, by + 1, bw - 2, bh - 2);
      G.textC(ctx, b.label, b.x + bw / 2, by + 3, j ? C.yellow : C.white);
      buttons.push({ x: b.x, y: by, w: bw, h: bh, fn: b.fn, label: 'TOUR ' + b.label });
    });
    tourShown = true;
    tourCard = { step: tourStep, id: st[0], title: st[1], words: st[2], lines: card.lines, tab: tab, frame: part, part: part ? part.key : null,
                 card: { x: card.x, y: card.y, w: card.w, h: card.h }, where: card.where, buttons: bs.map(function (b) { return { x: b.x, y: by, w: bw, h: bh, label: b.label }; }) };
  }
  window._linkTour = function () { return { live: tourLive(), shown: tourShown, card: tourShown ? tourCard : null, step: tourStep, calm: tourCalm, seen: tourSeen(),
    tab: tab, steps: tourSteps().map(function (s) { return [s[0], s[1], s[2], s[3], s[4]]; }), parts: tourBox, W: W, H: H }; };
  window._linkTourGo = function (n) { if (n < 0) tourEnd(false); else { if (tourStep < 0) tourBegin(); tourGo(n); } draw(); };
  window._linkTourReset = function () { try { store.removeItem(TOUR_KEY); } catch (e) {} tourAsked = false; tourCalm = 0; };

  window.__cm = { setTab: function (t) { tab = t; draw(); }, drawer: function (on) { if (on != null) { setDrawer(!!on, true); draw(); } return { on: drawer, t: panelT, x: Math.round(W - panelW() * panelT), w: panelW() }; }, tick: tick, tab: function () { return tab; }, size: function () { return [W, H]; },
    layout: function () { return layout; }, buttons: function () { return buttons.map(function (b) { return { x: b.x, y: b.y, w: b.w, h: b.h, label: b.label }; }); },
    tap: function (x, y) { tapAt(x, y); }, opts: function () { return opts; }, at: function (n) { tickN = n; draw(); }, parts: function () { return tourBox; },
    world: function () { return world; }, listBox: function (k) { draw(); return lists.filter(function (l) { return l.key === k; }).map(function (l) { return { x: l.x, y: l.y, w: l.w, h: l.h }; })[0] || null; }, setWatch: function (k) { if (watch) watch.kills = k; }, pick: function (id) { pickedEnemy = id; draw(); }, drops: function () { draw(); return { key: hereKey(), ids: dropList(true).map(function (e) { return e.id; }), shown: dropList().map(function (e) { return e.id; }), card: cardId, top: at.drops || 0 }; }, marks: function () { return marksNow(); }, cell: function () { return cellNow(); }, step: function () { return nextStep(); }, ram: function () { return ram; }, progress: function () { return progress(); }, map: function () { return mapBox; }, lists: function () { return lists.map(function (l) { return [l.key, l.x, l.y, l.w, l.h]; }); }, at: function (n) { tickN = n; draw(); }, chance: function (d) { return chance(d); },
    next: function () { return nextMark; }, arrow: arrow, quiet: function () { return { quiet: quiet, run: quietRun, logo: logoBox, closed: reportClosed, report: !!report, sig: sigBox, pad: endPad, small: endSmall, ink: report ? report.ink.length : 0, next: nextShown }; } };

  resize();
  loadRom();
  setInterval(tick, 66);
})();
