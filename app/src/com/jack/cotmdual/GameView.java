package com.jack.cotmdual;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.view.View;

/** Draws the GBA picture, plus the stone border in the space a 3:2 picture leaves on wider screens. */
final class GameView extends View {
    final Object lock = new Object();
    // 0.12: the emulation thread only hands over pixels (post). Bitmaps are written here on the UI thread, just before they're
    // drawn: Android's render thread reads a Bitmap on its own schedule, so writing one from the emulation thread could show
    // half a new frame. One picture per draw, oldest first, keeps the steps even (FrameQueue, from Shantae Dual).
    private final FrameQueue queue = new FrameQueue(Gba.WIDE_W * 160 * 2);
    private final Bitmap[] frames = new Bitmap[3];
    private int bmpIdx;
    Bitmap frame;                       // the picture drawn, under lock
    String aspect = "3:2";              // "3:2" (square pixels), "stretch"
    boolean bezels = true, hud = true, integer = false, showStats = false;
    MainActivity host;
    volatile String osd = "";
    volatile long osdUntil;
    RomGfx gfx;

    private final Paint pix = new Paint(), fill = new Paint();
    private final Rect src = new Rect();
    final RectF dst = new RectF();
    private final Matrix m = new Matrix();
    private int hudTick;
    private String hudArea = "", hudHp = "", hudMp = "", hudHearts = "", hudTime = "";
    private boolean hudInGame;

    GameView(Context c) {
        super(c);
        pix.setFilterBitmap(false);
        pix.setDither(false);
        setBackgroundColor(0xFF000000);
    }

    /** LOOKS (0.7): LookView, under this view, draws the picture; this leaves its place open and draws the rest over it. */
    private volatile boolean look;
    private volatile int lookW, lookH, lookTick;
    void setLook(boolean on) {
        if (look == on) return;
        look = on; lookW = lookH = 0;
        setBackgroundColor(on ? 0 : 0xFF000000);
        synchronized (lock) { queue.clear(); if (frame != null) { lookW = frame.getWidth(); lookH = frame.getHeight(); } }
        invalidate();
    }

    /** The emulation thread's new picture: px is w x h RGB565. */
    void post(java.nio.ByteBuffer px, int w, int h) {
        if (look) {                      // only its size, and now and then a new drawing for what lies over it
            if (w != lookW || h != lookH || ++lookTick % 6 == 0) { lookW = w; lookH = h; postInvalidateOnAnimation(); }
            return;
        }
        synchronized (lock) { queue.put(px, w, h); }
        postInvalidateOnAnimation();
    }
    void clearFrame() {
        synchronized (lock) { frame = null; queue.clear(); lookW = lookH = 0; }
        postInvalidate();
    }
    /** Under lock, on the UI thread: the next picture into a bitmap the render thread isn't drawing from. */
    private void takePending() {
        FrameQueue.Slot q = queue.take();
        if (q == null) return;
        bmpIdx = (bmpIdx + 1) % 3;
        Bitmap b = frames[bmpIdx];
        if (b == null || b.getWidth() != q.w || b.getHeight() != q.h) b = frames[bmpIdx] = Bitmap.createBitmap(q.w, q.h, Bitmap.Config.RGB_565);
        q.pic.rewind(); b.copyPixelsFromBuffer(q.pic);
        frame = b;
        if (queue.waiting()) postInvalidateOnAnimation();
    }

    void layoutGame(int w, int h) {
        float W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        if (aspect.equals("stretch")) { dst.set(0, 0, W, H); return; }
        float dispW = w;
        float s = Math.min(W / dispW, H / (float) h);
        if (integer && s >= 1) s = (float) Math.floor(s);
        float gw = dispW * s, gh = h * s;
        float x = (W - gw) / 2f, y = (H - gh) / 2f;
        dst.set(Math.round(x), Math.round(y), Math.round(x + gw), Math.round(y + gh));
    }

    @Override protected void onDraw(Canvas c) {
        Bitmap f;
        synchronized (lock) {
            if (!look) takePending();
            f = look ? null : frame;
            int fw = look ? lookW : f == null ? 0 : f.getWidth(), fh = look ? lookH : f == null ? 0 : f.getHeight();
            if (fw <= 0 || fh <= 0) { c.drawColor(0xFF000000); return; }
            src.set(0, 0, fw, fh);
            layoutGame(fw, fh);
            float px = dst.height() / fh;
            if (look) { c.save(); c.clipRect(dst, android.graphics.Region.Op.DIFFERENCE); }
            drawBezels(c, px);
            if (look) c.restore();
            else c.drawBitmap(f, src, dst, pix);
        }
        drawStats(c);
        drawOver(c, dst.height() / 160f);
        drawCard(c, dst.height() / 160f);
        drawOsd(c);
    }

