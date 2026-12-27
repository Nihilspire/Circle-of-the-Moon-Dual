/* mapart.js - the map screen's dress, after the DS Castlevanias' map screens (0.2): an ornate frame in one of four styles (0.5), a dark cloth with the castle under
 * the moon in it, the LINK panel's leather pull tab. The frame, the cloth and the tab are drawn here: Circle of the Moon has no such border of its
 * own. The castle is the game's own story picture, read from the player's ROM (cotmgfx.js, FG.night), tinted to the cloth. */
(function (root) {
  'use strict';
  var A = {}, FG = root.FG;
  // the DS map's own colours: plum rooms, white walls, red saves, orange warps
  A.MAP = { room: '#a04080', wall: '#f8f8f8', save: '#f80000', warp: '#f88000', dark: { room: '#3c4860', save: '#701820', warp: '#74481c' } };

  // ---- the frames (0.5): each is a relief, heights and what it's made of, mirrored into the four corners, then lit from the top left as one piece
  var STUFF = {                                                            // dark to light
    silver: ['#0c1428', '#26385e', '#466090', '#7490c0', '#a8c0e6', '#eef4ff'],
    gold: ['#241004', '#5a300c', '#925c18', '#c88c30', '#eec25c', '#fff2b8'],
    stone: ['#101218', '#282a34', '#40434e', '#5c606c', '#7e838e', '#a8adb6'],
    pit: ['#05060a', '#08090e', '#0c0e14', '#12141c', '#181b24', '#20242e'],
    vine: ['#060e0a', '#12281a', '#22442a', '#38663a', '#5c9050', '#94c078'],
    rose: ['#22040c', '#500a18', '#841226', '#b82036', '#e44c56', '#ffa49a'],
    bark: ['#0c0604', '#24140c', '#442a18', '#684428', '#90683c', '#c09a64'],
    night: ['#05061a', '#0a0d2c', '#101542', '#182058', '#263078', '#4654a8'],
    moon: ['#4a4c5c', '#7c7c84', '#aaa89c', '#d0ccb4', '#ece6cc', '#fffdf0'],
    blue: ['#04102c', '#0a2860', '#1450a0', '#2c84d8', '#70bcf8', '#e0f6ff']
  }, NAMES = Object.keys(STUFF), EDGE = '#03060c';
  function Relief(w, h) { this.w = w; this.h = h; this.z = new Float32Array(w * h); this.m = new Uint8Array(w * h); }
  Relief.prototype = {
    one: function (x, y, z, m) { if (x < 0 || y < 0 || x >= this.w || y >= this.h) return; var o = y * this.w + x; if (z > this.z[o]) { this.z[o] = z; this.m[o] = m; } },
    /** a point given from the top left corner, in all four */
    put: function (x, y, z, m) { var X = this.w - 1 - x, Y = this.h - 1 - y; m = NAMES.indexOf(m); this.one(x, y, z, m); this.one(X, y, z, m); this.one(x, Y, z, m); this.one(X, Y, z, m); },
    /** cut into what's there: the last word on a pixel, whatever its height */
    carve: function (x, y, z, m) { var X = this.w - 1 - x, Y = this.h - 1 - y, S = this; m = NAMES.indexOf(m); [[x, y], [X, y], [x, Y], [X, Y]].forEach(function (q) { var o = q[1] * S.w + q[0]; S.z[o] = z; S.m[o] = m; }); },
    clear: function (x0, y0, x1, y1) { for (var y = y0; y <= y1; y++) for (var x = x0; x <= x1; x++) { var X = this.w - 1 - x, Y = this.h - 1 - y; this.z[y * this.w + x] = this.z[y * this.w + X] = this.z[Y * this.w + x] = this.z[Y * this.w + X] = 0; } },
    dome: function (cx, cy, r, z, m, k) { for (var y = Math.floor(cy - r); y <= cy + r; y++) for (var x = Math.floor(cx - r); x <= cx + r; x++) { var d = ((x - cx) * (x - cx) + (y - cy) * (y - cy)) / (r * r); if (d <= 1) this.put(x, y, z + (k == null ? r : k) * Math.sqrt(1 - d), m); } },
    stroke: function (f, r0, r1, z, m) { for (var i = 0; i <= 140; i++) { var t = i / 140, p = f(t), r = r0 + (r1 - r0) * t; this.dome(p[0], p[1], Math.max(0.72, r), z, m); } },
    /** a leaf along f, widest at a third, a vein down the middle and its two halves tilted */
    leaf: function (f, wide, z, m) {
      for (var i = 0; i <= 160; i++) {
        var t = i / 160, p = f(t), q = f(Math.min(1, t + 0.01)), b = f(Math.max(0, t - 0.01)), dx = q[0] - b[0], dy = q[1] - b[1], l = Math.hypot(dx, dy) || 1, w = wide * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.62)), 0.8);
        for (var v = -w; v <= w; v += 0.4) this.put(Math.round(p[0] - dy / l * v), Math.round(p[1] + dx / l * v), z + (w - Math.abs(v)) * 0.95 + 0.3, m);
      }
    },
    canvas: function () {
      var c = FG.canvas(this.w, this.h), g = c.getContext('2d'), w = this.w, h = this.h, S = this, at = function (x, y) { return x < 0 || y < 0 || x >= w || y >= h ? 0 : S.z[y * w + x]; };
      for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
        var z = at(x, y);
        if (z > 0) {
          var lo = function (v) { return Math.max(z - 2.6, Math.min(z + 2.6, v)); }, s = 0.72 * (lo(at(x + 1, y)) - lo(at(x - 1, y))) + 1.4 * (lo(at(x, y + 1)) - lo(at(x, y - 1)));
          g.fillStyle = STUFF[NAMES[S.m[y * w + x]]][Math.max(0, Math.min(5, Math.round(2.5 + s * 0.72)))];
        } else if (at(x - 1, y) || at(x + 1, y) || at(x, y - 1) || at(x, y + 1)) g.fillStyle = EDGE;
        else if (at(x - 1, y - 1) || at(x - 2, y - 2) || at(x - 1, y - 2)) g.fillStyle = 'rgba(3,6,12,0.6)';          // its shadow on the cloth
        else continue;
        g.fillRect(x, y, 1, 1);
      }
      return c;
    }
  };
  function curve(a, b, c, d) { return function (t) { var u = 1 - t, k = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t]; return [a[0] * k[0] + b[0] * k[1] + c[0] * k[2] + d[0] * k[3], a[1] * k[0] + b[1] * k[1] + c[1] * k[2] + d[1] * k[3]]; }; }
  function spiral(cx, cy, r0, a0, turns, in_) { return function (t) { var a = a0 + turns * 2 * Math.PI * t, r = r0 * (1 - (in_ || 0.8) * t); return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]; }; }
  function flip(f) { return function (t) { var p = f(t); return [p[1], p[0]]; }; }

  A.INSET = 13;        // the frame's band
  A.CORNER = 38;       // how far a corner's piece reaches along each side
  /** Runs put(along, across) round the band, from s0 to the middle of each side, in the same whole number of steps of about `step` */
  function band(R, s0, step, put) {
    [[R.w, 0], [R.h, 1]].forEach(function (q) {
      var to = (q[0] - 1) / 2, n = Math.max(1, Math.round((to - s0) / step)), L = (to - s0) / n;
      put(function (s, d, z, m) { if (q[1]) R.put(d, s, z, m); else R.put(s, d, z, m); }, s0, to, L, n, function (s, d, r, z, m, k) { if (q[1]) R.dome(d, s, r, z, m, k); else R.dome(s, d, r, z, m, k); }, q[1]);
    });
  }
  function rail(R, d, r, z, m, from) { band(R, from || 0, 9, function (p, a, to) { for (var s = Math.max(from || 0, d - r); s <= to + 0.5; s++) for (var v = -Math.floor(r); v <= r; v++) p(Math.floor(s), d + v, z + Math.sqrt(Math.max(0, r * r + 0.3 - v * v)), m); }); }
  var DRESS = {
    /** silver: a twisted rope between two rails, a fleur-de-lis across each corner, sapphires */
    silver: function (R) {
      rail(R, 1, 1, 1, 'silver'); rail(R, 11, 1, 1, 'silver');
      rope(R, 6, 3.6, 7, 'silver');
      both(R, 'leaf', curve([12, 12], [22, 0], [34, 4], [37, 14]), 4.6, 3, 'silver');
      both(R, 'stroke', spiral(31, 15.5, 5, -0.9, 1.1), 1.7, 1.1, 4.5, 'silver');
      both(R, 'leaf', curve([14, 13], [22, 15], [26, 19], [27, 28]), 3.4, 4.2, 'silver');
      R.leaf(curve([14, 14], [20, 20], [26, 26], [33, 33]), 3.8, 6.5, 'silver');
      R.dome(11, 11, 9.4, 4, 'silver', 6); for (var a = 0; a < 8; a++) R.dome(11 + Math.cos(a * 0.785) * 7.6, 11 + Math.sin(a * 0.785) * 7.6, 2.2, 8, 'silver'); R.dome(11, 11, 5, 11, 'blue', 4);
      mids(R, function (at) { at(function (u, v) { var q = Math.abs(u) / 11 + Math.abs(v - 6.5) / 6.6; if (q <= 1) return [3 + 6 * (1 - q), 'silver']; }, 14); at(function (u, v) { var q = Math.abs(u) / 5 + Math.abs(v - 6.5) / 3.6; if (q <= 1) return [9 + 3 * (1 - q), 'blue']; }, 6); });
    },
    /** gold: a picture frame's moulding with a row of pearls, a shell and scrolls in each corner, rubies */
    gold: function (R) {
      band(R, 0, 9, function (p, a, to) { for (var s = 0; s <= to + 0.5; s++) for (var d = 0; d < 13; d++) if (d <= s) p(s, d, [1.2, 2.6, 3, 2.2, 1, 0.5, 0.5, 0.5, 1, 1.8, 2.4, 2, 1][d], 'gold'); });
      band(R, 34, 7, function (p, s0, to, L, n, ball) { for (var k = 0; k <= n; k++) ball(Math.round(s0 + k * L), 6, 3, 1, 'gold', 3); });
      both(R, 'stroke', curve([22, 9], [28, 2], [37, 4], [36, 11]), 2.6, 1.6, 4, 'gold');
      both(R, 'stroke', spiral(32.5, 11.5, 4, -0.1, 0.9), 1.7, 1.4, 4, 'gold');
      for (var k = -3; k <= 3; k++) { var a = Math.PI / 4 + k * 0.36, l = 23 - Math.abs(k) * 2; R.stroke(curve([8, 8], [8 + Math.cos(a) * l * 0.4, 8 + Math.sin(a) * l * 0.4], [8 + Math.cos(a) * l * 0.7, 8 + Math.sin(a) * l * 0.7], [8 + Math.cos(a) * l, 8 + Math.sin(a) * l]), 1.2, 3.1, 5, 'gold'); }
      R.dome(9, 9, 7.4, 6.5, 'gold', 4); R.dome(9, 9, 4.6, 11, 'rose', 4);
      mids(R, function (at) {
        at(function (u, v) { var q = u * u / 121 + (v - 6.5) * (v - 6.5) / 42; if (q <= 1) return [3.5 + 5 * Math.sqrt(1 - q) - (q > 0.42 && q < 0.6 ? 2 : 0), 'gold']; }, 12);
        at(function (u, v) { var q = u * u / 30 + (v - 6.5) * (v - 6.5) / 13; if (q <= 1) return [9 + 3 * Math.sqrt(1 - q), 'rose']; }, 6);
        at(function (u, v) { var e = Math.abs(u) - 16, q = e * e / 30 + Math.pow(v - 6.5, 2) / 14; if (q <= 1) return [3 + 3 * Math.sqrt(1 - q), 'gold']; }, 22);
      });
    },
    /** stone: a chapel's arcade, a rose window in each corner */
    stone: function (R) {
      band(R, 0, 9, function (p, a, to) { for (var s = 0; s <= to + 0.5; s++) for (var d = 0; d < 13; d++) if (d <= s) p(s, d, d === 0 ? 2 : d === 1 || d === 10 ? 3 : d > 10 ? 2.4 : 2.2, d > 10 ? 'gold' : 'stone'); });
      band(R, 30, 9, function (p, s0, to, L, n, ball, turned) {
        for (var s = Math.floor(s0); s <= to + 0.5; s++) for (var d = 2; d <= 10; d++) {
          var u = Math.abs((((s - s0) / L) % 1) - 0.5) * L, roof = d < 6 ? Math.max(0, (6 - d) * (6 - d) * 0.2) : 0;                           // the arch narrows to its point
          if (d >= 3 && d <= 8 && u < L / 2 - 1.4 - roof) { if (turned) R.carve(d, s, 0.4, 'pit'); else R.carve(s, d, 0.4, 'pit'); }
        }
      });
      for (var y = 0; y < 27; y++) for (var x = 0; x < 27; x++) {
        var dx = x - 13, dy = y - 13, r = Math.hypot(dx, dy), a = Math.atan2(dy, dx);
        if (r <= 13.4) { var petal = Math.abs(((a / (Math.PI / 4)) % 1 + 1) % 1 - 0.5), hole = r > 4.6 && r < 9.6 && petal < 0.36 - Math.abs(r - 7.6) * 0.055; R.carve(x, y, hole ? 0.4 : r > 11 ? 7 + 1.5 * (1 - Math.abs(r - 12.2)) : 6.4 - (r > 10 ? 1 : 0), hole ? 'pit' : 'stone'); if (r < 3.4) R.put(x, y, 8 + Math.sqrt(12 - r * r), 'rose'); }
      }
      both(R, 'leaf', curve([22, 17], [27, 15], [32, 19], [37, 14]), 2.6, 3, 'stone');
      R.leaf(curve([20, 20], [24, 24], [27, 27], [31, 31]), 3.2, 4, 'stone');
      mids(R, function (at) {
        at(function (u, v) { u = Math.abs(u); var e = v < 7 ? 8 : 8 - (v - 7) * (v - 7) * 0.19; if (u <= e && v <= 13) return [(u > e - 2 || v < 1.5 ? 7.6 : 6), 'stone']; }, 9);
        at(function (u, v) { u = Math.abs(u); if ((u < 1.5 && v >= 2 && v <= 11) || (u <= 4 && v >= 4 && v < 7)) return [10 - u * 0.5, 'gold']; }, 5);
      });
    },
    /** moon: the month's phases on night-blue enamel, thin at the corners and full in the middle; a crescent and its star in each corner */
    moon: function (R) {
      band(R, 0, 9, function (p, a, to) { for (var s = 0; s <= to + 0.5; s++) for (var d = 1; d < 12; d++) if (d <= s) p(s, d, 0.9, 'night'); });
      rail(R, 1, 1, 1, 'silver'); rail(R, 11, 1, 1, 'silver');
      band(R, 44, 13, function (p, s0, to, L, n, ball) {
        for (var k = 0; k < n; k++) {
          var c = Math.round(s0 + k * L), f = (k + 0.7) / n;
          for (var y = -3; y <= 3; y++) for (var x = -3; x <= 3; x++) if (x * x + y * y <= 11.5) { var e = Math.sqrt(11.5 - y * y); p(c + x, 6 + y, 2.2 + 0.5 * Math.sqrt(11.5 - x * x - y * y), x >= e * (1 - 2 * f) ? 'moon' : 'night'); }
          var h = Math.round(c + L / 2); if (k < n - 1) { p(h, 6, 1.6, 'moon'); if (k % 2) { p(h - 1, 6, 1.3, 'silver'); p(h + 1, 6, 1.3, 'silver'); p(h, 5, 1.3, 'silver'); p(h, 7, 1.3, 'silver'); } }
        }
      });
      for (var y = 0; y < 30; y++) for (var x = 0; x < 30; x++) { var r = Math.hypot(x - 14, y - 14), q = Math.hypot(x - 17.2, y - 17.2); if (r <= 14.4) { if (q > 10) R.put(x, y, 5 + Math.min(14.4 - r, q - 10, 3.4) * 1.5, 'moon'); else if (r <= 13.6) R.put(x, y, 1.2, 'night'); } }
      for (var k = 0; k < 8; k++) { var a = k * Math.PI / 4, l = k % 2 ? 4 : 7.4; R.leaf(curve([17, 17], [17 + Math.cos(a) * l * 0.3, 17 + Math.sin(a) * l * 0.3], [17 + Math.cos(a) * l * 0.7, 17 + Math.sin(a) * l * 0.7], [17 + Math.cos(a) * l, 17 + Math.sin(a) * l]), 1.5, 3.4, 'silver'); }
      R.dome(17, 17, 1.8, 6, 'blue', 2);
      both(R, 'leaf', curve([26, 8], [31, 5], [35, 8], [39, 6]), 2.6, 3, 'silver');
      mids(R, function (at) { at(function (u, v) { var q = (u * u + (v - 6) * (v - 6)) / 38; if (q <= 1) return [3 + 4 * Math.sqrt(1 - q) - ((u === 2 && v === 5) || (Math.round(u) === -2 && v === 7) ? 1.5 : 0), 'moon']; }, 7); at(function (u, v) { var e = Math.abs(u) - 7, w = 5.4 * (1 - e / 11) * (0.72 + 0.28 * Math.abs(Math.cos(e * 0.85))); if (e >= 0 && e < 11 && v >= 6 - w && v <= 6 + w * 0.3 + 1) return [2.4 + 0.9 * Math.abs(Math.sin(e * 0.85)), 'silver']; }, 19); });
    },
    /** thorns: a briar round a dark iron rail, a rose in each corner and its buds along the way */
    thorns: function (R) {
      rail(R, 6, 1, 0.6, 'stone');
      band(R, 24, 22, function (p, s0, to, L, n, ball, turned) {
        for (var s = s0; s <= to + 0.5; s += 0.34) {
          var a = (s - s0) / L * 2 * Math.PI, v = Math.sin(a) * 3.6; ball(s, 6 + v, 1.5, 2.4 + Math.cos(a), 'vine'); ball(s, 6 - v, 1.35, 2.4 - Math.cos(a), 'bark');
        }
        for (var k = 0; k < n; k++) [0.25, 0.75].forEach(function (q) {
          var c = s0 + (k + q) * L, out = k % 2 ? 1 : -1;
          for (var i = 0; i < 4; i++) { p(Math.round(c) + (i >> 1), 11 + (i > 1 ? 2 : i), 3 - i * 0.4, 'vine'); }                     // thorns
          var lf = curve([c, 6], [c + 2, 6 + out * 3], [c + 4, 6 + out * 5], [c + 8, 6 + out * 4]); if (q < 0.5) R.leaf(turned ? flip(lf) : lf, 2.3, 4, 'vine');
        });
      });
      both(R, 'leaf', curve([14, 8], [22, -1], [31, 2], [37, 8]), 4.2, 3, 'vine');
      both(R, 'leaf', curve([16, 14], [24, 13], [29, 17], [32, 24]), 3.8, 2.6, 'vine');
      both(R, 'stroke', curve([18, 11], [27, 12], [33, 16], [37, 12]), 1.2, 0.8, 4, 'vine');
      rose(R, 12, 12, 1);
      mids(R, null, function (cx, cy, up) { [-1, 1].forEach(function (s) { var l = curve([0, 0], [s * 5, -5], [s * 10, -3], [s * 14, 1]); one(R, up ? function (t) { var q = l(t); return [cx + (cx < R.w / 2 ? -q[1] : q[1]), cy + q[0]]; } : function (t) { var q = l(t); return [cx + q[0], cy + (cy < R.h / 2 ? -q[1] : q[1])]; }, 3, 3); }); rose(R, cx, cy, 0.56, true); });
    }
  };
  /** Twisted one way all round, so the light falls the same on every side */
  function rope(R, mid, half, step, m) {
    m = NAMES.indexOf(m);
    [[R.w, R.h, 0], [R.h, R.w, 1]].forEach(function (q) {
      for (var s = 3; s < q[0] - 3; s++) for (var d = Math.ceil(mid - half); d <= mid + half; d++) [d, q[1] - 1 - d].forEach(function (y, far) {
        if (s < d || s > q[0] - 1 - d) return;                                                                        // mitred
        var v = (d - mid) / (half + 0.2), u = ((s + (far ? -1 : 1) * (d - mid) * 0.7) / step) % 1; if (u < 0) u++;
        var z = 1 + 2 * Math.sqrt(1 - v * v) + 2 * Math.sin(Math.PI * u); if (q[2]) R.one(y, s, z, m); else R.one(s, y, z, m);
      });
    });
  }
  function both(R, how, f, a, b, c, d) { R[how](f, a, b, c, d); R[how](flip(f), a, b, c, d); }
  /** Something drawn once, not in all four corners */
  function alone(R, fn) { var p = R.put; R.put = function (x, y, z, m) { R.one(x, y, z, NAMES.indexOf(m)); }; fn(); R.put = p; }
  function one(R, f, wide, z) { alone(R, function () { R.leaf(f, wide, z, 'vine'); }); }
  function rose(R, cx, cy, k, single) {
    var go = function () {
      var i, a;
      for (i = 0; i < 5; i++) { a = i * 1.2566 - 0.5; R.dome(cx + Math.cos(a) * 6 * k, cy + Math.sin(a) * 6 * k, 5.4 * k, 6, 'rose', 4 * k + 0.6); }
      for (i = 0; i < 4; i++) { a = i * 1.5708 + 0.35; R.dome(cx + Math.cos(a) * 3.1 * k, cy + Math.sin(a) * 3.1 * k, 4 * k, 9.4, 'rose', 3.6 * k + 0.6); }
      R.stroke(spiral(cx, cy, 2.6 * k, 0.6, 1.2, 0.7), 1.1 * k, 0.8 * k, 14, 'rose');
    };
    if (single) alone(R, go); else go();
  }
  /** The middle of each side: at(fn(along, across) -> [height, stuff], reach), or each(cx, cy, upright) */
  function mids(R, fn, each) {
    var cx = (R.w - 1) / 2, cy = (R.h - 1) / 2;
    if (each) { each(Math.round(cx), 6, false); each(Math.round(cx), R.h - 7, false); each(6, Math.round(cy), true); each(R.w - 7, Math.round(cy), true); return; }
    fn(function (f, reach) {
      for (var v = 0; v <= 13; v++) for (var u = -reach - 1; u <= reach + 1; u++) {
        var x = Math.round(cx + u), y = Math.round(cy + u), q = f(x - cx, v), r = f(y - cy, v);
        if (q) { R.one(x, v, q[0], NAMES.indexOf(q[1])); R.one(x, R.h - 1 - v, q[0], NAMES.indexOf(q[1])); }
        if (r) { R.one(v, y, r[0], NAMES.indexOf(r[1])); R.one(R.w - 1 - v, y, r[0], NAMES.indexOf(r[1])); }
      }
    });
  }
  A.FRAMES = ['silver', 'gold', 'stone', 'moon', 'thorns'];
  var frames = {};
  A.frame = function (w, h, style) {
    if (!DRESS[style]) style = A.FRAMES[0];
    var key = w + 'x' + h + style; if (frames[key]) return frames[key];
    var R = new Relief(w, h); DRESS[style](R);
    return (frames[key] = R.canvas());
  };

  /** The cloth: slate blue weave, dark toward the edges, the castle and its moon worked into it */
  var cloths = {};
  A.cloth = function (w, h) {
    var night = FG.night ? FG.night() : null, key = w + 'x' + h + (night ? 'n' : ''); if (cloths[key]) return cloths[key];
    var c = FG.canvas(w, h), g = c.getContext('2d'), s = 1, nd = null;
    if (night) {                                        // covering the screen in whole pixels, the moon and towers in the middle
      s = Math.max(1, Math.ceil(Math.max(w / night.width, h / 232)));
      g.imageSmoothingEnabled = false;
      g.drawImage(night, Math.round((w - night.width * s) / 2) - 16 * s + 8 * s, Math.min(0, Math.round((h - 200 * s) / 2)), night.width * s, night.height * s);
      nd = g.getImageData(0, 0, w, h).data;
    }
    var im = g.createImageData(w, h), d = im.data, r = 12345, rnd = function () { r = (r * 1103515245 + 12345) & 0x7fffffff; return (r >> 8 & 255) / 255; }, col = [], x, y;
    for (x = 0; x < w; x++) col.push(rnd());
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var o = (y * w + x) * 4, e = Math.min(x, w - 1 - x, y, h - 1 - y), v = Math.min(1, e / 46), l = 0.42;
      if (nd) { l = (nd[o] * 0.3 + nd[o + 1] * 0.5 + nd[o + 2] * 0.2) / 255; l = 0.14 + 0.62 * Math.pow(l, 0.8); }
      l += (col[x] - 0.5) * 0.045 + (rnd() - 0.5) * 0.06;                                   // the weave
      l = Math.round(Math.max(0, l * (0.3 + 0.7 * v * (2 - v))) * 22) / 22;                  // a few flat steps, as on the DS
      d[o] = 6 + 88 * l; d[o + 1] = 16 + 132 * l; d[o + 2] = 30 + 146 * l; d[o + 3] = 255;
    }
    g.putImageData(im, 0, 0);
    return (cloths[key] = c);
  };

  /** The pull tab, after the DS Duals' own: brown leather, a gilded double edge, a gold arrow (left: shut, right: open) */
  var tabs = {};
  A.tab = function (w, h, open) {
    var key = w + 'x' + h + open; if (tabs[key]) return tabs[key];
    var c = FG.canvas(w, h), g = c.getContext('2d'), x, y, R = 5, i;
    var inside = function (px, py, n) { if (px < n || py < n || py >= h - n) return false; var q = R - Math.min(R, Math.max(0, n - 1)), ax = n + q - px - 0.5, ay = Math.max(n + q - py - 0.5, py + 0.5 - (h - n - q)); return ax <= 0 || ay <= 0 || ax * ax + ay * ay <= q * q; };
    var LE = ['#2a140a', '#44240f', '#5a3218', '#6a3c1e', '#6e4020', '#5e361a', '#4a2812', '#3a1e0e'];
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      if (!inside(x, y, 0)) continue;
      g.fillStyle = !inside(x, y, 1) ? '#e2b95a' : !inside(x, y, 2) ? '#2a140a' : !inside(x, y, 3) ? '#9a7428' : LE[Math.min(7, Math.floor(x / w * 8))]; g.fillRect(x, y, 1, 1);
    }
    var cx = (w >> 1) + 1, cy = h >> 1, k = Math.max(3, Math.round(w / 5));
    [Math.round(h * 0.22), h - 1 - Math.round(h * 0.22)].forEach(function (yy) { for (i = -2; i <= 2; i++) { g.fillStyle = i < 0 ? '#ffe08a' : '#c8962e'; g.fillRect(cx - (2 - Math.abs(i)), yy + i, 5 - 2 * Math.abs(i), 1); } });
    for (i = -k; i <= k; i++) { var n = k - Math.abs(i) + 1, x0 = open ? cx - (k >> 1) : cx + (k >> 1) - n + 1; g.fillStyle = '#2a140a'; g.fillRect(x0 - 1, cy + i, n + 2, 1); g.fillStyle = i < 0 ? '#ffe08a' : i ? '#c8962e' : '#f0c860'; g.fillRect(x0, cy + i, n, 1); }
    return (tabs[key] = c);
  };
  A.forget = function () { cloths = {}; };
  root.MapArt = A;
})(this);
