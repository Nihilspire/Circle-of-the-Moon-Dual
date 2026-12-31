/* mapart.js - the map screen's dress, after the DS Castlevanias' map screens (0.2): a frame of thin openwork in one of four styles (0.19), a dark cloth with the castle under
 * the moon in it, the LINK panel's leather pull tab. The frame, the cloth and the tab are drawn here: Circle of the Moon has no such border of its
 * own. The castle is the game's own story picture, read from the player's ROM (cotmgfx.js, FG.night), tinted to the cloth. */
(function (root) {
  'use strict';
  var A = {}, FG = root.FG;
  // the DS map's own colours: plum rooms, white walls, red saves, orange warps
  A.MAP = { room: '#a04080', wall: '#f8f8f8', save: '#f80000', warp: '#f88000', dark: { room: '#3c4860', save: '#701820', warp: '#74481c' } };

  // ---- the frames (0.19): thin openwork, as the DS games' are, in motifs of the app's own. A pen draws tapering metal wire, lit from the top left,
  // mirrored into the four corners; each frame gives back the shade that lies on the cloth under the map
  A.INSET = 13;        // the frame's band
  A.CORNER = 38;       // how far a corner's piece reaches along each side
  var INK = {                                                   // dark to light
    ivory: ['#10160e', '#2e3624', '#5c6040', '#949468', '#ccc898', '#f8f4d0'],
    steel: ['#081220', '#1c3050', '#34507c', '#5474a4', '#84a4cc', '#cce0f4'],
    pewter: ['#101410', '#30362f', '#565e55', '#889086', '#b8beb2', '#f0f2ea'],
    iron: ['#0c0c12', '#24262e', '#44464f', '#6c6e78', '#9c9ea8', '#d8dae0'],
    gold: ['#1c0e04', '#4c2c0c', '#8c5c1c', '#c4902c', '#ecc860', '#fff6c0'],
    wine: ['#14040a', '#380a16', '#6c1424', '#a82438', '#dc5060', '#ffc0b8'],
    web: ['#060c18', '#0c1a30', '#14263f', '#1c3452', '#244064', '#2c4c74']
  }, OUT = '#04070c';
  function Pen(w, h) { this.w = w; this.h = h; this.c = new Array(w * h); this.four = true; }
  Pen.prototype = {
    spots: function (x, y) { var X = this.w - 1 - x, Y = this.h - 1 - y; return this.four ? [[x, y, 1, 1], [X, y, -1, 1], [x, Y, 1, -1], [X, Y, -1, -1]] : [[x, y, 1, 1]]; },
    /** a wire along f(t), r(t) its half width; what it crosses is parted by a dark line */
    wire: function (f, r, ink, o) {
      o = o || {}; var S = this, N = o.n || 160, best = {}, halo = {}, rr = typeof r === 'function' ? r : function () { return r; };
      for (var i = 0; i <= N; i++) {
        var t = i / N, p = f(t), R = rr(t); if (R <= 0) continue;
        S.spots(p[0], p[1]).forEach(function (q) {
          var a = R + 1.3;
          for (var y = Math.floor(q[1] - a); y <= q[1] + a; y++) for (var x = Math.floor(q[0] - a); x <= q[0] + a; x++) {
            if (x < 0 || y < 0 || x >= S.w || y >= S.h) continue;
            var dx = x - q[0], dy = y - q[1], d = Math.hypot(dx, dy), k = y * S.w + x, e = R - d;
            if (e > -0.32) { if (!best[k] || e > best[k][0]) best[k] = [e, Math.max(0, Math.min(5, Math.round((o.tone == null ? 2.1 : o.tone) + (Math.min(R, 1.9) - 0.9) * (o.sink || 1.1) + 0.7 - (dx * 0.6 + dy * 0.8) / Math.max(R, 0.9) * (o.cut || 1.8))))]; }
            else if (o.part !== false && t > 0.08 && t < 0.92 && e > -1.25) halo[k] = 1;
          }
        });
      }
      for (var k in halo) if (!best[k] && S.c[k]) S.c[k] = OUT;
      for (k in best) S.c[k] = INK[ink][best[k][1]];
    },
    blob: function (x, y, r, ink, tone) { this.wire(function () { return [x, y]; }, r, ink, { n: 0, tone: tone, part: false }); },
    /** fills a shape given as points, flat */
    fill: function (pts, ink, tone) {
      var S = this, xs = pts.map(function (p) { return p[0]; }), ys = pts.map(function (p) { return p[1]; });
      for (var y = Math.floor(Math.min.apply(0, ys)); y <= Math.max.apply(0, ys); y++) for (var x = Math.floor(Math.min.apply(0, xs)); x <= Math.max.apply(0, xs); x++) {
        var in_ = false; for (var i = 0, j = pts.length - 1; i < pts.length; j = i++) if ((pts[i][1] > y) !== (pts[j][1] > y) && x < (pts[j][0] - pts[i][0]) * (y - pts[i][1]) / (pts[j][1] - pts[i][1]) + pts[i][0]) in_ = !in_;
        if (in_) S.spots(x, y).forEach(function (q) { if (q[0] >= 0 && q[1] >= 0 && q[0] < S.w && q[1] < S.h && !S.c[q[1] * S.w + q[0]]) S.c[q[1] * S.w + q[0]] = INK[ink][tone]; });
      }
    },
    canvas: function () {
      var c = FG.canvas(this.w, this.h), g = c.getContext('2d'), w = this.w, h = this.h, S = this, at = function (x, y) { return x >= 0 && y >= 0 && x < w && y < h && S.c[y * w + x] && S.c[y * w + x] !== OUT; };
      for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
        var v = S.c[y * w + x];
        if (v) g.fillStyle = v; else if (at(x - 1, y) || at(x + 1, y) || at(x, y - 1) || at(x, y + 1)) g.fillStyle = OUT; else if (at(x - 1, y - 1)) g.fillStyle = 'rgba(4,7,12,.6)'; else continue;
        g.fillRect(x, y, 1, 1);
      }
      return c;
    }
  };
  function bez(a, b, c, d) { return function (t) { var u = 1 - t, k = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t]; return [a[0] * k[0] + b[0] * k[1] + c[0] * k[2] + d[0] * k[3], a[1] * k[0] + b[1] * k[1] + c[1] * k[2] + d[1] * k[3]]; }; }
  function curl(cx, cy, r, a0, turns) { return function (t) { var a = a0 + turns * 2 * Math.PI * t, q = r * (1 - 0.78 * t); return [cx + Math.cos(a) * q, cy + Math.sin(a) * q]; }; }
  function swell(lo, hi) { return function (t) { return lo + (hi - lo) * Math.sin(Math.PI * t); }; }
  function taper(a, b) { return function (t) { return a + (b - a) * t; }; }
  function turn(f) { return function (t) { var p = f(t); return [p[1], p[0]]; }; }
  /** both sides that meet in a corner: draw(side, length to the middle, along(f)): f gives [along, across] */
  function sides(P, draw) { [[P.w, false], [P.h, true]].forEach(function (q) { draw((q[0] - 1) / 2, function (f) { return q[1] ? turn(f) : f; }); }); }

  /** the cloth burnt away to black at the edge, round at the corners */
  function burnt(depth, col) {
    return function (g, w, h) {
      var im = g.createImageData(w, h), d = im.data, r = 777;
      for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
        r = (r * 1103515245 + 12345) & 0x7fffffff; var n = (r >> 9 & 255) / 255, X = Math.min(x, w - 1 - x), Y = Math.min(y, h - 1 - y), R = 34, e = X < R && Y < R ? R - Math.hypot(R - X, R - Y) : Math.min(X, Y), a = 1 - Math.max(0, Math.min(1, (e - 5 + (n - 0.5) * 5 + Math.sin(x * 0.21) * 1.2 + Math.sin(y * 0.17) * 1.2) / depth));
        var o = (y * w + x) * 4; d[o] = col[0]; d[o + 1] = col[1]; d[o + 2] = col[2]; d[o + 3] = 255 * Math.round(a * a * (3 - 2 * a) * 8) / 8;
      }
      g.putImageData(im, 0, 0);
    };
  }
  function strip(n, col) { return function (g, w, h) { g.fillStyle = col; g.fillRect(0, 0, w, n); g.fillRect(0, h - n, w, n); g.fillRect(0, 0, n, h); g.fillRect(w - n, 0, n, h); }; }

  var DRESS = {
    /** scrollwork: ivory tendrils that run out before the corners, a shell in the middle of each side */
    scroll: function (P) {
      sides(P, function (mid, on) {
        var a = 27, end = mid - 9, n = Math.max(1, Math.round((end - a) / 40)), L = (end - a) / n;
        for (var k = 0; k < n; k++) {
          var s = a + k * L, u = L / 40;
          P.wire(on(bez([s, 8.5], [s + 13 * u, -1], [s + 24 * u, 1.5], [s + L, 8])), swell(0.5, 1.5), 'ivory', { tone: 2.4, sink: 2.4 });
          P.wire(on(curl(s + 25 * u, 8.6, 3.7, -1.9, 1.05)), taper(1.35, 0.6), 'ivory', { tone: 2.5, sink: 2.2 });                       // its curl, hanging in
          P.wire(on(bez([s + 14 * u, 3.6], [s + 15 * u, 7], [s + 11 * u, 9], [s + 8 * u, 11])), taper(1.3, 0.35), 'ivory', { tone: 2.7, sink: 2.4 });       // a leaf
          P.wire(on(bez([s + 30 * u, 4.2], [s + 33 * u, 1], [s + 37 * u, 1], [s + 39 * u, 2.8])), taper(1.1, 0.4), 'ivory', { tone: 2.6, sink: 2.4 });
        }
        P.wire(on(curl(a + 0.5, 5.2, 3.6, 1.4, 1.0)), taper(1.3, 0.6), 'ivory', { tone: 2.9, sink: 2.4 });                               // the loose end by the corner
        P.wire(on(bez([a - 3, 4], [a - 7, 2], [a - 10, 4], [a - 13, 2.5])), taper(0.9, 0.3), 'ivory');
        for (var q = -3; q <= 0; q++) { var v = q * 0.42; P.wire(on(bez([mid + v * 2, 2], [mid + Math.sin(v) * 6, 5], [mid + Math.sin(v) * 10, 8], [mid + Math.sin(v) * 12, 3 + Math.cos(v) * 9.4])), taper(0.6, 1.35), 'ivory', { tone: q ? 2.7 : 3.4, sink: 2, cut: 2.2 }); }
        P.wire(on(curl(mid - 9.5, 3.8, 2.8, 0.4, -0.95)), taper(1.2, 0.6), 'ivory', { tone: 2.8, sink: 2.4 });
        P.blob.apply(P, on(function () { return [mid, 2.2]; })(0).concat([1.7, 'ivory', 3.2]));
      });
      return burnt(15, [4, 7, 9]);
    },
    /** braid: two wires wound round each other; in each corner a bat's wings spread round a crescent moon */
    bat: function (P) {
      sides(P, function (mid, on) {
        var a = 29, n = Math.max(2, Math.round((mid - a) / 15)), L = (mid - a) / n;                             // n crossings, the middle one shared with the far half
        var part = function (k, s) { return on(function (t) { return [a + (k + t) * L, 4.6 + s * 2.7 * Math.sin(Math.PI * t) * (k % 2 ? -1 : 1)]; }); };
        for (var k = 0; k < n; k++) { P.wire(part(k, 1), 0.85, 'steel', { tone: 1.7, n: 70 }); }
        for (k = 0; k < n; k++) { P.wire(part(k, -1), 0.95, 'steel', { tone: 2.9, n: 70 }); }
        P.wire(on(function (t) { return [27.5 + t * 1.8, 4.6]; }), 2.4, 'steel', { n: 8 });                          // the collar where the braid leaves the wing
      });
      var ribs = [[42, 9, 24, -4], [37.5, 17.5, 25, 1], [28.5, 26.5, 22, 10]], tip = function (r, s) { return s ? [r[1], r[0]] : [r[0], r[1]]; };
      [0, 1].forEach(function (s) {
        var w = s ? turn : function (f) { return f; }, pts = [[5, 5]], arm = [];
        ribs.forEach(function (r, i) {
          arm.push(bez([5, 5], [12, 3 + i * 3], [r[2], r[3] + 2], [r[0], r[1]]));
        });
        for (var i = 0; i < 2; i++) {                                                                           // the skin between two fingers, scalloped
          var poly = [], t; for (t = 0; t <= 1; t += 0.1) poly.push(arm[i](t)); var A = arm[i](1), B = arm[i + 1](1), M = [(A[0] + B[0]) / 2 - 9, (A[1] + B[1]) / 2 - 3];
          for (t = 0.1; t < 1; t += 0.1) poly.push([A[0] * (1 - t) * (1 - t) + 2 * M[0] * t * (1 - t) + B[0] * t * t, A[1] * (1 - t) * (1 - t) + 2 * M[1] * t * (1 - t) + B[1] * t * t]);
          for (t = 1; t >= 0; t -= 0.1) poly.push(arm[i + 1](t));
          P.fill(s ? poly.map(function (p) { return [p[1], p[0]]; }) : poly, 'web', 5 - i);
        }
        arm.forEach(function (f, i) { P.wire(w(f), taper(1.35, 0.4), 'steel', { tone: 3 - i * 0.2, sink: 1.6 }); });
      });
      for (var y = 5; y < 27; y++) for (var x = 5; x < 27; x++) { var r = Math.hypot(x - 13.5, y - 13.5), q = Math.hypot(x - 16, y - 16); if (r <= 7.2 && q > 5.5) { var e = Math.min(7.2 - r, q - 5.5); P.spots(x, y).forEach(function (o) { P.c[o[1] * P.w + o[0]] = INK.ivory[e < 0.7 ? 3 : e < 1.7 ? 4 : 5]; }); } else if (r <= 8.3) P.spots(x, y).forEach(function (o) { P.c[o[1] * P.w + o[0]] = OUT; }); }
      P.blob(4.6, 4.6, 3.2, 'steel', 2); P.blob(4.6, 4.6, 1.2, 'steel', 0);
      return strip(10, 'rgba(8,20,36,.72)');
    },
    /** pewter: a spike of leaves out of each corner, a beaded rod in the middle of each side */
    pewter: function (P) {
      sides(P, function (mid, on) {
        P.wire(on(function (t) { return [30 + t * (mid - 30), 5]; }), 0.42, 'pewter', { tone: 0.6, n: 400 });
        var spear = function (R) { return function (t) { return 0.3 + R * (t < 0.28 ? t / 0.28 : (1 - t) / 0.72); }; };
        P.wire(on(bez([18, 5], [26, 5.6], [33, 4.6], [42, 5])), spear(1.7), 'pewter', { tone: 2.2, cut: 2.3 });
        [[20, 1, 11, 1.7], [18, -1, 10, 1.4], [11, 1, 13, 2.2], [10, -1, 11, 1.7], [4, 1, 13, 2.5]].forEach(function (q) {
          P.wire(on(bez([q[0], 5 + q[1] * 0.4], [q[0] + q[2] * 0.4, 5 + q[1] * 1.2], [q[0] + q[2] * 0.7, 5 + q[1] * 2.6], [q[0] + q[2], 5 + q[1] * (q[1] > 0 ? 5.2 : 4)])), spear(q[3]), 'pewter', { tone: 2.1, cut: 2.4 });
        });
        var half = Math.min(34, (mid - 40) * 0.8), n = Math.floor(half / 4);
        for (var k = n; k >= 0; k--) { var e = 1 - k / (n + 1); P.blob.apply(P, on(function () { return [mid - k * 4, 5]; })(0).concat([k % 2 ? 0.9 : 1.1 + 1.15 * e, 'pewter', 2.2])); }
        P.wire(on(function (t) { return [mid - half - 5 + t * 5, 5]; }), taper(0.4, 1.1), 'pewter');
        P.blob.apply(P, on(function () { return [mid, 5]; })(0).concat([3.4, 'pewter', 1.6])); P.blob.apply(P, on(function () { return [mid, 5]; })(0).concat([1.9, 'wine', 2.2]));
      });
      P.wire(bez([4, 4], [10, 10], [15, 13], [23, 23]), function (t) { return 0.3 + 3.1 * (t < 0.35 ? t / 0.35 : (1 - t) / 0.65); }, 'pewter', { tone: 2.1, cut: 2.6 });
      P.wire(bez([8, 8], [12, 12], [15, 15], [20, 20]), 0.4, 'pewter', { tone: 4, part: false, sink: 0 });
      P.blob(4.5, 4.5, 3.9, 'pewter', 2.2); P.blob(4.5, 4.5, 1.9, 'wine', 2.4);
      return burnt(9, [6, 8, 14]);
    },
    /** chain: iron links, face and edge by turns, hung from a gold crescent in each corner */
    chain: function (P) {
      sides(P, function (mid, on) {
        var a = 27, n = Math.max(3, Math.round((mid - a) / 14)), L = (mid - a) / n;
        for (var k = 0; k <= n; k++) { var c = a + k * L; P.wire(on(function (t) { var q = t * 2 * Math.PI; return [c + Math.cos(q) * L * 0.37, 5 + Math.sin(q) * 3.3]; }), 0.9, 'iron', { tone: 2.5, part: false, cut: 2.3 }); }
        for (k = 0; k < n; k++) { c = a + (k + 0.5) * L; P.wire(on(function (t) { return [c - L * 0.25 + t * L * 0.5, 5]; }), 1, 'iron', { tone: 2.8 }); }
        P.wire(on(function (t) { return [20 + t * 5, 5]; }), 1.1, 'iron', { tone: 2.4 });
      });
      for (var y = 0; y < 27; y++) for (var x = 0; x < 27; x++) {
        var r = Math.hypot(x - 12.5, y - 12.5), q = Math.hypot(x - 16.2, y - 16.2);
        if (r <= 11.6 && q > 8.6) { (function (x, y, e) { P.spots(x, y).forEach(function (o) { var lit = -((o[0] - (o[2] > 0 ? 12.5 : P.w - 13.5)) * 0.6 + (o[1] - (o[3] > 0 ? 12.5 : P.h - 13.5)) * 0.8) / 11.6; P.c[o[1] * P.w + o[0]] = INK.gold[Math.max(1, Math.min(5, Math.round(2.6 + Math.min(e, 2.4) * 0.7 + lit * 1.5)))]; }); })(x, y, Math.min(11.6 - r, q - 8.6)); }
        else if (r <= 12.7 && q > 7.4) P.spots(x, y).forEach(function (o) { P.c[o[1] * P.w + o[0]] = OUT; });
      }
      P.four = false;                                                                                            // a small cross in its lap, upright in all four
      [[17, 12], [P.w - 18, 12], [17, P.h - 23], [P.w - 18, P.h - 23]].forEach(function (c) {
        P.wire(function (t) { return [c[0], c[1] - 0.5 + t * 11]; }, 0.95, 'gold', { tone: 2.6 }); P.wire(function (t) { return [c[0] - 3.6 + t * 7.2, c[1] + 3.2]; }, 0.95, 'gold', { tone: 2.6, part: false }); P.blob(c[0], c[1] + 3.2, 1.5, 'wine', 2.8);
      });
      P.four = true;
      return strip(10, 'rgba(6,8,14,.6)');
    }
  };
  A.FRAMES = ['chain', 'scroll', 'bat', 'pewter'];               // the first is the default, and what an unknown name gets (a border of before 0.19)
  var frames = {};
  function made(w, h, style) {
    if (!DRESS[style]) style = A.FRAMES[0];
    var key = w + 'x' + h + style; if (frames[key]) return frames[key];
    var P = new Pen(w, h), dim = DRESS[style](P), c = FG.canvas(w, h); dim(c.getContext('2d'), w, h);
    return (frames[key] = { ink: P.canvas(), shade: c });
  }
  A.frame = function (w, h, style) { return made(w, h, style).ink; };
  /** what lies on the cloth, under the map: the frame's dark bed */
  A.shade = function (w, h, style) { return made(w, h, style).shade; };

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
