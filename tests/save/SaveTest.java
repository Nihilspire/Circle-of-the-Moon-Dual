import java.io.File;
import java.io.InputStream;
import java.nio.file.*;
/** MainActivity.cartSave (cut in by save.sh) on every save given: 32 KB, this game's; a .sav of the same bytes gives them back; anything else null.
 *  MainActivity.fileBytes (Export save's reader): every byte of each, an empty file, and an exception for one that isn't there. */
public class SaveTest {
// METHODS
    public static void main(String[] a) throws Exception {
        int bad = 0, n = 0;
        for (String f : a) {
            byte[] r = cartSave(Files.readAllBytes(Paths.get(f))); n++;
            boolean ok = r != null && r.length == 0x8000 && java.util.Arrays.equals(cartSave(r), r);
            Path sav = Paths.get(System.getProperty("out"), n + ".sav"); if (ok) Files.write(sav, r);
            if (!ok) { bad++; System.out.println("FAIL " + f); }
            else if (!java.util.Arrays.equals(fileBytes(sav.toFile()), r) || !java.util.Arrays.equals(fileBytes(new File(f)), Files.readAllBytes(Paths.get(f)))) { bad++; System.out.println("FAIL export " + f); }
        }
        File gone = new File(System.getProperty("out"), "gone"), none = new File(System.getProperty("out"), "none"); Files.write(none.toPath(), new byte[0]);
        if (fileBytes(none).length != 0) { bad++; System.out.println("FAIL an empty file"); }
        try { fileBytes(gone); bad++; System.out.println("FAIL a missing file was read"); } catch (java.io.IOException e) { }
        byte[] z = new byte[0x8000];
        if (cartSave(z) != null || cartSave(new byte[0]) != null || cartSave(new byte[200]) != null) { bad++; System.out.println("FAIL something else taken for a save"); }
        byte[] cut = Files.readAllBytes(Paths.get(a[0]));
        for (int k = 0; k < cut.length; k += 97) try { cartSave(java.util.Arrays.copyOf(cut, k)); } catch (Exception e) { bad++; System.out.println("FAIL cut at " + k + ": " + e); break; }
        System.out.println(n + " saves, " + (bad == 0 ? "PASS" : bad + " FAILED")); System.exit(bad == 0 ? 0 : 1);
    }
}
