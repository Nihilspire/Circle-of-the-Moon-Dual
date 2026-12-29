/* cotmgfx.js - what the two pages read from the player's own Circle of the Moon ROM: the game's small letters, its names and help
 * texts, the enemy table, the castle's map, and what stands in each room. Nothing here ships with the app. Addresses: RAM-MAP.md.
 *   FG.init(romFn)   romFn(off, len) -> base64 (Native.rom / Host.rom)
 *   FG.text / textR / textC / width / fit   the small letters in any colour, 7 pixels tall
 *   FG.str(n)        a line of the game's text; FG.item(id), FG.area(a), FG.combo(action, attribute)
 *   FG.world()       { cells, enemies, rooms, items, relics, bosses } (made at the first call) */
(function (root) {
  'use strict';
  var FG = { ok: false, GH: 7, LH: 9 }, rom = null, blocks = {};
  var R = FG.R = { STR: 0x6707D8, FONT: 0x6711E8, ENEMY: 0x0CB2B8, CELLS: 0x0D9B3C, SECRETS: 0x0DAB3C, ORIGIN: 0x66EB08, ENTS: 0x0D9A40,
                    NIGHTPAL: 0x65B220, NIGHT1: 0x65B280, NIGHT2: 0x65C6DC, NIGHTBLK: 0x65D8D4, NIGHTMAP: 0x65E1D4,
                    FOEGFX: 0x0CDAA8, FOEPIECES: 0x0CD404 };
  var CH = "eatorinslhdcu.mwpgfybkAvHSMICDRT?W!P,BEG+'NY()Fx-[]><^_LUqj20zKO%51J3XVZ/48&";
  FG.b64 = function (s) { var b = atob(s || ''), a = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a; };
  function u16(b, o) { return b[o] | b[o + 1] << 8; }
  function s16(b, o) { var v = u16(b, o); return v & 0x8000 ? v - 0x10000 : v; }
  function u32(b, o) { return (b[o] | b[o + 1] << 8 | b[o + 2] << 16 | b[o + 3] << 24) >>> 0; }
  FG.u16 = u16; FG.u32 = u32;
  /** ROM bytes, read 32 KB at a time and kept. */
  function get(off, len) {
    var out = new Uint8Array(len);
    for (var i = 0; i < len;) {
      var n = (off + i) >> 15, o = (off + i) & 0x7FFF, b = blocks[n] || (blocks[n] = FG.b64(rom(n << 15, 0x8000))), k = Math.min(len - i, 0x8000 - o);
      out.set(b.subarray(o, o + k), i); i += k;
    }
    return out;
  }
  FG.bytes = get;
  function ptr(off) { return u32(get(off, 4), 0) - 0x08000000; }
  FG.canvas = function (w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

  // ---- letters: the game's 8x8 1-bit font (each two pixels swapped), rows 1 to 7
  var glyphs = {}, inks = {};
  // marks the game's font hasn't got, in its style
  var HAND = { '6': ['01110', '10001', '10000', '11110', '10001', '10001', '01110'], '7': ['11111', '10001', '00010', '00010', '00100', '00100', '00100'],
               '9': ['01110', '10001', '10001', '01111', '00001', '10001', '01110'], 'Q': ['01110', '10001', '10001', '10001', '10101', '10010', '01101'],
               'V': ['10001', '10001', '10001', '10001', '01010', '01010', '00100'],      // the game's own V is drawn as its Y
               ':': ['0', '1', '0', '0', '0', '1', '0'], ';': ['00', '01', '00', '00', '01', '01', '10'], '=': ['0000', '0000', '1111', '0000', '1111', '0000', '0000'],
               '*': ['00000', '10101', '01110', '11111', '01110', '10101', '00000'], '#': ['01010', '11111', '01010', '01010', '01010', '11111', '01010'], '"': ['101', '101', '000', '000', '000', '000', '000'],
               '!': ['1', '1', '1', '1', '1', '0', '1'], '.': ['0', '0', '0', '0', '0', '0', '1'], ',': ['00', '00', '00', '00', '01', '01', '10'], "'": ['1', '1', '0', '0', '0', '0', '0'], '|': ['1', '1', '1', '1', '1', '1', '1'],
               'I': ['111', '010', '010', '010', '010', '010', '111'], '&': ['01100', '10010', '10100', '01000', '10101', '10010', '01101'],
               '>': ['1000', '1100', '1110', '1111', '1110', '1100', '1000'], '<': ['0001', '0011', '0111', '1111', '0111', '0011', '0001'],
               '^': ['0000000', '0001000', '0011100', '0111110', '1111111', '0000000', '0000000'], '_': ['0000000', '1111111', '0111110', '0011100', '0001000', '0000000', '0000000'],
               '\x01': ['0000001', '0000011', '0000110', '1001100', '1111000', '0110000', '0000000'] };       // \x01: a tick
  function addGlyph(ch, rows) {
    var l = 8, r = -1;
    rows.forEach(function (q) { q.forEach(function (v, x) { if (v) { if (x < l) l = x; if (x > r) r = x; } }); });
    glyphs[ch] = { rows: rows, l: r < 0 ? 0 : l, w: r < 0 ? 3 : r - l + 1 };
  }
  function buildFont() {
    var i, y, x;
    for (i = 0; i < CH.length; i++) {
      var g = get(ptr(R.FONT + i * 4), 8), rows = [];
      for (y = 1; y < 8; y++) { var q = []; for (x = 0; x < 8; x++) q.push((g[y] >> (7 - (x ^ 1)) & 1) === 1); rows.push(q); }
      addGlyph(CH[i], rows);
    }
    for (var ch in HAND) addGlyph(ch, HAND[ch].map(function (s) { return s.split('').map(function (c) { return c === '1'; }); }));
  }
  function sheet(col) {
    var s = inks[col];
    if (s) return s;
    var keys = Object.keys(glyphs), c = FG.canvas(keys.length * 8, 7), x = c.getContext('2d'), pos = {};
    x.fillStyle = col;
    keys.forEach(function (k, i) {
      var g = glyphs[k]; pos[k] = i * 8;
      for (var y = 0; y < 7; y++) for (var xx = 0; xx < 8; xx++) if (g.rows[y][xx]) x.fillRect(i * 8 + xx - g.l, y, 1, 1);
    });
    return (inks[col] = { c: c, pos: pos });
  }
  FG.width = function (s) { s = String(s); var w = 0; for (var i = 0; i < s.length; i++) { var g = glyphs[s[i]]; w += (g ? g.w : 3) + 1; } return Math.max(0, w - 1); };
  FG.text = function (ctx, s, x, y, col, scale) {
    s = String(s); scale = scale || 1; x = Math.round(x); y = Math.round(y);
    var sh = sheet(col || '#fff');
    for (var i = 0; i < s.length; i++) {
      var g = glyphs[s[i]];
      if (!g) { x += 4 * scale; continue; }
      ctx.drawImage(sh.c, sh.pos[s[i]], 0, g.w, 7, x, y, g.w * scale, 7 * scale);
      x += (g.w + 1) * scale;
    }
    return x;
  };
  FG.textR = function (ctx, s, rx, y, col, scale) { FG.text(ctx, s, rx - FG.width(s) * (scale || 1), y, col, scale); };
  FG.textC = function (ctx, s, cx, y, col, scale) { FG.text(ctx, s, cx - Math.floor(FG.width(s) * (scale || 1) / 2), y, col, scale); };
  FG.fit = function (s, w) { s = String(s); while (s && FG.width(s) > w) s = s.slice(0, -1); return s; };
  FG.wrap = function (s, w, max) {
    var out = [''];
    String(s).split(/\s+/).forEach(function (wd) { wd = FG.fit(wd, w); var t = out[out.length - 1]; if (t && FG.width(t + ' ' + wd) > w) out.push(wd); else out[out.length - 1] = t ? t + ' ' + wd : wd; });
    return max ? out.slice(0, max) : out;
  };

  // ---- the game's text
  var strs = {};
  FG.str = function (n) {
    if (strs[n] != null) return strs[n];
    var p = ptr(R.STR + n * 4), b = get(p, 200), s = '';
    for (var i = 0; i < 200 && b[i]; i++) {
      var c = b[i];
      if (c >= 0x28 && c - 0x28 < CH.length) s += CH[c - 0x28]; else if (c === 0x26 || c === 0x27 || c === 9) s += ' ';
      else if (c === 0x1D || c === 0x0E) i++;                     // a pause or a picture: with one byte after it
    }
    return (strs[n] = s.replace(/\s+/g, ' ').trim());
  };
  // the enemy table's row -> its name
  var NAMES = [57,59,60,61,62,63,64,65,66,67,74,75,76,77,98,155,130,164,165,166,80,81,38,82,83,84,85,86,87,88,39,89,40,90,41,156,96,42,105,143,149,68,126,127,58,97,128,161,103,104,158,144,167,136,118,121,122,153,129,99,
    150,107,108,78,114,115,110,111,170,45,46,47,131,132,49,50,171,112,137,145,146,163,162,159,172,36,55,101,134,173,124,138,141,139,140,174,119,100,168,95,175,176,177,178,179,69,109,106,133,135,43,56,91,151,70,71,72,73,44,79,
    116,92,157,160,169,154,123,125,51,48,142,113,93,152,94,37,147,148,52,53,54];
  var BOSS = { 68: 0xB3, 76: 0xB4, 84: 0xB5, 89: 0xB6, 95: 0xB7, 100: 0xB8, 101: 0xB9, 102: 0xBA, 103: 0xBB, 104: 0xBC };
  function card(i) { return FG.str(570 + i).replace(/^.*Received /, '').replace(/ Card.*$/, ''); }
  FG.attribute = function (i) { return card(i); };
  FG.action = function (i) { return card(10 + i); };
  /** 1-40 worn, 41-54 used, 55-64 attribute cards, 65-74 action cards */
  FG.item = function (id) { return id < 55 ? FG.str(182 + id) : id < 65 ? card(id - 55) + ' card' : id < 75 ? card(id - 55) + ' card' : ''; };
  FG.about = function (id) { return id >= 1 && id < 55 ? FG.str(514 + id) : ''; };
  FG.combo = function (action, attribute) { return FG.str(391 + action * 10 + attribute); };
  FG.area = function (a) { return FG.str([291, 292, 293, 295, 297, 299, 301, 303, 304, 306, 308, 310, 311, 313, 315][a] || 291); };
  FG.RELICS = [317, 318, 319, 320, 321, 322, 323, 324, 325];      // names; flags 0xA8 on; owned bytes 0x0202572F on

  // ---- the castle
  var ROOMS = [6, 26, 8, 25, 4, 26, 9, 28, 26, 24, 20, 6, 21, 3, 25], world = null;
  FG.world = function () {
    if (world) return world;
    var w = { cells: get(R.CELLS, 64 * 42), enemies: [], rooms: [], ups: [], relics: {}, bosses: [], secrets: [], area: new Int8Array(64 * 42).fill(-1), room: new Int16Array(64 * 42).fill(-1) };
    var t = get(R.ENEMY, 141 * 20), i, a, q;
    for (i = 0; i < 141; i++) {
      var o = i * 20, d = [];
      if (u16(t, o + 12)) d.push([u16(t, o + 12), u16(t, o + 14), 0]);
      if (u16(t, o + 16)) d.push([u16(t, o + 16), u16(t, o + 18), 1]);
      w.enemies.push({ id: i, name: FG.str(NAMES[i]), hp: u16(t, o + 2), atk: u16(t, o + 4), def: u16(t, o + 6), xp: u32(t, o + 8), drops: d, boss: BOSS[i] || 0, rooms: [] });
    }
    // rooms as the map shows them: cells joined by an open edge
    function open(x, y, dx, dy) {
      var c = dx < 0 || dy < 0 ? w.cells[(y + dy) * 64 + x + dx] : w.cells[y * 64 + x];
      return (dx ? c >> 2 & 3 : c & 3) === 0;
    }
    function flood(x, y, id, ar) {
      var st = [[x, y]];
      while (st.length) {
        var p = st.pop(), k = p[1] * 64 + p[0];
        if (p[0] < 0 || p[1] < 0 || p[0] > 63 || p[1] > 41 || !(w.cells[k] >> 4) || w.room[k] >= 0) continue;
        w.room[k] = id; w.area[k] = ar; w.rooms[id].cells.push([p[0], p[1]]);
        [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { if (p[0] + d[0] >= 0 && p[1] + d[1] >= 0 && open(p[0], p[1], d[0], d[1])) st.push([p[0] + d[0], p[1] + d[1]]); });
      }
    }
    for (a = 0; a < 15; a++) for (q = 0; q < ROOMS[a]; q++) {
      var og = get(ptr(R.ORIGIN + a * 4) + q * 2, 2), rec = get(ptr(R.ENTS + a * 4) + q * 0x1C, 20), e = u32(rec, 0) - 0x08000000, id = w.rooms.length, ents = [];
      var rm = { id: id, a: a, q: q, x: og[0], y: og[1], cells: [], enemies: [] };
      w.rooms.push(rm);
      for (i = 0; i < 8; i++) { var n = u16(rec, 4 + i * 2); if (n < 141 && rm.enemies.indexOf(n) < 0) { rm.enemies.push(n); w.enemies[n].rooms.push(id); } }
      for (i = 0; i < 300; i++, e += 12) {
        var b = get(e, 12); if (b[11] & 0x80) break;
        ents.push({ x: og[0] + (s16(b, 0) >> 8), y: og[1] + (s16(b, 2) >> 8), t: u16(b, 4), p: u16(b, 6), f: u16(b, 8) });
      }
      var at = function (x, y) { return x >= 0 && y >= 0 && x < 64 && y < 42 && w.cells[y * 64 + x] >> 4; };
      ents.forEach(function (v) { if (v.t < 0x1EB && at(v.x, v.y)) flood(v.x, v.y, id, a); });
      if (!rm.cells.length && at(og[0], og[1])) flood(og[0], og[1], id, a);
      ents.forEach(function (v) {
        if (v.t === 0x1E4 && v.f >= 0x35 && v.f <= 0xA7) w.ups.push({ kind: ['Heart', 'HP', 'MP'][v.p] || 'Heart', k: v.p, f: v.f, x: v.x, y: v.y, a: a, r: id });
        if (v.t === 0x1E8 && v.f >= 0xA8 && v.f <= 0xB0) w.relics[v.f] = { f: v.f, x: v.x, y: v.y, a: a, r: id };
        if (v.t === 0x1F0 && v.p === 1) w.maiden = { f: 0x2A, x: v.x, y: v.y, a: a, r: id };      // the switch behind Adramelech: stood on, every iron maiden falls to pieces
        if (v.t === 0x1E6 || v.t === 0x1E7) w.ups.push({ kind: v.t === 0x1E6 ? 'Card' : 'Armor', k: 3, f: v.f, x: v.x, y: v.y, a: a, r: id });
      });
      rm.enemies.forEach(function (n) { if (w.enemies[n].boss && !w.bosses.some(function (z) { return z.id === n; })) {
        var c = rm.cells[rm.cells.length >> 1] || [og[0], og[1]]; w.bosses.push({ id: n, f: w.enemies[n].boss, x: c[0], y: c[1], a: a, r: id }); } });
    }
    // what no room's list reached: the nearest room's area by its neighbours
    for (i = 0; i < 64 * 42; i++) if (w.cells[i] >> 4 && w.room[i] < 0) { w.rooms.push({ id: w.rooms.length, a: -1, q: -1, cells: [], enemies: [] }); flood(i % 64, i >> 6, w.rooms.length - 1, -1); }
    for (var pass = 0; pass < 8; pass++) w.rooms.forEach(function (r) {
      if (r.a >= 0) return;
      r.cells.forEach(function (c) { [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { var k = (c[1] + d[1]) * 64 + c[0] + d[0]; if (r.a < 0 && w.area[k] >= 0) r.a = w.area[k]; }); });
      if (r.a >= 0) r.cells.forEach(function (c) { w.area[c[1] * 64 + c[0]] = r.a; });
    });
    var s = get(R.SECRETS, 40 * 4);
    for (i = 0; i < 40 && s[i * 4] !== 0xFF; i++) w.secrets.push({ f: s[i * 4], x: s[i * 4 + 1], y: s[i * 4 + 2], dir: s[i * 4 + 3] });
    w.bosses.sort(function (x, y) { return x.f - y.f; });
    return (world = w);
  };
  /** The BIOS's LZ77 */
  function unlz(off) {
    var h = get(off, 4), n = h[1] | h[2] << 8 | h[3] << 16, out = new Uint8Array(n), o = 0, p = 4, b = get(off, Math.min(n + (n >> 3) + 16, 0x3000));
    if (h[0] !== 0x10) return null;
    while (o < n) { var f = b[p++]; for (var i = 0; i < 8 && o < n; i++, f <<= 1) { if (f & 0x80) { var c = b[p] << 8 | b[p + 1], k = (c >> 12) + 3, d = (c & 0xFFF) + 1; p += 2; while (k-- && o < n) { out[o] = out[o - d]; o++; } } else out[o++] = b[p++]; } }
    return out;
  }
  // ---- enemies (0.4): each one's own sprites, by its id in the enemy table: 16 bytes { palette, tiles (LZ77), .. }, and 12 bytes { piece lists, .. }.
  // A picture is one frame: pieces of 8 bytes (dx, dy, tile, flags) until the one with bit 0 set. The first frame is the enemy standing or walking,
  // but for these, by the first piece of the one that shows it best (looked at one by one). An arena copy shares its original's lists, so its pick too.
  var POSE = { 16: 3, 17: 5, 18: 5, 19: 5, 45: 3, 47: 11, 51: 2, 57: 4, 80: 8 };
  // the bosses' own entries hold only their effects; what the game draws is kept instead (native/cotmwatch.c)
  FG.BOSS = [68, 76, 84, 89, 95, 100, 101, 102, 103, 104];
  var foes = {}, posed = null, SHAPE = [[[1, 1], [2, 2], [4, 4], [8, 8]], [[2, 1], [4, 1], [4, 2], [8, 4]], [[1, 2], [1, 4], [2, 4], [4, 8]]];
  /** An enemy's picture from the ROM, or null (a boss, or a ROM without it). piece: another frame, by its first piece (tests/foes.py) */
  FG.enemy = function (id, piece) {
    var key = piece === undefined ? id : id + ':' + piece;
    if (foes[key] !== undefined) return foes[key];
    foes[key] = null;
    if (id < 0 || id > 140 || FG.BOSS.indexOf(id) >= 0) return null;
    try {
      if (!posed) { posed = {}; for (var q in POSE) posed[ptr(R.FOEPIECES + q * 12)] = POSE[q]; }
      var pal = get(ptr(R.FOEGFX + id * 16), 0x200), tiles = unlz(ptr(R.FOEGFX + id * 16 + 4)), list = ptr(R.FOEPIECES + id * 12), px = {}, x0 = 999, y0 = 999, x1 = -999, y1 = -999, k;
      if (!tiles) return null;
      list += (piece === undefined ? posed[list] || 0 : piece) * 8;
      for (var n = 0; n < 64; n++) {
        var b = get(list + n * 8, 8), dx = s16(b, 0), dy = s16(b, 2), t = u16(b, 4), f = u16(b, 6), S = SHAPE[f >> 14];
        if (!S) return null;
        var w = S[f >> 6 & 3][0] * 8, h = S[f >> 6 & 3][1] * 8, big = f & 0x2000 ? 2 : 1;
        for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
          k = (dy + y + 512) * 1024 + dx + x + 512; if (px[k] !== undefined) continue;                  // the first piece is in front
          var sx = f & 0x10 ? w - 1 - x : x, sy = f & 0x20 ? h - 1 - y : y, o = ((t & 0x3FF) + (sy >> 3) * (w >> 3) * big + (sx >> 3) * big) * 32 + (big === 2 ? (sy & 7) * 8 + (sx & 7) : (sy & 7) * 4 + ((sx & 7) >> 1)), v = tiles[o] || 0;
          if (big === 1) { v = sx & 1 ? v >> 4 : v & 15; if (v) v += (t >> 12) * 16; }
          if (!v) continue;
          px[k] = u16(pal, v * 2); if (dx + x < x0) x0 = dx + x; if (dx + x > x1) x1 = dx + x; if (dy + y < y0) y0 = dy + y; if (dy + y > y1) y1 = dy + y;
        }
        if (f & 1) break;
      }
      if (x1 < x0) return null;
      var c = FG.canvas(x1 - x0 + 1, y1 - y0 + 1), g = c.getContext('2d'), im = g.createImageData(c.width, c.height);
      for (k in px) { var i = ((Math.floor(k / 1024) - 512 - y0) * c.width + k % 1024 - 512 - x0) * 4, q5 = px[k], r = q5 & 31, gg = q5 >> 5 & 31, bl = q5 >> 10 & 31; im.data[i] = r << 3 | r >> 2; im.data[i + 1] = gg << 3 | gg >> 2; im.data[i + 2] = bl << 3 | bl >> 2; im.data[i + 3] = 255; }
      g.putImageData(im, 0, 0); foes[key] = c;
    } catch (e) { foes[key] = null; }
    return foes[key];
  };
  var nightC;
  /** The story's picture of the castle before the moon, 240 x 288: two sheets of tiles, blocks of 4 x 4 tiles, a map 8 blocks wide. Null if it isn't there. */
  FG.night = function () {
    if (nightC !== undefined) return nightC;
    nightC = null;
    try {
      var t1 = unlz(R.NIGHT1), t2 = unlz(R.NIGHT2), pal = get(R.NIGHTPAL, 96), map = get(R.NIGHTMAP, 8 * 9 * 2), W = 240, H = 288, c = FG.canvas(W, H), x = c.getContext('2d'), im = x.createImageData(W, H), d = im.data;
      if (!t1 || !t2) return null;
      for (var ty = 0; ty < 36; ty++) for (var tx = 0; tx < 30; tx++) {
        var blk = u16(map, ((ty >> 2) * 8 + (tx >> 2)) * 2), en = u16(get(R.NIGHTBLK + blk * 32 + ((ty & 3) * 4 + (tx & 3)) * 2, 2), 0), t = (en & 0x3FF) - 0x100, s = t < 0x100 ? t1 : t2, po = ((en >> 12) - 8) * 32;
        if (t < 0 || po < 0 || po > 64) continue;
        for (var py = 0; py < 8; py++) for (var px = 0; px < 8; px++) {
          var sx = en & 0x400 ? 7 - px : px, sy = en & 0x800 ? 7 - py : py, q = s[(t & 0xFF) * 32 + sy * 4 + (sx >> 1)] || 0, v = sx & 1 ? q >> 4 : q & 15, k = u16(pal, po + v * 2), o = ((ty * 8 + py) * W + tx * 8 + px) * 4;
          d[o] = (k & 31) * 255 / 31; d[o + 1] = (k >> 5 & 31) * 255 / 31; d[o + 2] = (k >> 10 & 31) * 255 / 31; d[o + 3] = 255;
        }
      }
      x.putImageData(im, 0, 0); nightC = c;
    } catch (e) { nightC = null; }
    return nightC;
  };
  FG.isBoss = function (id) { return !!BOSS[id]; };

  // the app's own colours, after the game's menus: deep blue glass, silver-blue edges, gold and red
  FG.C = { ink: '#000000', navy: '#081052', blue: '#2139b5', blue2: '#3a4a94', blue3: '#182973', cyan: '#9cb5ff', cyan4: '#4a63ce', white: '#ffffff', pale2: '#adb5de', yellow: '#ffd64a', gold: '#e7a521',
           red: '#e73131', pink: '#ff7b84', plum: '#631029', green: '#6bde84', green3: '#184a39', teal: '#31529c', dgrey: '#29314a', grey: '#737b94', silver: '#bdc6de' };
  FG.init = function (romFn) {
    rom = romFn; blocks = {}; glyphs = {}; inks = {}; strs = {}; world = null; nightC = undefined; foes = {}; posed = null; FG.ok = false;
    try { buildFont(); FG.ok = FG.str(183) === 'Leather Armor'; } catch (e) { FG.ok = false; }
    return FG.ok;
  };
  root.FG = FG;
})(this);
