package com.jack.cotmdual;

import android.opengl.GLES20;
import java.io.*;
import java.nio.*;
import java.nio.file.*;

/** Runs LookRenderer's own code over frames from the driver ("lookshot") and writes its GL calls: LookRun out.jsonl WxH light depth settle [options] a.look b.look ...
 *  Each file is drawn "settle" times (the light eases in), the last is the picture taken. Options: stretch, integer, context (a new GL context before each), fx, water, lcd, crt, crtflat, resize (the frame before the last is drawn at half the size), and movie: only the first file
 *  settles, the others are the frames after it. What happened in a frame (its events) counts once. */
public class LookRun {
    public static void main(String[] a) throws Exception {
        GLES20.out = new PrintStream(new BufferedOutputStream(new FileOutputStream(a[0]), 1 << 20));
        int w = Integer.parseInt(a[1].split("x")[0]), h = Integer.parseInt(a[1].split("x")[1]), settle = Integer.parseInt(a[4]);
        LookRenderer r = new LookRenderer(); final int[] again = { 0 };
        r.host = new LookRenderer.Host() { public void again() { again[0]++; } public void failed(String s) { throw new RuntimeException(s); } };
        r.light = Float.parseFloat(a[2]); r.depth = Float.parseFloat(a[3]);
        r.onSurfaceCreated(null, null); r.onSurfaceChanged(null, w, h);
        boolean ctx = false, movie = false, resize = false; int seen = 0; r.fx = r.water = false; ByteBuffer b = ByteBuffer.allocateDirect(LookRenderer.BYTES).order(ByteOrder.nativeOrder());
        for (int i = 5; i < a.length; i++) {
            if (a[i].equals("fx")) { r.fx = true; continue; } if (a[i].equals("water")) { r.water = true; continue; } if (a[i].equals("movie")) { movie = true; continue; }
            if (a[i].equals("lcd") || a[i].startsWith("crt")) { r.screen = a[i].equals("lcd") ? 1 : a[i].equals("crt") ? 2 : 3; continue; } if (a[i].equals("resize")) { resize = true; continue; }
            if (a[i].equals("stretch")) { r.stretch = true; continue; } if (a[i].equals("integer")) { r.integer = true; continue; } if (a[i].equals("context")) { ctx = true; continue; }
            byte[] f = Files.readAllBytes(Paths.get(a[i])); b.clear(); b.put(f); b.clear();
            if (ctx) { GLES20.log("CONTEXT"); r.onSurfaceCreated(null, null); r.onSurfaceChanged(null, w, h); }
            PrintStream keep = GLES20.out;
            int times = movie && seen++ > 0 ? 1 : settle, events = b.getInt(72);
            for (int k = 0; k < times; k++) { if (resize && k >= times - 2) r.onSurfaceChanged(null, k == times - 2 ? w / 2 : w, k == times - 2 ? h / 2 : h); if (k > 0 && k < times - 3) GLES20.out = null; b.putInt(72, k == times - 1 ? events : 0); r.submit(b, b.getInt(60)); r.onDrawFrame(null); GLES20.out = keep; }
            GLES20.log("SHOT", new File(a[i]).getName().replace(".look", ""));
        }
        GLES20.out.close();
        // queue: three frames at once keep the two newest, and ask to be drawn again
        r.submit(b, b.getInt(60)); r.submit(b, b.getInt(60)); int was = again[0]; GLES20.out = null; r.onDrawFrame(null);
        if (again[0] != was + 1) throw new RuntimeException("a waiting frame isn't asked for");
        System.out.println("live GL objects " + GLES20.live);
    }
}
