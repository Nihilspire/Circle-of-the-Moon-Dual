package com.jack.cotmdual;

import android.content.Context;
import android.opengl.GLSurfaceView;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** LOOKS (0.7): the surface LookRenderer draws on, under GameView, which keeps the border, the bars, the cards and the messages. There only while a look is on. */
final class LookView extends GLSurfaceView {
    final LookRenderer draw = new LookRenderer();
    private final ByteBuffer buf = ByteBuffer.allocateDirect(LookRenderer.BYTES).order(ByteOrder.nativeOrder());

    LookView(Context c, final Runnable failed) {
        super(c);
        setEGLContextClientVersion(2);
        setEGLConfigChooser(8, 8, 8, 0, 0, 0);
        setPreserveEGLContextOnPause(true);
        draw.host = new LookRenderer.Host() {
            public void again() { requestRender(); }
            public void failed(String why) { android.util.Log.e("CotmDual", "looks: " + why); post(failed); }
        };
        setRenderer(draw);
        setRenderMode(RENDERMODE_WHEN_DIRTY);
        setFocusable(false);
    }
    /** On the emulation thread, after a frame. */
    void frame() {
        int n = Native.look(buf);
        if (n > 0) { draw.submit(buf, n); requestRender(); }
    }
}
