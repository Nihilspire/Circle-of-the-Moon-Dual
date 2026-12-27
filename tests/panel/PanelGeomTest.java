package com.jack.cotmdual;

/** PanelGeom on a desktop JVM: javac -d O app/src/com/jack/cotmdual/PanelGeom.java tests/panel/PanelGeomTest.java; java -cp O com.jack.cotmdual.PanelGeomTest */
public class PanelGeomTest {
    static int n, bad;
    static void ok(String what, boolean good) { n++; if (!good) { bad++; System.out.println("FAIL " + what); } }
    static String s(int[] r) { return r[0] + "," + r[1] + "," + r[2] + "," + r[3]; }
    public static void main(String[] a) {
        int[][] screens = { { 1920, 1080 }, { 1080, 1920 }, { 1240, 1080 }, { 2784, 1800 }, { 1800, 2784 }, { 1350, 1800 }, { 960, 540 }, { 2560, 1440 }, { 1280, 960 }, { 640, 480 } };
        for (int[] z : screens) {
            int W = z[0], H = z[1], p = PanelGeom.width(W, H), cw = PanelGeom.compactW(W, H), ch = PanelGeom.compactH(W, H);
            String t = W + "x" + H + " ";
            ok(t + "panel leaves some game", p > 0 && p <= W * 7 / 8);
            ok(t + "arrow fits beside it", PanelGeom.arrowW(W, H) <= W - p && PanelGeom.arrowH(W, H) < H);
            ok(t + "box is small", cw <= Math.round(W / 3f) + 1 && ch <= Math.round(H * 0.3f) && cw < p);
            ok(t + "box is 4:3", Math.abs(cw * 3 - ch * 4) <= 4);
            ok(t + "field is the window", s(PanelGeom.full(W, H, null, null)).equals("0,0," + W + "," + H));
        }
        int[] v = { 1350, 0, 1434, 1800 }, h = { 0, 1350, 1800, 1434 }, left = { 0, 0, 1350, 1800 }, right = { 1434, 0, 2784, 1800 };
        ok("spanned, swapped: Link's own screen", s(PanelGeom.full(2784, 1800, v, left)).equals("0,0,1350,1800"));
        ok("spanned: Link's own screen", s(PanelGeom.full(2784, 1800, v, right)).equals("1434,0,2784,1800"));
        ok("spanned, slide-in: the right screen", s(PanelGeom.full(2784, 1800, v, null)).equals("1434,0,2784,1800"));
        ok("spanned upright, slide-in: the lower screen", s(PanelGeom.full(1800, 2784, h, null)).equals("0,1434,1800,2784"));
        ok("side panel: the whole window", s(PanelGeom.full(1920, 1080, null, new int[] { 1600, 0, 1920, 1080 })).equals("0,0,1920,1080"));
        System.out.println("PanelGeom " + (bad == 0 ? "PASS" : "FAILED " + bad) + " " + n + " checks");
        System.exit(bad == 0 ? 0 : 1);
    }
}
