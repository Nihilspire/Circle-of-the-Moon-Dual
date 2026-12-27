"""panelkey.py - the LINK MAP and LINK PANEL keys (0.14) in MainActivity's own words: act()'s two cases and the start of setPanel(), run on the plain JVM.
What the page does with it: linktest.py drawer."""
import re, subprocess, tempfile
from pathlib import Path
root = Path(__file__).resolve().parents[2]; src = (root / 'app/src/com/jack/cotmdual/MainActivity.java').read_text(encoding='utf-8')
i = src.index('            case Keymap.LINK_MAP:'); cases = src[i:src.index('            case Keymap.FAST:', i)]
i = src.index('    void setPanel(boolean open, boolean animate) {'); put = src[i:src.index('        if (panelAnim != null)', i)] + '    }'
T = """import java.util.*;
public class PanelKey {
    static class Keymap { static final int LINK_MAP = 16, PANEL = 18; }
    static class Root { void requestLayout() {} }
    boolean on = true, one = true, started = true, menuOpen, panelOpen, panelFull, panelCompact; Root root = new Root(); List<String> log = new ArrayList<String>();
    boolean linkOn() { return on; } boolean singleScreen() { return one; } void setHud() {} void osd(String s) { log.add(s); }
    void evalLink(String s) { log.add(s.replaceAll("window\\\\.\\\\w+&&", "")); }
    void act(int f) { switch (f) {
%s        default: } }
%s
    static int bad;
    void press(int f, boolean open, String... want) { log.clear(); act(f); if (panelOpen != open || !log.equals(Arrays.asList(want))) { bad++; System.out.println("FAIL: " + f + " open " + panelOpen + " " + log + ", want " + open + " " + Arrays.asList(want)); } }
    public static void main(String[] a) {
        PanelKey k = new PanelKey(); int M = 16, P = 18;
        k.press(M, true, "onLinkOut(false)", "onLinkOut(true)"); k.press(P, true, "onPanelKey(false)"); k.press(M, false);
        k.press(P, true, "onLinkOut(false)", "onPanelKey(true)"); k.press(P, true, "onPanelKey(false)"); k.press(M, false);
        k.started = false; k.press(P, false); k.press(M, false); k.started = true;                       // no game: nothing to bring it over
        k.on = false; k.press(P, false, "Link panel is off"); k.press(M, false, "Link panel is off"); k.on = true;
        k.one = false; k.press(M, false, "onDrawer()"); k.press(P, false, "onPanelKey(false)");          // a screen of its own: both slide the panel
        System.out.println(bad == 0 ? "panel keys PASS" : "panel keys FAILED " + bad); System.exit(bad == 0 ? 0 : 1);
    }
}
""" % (cases, put)
with tempfile.TemporaryDirectory() as d:
    Path(d, 'PanelKey.java').write_text(T, encoding='utf-8')
    subprocess.run(['javac', '-encoding', 'UTF-8', 'PanelKey.java'], cwd=d, check=True, timeout=60); raise SystemExit(subprocess.run(['java', 'PanelKey'], cwd=d, timeout=60).returncode)
