package com.jack.cotmdual;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;

import java.io.File;
import java.io.FileInputStream;

/** What the Java side draws from the player's own ROM (nothing from the game ships in the APK): the game's small letters, 7 pixels
 *  tall, and its names. The same as assets/link/cotmgfx.js, which has the pages' side. */
final class RomGfx {
    static final int GH = 7;
    byte[] rom;
    private final Bitmap[] glyphs = new Bitmap[128];
    private final int[] widths = new int[128];
    private final Paint paint = new Paint();
    private final Rect src = new Rect(), dst = new Rect();
    /** The game's character codes from 0x28 on. */
    private static final String CH = "eatorinslhdcu.mwpgfybkAvHSMICDRT?W!P,BEG+'NY()Fx-[]><^_LUqj20zKO%51J3XVZ/48&";

    boolean load(File f) {
        try {
            if (!f.exists()) return false;
            byte[] b = new byte[(int) f.length()];
            FileInputStream in = new FileInputStream(f);
            int n = 0; while (n < b.length) { int r = in.read(b, n, b.length - n); if (r < 0) break; n += r; }
            in.close();
            if (b.length != 0x800000) return false;
            rom = b;
            for (int i = 0; i < CH.length(); i++) {
                int g = u32(Gba.ROM_FONT + i * 4) - 0x08000000;
                if (g < 0 || g + 8 > rom.length) { rom = null; return false; }
                boolean[][] on = new boolean[GH][8];
                for (int y = 0; y < GH; y++) for (int x = 0; x < 8; x++) on[y][x] = (rom[g + y + 1] >> (7 - (x ^ 1)) & 1) != 0;
                glyph(CH.charAt(i), on);
            }
            for (int i = 0; i < HAND.length; i += 2) {
                String[] r = HAND[i + 1].split("\\|");
                boolean[][] on = new boolean[GH][8];
                for (int y = 0; y < GH; y++) for (int x = 0; x < r[y].length(); x++) on[y][x] = r[y].charAt(x) == '1';
                glyph(HAND[i].charAt(0), on);
            }
            paint.setFilterBitmap(false);
            return true;
        } catch (Exception e) { rom = null; return false; }
    }
    boolean ready() { return rom != null; }

    private int u32(int o) { return (rom[o] & 255) | (rom[o + 1] & 255) << 8 | (rom[o + 2] & 255) << 16 | (rom[o + 3] & 255) << 24; }

    private void glyph(char c, boolean[][] on) {
        int l = 8, r = -1;
        for (int y = 0; y < GH; y++) for (int x = 0; x < 8; x++) if (on[y][x]) { if (x < l) l = x; if (x > r) r = x; }
        if (r < 0) { glyphs[c] = null; widths[c] = 3; return; }
        Bitmap bm = Bitmap.createBitmap(r - l + 1, GH, Bitmap.Config.ARGB_8888);
        for (int y = 0; y < GH; y++) for (int x = l; x <= r; x++) if (on[y][x]) bm.setPixel(x - l, y, 0xFFFFFFFF);
        glyphs[c] = bm;
        widths[c] = r - l + 1;
    }

    /** The marks the game's font hasn't got (or draws oddly), in its style: cotmgfx.js's HAND. Seven rows each, split by '|'. */
    static final String[] HAND = {
            "6", "01110|10001|10000|11110|10001|10001|01110",
            "7", "11111|10001|00010|00010|00100|00100|00100",
            "9", "01110|10001|10001|01111|00001|10001|01110",
            "Q", "01110|10001|10001|10001|10101|10010|01101",
            "V", "10001|10001|10001|10001|01010|01010|00100",
            ":", "0|1|0|0|0|1|0",
            ";", "00|01|00|00|01|01|10",
            "=", "0000|0000|1111|0000|1111|0000|0000",
            "*", "00000|10101|01110|11111|01110|10101|00000",
            "#", "01010|11111|01010|01010|01010|11111|01010",
            "\"", "101|101|000|000|000|000|000",
            "!", "1|1|1|1|1|0|1",
            ".", "0|0|0|0|0|0|1",
            ",", "00|00|00|00|01|01|10",
            "'", "1|1|0|0|0|0|0",
            "|", "1|1|1|1|1|1|1",
            "I", "111|010|010|010|010|010|111",
            "&", "01100|10010|10100|01000|10101|10010|01101",
            ">", "1000|1100|1110|1111|1110|1100|1000",
            "<", "0001|0011|0111|1111|0111|0011|0001",
            "^", "0000000|0001000|0011100|0111110|1111111|0000000|0000000",
            "_", "0000000|1111111|0111110|0011100|0001000|0000000|0000000",
    };

    /** A line of the game's text (RAM-MAP.md: strings). */
    String str(int n) {
        if (rom == null) return "";
        int p = u32(Gba.ROM_STRINGS + n * 4) - 0x08000000;
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < 200 && p >= 0 && p + i < rom.length && rom[p + i] != 0; i++) {
            int c = rom[p + i] & 255;
            if (c >= 0x28 && c - 0x28 < CH.length()) s.append(CH.charAt(c - 0x28));
            else if (c == 0x26 || c == 0x27 || c == 9) s.append(' ');
            else if (c == 0x1D || c == 0x0E) i++;
        }
        return s.toString().replaceAll(" +", " ").trim();
    }
    /** 1-40 worn, 41-54 used, 55-64 attribute cards, 65-74 action cards */
    String item(int id) {
        if (id < 1 || id > 74) return "";
        return id < 55 ? str(Gba.STR_ITEMS + id) : str(515 + id).replaceAll("^.*Received ", "").replaceAll(" Card.*$", "") + " card";
    }

    /** Width of a string in GBA pixels. */
    int width(String s) {
        int w = 0;
        for (int i = 0; i < s.length(); i++) { char ch = s.charAt(i); w += (ch < 128 && widths[ch] > 0 ? widths[ch] : 3) + 1; }
        return Math.max(0, w - 1);
    }

    /** Draws text; px is the size of one GBA pixel on screen. */
    void text(Canvas c, String s, float x, float y, float px, int color) {
        if (!ready()) return;
        paint.setColorFilter(new android.graphics.PorterDuffColorFilter(color, android.graphics.PorterDuff.Mode.MULTIPLY));
        float bx = x;
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch >= 128 || glyphs[ch] == null) { bx += 4 * px; continue; }
            src.set(0, 0, widths[ch], GH);
            dst.set(Math.round(bx), Math.round(y), Math.round(bx + widths[ch] * px), Math.round(y + GH * px));
            c.drawBitmap(glyphs[ch], src, dst, paint);
            bx += (widths[ch] + 1) * px;
        }
        paint.setColorFilter(null);
    }
}