    // RetroAchievements' cards (Dual Playbook 13): an unlock, the set loaded, offline and back, one at a time for CARD_MS, at the foot
    // of the picture: a dark see-through card with a thin gold edge, the heading in blue, the title in the OSD's yellow (two lines at
    // most), the description in white (three), in the game's small letters (RomGfx; Ra.plain keeps RA's words to what it draws). RA's
    // badge, or the game's icon, at the card's left, 32 game pixels (RA's are 64), drawn smooth. 232 game pixels wide at most.
    static final long CARD_MS = 4500;
    private final java.util.ArrayDeque<String[]> cards = new java.util.ArrayDeque<String[]>();
    private String[] card;
    private long cardUntil;
    private final Paint cardFill = new Paint(), cardEdge = new Paint();
    { cardEdge.setStyle(Paint.Style.STROKE); }
    private Bitmap cardImg;
    private final RectF cardImgAt = new RectF();
    private final Paint cardImgPaint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);

    /** Any thread. At most 8 wait; more are dropped. image: a kept picture's path (Ra.imagePath), or null. */
    void showCard(String head, String title, String desc, String image) {
        synchronized (cards) {
            if (cards.size() < 8) cards.add(new String[] { Ra.plain(head), Ra.plain(title), Ra.plain(desc), image });
        }
        postInvalidate();
    }
    /** The card showing now (tests), or null. */
    String[] cardNow() { synchronized (cards) { return card != null && android.os.SystemClock.uptimeMillis() < cardUntil ? card : null; } }
    /** Leaving the game: cards still waiting aren't shown at the next one. */
    void dropCards() {
        synchronized (cards) { cards.clear(); card = null; cardUntil = 0; }
    }

    /** Words to lines at most maxW game pixels wide in the font's own widths (RomGfx.width; a longer word is cut), at
     *  most max lines, the last ending "..." if cut. */
    static java.util.List<String> wrapWidth(RomGfx g, String s, int maxW, int max) {
        java.util.List<String> out = new java.util.ArrayList<String>();
        String line = "";
        for (String w : s.trim().split(" ")) {
            if (w.isEmpty()) continue;
            while (g.width(w) > maxW) {   // a word wider than a line: as much as fits, then the rest
                if (!line.isEmpty()) { out.add(line); line = ""; }
                int n = 1;
                while (n < w.length() && g.width(w.substring(0, n + 1)) <= maxW) n++;
                out.add(w.substring(0, n));
                w = w.substring(n);
            }
            String t = line.isEmpty() ? w : line + " " + w;
            if (g.width(t) <= maxW) { line = t; continue; }
            out.add(line);
            line = w;
        }
        if (!line.isEmpty()) out.add(line);
        if (out.size() > max) {
            java.util.List<String> cut = new java.util.ArrayList<String>(out.subList(0, max));
            String last = cut.get(max - 1);
            while (!last.isEmpty() && g.width(last + "...") > maxW) last = last.substring(0, last.length() - 1);
            cut.set(max - 1, last.trim() + "...");
            return cut;
        }
        return out;
    }

    void drawCard(Canvas c, float px) {
        final GameView v = this;
        long now = android.os.SystemClock.uptimeMillis();
        String[] k;
        Bitmap img;
        synchronized (cards) {
            if (card == null || now >= cardUntil) {
                card = cards.poll();
                if (cardImg != null) { cardImg.recycle(); cardImg = null; }
                if (card == null) return;
                cardUntil = now + CARD_MS;
                if (card[3] != null) {   // decoded once per card; a file that won't decode: no picture
                    try { cardImg = android.graphics.BitmapFactory.decodeFile(card[3]); } catch (Throwable e) { cardImg = null; }
                }
            }
            k = card;
            img = cardImg;
            v.postInvalidateDelayed(cardUntil - now + 20);   // gone (or the next one up) even while no frame comes
            if (gfx == null || !gfx.ready() || v.dst.height() <= 0 || px <= 0) return;
            float w = Math.min(v.getWidth() - 8 * px, 232 * px), pad = 5 * px, step = 9 * px;
            float is = img != null ? 32 * px : 0, gap = img != null ? 5 * px : 0;
            int tw = Math.max(40, (int) ((w - 2 * pad - is - gap) / px));
            java.util.List<String> head = wrapWidth(gfx, k[0], tw, 1), title = wrapWidth(gfx, k[1], tw, 2),
                    desc = wrapWidth(gfx, k[2], tw, 3);
            float th = (head.size() + title.size() + desc.size()) * step - 2 * px;
            float h = 2 * pad + Math.max(th, is);
            float left = (v.dst.left + v.dst.right) / 2f - w / 2f, top = v.dst.bottom - 4 * px - h;
            left = Math.max(4 * px, Math.min(left, v.getWidth() - 4 * px - w));
            top = Math.max(4 * px, top);
            cardFill.setColor(0xE0081028);
            c.drawRect(left, top, left + w, top + h, cardFill);
            cardEdge.setColor(0xFFF8C848);
            cardEdge.setStrokeWidth(Math.max(1f, px));
            c.drawRect(left + px / 2, top + px / 2, left + w - px / 2, top + h - px / 2, cardEdge);
            if (img != null) {
                cardImgAt.set(left + pad, top + pad, left + pad + is, top + pad + is);
                c.drawBitmap(img, null, cardImgAt, cardImgPaint);
            }
            float x = left + pad + is + gap, y = top + pad;
            for (String s : head) { gfx.text(c, s, x, y, px, 0xFF9CB5FF); y += step; }
            for (String s : title) { gfx.text(c, s, x, y, px, 0xFFF8E038); y += step; }
            for (String s : desc) { gfx.text(c, s, x, y, px, 0xFFF8F8F8); y += step; }
        }
    }

    private void drawStats(Canvas c) {
        if (showStats && host != null && host.emu != null) {
            float spx = Math.max(1, getHeight() / 200f);
            fill.setColor(0xB0000000);
            String st = host.emu.stats;
            c.drawRect(0, 0, ((gfx != null ? gfx.width(st) : 0) + 4) * spx, 11 * spx, fill);
            if (gfx != null && gfx.ready()) gfx.text(c, st, 2 * spx, 2 * spx, spx, 0xFF58F898);
        }
    }

    /** Short message centred near the top of the picture. */
    void showOsd(String text) { osd = text; osdUntil = System.currentTimeMillis() + 1500; postInvalidate(); }
    private void drawOsd(Canvas c) {
        if (System.currentTimeMillis() >= osdUntil || gfx == null || !gfx.ready()) return;
        float spx = Math.max(1, Math.round(getHeight() / 180f));
        String t = osd;
        float tw = (gfx.width(t) + 8) * spx, x = (getWidth() - tw) / 2f, y = dst.top + 12 * spx;
        fill.setColor(0xC0000000);
        c.drawRect(x, y, x + tw, y + 12 * spx, fill);
        gfx.text(c, t, x + 4 * spx, y + 2 * spx, spx, 0xFFF8E038);
    }

    // The standard border (0.3): the DS Castlevania Duals' stone with a gold line against the picture, the same on every screen. Until 0.2 it took
    // its texture and line from the room's own tiles, which could turn it bright green (seen at a game over).
    static final int GOLD = 0xFFC8A860;
    private Bitmap stone;
    private int stoneX, stoneY, stoneW, stoneH, stoneFW, stoneFH;
    private void drawBezels(Canvas c, float px) {
        c.drawColor(0xFF000000);
        if (!bezels || px <= 0 || !(dst.left > 2 * px || dst.top > 2 * px)) return;
        int l = Math.max(0, (int) Math.ceil(dst.left / px)), t = Math.max(0, (int) Math.ceil(dst.top / px)), fw = src.width(), fh = src.height(), w = fw + 2 * l + 1, h = fh + 2 * t + 1;
        if (stone == null || stoneX != l || stoneY != t || stoneW != w || stoneH != h || stoneFW != fw || stoneFH != fh) {
            if ((long) w * h > 4000000L) return;
            int[] p = new int[w * h];
            Native.stone(p, w, h, l, t, fw, fh);
            stone = Bitmap.createBitmap(p, w, h, Bitmap.Config.ARGB_8888);
            stoneX = l; stoneY = t; stoneW = w; stoneH = h; stoneFW = fw; stoneFH = fh;
        }
        m.reset();
        m.setScale(dst.width() / fw, px);
        m.postTranslate(dst.left - l * dst.width() / fw, dst.top - t * px);
        c.drawBitmap(stone, m, pix);
        if (hud && gfx != null && gfx.ready() && dst.left > 50 * px) drawHud(c, px, GOLD);
    }

    /** Compact status in the side borders, used when there is no Link screen. */
    private void drawHud(Canvas c, float px, int accent) {
        if (hudTick++ % 10 == 0) readHud();
        if (!hudInGame) return;
        float cx = dst.left / 2f, y = dst.top + 20 * px;
        center(c, hudArea, cx, y, px, accent);
        center(c, hudTime, cx, y + 12 * px, px, 0xFFF8F8F8);
        float rx = dst.right + (getWidth() - dst.right) / 2f;
        center(c, hudHp, rx, y, px, 0xFFFF7B84);
        center(c, hudMp, rx, y + 12 * px, px, 0xFF9CB5FF);
        center(c, hudHearts, rx, y + 24 * px, px, 0xFFFFFFFF);
    }
    private void center(Canvas c, String s, float cx, float y, float px, int color) {
        gfx.text(c, s, cx - gfx.width(s) * px / 2f, y, px, color);
    }

    private void readHud() {
        hudInGame = Gba.inGame();
        if (!hudInGame) return;
        int a = Native.peek(Gba.AREA);
        hudArea = a < Gba.STR_AREAS.length ? gfx.str(Gba.STR_AREAS[a]) : "";
        hudHp = "HP " + Gba.u16(Gba.HP) + "/" + Gba.u16(Gba.HP_MAX);
        hudMp = "MP " + Gba.u16(Gba.MP) + "/" + Gba.u16(Gba.MP_MAX);
        hudHearts = "Hearts " + Gba.u16(Gba.HEARTS);
        int t = Gba.u32(Gba.TIMER) / 60, m = t / 60 % 60, s = t % 60;
        hudTime = t / 3600 + ":" + (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
    }

    // Over the picture (SETTINGS > Picture): the boss's HP along the foot, and the drop being tracked in the top right corner. Read by the
    // emulation thread (Emu.readOver) a few times a second.
    volatile int[] over;
    volatile int overBosses;
    boolean bossBars = true, trackPin = true;
    private String pinName = ""; private int pinItem = -1;
    private void drawOver(Canvas c, float px) {
        int[] o = over;
        if (o == null || gfx == null || !gfx.ready() || px <= 0) return;
        if (trackPin && o[1] > 0) {
            if (pinItem != o[1]) { pinItem = o[1]; pinName = gfx.item(o[1]); }
            String s = pinName + (o[4] >= 0 ? ": got one" : ": " + o[2] + (o[2] == 1 ? " kill" : " kills"));
            float w = (gfx.width(s) + 6) * px, x = dst.right - w - 3 * px, y = dst.top + 3 * px;
            fill.setColor(0x90000000);
            c.drawRect(x, y, x + w, y + 11 * px, fill);
            gfx.text(c, s, x + 3 * px, y + 2 * px, px, o[4] >= 0 ? 0xFFFFD64A : 0xFFFFFFFF);
        }
        if (!bossBars) return;
        float wide = 120;                                             // as wide as the longest name and its number need (0.19: Dragon Zombies ran into 1400/1400), all bars alike
        for (int i = 0, n = overBosses; i < n; i++) if (o[6 + i * 3] > 0) wide = Math.max(wide, gfx.width(Gba.bossName(o[5 + i * 3])) + 8 + gfx.width(o[7 + i * 3] + "/" + o[7 + i * 3]));
        for (int i = 0, n = overBosses; i < n; i++) {
            int hp = o[6 + i * 3], full = Math.max(1, o[7 + i * 3]);
            if (hp <= 0) continue;
            float w = wide * px, x = (dst.left + dst.right) / 2f - w / 2f, y = dst.bottom - (10 + i * 17) * px;
            String name = Gba.bossName(o[5 + i * 3]), num = hp + "/" + full;
            fill.setColor(0x90000000);
            c.drawRect(x - 2 * px, y - 10 * px, x + w + 2 * px, y + 6 * px, fill);
            gfx.text(c, name, x, y - 8 * px, px, 0xFFFFFFFF);
            gfx.text(c, num, x + w - gfx.width(num) * px, y - 8 * px, px, 0xFFADB5DE);
            fill.setColor(0xFF29314A);
            c.drawRect(x, y + px, x + w, y + 4 * px, fill);
            fill.setColor(0xFFE73131);
            c.drawRect(x, y + px, x + Math.max(px, w * hp / full), y + 4 * px, fill);
        }
    }
}
