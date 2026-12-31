package com.jack.cotmdual;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.view.Display;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.zip.CRC32;

public class MainActivity extends Activity {
    /** Android 8+ frames the view that has key focus once buttons are used (this theme: a thin green line), and the game view
     *  keeps the focus, so the line stayed round the picture. Call this on every view that can take focus. */
    private static void noFocusFrame(android.view.View v) {
        if (android.os.Build.VERSION.SDK_INT >= 26) v.setDefaultFocusHighlightEnabled(false);
    }

    static final String VERSION = "0.24";
    static final int PICK_ROM = 1, PICK_SAVE = 2, PUT_SAVE = 3;

    SharedPreferences prefs;
    File romFile, stateDir;
    final RomGfx gfx = new RomGfx();
    final Handler ui = new Handler(Looper.getMainLooper());

    DualLayout root;
    FrameLayout gamePane, linkPane;
    GameView game;
    LookView look;                     // LOOKS (0.7): made the first time a look is on
    private boolean lookFailed;
    TouchPadView pad;
    WebView menu, link;
    Presentation presentation;
    DisplayManager displays;

    Emu emu;
    volatile boolean started; // a game session exists (launcher closed at least once)
    volatile boolean menuOpen = true;
    boolean linkOverlay;
    volatile int keyBits, axisBits, specialBits;
    /** SETTINGS > CONTROLLER BUTTONS (0.12, Keymap): the row waiting for its key, or -1. */
    volatile int rebindTarget = -1;
    final Keymap keys = new Keymap();
    /** Why the last run stopped (Crash.java), for the launcher's card; empty when it ended normally. */
    final java.util.List<String> lastCrash = new java.util.concurrent.CopyOnWriteArrayList<String>();
    /** Fast forward (0.12: a toggle; the FAST FORWARD key, its combo and the Link page's FF tab share it). */
    volatile boolean ffOn;

    // ------------------------------------------------------------------ lifecycle

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        prefs = getSharedPreferences("cotmdual", MODE_PRIVATE);
        titleMusic = new TitleMusic(musicApp, getFilesDir(), prefs, ui);
        Crash.install(this);
        lastCrash.addAll(Crash.collect(this, prefs));
        if (!lastCrash.isEmpty()) lastCrash.add(0, "The last run stopped");
        upgradeDefaults();
        romFile = new File(getFilesDir(), "rom.gba");
        File ext = getExternalFilesDir("states");
        stateDir = ext != null ? ext : new File(getFilesDir(), "states");
        stateDir.mkdirs();
        keys.load(prefs.getString("keyBinds", ""));
        keys.loadCombos(prefs.getString("comboBinds", ""));
        gfx.load(romFile);
        romCrc = crcOf(gfx.rom);

        Native.init(getFilesDir().getAbsolutePath(), getFilesDir().getAbsolutePath());
        Native.setColorCorrection(prefs.getBoolean("colorfix", false));
        Native.setFrameBlend(prefs.getBoolean("blend", false));
        Native.setOverclock(prefs.getBoolean("overclock", true));
        Native.setWide(wideW());
        Native.setLook(lookOn() ? 1 : 0);
        Native.watchLoad(watchFile().getAbsolutePath());
        Native.rewindSet(prefs.getBoolean("rewind", true), REWIND_MB, 1);

        root = new DualLayout(this);
        gamePane = new FrameLayout(this);
        linkPane = new FrameLayout(this);
        linkPane.setBackgroundColor(0xFF000000);
        game = new GameView(this);
        noFocusFrame(game);
        game.gfx = gfx;
        game.host = this;
        game.setFocusable(true);
        game.setFocusableInTouchMode(true);
        pad = new TouchPadView(this);
        noFocusFrame(pad);
        pad.gfx = gfx;
        pad.listener = new TouchPadView.Listener() { public void onMenu() { openMenu(); } };
        menu = web("file:///android_asset/menu/index.html", new Host(), "Host");
        link = web("file:///android_asset/link/index.html", new LinkBridge(), "Native");
        gamePane.addView(game, new FrameLayout.LayoutParams(-1, -1));
        gamePane.addView(pad, new FrameLayout.LayoutParams(-1, -1));
        gamePane.addView(menu, new FrameLayout.LayoutParams(-1, -1));
        linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
        panelArrow = new PanelArrow(this);
        noFocusFrame(panelArrow);
        panelArrow.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { setPanel(!panelOpen, true); } });
        root.addView(gamePane);
        root.addView(linkPane);
        root.addView(panelArrow);
        setContentView(root);
        applySettings();

        displays = (DisplayManager) getSystemService(Context.DISPLAY_SERVICE);
        displays.registerDisplayListener(new DisplayManager.DisplayListener() {
            public void onDisplayAdded(int id) { updatePresentation(); }
            public void onDisplayRemoved(int id) { updatePresentation(); }
            public void onDisplayChanged(int id) { root.requestLayout(); }
        }, ui);
        updatePresentation();
        // touch pad AUTO, live (0.12, Dual Playbook 05 "Touch pad"): a pad connecting hides it at once, leaving brings it back
        ((android.hardware.input.InputManager) getSystemService(Context.INPUT_SERVICE)).registerInputDeviceListener(
                new android.hardware.input.InputManager.InputDeviceListener() {
                    public void onInputDeviceAdded(int id) { padsChanged(); }
                    public void onInputDeviceRemoved(int id) { padsChanged(); }
                    public void onInputDeviceChanged(int id) { padsChanged(); }
                }, ui);

        emu = new Emu();
        emu.start();
        // RetroAchievements (0.12, softcore): the client, and the saved token's login if it's on (nothing sent if off)
        ra = new Ra(raCore, raStore, raUi, "CotmDual/" + VERSION + " (Android " + android.os.Build.VERSION.RELEASE + ")");
        ra.images(new File(getFilesDir(), "ra-badges"), Ra.IMAGE_BASE);   // RA's badges and the game's icon, kept
        ra.start();
        ui.post(raTick);
        ensureKit(false);
        Crash.stage("launcher");
        if (prefs.getBoolean("skipLauncher", false) && lastCrash.isEmpty() && romFile.exists() && new File(stateDir, "auto.st").exists()) {
            ui.post(new Runnable() { public void run() { startGame(true); } });
        }
    }

    private WebView web(String url, Object bridge, String name) {
        WebView w = new WebView(this);
        noFocusFrame(w);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        w.setBackgroundColor(0xFF000000);
        w.setWebViewClient(new WebViewClient());
        w.setWebChromeClient(new WebChromeClient());
        w.setVerticalScrollBarEnabled(false);
        w.setFocusable(false);                    // controller focus lock: taps never move key focus here
        w.setFocusableInTouchMode(false);
        w.setHorizontalScrollBarEnabled(false);
        w.addJavascriptInterface(bridge, name);
        w.loadUrl(url);
        return w;
    }

    @Override protected void onResume() {
        super.onResume();
        if (look != null) look.onResume();
        resumed = true;
        immersive();
        if (started && !menuOpen) emu.setPaused(false);
        if (menuOpen) evalMenu("window.musicStart&&musicStart()");      // wakes the menu's scene (0.12)
        if (menuOpen && !started) titleMusic.soon();                   // 0.13: recorded once there's a ROM, or found
    }

    @Override protected void onPause() {
        super.onPause();
        if (look != null) look.onPause();
        resumed = false;
        dropRebind();
        letGo();
        emu.setPaused(true);
        evalMenu("window.musicStop&&musicStop()");
        titleMusic.stop();
        if (started) {
            // Give the lifecycle save a bounded head start. It remains requested if I/O is slow.
            java.util.concurrent.CountDownLatch saved = new java.util.concurrent.CountDownLatch(1);
            emu.enqueue(new Runnable() { public void run() {
                try { if (!saveSession()) notice("Save failed. Check free storage and retry."); }
                finally { saved.countDown(); }
            } });
            try { saved.await(1500, java.util.concurrent.TimeUnit.MILLISECONDS); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }
    }

    @Override protected void onDestroy() {
        if (presentation != null) presentation.dismiss();
        titleMusic.close();
        emu.quit();
        super.onDestroy();
    }

    @Override public void onWindowFocusChanged(boolean f) {
        super.onWindowFocusChanged(f);
        if (f) { immersive(); (menuOpen ? menu : game).requestFocus(); }
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        root.requestLayout();
        evalLink("window.onLayout&&onLayout()");
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    // ------------------------------------------------------------------ game control

    void notice(String message) {
        ui.post(new Runnable() { public void run() { android.widget.Toast.makeText(MainActivity.this, message, android.widget.Toast.LENGTH_LONG).show(); } });
    }

    void startGame(boolean cont) { startSession(cont ? "auto" : null); }

    // null starts fresh. A requested state must load before any frame or autosave.
    void startSession(final String state) {
        if (started || starting || quitting || isFinishing() || isDestroyed()) return;
        if ("working".equals(kitState)) {
            pendingStart = new Runnable() { public void run() { startSession(state); } };
            return;
        }
        pendingStart = null;
        starting = true;
        titleMusic.stop();                                     // 0.13: a recording that's running gives the core up
        ffOn = false;
        emu.call(new Runnable() { public void run() {
            Crash.stage("game: load");
            boolean loaded = romFile.exists() && Native.load(romFile.getAbsolutePath()) == 0;
            boolean restored = loaded && (state == null ||
                    Native.stateLoad(new File(stateDir, state + ".st").getAbsolutePath()) == 0);
            if (!restored) {
                if (loaded) Native.unload();
                String error = !loaded ? "Could not load ROM" : "Could not load " + state + " save";
                Crash.note(error);
                Crash.stage("launcher");
                ui.post(new Runnable() { public void run() { starting = false; notice(error); titleMusic.soon(); evalMenu("window.refresh&&refresh()"); } });
                return;
            }
            emu.newSession();
            devUsed = codeHealth;
            Crash.stage("game: play");
            ui.post(new Runnable() { public void run() {
                starting = false;
                if (isFinishing() || isDestroyed()) return;
                started = true;
                ra.gameStart(romFile.getAbsolutePath(), romKey(), state == null, "");
                closeMenu();
                if (state != null && state.startsWith("slot")) osd("Loaded slot " + state.substring(4));
                evalLink("window.onSession&&onSession()");
            } });
        } }, 0);
    }

    void openMenu() {
        if (menuOpen) return;
        letGo();
        dropFull();
        setPanel(false, false);     // the panel is above the menu
        emu.setPaused(true);
        menuOpen = true;
        syncPanel();
        menu.setVisibility(View.VISIBLE);
        menu.requestFocus();
        evalMenu("window.show&&show('pause')");
    }

    void closeMenu() {
        dropRebind();
        menuOpen = false;
        menu.setVisibility(View.GONE);
        evalMenu("window.musicStop&&musicStop()");
        titleMusic.play(false);
        game.requestFocus();
        if (started && resumed) { emu.setPaused(false); ra.resumed(); }
        syncPanel();
    }

    // ------------------------------------------------------------------ SINGLE SCREEN (after Shantae Dual 0.42)
    // The game fills the window. Link's page sits just past the right edge, still running, so its map keeps up; the arrow
    // (or LINK MAP, R3 or F4 by default, or LINK PANEL) slides it in over the game. The game keeps running under it, and its controller input
    // stays with the game.
    PanelArrow panelArrow;
    boolean panelOpen;
    private float panelT;                       // 0 shut .. 1 open
    private android.animation.ValueAnimator panelAnim;

    /** The layout in force is the slide-in panel: SCREEN LAYOUT's SINGLE SCREEN, or AUTO (the default from 0.17) with one
     *  screen. Worked out by DualLayout.compute from the hinge, the second display and the settings; the Link page's bridge
     *  thread reads it too. */
    private volatile boolean single;
    boolean singleScreen() { return single; }
    /** LINK PANEL: ON / OFF (0.17, Portrait of Ruin Dual 0.60's): off, Link is nowhere and the game is alone. */
    boolean linkOn() { return prefs.getBoolean("linkOn", true); }
    /** A second display is there for Link, used or not (updatePresentation). */
    boolean secondDisplay;

    /** DualLayout, in a measure or layout pass: the panel or not, now. A change (a display plugged in or out, a fold spanned,
     *  a setting) starts with the panel shut, and the Link page is told once the pass is over. */
    void layoutIs(boolean panel) {
        if (panel == single) return;
        single = panel;
        if (panelCompact) evalLink("window.onPanelShut&&onPanelShut()");
        if (panelFull) evalLink("window.onPadShut&&onPadShut()");
        panelOpen = panelFull = panelCompact = false; panelT = 0;
        if (panelAnim != null) { panelAnim.cancel(); panelAnim = null; }
        if (panel) linkOverlay = false;
        evalLink("window.onLayout&&onLayout()");
    }

    void setPanel(boolean open, boolean animate) {
        if (open && (!singleScreen() || !started || menuOpen)) return;
        if (!open && (panelFull || panelCompact)) {
            if (panelFull) evalLink("window.onPadShut&&onPadShut()");
            if (panelCompact) evalLink("window.onPanelShut&&onPanelShut()");
            panelFull = panelCompact = false;
            root.requestLayout();
        }
        if (open && !panelOpen) evalLink("window.onLinkOut&&onLinkOut(false)");
        panelOpen = open;
        setHud();
        if (panelAnim != null) { panelAnim.cancel(); panelAnim = null; }
        if (!animate) { panelT = open ? 1 : 0; syncPanel(); return; }
        panelAnim = android.animation.ValueAnimator.ofFloat(panelT, open ? 1 : 0);
        panelAnim.setDuration(260);
        panelAnim.setInterpolator(new android.view.animation.DecelerateInterpolator());
        panelAnim.addUpdateListener(new android.animation.ValueAnimator.AnimatorUpdateListener() {
            public void onAnimationUpdate(android.animation.ValueAnimator a) { panelT = (Float) a.getAnimatedValue(); syncPanel(); }
        });
        panelAnim.start();
    }

    // The end card (Dual Playbook 05 "Tap to sign", "Single screen: the end card shrinks after it's signed"; after Fire Emblem Dual 0.74).
    // The page asks; DualLayout gives its pane the room.
    /** The signing field is up: the Link page over the whole screen it's on, in every layout, the game running on underneath. */
    boolean panelFull;
    /** The signed card is the small box at the right edge; SINGLE SCREEN with the panel open only. */
    boolean panelCompact;

    void setPanelFull(boolean on) {
        if (on && (!started || menuOpen || (singleScreen() ? !panelOpen : !linkVisibleSomewhere()))) { evalLink("window.onPadShut&&onPadShut()"); return; }
        if (panelFull == on) return;
        panelFull = on;
        if (on) panelCompact = false;
        root.requestLayout();
    }
    void setPanelCompact(boolean on) {
        if (on && !(singleScreen() && panelOpen)) { evalLink("window.onPanelShut&&onPanelShut()"); on = false; }
        if (panelCompact == on && !panelFull) return;
        panelCompact = on;
        panelFull = false;          // Save on the signing field goes straight to the box
        root.requestLayout();
    }
    /** The signing field folded by a key, the pause menu or its screen going: the page goes back to the card, its ink kept. */
    void dropFull() {
        if (!panelFull) return;
        panelFull = false;
        root.requestLayout();
        evalLink("window.onPadShut&&onPadShut()");
    }
    /** BACK and PAUSE MENU, one step a press: the signing field folds, then the overlay or the panel shuts, then the pause menu opens. */
    void stepBack() {
        if (panelFull) dropFull();
        else if (linkOverlay) { linkOverlay = false; root.requestLayout(); setHud(); }
        else if (panelOpen) setPanel(false, true);
        else openMenu();
    }

    /** Puts the panel and arrow where panelT says, and shows the arrow only in play. */
    void syncPanel() {
        if (panelArrow == null || root == null) return;
        if (!singleScreen()) {
            panelOpen = false; panelT = 0;
            linkPane.setTranslationX(0); panelArrow.setTranslationX(0);
            if (panelArrow.getVisibility() != View.GONE) panelArrow.setVisibility(View.GONE);
            return;
        }
        int pw = root.panelW;
        linkPane.setTranslationX(pw * (1 - panelT));
        panelArrow.setTranslationX(-pw * panelT);
        panelArrow.setOpen(panelT);
        int vis = started && !menuOpen && !panelFull ? View.VISIBLE : View.GONE;
        if (panelArrow.getVisibility() != vis) panelArrow.setVisibility(vis);
    }

    /** WIDE (native/cotmwide.c): a 16:9 picture drawn from the game's own rooms; off, the game's own 240x160. */
    boolean wideOn() { return prefs.getBoolean("wide", true); }
    /** LOOKS (0.7; LookRenderer): "light" off, soft or full, "depth", "hits", "water" and "screen". All of them are off as it comes. What they draw comes from
     *  WIDE's own drawing, so with WIDE off it draws 240. */
    boolean lookOn() { return !lookFailed && (!lightSet().equals("off") || effect("depth") || effect("hits") || effect("water") || screenLook() > 0); }
    /** The four effects. 0.10 to 0.12 kept them behind the playtest codes; since 0.13 they're ordinary settings. */
    boolean effect(String k) { return prefs.getBoolean(k, false); }
    String lightSet() { return prefs.getString("light", "off"); }
    /** SCREEN LOOK: "off", "lcd", "crt" (curved) or "crtflat", on both screens: the game's in LookRenderer, the Link's and the menus' in assets/link/screen.js. */
    String screenSet() { return prefs.getString("screen", "off"); }
    int screenLook() { String v = screenSet(); return v.equals("lcd") ? 1 : v.equals("crt") ? 2 : v.equals("crtflat") ? 3 : 0; }
    int wideW() { return wideOn() ? Gba.WIDE_W : lookOn() ? 240 : 0; }
    private void applyLook() {
        boolean on = lookOn();
        if (on && look == null) {
            try {
                look = new LookView(this, new Runnable() { public void run() {
                    if (lookFailed) return;
                    lookFailed = true;
                    osd("Graphics effects don't work here");
                    lookCore(); applyLook();
                } });
                gamePane.addView(look, 0, new FrameLayout.LayoutParams(-1, -1));
            } catch (RuntimeException e) { lookFailed = true; look = null; on = false; lookCore(); }
        }
        if (look != null) {
            String l = lightSet();
            look.draw.light = l.equals("full") ? 1 : l.equals("soft") ? .55f : 0;
            look.draw.depth = effect("depth") ? 1 : 0;
            look.draw.fx = effect("hits");
            look.draw.water = effect("water");
            look.draw.screen = screenLook();
            look.draw.stretch = game.aspect.equals("stretch");
            look.draw.integer = game.integer;
            int v = on ? View.VISIBLE : View.GONE;
            if (look.getVisibility() != v) look.setVisibility(v);
            if (on) look.requestRender();
        }
        game.setLook(on);
    }
    /** The core's side of it, on the emulation thread. */
    private void lookCore() {
        final int w = wideW(); final boolean on = lookOn();
        emu.call(new Runnable() { public void run() { Native.setWide(w); Native.setLook(on ? 1 : 0); if (on && look != null && started) look.frame(); } }, 0);
    }
    /** DROPS' kills, the tracked drop and the enemies' pictures, kept between runs (native/cotmwatch.c). */
    File watchFile() { return new File(getFilesDir(), "watch.bin"); }

    boolean saveSession() {
        Native.watchSave(watchFile().getAbsolutePath());
        boolean battery = Native.saveFlush() >= 0;
        return saveSlot("auto") && battery;
    }

    void quitToLauncher() {
        if (!started || quitting) return;
        quitting = true;
        started = false;
        emu.enqueue(new Runnable() { public void run() {
            Crash.stage("game: quit");
            if (!saveSession()) {
                Crash.stage("game: play");
                ui.post(new Runnable() { public void run() {
                    started = true;
                    quitting = false;
                    notice("Save failed. Game still paused. Check storage and retry.");
                } });
                return;
            }
            Native.unload();
            Crash.stage("launcher");
            ui.post(new Runnable() { public void run() {
                ra.gameOver();
                ffOn = false;
                dropFull();
                setPanel(false, false);
                game.clearFrame();
                if (look != null) look.draw.clear();
                game.dropCards();
                quitting = false;
                titleMusic.soon();
                evalMenu("window.show&&show('launcher')");
            } });
        } });
    }

    /** Runs on the emulation thread. */
    boolean saveSlot(String name) {
        int r = Native.stateSave(new File(stateDir, name + ".st").getAbsolutePath());
        if (r != 0) return false;
        // Dual Playbook 12, rule 3: a state whose picture can't be made shows the dimmed logo, never the slot's older picture
        Bitmap f = emu.lastFrame();
        File png = new File(stateDir, name + ".png"), tmp = new File(stateDir, name + ".png.tmp");
        boolean pic = false;
        if (f != null) {
            try {
                FileOutputStream o = new FileOutputStream(tmp);
                pic = f.compress(Bitmap.CompressFormat.PNG, 100, o);
                o.close();
                pic = pic && tmp.renameTo(png);
            } catch (Exception e) { pic = false; }
        }
        if (!pic) { tmp.delete(); png.delete(); }
        return true;
    }

    /** A short line over the game. */
    void osd(String s) { game.showOsd(s); }

    /** Slot screenshot as a data: URL for the menu and the Link screen ("" when there is none). */
    String slotThumb(int slot) {
        File f = new File(stateDir, "slot" + slot + ".png");
        if (!f.exists()) return "";
        try {
            byte[] b = new byte[(int) f.length()];
            InputStream in = new java.io.FileInputStream(f); int n = 0; while (n < b.length) n += in.read(b, n, b.length - n); in.close();
            return "data:image/png;base64," + Base64.encodeToString(b, Base64.NO_WRAP);
        } catch (Exception e) { return ""; }
    }

    void applySettings() {
        game.aspect = prefs.getString("aspect", "3:2");
        game.bezels = prefs.getBoolean("bezels", true);
        game.integer = prefs.getBoolean("integer", false);
        game.showStats = prefs.getBoolean("stats", false);
        loadCodes();
        game.bossBars = prefs.getBoolean("bossBars", true);
        game.trackPin = prefs.getBoolean("trackPin", true);
        applyLook();
        pad.opacity = prefs.getInt("padOpacity", 70);
        updatePadVisibility();
        root.requestLayout();
        game.invalidate();
    }

    /** Touch pad AUTO (Dual Playbook 05 "Touch pad"): shown only while no controller is connected. A handheld's own buttons
     *  count (the Retroid Pocket Duo's report SOURCE_GAMEPAD | SOURCE_JOYSTICK). */
    void updatePadVisibility() {
        String mode = prefs.getString("touch", "auto");
        boolean show = mode.equals("on") || (mode.equals("auto") && !controllerConnected());
        int v = show ? View.VISIBLE : View.GONE;
        if (pad.getVisibility() != v) pad.setVisibility(v);
    }

    static boolean controllerConnected() {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null || d.isVirtual()) continue;
            int s = d.getSources();
            if ((s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK) return true;
        }
        return false;
    }

    /** A controller connected, left or changed: the pad follows at once, and an open menu's CONTROLS page says so. */
    void padsChanged() {
        updatePadVisibility();
        if (menuOpen) evalMenu("window.refresh&&refresh()");
    }

    /** Prefs keep whatever was ever set, so a changed default reaches an old install only through here (once each, by
     *  version). 1 (0.12): the touch pad's AUTO (Vagrant Story Dual's migrateTouchPrefs): an explicit OFF stays OFF,
     *  anything else becomes AUTO. */
    void upgradeDefaults() {
        int v = prefs.getInt("defaultsVer", 0);
        if (v >= 1) return;
        SharedPreferences.Editor ed = prefs.edit();
        if (!"off".equals(prefs.getString("touch", "auto"))) ed.putString("touch", "auto");
        ed.putInt("defaultsVer", 1).apply();
    }

    /** REWIND's history budget: about 4.5 minutes of play at ~3 KB a frame (tests/rewind/rewind.sh). */
    static final int REWIND_MB = 48;

    static final int SLOTS = 4;
    
    // ------------------------------------------------------------------ playtest codes (hidden, Konami code)
    volatile boolean codeHealth, devUsed;

    /** Runs on the emulation thread every so often while the code is on: HP stays full. */
    void applyCodes() {
        if (Gba.inGame()) copy16(Gba.HP, Gba.HP_MAX);
    }
    static void copy16(int to, int from) { Native.poke(to, Native.peek(from)); Native.poke(to + 1, Native.peek(from + 1)); }

    void loadCodes() {
        boolean unlocked = prefs.getBoolean("devUnlock", false);      // hidden and off unless unlocked (Konami code)
        codeHealth = unlocked && prefs.getBoolean("codeHealth", false);
        if (codeHealth) devUsed = true;
    }

    /** One-shot playtest actions. Returns a short message for the menu. */
    String devAction(final String what) {
        if (!started) return "Start a game first";
        devUsed = true;
        final String[] msg = { "Done" };
        if (!emu.call(new Runnable() { public void run() {
            if (!Gba.inGame()) { msg[0] = "Start a game first"; return; }
            switch (what) {
                case "refill":
                    copy16(Gba.HP, Gba.HP_MAX); copy16(Gba.MP, Gba.MP_MAX); copy16(Gba.HEARTS, Gba.HEARTS_MAX);
                    msg[0] = "Refilled"; break;
                case "cards":                  // all 20 DSS cards
                    for (int i = 0; i < 20; i++) if (Native.peek(Gba.CARDS + i) == 0) Native.poke(Gba.CARDS + i, 1);
                    msg[0] = "All cards"; break;
                case "relics":                 // the eight relics and the Map
                    for (int i = 0; i < 9; i++) Native.poke(Gba.RELICS + i, 1);
                    msg[0] = "All relics"; break;
                case "potions":                // nine of each item that's used
                    for (int i = 41; i <= 54; i++) Native.poke(Gba.ITEMS + i - 1, Math.max(9, Native.peek(Gba.ITEMS + i - 1)));
                    msg[0] = "Nine of each"; break;
                default:
            }
        } }, 1000)) return "Busy";
        evalLink("window.onDev&&onDev()");
        return msg[0];
    }

    void setHud() {
        boolean h = !linkVisibleSomewhere();
        game.hud = h;
        game.postInvalidate();
    }

    boolean linkVisibleSomewhere() {
        return presentation != null || root.split != 0 || root.side || linkOverlay || panelOpen;
    }


    // ------------------------------------------------------------------ second display (presentation)

    void updatePresentation() {
        Display target = null, mine = getWindowManager().getDefaultDisplay();
        for (Display d : displays.getDisplays(DisplayManager.DISPLAY_CATEGORY_PRESENTATION))
            if (d.getDisplayId() != mine.getDisplayId()) { target = d; break; }
        secondDisplay = target != null;
        // SINGLE SCREEN: Link stays in the panel; LINK PANEL: OFF (0.17): nowhere
        if (!LayoutPick.mayPresent(prefs.getString("layout", LayoutPick.AUTO), linkOn(), prefs.getBoolean("useExternal", true))) target = null;
        if (presentation != null && (target == null || presentation.getDisplay().getDisplayId() != target.getDisplayId())) {
            ((ViewGroup) link.getParent()).removeView(link);
            presentation.dismiss();
            presentation = null;
            linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
        }
        if (target != null && presentation == null) {
            try {
                presentation = new LinkPresentation(this, target);
                // Controller focus lock: the Link display's window can be touched but never takes input focus,
                // so tapping it doesn't steal the controller from the game (Android moves focus to the last
                // touched display otherwise).
                presentation.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
                ((ViewGroup) link.getParent()).removeView(link);
                FrameLayout box = new FrameLayout(presentation.getContext());
                box.setBackgroundColor(0xFF000000);
                box.addView(link, new FrameLayout.LayoutParams(-1, -1));
                presentation.setContentView(box);
                presentation.show();
            } catch (Exception e) {
                presentation = null;
                if (link.getParent() == null) linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
            }
        }
        root.requestLayout();
        setHud();
    }

    /** Presentation that hands any key or stick input it receives straight back to the game. */
    final class LinkPresentation extends Presentation {
        LinkPresentation(Context c, Display d) { super(c, d); }
        @Override public boolean dispatchKeyEvent(KeyEvent e) { return MainActivity.this.dispatchKeyEvent(e); }
        @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
            return (e.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
                    ? MainActivity.this.dispatchGenericMotionEvent(e) : super.dispatchGenericMotionEvent(e);
        }
    }

    // ------------------------------------------------------------------ input
    // 0.12 (Dual Playbook 05 "Remapping" and "Combos", after Portrait of Ruin Dual 0.21-0.24 and Secret of Mana Dual 0.23-0.29):
    // every function remappable (Keymap), BACK never bound, the L3 combos, FAST FORWARD a toggle, REWIND held, triggers
    // read as axes counting as the L2 and R2 keys.

    /** The key just bound: its release and repeats are swallowed, and a second press within 250 ms (a pad sending a trigger
     *  as a key and as an axis) too, so it doesn't also work the menu. */
    int swallowCode = -1;
    long swallowUntil;
    /** One-shot functions (menu, panel, quick save and load, fast): the last press, for the 250 ms rule. */
    final long[] shotAt = new long[Keymap.COUNT];

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int code = e.getKeyCode();
        if (code == KeyEvent.KEYCODE_VOLUME_UP || code == KeyEvent.KEYCODE_VOLUME_DOWN || code == KeyEvent.KEYCODE_VOLUME_MUTE)
            return super.dispatchKeyEvent(e);
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
        if (code == swallowCode) {
            // held on after binding, its repeats mustn't work the menu either
            if (!down) { swallowCode = -1; return true; }
            if (e.getRepeatCount() > 0 || android.os.SystemClock.uptimeMillis() < swallowUntil) return true;
            swallowCode = -1;
        }
        if (rebindTarget >= 0 && menuOpen) {
            // the next key pressed is the row's; BACK (and Esc) cancel. The OK press that asked ends here too.
            if (down && e.getRepeatCount() == 0) {
                if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) {
                    rebindTarget = -1;
                    swallow(code);
                    evalMenu("window.onRebind&&onRebind(-1)");
                } else capture(code);
            }
            return true;
        }
        if (comboKey(code, down, e.getRepeatCount())) return true;
        int f = keys.function(code);
        if (menuOpen) {
            if (!down) return true;
            String nav = null;
            if (f < 0) f = Keymap.defaultFunction(code);     // a cleared button still works the menus (0.3), so nothing can be locked out
            if (f == Keymap.UP) nav = "up"; else if (f == Keymap.DOWN) nav = "down";
            else if (f == Keymap.LEFT) nav = "left"; else if (f == Keymap.RIGHT) nav = "right";
            else if (f == Keymap.A || f == Keymap.START || code == KeyEvent.KEYCODE_ENTER || code == KeyEvent.KEYCODE_DPAD_CENTER) nav = "ok";
            else if (f == Keymap.B || f == Keymap.MENU || code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) nav = "back";
            if (nav != null) {                 // held, the d-pad repeats; A and B don't, so holding A never answers SURE? (0.17)
                if (e.getRepeatCount() == 0 || f >= Keymap.UP && f <= Keymap.RIGHT) evalMenu("window.pad&&pad('" + nav + "')");
                return true;
            }
            return super.dispatchKeyEvent(e);
        }
        if (linkOverlay && (code == KeyEvent.KEYCODE_BACK || f == Keymap.MENU)) {
            if (down && e.getRepeatCount() == 0) stepBack();
            return true;
        }
        if (code == KeyEvent.KEYCODE_BACK) {   // never bound: the panel first, then the menu
            if (down && e.getRepeatCount() == 0) stepBack();
            return true;
        }
        if (f < 0) return super.dispatchKeyEvent(e);
        act(f, down, e.getRepeatCount());
        return true;
    }

    /** CONTROLLER BUTTONS (0.3; a function can be left with no button):
     *  the row waits REBIND_MS for a key; none pressed, it's left with none. BACK, leaving the menu or the app keeps what it had. */
    static final long REBIND_MS = 3000;
    volatile int rebindTurn;
    void askKey(final int row) {
        final int turn = ++rebindTurn;
        rebindTarget = row >= 0 && row < Keymap.ROWS ? row : -1;
        if (rebindTarget < 0) return;
        ui.postDelayed(new Runnable() { public void run() {
            if (turn != rebindTurn || rebindTarget != row || !menuOpen) return;
            rebindTarget = -1;
            keys.clearRow(row);
            prefs.edit().putString("keyBinds", keys.save()).putString("comboBinds", keys.saveCombos()).apply();
            letGo();
            evalMenu("window.onRebind&&onRebind(-3)");
        } }, REBIND_MS);
    }
    void dropRebind() { if (rebindTarget >= 0) { rebindTarget = -1; evalMenu("window.onRebind&&onRebind(-1)"); } }

    void swallow(int code) { swallowCode = code; swallowUntil = android.os.SystemClock.uptimeMillis() + 250; }

    /** The key pressed while CONTROLLER BUTTONS waits: bound, saved, the page told (onRebind(-2): refused, a combo's key
     *  the same as the COMBO KEY). */
    void capture(int code) {
        int row = rebindTarget;
        rebindTarget = -1;
        if (row < 0) return;
        swallow(code);
        boolean ok = keys.assignRow(code, row);
        prefs.edit().putString("keyBinds", keys.save()).putString("comboBinds", keys.saveCombos()).apply();
        keyBits = 0; specialBits = 0;
        evalMenu("window.onRebind&&onRebind(" + (ok ? row : -2) + ")");
    }

    /** A function's key went down or up, in play. The GBA's buttons and the turbos are held; REWIND is held; the rest
     *  act once a press. */
    void act(int f, boolean down, int repeat) {
        int bit = Gba.bit(f), special = Gba.special(f);
        if (bit != 0 || special != 0) {
            if (down) { keyBits |= bit; specialBits |= special; } else { keyBits &= ~bit; specialBits &= ~special; }
            return;
        }
        if (f == Keymap.REWIND) {
            if (repeat != 0 || down == rwKey) return;
            rwKey = down;
            if (down) rewindStart();
            return;
        }
        if (!down) return;
        if (repeat != 0) return;
        // a pad may send a trigger as a key and as an axis for one press: a second within 250 ms is that
        long t = android.os.SystemClock.uptimeMillis();
        if (t - shotAt[f] < 250) return;
        shotAt[f] = t;
        switch (f) {
            case Keymap.MENU: stepBack(); break;
            case Keymap.LINK_MAP:   // SINGLE SCREEN: the Link itself, on its map; with a screen of its own, the panel over its map (0.2)
                if (!linkOn()) osd("Link panel is off");
                else if (singleScreen()) {
                    setPanel(!panelOpen, true);
                    if (panelOpen) evalLink("window.onLinkOut&&onLinkOut(true)");
                } else evalLink("window.onDrawer&&onDrawer()");
                break;
            case Keymap.PANEL:      // the panel over the map, in every layout; SINGLE SCREEN: it brings the Link with it, and the page (onPanelKey) puts both away (0.14)
                if (!linkOn()) osd("Link panel is off");
                else if (singleScreen() && !panelOpen) {
                    setPanel(true, true);
                    if (panelOpen) evalLink("window.onPanelKey&&onPanelKey(true)");
                } else evalLink("window.onPanelKey&&onPanelKey(false)");
                break;
            case Keymap.FAST: toggleFast(); break;
            case Keymap.SAVE: quickSave(); break;
            case Keymap.LOAD: quickLoad(); break;
            default:
        }
    }

    /** QUICK SAVE and QUICK LOAD: their own hidden quick.st, never a slot, and never asking; they say what they did. */
    void quickSave() {
        if (!started) return;
        emu.call(new Runnable() { public void run() { osd(saveSlot("quick") ? "Quick saved" : "Save failed"); } }, 0);
    }
    void quickLoad() {
        if (!started) return;
        emu.call(new Runnable() { public void run() {
            File f = new File(stateDir, "quick.st");
            osd(!f.exists() ? "No quick save yet" : Native.stateLoad(f.getAbsolutePath()) == 0 ? "Quick loaded" : "Load failed");
        } }, 0);
    }

    // Combos: while the COMBO KEY is held, a combo's key does the combo instead of its own job, until it's let go. The
    // COMBO KEY's own job (L3's: FAST FORWARD) is done when it's let go with no combo made; one that is a GBA button goes
    // to the game as ever. Only in play: in the menu a combo's key or the COMBO KEY let go only ends what it began.
    boolean comboHeld, comboUsed;
    final java.util.HashSet<Integer> comboDown = new java.util.HashSet<Integer>();
    /** The last time each combo was made: a pad may send a trigger as a key and as an axis for one press. */
    final long[] comboAt = new long[Keymap.COMBO_NAMES.length];

    /** A key or trigger went down or up, out of a rebind: true if the combos took it. */
    boolean comboKey(int code, boolean down, int repeat) {
        if (!down && comboDown.remove(code)) {                // a combo's key let go: it did only its combo
            if (keys.comboOf(code) == Keymap.C_REWIND) rwCombo = false;
            return true;
        }
        int ck = keys.comboKey();
        if (menuOpen) {
            if (!down && ck > 0 && code == ck) { comboHeld = false; rwCombo = false; }
            return false;
        }
        if (ck > 0 && code == ck) {
            int f = keys.function(code);
            boolean gbaKey = Keymap.gameButton(f);
            if (down) {
                if (repeat == 0) { comboHeld = true; comboUsed = false; }
                return !gbaKey;               // a GBA button goes to the game; any other job waits for the release
            }
            boolean tap = comboHeld && !comboUsed;
            comboHeld = false;
            rwCombo = false;                  // REWIND's combo ends with either key
            if (gbaKey) return false;
            // its own job, as a press of it would do (REWIND is held, so it has none done on a release)
            if (tap && f >= 0 && f != Keymap.REWIND) { act(f, true, 0); act(f, false, 0); }
            return true;
        }
        if (comboHeld && down) {
            int c = keys.comboOf(code);
            if (c >= 0) {
                if (repeat == 0) { comboUsed = true; comboDown.add(code); combo(c); }
                return true;
            }
        }
        return false;
    }

    /** A combo made (Keymap.C_*). Slot 1 is the SAVE STATES page's first card, saved over without asking. */
    void combo(int c) {
        // REWIND is held: quick taps to go back a little must each count
        if (c == Keymap.C_REWIND) { if (started) { rwCombo = true; rewindStart(); } return; }
        long t = android.os.SystemClock.uptimeMillis();
        if (t - comboAt[c] < 250) return;
        comboAt[c] = t;
        if (!started) return;
        if (c == Keymap.C_FAST) toggleFast();
        else if (c == Keymap.C_SAVE1) emu.call(new Runnable() { public void run() { osd(saveSlot("slot1") ? "Saved to slot 1" : "Save failed"); } }, 0);
        else if (c == Keymap.C_LOAD1) emu.call(new Runnable() { public void run() {
            File f = new File(stateDir, "slot1.st");
            osd(!f.exists() ? "Slot 1 is empty" : Native.stateLoad(f.getAbsolutePath()) == 0 ? "Loaded slot 1" : "Load failed");
        } }, 0);
    }

    /** Fast forward on or off (Secret of Mana Dual 0.29: a press turns it on or off, the combo too).
     *  x3, sound off. */
    void toggleFast() { setFast(!ffOn); }
    void setFast(boolean on) {
        if (!started || on == ffOn) return;
        ffOn = on;
        osd(on ? "Fast forward" : "Normal speed");
    }

    // REWIND (0.12, native/rewind.c): held by its key (CONTROLLER BUTTONS, none at first) or its combo (L3 & X). While
    // held, each frame goes one state back with no buttons and no sound; play goes on from there when it's let go.
    volatile boolean rwKey, rwCombo;

    boolean rewindOn() { return prefs.getBoolean("rewind", true); }
    boolean rewinding() { return (rwKey || rwCombo) && started && !menuOpen && rewindOn(); }
    void rewindStart() { if (started) osd(rewindOn() ? "Rewind" : "Rewind is off"); }

    /** The menu opening and onPause let go of everything held (a key's up may never come). */
    void letGo() {
        comboHeld = false; rwKey = false; rwCombo = false; comboDown.clear();
        keyBits = 0; specialBits = 0; axisBits = 0;
    }

    private int lastNav;
    boolean l2, r2;

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if ((e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction() != MotionEvent.ACTION_MOVE)
            return super.dispatchGenericMotionEvent(e);
        float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        float sx = e.getAxisValue(MotionEvent.AXIS_X), sy = e.getAxisValue(MotionEvent.AXIS_Y);
        if (Math.abs(sx) > Math.abs(x)) x = sx;
        if (Math.abs(sy) > Math.abs(y)) y = sy;
        int b = 0;
        if (x < -0.5f) b |= Gba.LEFT; else if (x > 0.5f) b |= Gba.RIGHT;
        if (y < -0.5f) b |= Gba.UP; else if (y > 0.5f) b |= Gba.DOWN;
        if (menuOpen) {
            if (b != lastNav && b != 0) {
                String nav = (b & Gba.UP) != 0 ? "up" : (b & Gba.DOWN) != 0 ? "down" : (b & Gba.LEFT) != 0 ? "left" : "right";
                evalMenu("window.pad&&pad('" + nav + "')");
            }
            lastNav = b;
            axisBits = 0;
        } else axisBits = b;
        // Most pads report L2 and R2 as axes: they do what the L2 and R2 keys are bound to (QUICK SAVE and QUICK LOAD by
        // default), the combos first (L3 & L2 loads slot 1).
        boolean nl2 = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)) > 0.5f;
        boolean nr2 = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)) > 0.5f;
        if (rebindTarget >= 0 && menuOpen) {
            if (nl2 && !l2) capture(KeyEvent.KEYCODE_BUTTON_L2);
            else if (nr2 && !r2) capture(KeyEvent.KEYCODE_BUTTON_R2);
        } else if (!menuOpen) {
            if (nl2 != l2) trigger(KeyEvent.KEYCODE_BUTTON_L2, nl2);
            if (nr2 != r2) trigger(KeyEvent.KEYCODE_BUTTON_R2, nr2);
        } else {
            // in the menu a trigger let go still ends a combo it made, or the COMBO KEY's hold
            if (l2 && !nl2) comboKey(KeyEvent.KEYCODE_BUTTON_L2, false, 0);
            if (r2 && !nr2) comboKey(KeyEvent.KEYCODE_BUTTON_R2, false, 0);
        }
        l2 = nl2; r2 = nr2;
        return true;
    }

    /** A trigger read as an axis went down or up: as its key would (the combos first). */
    void trigger(int code, boolean down) {
        if (comboKey(code, down, 0)) return;
        int f = keys.function(code);
        if (f >= 0) act(f, down, 0);
    }

    static final Keymap.Namer KEY_NAMER = new Keymap.Namer() {
        public String name(int code) { return KeyEvent.keyCodeToString(code).replace("KEYCODE_", "").replace('_', ' '); }
    };
    // ------------------------------------------------------------------ JS helpers

    void evalMenu(final String js) { ui.post(new Runnable() { public void run() { menu.evaluateJavascript(js, null); } }); }
    void evalLink(final String js) { ui.post(new Runnable() { public void run() { link.evaluateJavascript(js, null); } }); }

    String romB64(int off, int len) {
        byte[] r = gfx.rom;
        if (r == null || off < 0 || off + len > r.length) return "";
        return Base64.encodeToString(r, off, len, Base64.NO_WRAP);
    }

    JSONObject romInfo() throws Exception {
        JSONObject o = new JSONObject();
        o.put("present", romFile.exists());
        if (romFile.exists() && gfx.rom != null) {
            o.put("ok", romCrc == Gba.ROM_CRC);
            o.put("crc", Long.toHexString(romCrc));
            o.put("name", prefs.getString("romName", "rom.gba"));
        }
        return o;
    }

    static long crcOf(byte[] b) {
        if (b == null) return 0;
        CRC32 c = new CRC32(); c.update(b, 0, b.length); return c.getValue();
    }

    // ------------------------------------------------------------------ menu graphics from the ROM (first start)
    /* The launcher's backdrop is the game's own title screen: on first start (and after a new ROM is picked) the emulation thread boots
     * the game with an empty, throwaway save folder, walks to the title on its own and keeps that screen's video memory (native/extract.c).
     * Cached per capture version + ROM CRC; nothing touches the real game.sav. */
    static final int KIT_VER = 1;
    long romCrc;
    volatile String kitState = "none";        // none | working | ready | failed
    Runnable pendingStart;
    volatile boolean starting, quitting;

    File kitFile() { return new File(getFilesDir(), "kit-" + KIT_VER + "-" + Long.toHexString(romCrc) + ".bin"); }

    static void deleteTree(File f) {
        File[] l = f.listFiles();
        if (l != null) for (File c : l) deleteTree(c);
        f.delete();
    }

    void ensureKit(boolean force) {
        if (starting || quitting) return;
        if (!romFile.exists() || romCrc != Gba.ROM_CRC || started) { if (!started) kitState = "none"; return; }
        final File out = kitFile();
        if (out.exists() && !force) { kitState = "ready"; return; }
        // 0.12 (Dual Playbook 05): a capture that took the app down isn't tried again by itself, so it can't stop every start.
        // kitTry is written before it runs and cleared after; still set, with a crash report from the last run, it failed.
        // SETTINGS > GAMEPLAY > CAPTURE TITLE AGAIN (force) tries anyway.
        if (prefs.getBoolean("kitTry" + KIT_VER, false)) {
            boolean crashed = !lastCrash.isEmpty();
            prefs.edit().remove("kitTry" + KIT_VER).putBoolean("kitFail" + KIT_VER, crashed || prefs.getBoolean("kitFail" + KIT_VER, false)).apply();
            if (crashed) Crash.note("The title capture stopped the app: it waits for capture title again");
        }
        if (!force && prefs.getBoolean("kitFail" + KIT_VER, false)) { kitState = "failed"; return; }
        if ("working".equals(kitState)) return;
        kitState = "working";
        prefs.edit().putBoolean("kitTry" + KIT_VER, true).commit();
        emu.call(new Runnable() { public void run() {
            File tmp = new File(getCacheDir(), "kitrun");
            deleteTree(tmp); tmp.mkdirs();
            long t0 = System.currentTimeMillis();
            Native.setOverclock(false);
            Crash.stage("title capture");
            int r = Native.extract(romFile.getAbsolutePath(), tmp.getAbsolutePath(), getFilesDir().getAbsolutePath(), out.getAbsolutePath());
            Native.setOverclock(prefs.getBoolean("overclock", true));
            deleteTree(tmp);
            Crash.stage("launcher");
            prefs.edit().remove("kitTry" + KIT_VER).apply();
            android.util.Log.i("CotmDual", "title capture " + r + " in " + (System.currentTimeMillis() - t0) + " ms");
            File[] old = getFilesDir().listFiles();
            if (r > 0 && old != null) for (File f : old) if (f.getName().startsWith("kit-") && !f.equals(out)) f.delete();
            kitState = r > 0 ? "ready" : "failed";
            prefs.edit().putBoolean("kitFail" + KIT_VER, r <= 0).apply();
            ui.post(new Runnable() { public void run() {
                evalMenu("window.refresh&&refresh()");
                boolean again = musicAgain; musicAgain = false;
                if (pendingStart != null) { Runnable request = pendingStart; pendingStart = null; request.run(); }
                else titleMusic.ensure(again);
            } });
        } }, 0);
    }

    String kitB64() {
        if (!"ready".equals(kitState)) return "";
        try {
            File f = kitFile(); byte[] b = new byte[(int) f.length()];
            java.io.DataInputStream in = new java.io.DataInputStream(new java.io.FileInputStream(f));
            in.readFully(b); in.close();
            return Base64.encodeToString(b, Base64.NO_WRAP);
        } catch (Exception e) { return ""; }
    }

    // ------------------------------------------------------------------ menu music (0.13, Dual Playbook 05)
    /* The launcher plays the game's own title theme, recorded from the ROM after the title's picture (native/titlemusic.c). TitleMusic keeps the file
     * and the player; this is the app's side of it. The game is booted as for the picture, with an empty, throwaway save folder. */
    TitleMusic titleMusic;
    private boolean musicAgain;               // Capture title again: the music too, once the picture is done
    private final TitleMusic.App musicApp = new TitleMusic.App() {
        public long rom() { return romFile.exists() && romCrc == Gba.ROM_CRC ? romCrc : 0; }
        public boolean onLauncher() { return menuOpen && resumed && !started && !starting && !quitting; }
        public boolean coreFree() { return !"working".equals(kitState); }
        public void run(Runnable job) { emu.call(job, 0); }
        public void stop(boolean on) { Native.musicStop(on); }
        public void changed() { evalMenu("window.refresh&&refresh()"); }
        public int record(File out) {
            File tmp = new File(getCacheDir(), "musicrun");
            deleteTree(tmp); tmp.mkdirs();
            long t0 = System.currentTimeMillis();
            Crash.stage("title music");
            Native.setOverclock(false);
            Native.rewindSet(false, REWIND_MB, 1);
            Native.setWide(0); Native.setLook(0);
            int ms = Native.music(romFile.getAbsolutePath(), tmp.getAbsolutePath(), getFilesDir().getAbsolutePath(), out.getAbsolutePath());
            Native.setOverclock(prefs.getBoolean("overclock", true));
            Native.rewindSet(prefs.getBoolean("rewind", true), REWIND_MB, 1);
            Native.setWide(wideW()); Native.setLook(lookOn() ? 1 : 0);
            Crash.stage("launcher");
            deleteTree(tmp);
            android.util.Log.i("CotmDual", "title music " + ms + " in " + (System.currentTimeMillis() - t0) + " ms");
            return ms;
        }
    };

    // ------------------------------------------------------------------ ROM picking

    void pickRom() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        try { startActivityForResult(i, PICK_ROM); } catch (Exception e) {
            Intent g = new Intent(Intent.ACTION_GET_CONTENT); g.setType("*/*"); g.addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(g, PICK_ROM);
        }
    }

    // ------------------------------------------------------------------ the game's own save (Settings > Gameplay, on the launcher)
    File saveFile() { return new File(getFilesDir(), "game.sav"); }

    /** A save file's 32 KB of cartridge RAM: a plain .sav or .srm, or a GameShark/SharkPort .sps or .xps. Null: not this game's. */
    static byte[] cartSave(byte[] b) {
        int o = 0, n = b.length;
        byte[] magic = "SharkPortSave".getBytes();
        if (n > 0x80 && b[0] == 0x0D && java.util.Arrays.equals(java.util.Arrays.copyOfRange(b, 4, 17), magic)) {
            o = 17 + 4;                                                    // its type, then three texts, each with its length first
            for (int i = 0; i < 3; i++) {
                if (o + 4 > n) return null;
                int l = le32(b, o);
                if (l < 0 || l > n - o - 4) return null;
                o += 4 + l;
            }
            o += 4 + 0x1C;                                                 // the data's length, and its own header
        }
        if (n - o < 0x8000) return null;
        byte[] r = java.util.Arrays.copyOfRange(b, o, o + 0x8000), name = "DRACULA AGB".getBytes();
        for (int i = 0; i < name.length; i++) if (r[i] != name[i]) return null;
        return r;
    }
    static int le32(byte[] b, int o) { return (b[o] & 255) | (b[o + 1] & 255) << 8 | (b[o + 2] & 255) << 16 | (b[o + 3] & 255) << 24; }

    /** A whole file, without java.nio.file (Android 8's: till 0.15 Export save would have closed the app on 6 and 7; tests/apilevel.py). */
    static byte[] fileBytes(File f) throws java.io.IOException {
        InputStream in = new java.io.FileInputStream(f);
        try {
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[65536]; int n;
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            return bo.toByteArray();
        } finally { in.close(); }
    }

    void saveIo(final int req) {
        if (started || starting) return;
        Intent i = new Intent(req == PICK_SAVE ? Intent.ACTION_OPEN_DOCUMENT : Intent.ACTION_CREATE_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType(req == PICK_SAVE ? "*/*" : "application/octet-stream");
        if (req == PUT_SAVE) i.putExtra(Intent.EXTRA_TITLE, "Circle of the Moon.sav");
        try { startActivityForResult(i, req); } catch (Exception e) { evalMenu("window.toast&&toast('No file picker found')"); }
    }

    /** Off the UI thread. Import: the old save is kept as game.sav.old, and Continue's state (which carries its own copy of the save) as before-import.st. */
    String saveIoDone(int req, Uri u) {
        try {
            if (req == PUT_SAVE) {
                byte[] s = fileBytes(saveFile());                          // read first: a save that can't be read leaves the picked file alone
                OutputStream o = getContentResolver().openOutputStream(u);
                o.write(s); o.close();
                return "Save exported";
            }
            InputStream in = getContentResolver().openInputStream(u);
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[65536]; int n;
            while ((n = in.read(buf)) > 0 && bo.size() < 0x100000) bo.write(buf, 0, n);
            in.close();
            byte[] s = cartSave(bo.toByteArray());
            if (s == null) return "Not a Circle of the Moon save";
            File tmp = new File(getFilesDir(), "save.tmp"), to = saveFile(), auto = new File(stateDir, "auto.st");
            FileOutputStream o = new FileOutputStream(tmp); o.write(s); o.close();
            if (to.exists()) { File old = new File(getFilesDir(), "game.sav.old"); old.delete(); if (!to.renameTo(old)) return "Could not keep the old save"; }
            if (!tmp.renameTo(to)) return "Could not write the save";
            if (auto.exists()) auto.renameTo(new File(stateDir, "before-import.st"));
            return "Save imported: pick Start game";
        } catch (Exception e) { return req == PUT_SAVE ? "Could not write that file" : "Could not read that file"; }
    }

    /** A ROM picked (0.12, Dual Playbook 05 "Should be standard" 1: a wrong file never replaces a good one, Mario 2 Dual's
     *  rule): read off the UI thread, checked by size and CRC, and only Circle of the Moon (USA) goes in as rom.gba. */
    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if ((req == PICK_SAVE || req == PUT_SAVE) && res == RESULT_OK && data != null && data.getData() != null) {
            final Uri f = data.getData(); final int q = req;
            new Thread(new Runnable() { public void run() {
                final String m = started || starting ? "Leave the game first" : saveIoDone(q, f);
                evalMenu("window.refresh&&refresh();window.toast&&toast(" + JSONObject.quote(m) + ")");
            } }).start();
            return;
        }
        if (req != PICK_ROM || res != RESULT_OK || data == null || data.getData() == null) { evalMenu("window.refresh&&refresh()"); return; }
        final Uri u = data.getData();
        new Thread(new Runnable() { public void run() {
            String msg = null;
            boolean took = false;
            try {
                InputStream in = getContentResolver().openInputStream(u);
                java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[65536]; int n; long total = 0;
                while ((n = in.read(buf)) > 0) { bo.write(buf, 0, n); total += n; if (total > 0x2000000) break; }
                in.close();
                byte[] rom = bo.toByteArray();
                long crc = crcOf(rom);
                if (total < 0x100000 || total > 0x2000000) msg = "Not a GBA ROM";
                else if (crc != Gba.ROM_CRC) msg = "Not Circle of the Moon (USA): CRC " + Long.toHexString(crc).toUpperCase();
                else {
                    File tmp = new File(getFilesDir(), "rom.tmp");
                    FileOutputStream out = new FileOutputStream(tmp);
                    out.write(rom); out.close();
                    if (!tmp.renameTo(romFile)) { romFile.delete(); if (!tmp.renameTo(romFile)) throw new java.io.IOException("rename"); }
                    String name = "rom.gba";
                    android.database.Cursor c = null;
                    try {
                        c = getContentResolver().query(u, new String[] { android.provider.OpenableColumns.DISPLAY_NAME }, null, null, null);
                        if (c != null && c.moveToFirst() && c.getString(0) != null) name = c.getString(0);
                    } catch (Exception ignored) {} finally { if (c != null) c.close(); }
                    prefs.edit().putString("romName", name).remove("kitFail" + KIT_VER).apply();
                    took = true;
                }
            } catch (Exception e) { msg = "Could not read that file"; }
            final String m = msg; final boolean ok = took;
            ui.post(new Runnable() { public void run() {
                if (ok) {
                    gfx.load(romFile);
                    romCrc = crcOf(gfx.rom);
                    pad.invalidate();
                    ensureKit(false);
                    titleMusic.ensure(false);
                    evalLink("window.onRom&&onRom()");
                }
                if (m != null) evalMenu("window.toast&&toast('" + m + "')");
                evalMenu("window.refresh&&refresh()");
            } });
        } }).start();
    }

    // ------------------------------------------------------------------ bridges

    /** Bridge for the launcher / pause menu page (assets/menu). */
    final class Host {
        @JavascriptInterface public String info() {
            try {
                JSONObject o = new JSONObject();
                o.put("version", VERSION);
                o.put("mode", started ? "pause" : "launcher");
                o.put("rom", romInfo());
                o.put("kit", kitState);
                o.put("titleMusic", titleMusic.state);
                o.put("auto", new File(stateDir, "auto.st").exists());
                JSONObject s = new JSONObject();
                s.put("aspect", prefs.getString("aspect", "3:2"));
                s.put("bezels", prefs.getBoolean("bezels", true));
                s.put("integer", prefs.getBoolean("integer", false));
                s.put("colorfix", prefs.getBoolean("colorfix", false));
                s.put("blend", prefs.getBoolean("blend", false));
                s.put("touch", prefs.getString("touch", "auto"));
                s.put("rewind", prefs.getBoolean("rewind", true));
                s.put("padOpacity", prefs.getInt("padOpacity", 70));
                s.put("split", prefs.getString("split", "auto"));
                s.put("swap", prefs.getBoolean("swap", false));
                s.put("gap", prefs.getInt("gap", 0));
                s.put("side", prefs.getBoolean("side", false));
                s.put("layout", LayoutPick.pick(prefs.getString("layout", LayoutPick.AUTO)));
                s.put("linkOn", linkOn());
                s.put("useExternal", prefs.getBoolean("useExternal", true));
                s.put("skipLauncher", prefs.getBoolean("skipLauncher", false));
                s.put("audio", prefs.getBoolean("audio", true));
                s.put("overclock", prefs.getBoolean("overclock", true));
                s.put("music", prefs.getBoolean("music", true));
                s.put("romMenu", prefs.getBoolean("romMenu", true));
                s.put("stats", prefs.getBoolean("stats", false));
                s.put("wide", wideOn());
                s.put("light", lightSet());
                s.put("depth", effect("depth"));
                s.put("hits", effect("hits"));
                s.put("water", effect("water"));
                s.put("screen", screenSet());
                s.put("hasSave", saveFile().exists());
                s.put("bossBars", prefs.getBoolean("bossBars", true));
                s.put("trackPin", prefs.getBoolean("trackPin", true));
                s.put("devUnlock", prefs.getBoolean("devUnlock", false));
                s.put("codeHealth", prefs.getBoolean("codeHealth", false));
                o.put("settings", s);
                o.put("devUsed", devUsed);
                o.put("controller", controllerConnected());
                if (!lastCrash.isEmpty()) {
                    JSONArray cr = new JSONArray();
                    for (String l : lastCrash) cr.put(l);
                    o.put("crash", cr);
                    o.put("crashFile", new File(Crash.outDir, "last-crash.txt").exists());
                }
                o.put("screens", root.describe());
                o.put("linkShown", linkVisibleSomewhere());
                JSONArray slots = new JSONArray();
                for (int i = 1; i <= SLOTS; i++) {
                    File f = new File(stateDir, "slot" + i + ".st");
                    JSONObject sl = new JSONObject();
                    sl.put("n", i);
                    sl.put("time", f.exists() ? f.lastModified() : 0);
                    slots.put(sl);
                }
                o.put("slots", slots);
                o.put("ra", raJson());                                    // 0.12
                return o.toString();
            } catch (Exception e) { return "{}"; }
        }
        // SETTINGS > RETROACHIEVEMENTS (0.12): on or off, the app's own login box (the password never comes to the page),
        // log out; the ACHIEVEMENTS page's list (Ra.achievementsJson), or "null"
        @JavascriptInterface public void raOn(final boolean on) { ui.post(new Runnable() { public void run() { ra.setOn(on); } }); }
        @JavascriptInterface public void raLogin() { ui.post(new Runnable() { public void run() { showRaLogin(); } }); }
        @JavascriptInterface public void raLogout() { ui.post(new Runnable() { public void run() { ra.logout(); } }); }
        @JavascriptInterface public String raList() { return ra.achievementsJson(); }
        /** The launcher's crash card was read: it goes. */
        @JavascriptInterface public void crashSeen() { ui.post(new Runnable() { public void run() { lastCrash.clear(); } }); }
        @JavascriptInterface public String kit() { return kitB64(); }
        @JavascriptInterface public void rebuildKit() { ui.post(new Runnable() { public void run() {
            titleMusic.stop(); musicAgain = true;
            prefs.edit().remove("kitFail" + KIT_VER).apply(); ensureKit(true);
            if (!"working".equals(kitState)) musicAgain = false;
            evalMenu("window.refresh&&refresh()"); } }); }
        /** Menu music: play or pause it (menu.js music()); true when there's a recording. */
        @JavascriptInterface public boolean titleMusic(final boolean on) {
            ui.post(new Runnable() { public void run() { titleMusic.play(on); } });
            return "ready".equals(titleMusic.state);
        }
        @JavascriptInterface public String rom(int off, int len) { return romB64(off, len); }
        @JavascriptInterface public void importSave() { ui.post(new Runnable() { public void run() { saveIo(PICK_SAVE); } }); }
        @JavascriptInterface public void exportSave() { ui.post(new Runnable() { public void run() { saveIo(PUT_SAVE); } }); }
        @JavascriptInterface public void pickRom() { ui.post(new Runnable() { public void run() { if (!starting && pendingStart == null) MainActivity.this.pickRom(); } }); }
        @JavascriptInterface public void start(final boolean cont) { ui.post(new Runnable() { public void run() { startGame(cont); } }); }
        @JavascriptInterface public void resume() { ui.post(new Runnable() { public void run() { if (started) closeMenu(); } }); }
        @JavascriptInterface public void reset() {
            if (!started || !emu.call(new Runnable() { public void run() { Native.reset(); } }, 1000)) { notice("Reset failed"); return; }
            ui.post(new Runnable() { public void run() { closeMenu(); } });
        }
        @JavascriptInterface public boolean save(final int slot) {
            final boolean[] ok = { false };
            emu.call(new Runnable() { public void run() { ok[0] = started && saveSlot("slot" + slot); } }, 3000);
            return ok[0];
        }
        @JavascriptInterface public boolean load(final int slot) {
            final File f = new File(stateDir, "slot" + slot + ".st");
            if (!f.exists()) return false;
            final boolean[] ok = { false };
            if (quitting || starting) return false;
            if (!started) {
                ui.post(new Runnable() { public void run() { startSession("slot" + slot); } });
                return true; // accepted; startSession reports any error on the launcher
            }
            emu.call(new Runnable() { public void run() { ok[0] = Native.stateLoad(f.getAbsolutePath()) == 0; } }, 3000);
            if (ok[0]) ui.post(new Runnable() { public void run() { closeMenu(); osd("Loaded slot " + slot); } });
            return ok[0];
        }
        @JavascriptInterface public String thumb(int slot) { return slotThumb(slot); }
        @JavascriptInterface public void quit() { ui.post(new Runnable() { public void run() { quitToLauncher(); } }); }
        @JavascriptInterface public void exit() { ui.post(new Runnable() { public void run() { finish(); } }); }
        @JavascriptInterface public void set(final String k, final String v) {
            ui.post(new Runnable() { public void run() {
                SharedPreferences.Editor ed = prefs.edit();
                if (v.equals("true") || v.equals("false")) ed.putBoolean(k, v.equals("true"));
                else if (k.equals("padOpacity") || k.equals("gap")) ed.putInt(k, Integer.parseInt(v));
                else ed.putString(k, v);
                ed.apply();
                if (k.equals("colorfix")) Native.setColorCorrection(v.equals("true"));
                if (k.equals("blend")) Native.setFrameBlend(v.equals("true"));
                if (k.equals("overclock")) Native.setOverclock(v.equals("true"));
                if (k.equals("wide") || k.equals("light") || k.equals("depth") || k.equals("hits") || k.equals("water") || k.equals("screen")) { applyLook(); lookCore(); }
                if (k.equals("screen")) evalLink("window.onScreen&&onScreen(" + JSONObject.quote(v) + ")");
                if (k.equals("rewind")) { final boolean on = v.equals("true"); emu.call(new Runnable() { public void run() { Native.rewindSet(on, REWIND_MB, 1); } }, 0); }
                if (k.equals("linkOn") && v.equals("false")) linkOverlay = false;
                if (k.equals("useExternal") || k.equals("layout") || k.equals("linkOn")) updatePresentation();
                if (k.equals("layout") || k.equals("linkOn")) setPanel(false, false);
                applySettings();
                setHud();
            } });
        }
        /** SETTINGS > LINK PANEL's rows and SIGNED CARDS' DELETE (0.17): what the menu changed in the Link page's own store,
         *  as JSON (link.js onMenu). */
        @JavascriptInterface public void tellLink(String json) {
            try { evalLink("window.onMenu&&onMenu(" + new JSONObject(json).toString() + ")"); } catch (Exception ignored) {}
        }
        @JavascriptInterface public String binds() { return keys.describe(Gba.BUTTON_NAMES, KEY_NAMER); }
        @JavascriptInterface public String dev(String what) { return prefs.getBoolean("devUnlock", false) ? devAction(what) : "LOCKED"; }
        @JavascriptInterface public void rebind(int row) { askKey(row); }
        @JavascriptInterface public void cancelRebind() { rebindTarget = -1; }
        /** BACK TO DEFAULTS: the buttons and the combos. */
        @JavascriptInterface public void resetBinds() {
            keys.defaults();
            prefs.edit().remove("keyBinds").remove("comboBinds").apply();
        }
        @JavascriptInterface public void showLink(final boolean on) {
            ui.post(new Runnable() { public void run() {
                if (on && !linkOn()) return;
                if (singleScreen()) {
                    if (on) closeMenu();
                    setPanel(on, true);
                    return;
                }
                linkOverlay = on;
                root.requestLayout();
                setHud();
                if (on) closeMenu();
            } });
        }
    }

    /** Bridge for the Link page (assets/link). Same idea as the Link apps' window.Native, answered from emulator RAM. */
    final class LinkBridge {
        @JavascriptInterface public String version() { return VERSION; }
        /** The screen look, as the page loads; changes come through onScreen. */
        @JavascriptInterface public String screen() { return screenSet(); }
        @JavascriptInterface public boolean dual() { return true; }
        @JavascriptInterface public boolean running() { return started && linkOn() && Native.peek(0) >= 0; }
        @JavascriptInterface public String mem(String spec) { return started ? Native.mem(spec) : ""; }
        /** DROPS (native/cotmwatch.c): kills, the drop tracked, bosses; an enemy's picture as the game has drawn it; what to track (0, 0: nothing). */
        @JavascriptInterface public String watch() { return started ? Native.watch() : ""; }
        @JavascriptInterface public String pic(int id) { byte[] b = Native.pic(id); return b == null ? "" : Base64.encodeToString(b, Base64.NO_WRAP); }
        @JavascriptInterface public void target(final int enemy, final int item) { emu.call(new Runnable() { public void run() { Native.target(enemy, item); } }, 500); }
        @JavascriptInterface public String kit() { return kitB64(); }
        @JavascriptInterface public String rom(int off, int len) { return romB64(off, len); }
        @JavascriptInterface public boolean overlay() { return linkOverlay; }
        /** SINGLE SCREEN: the page is in the slide-in panel. */
        @JavascriptInterface public boolean panelOn() { return singleScreen(); }
        @JavascriptInterface public void panel(final boolean open) {
            ui.post(new Runnable() { public void run() { setPanel(open, true); } });
        }
        /** The end card's signing field over the whole screen, and its small box after (Dual Playbook 05). */
        @JavascriptInterface public void panelFull(final boolean on) { ui.post(new Runnable() { public void run() { setPanelFull(on); } }); }
        @JavascriptInterface public void panelCompact(final boolean on) { ui.post(new Runnable() { public void run() { setPanelCompact(on); } }); }
        @JavascriptInterface public void close() {
            ui.post(new Runnable() { public void run() { linkOverlay = false; root.requestLayout(); setHud(); } });
        }
        @JavascriptInterface public boolean devUsed() { return devUsed; }
        /** The pause menu is up over a running game (0.12): the page keeps its last view, dimmed (Dual Playbook 05, quiet screen). */
        @JavascriptInterface public boolean paused() { return started && menuOpen; }
    }

    // ------------------------------------------------------------------ emulation thread

    final class Emu extends Thread {
        private final Object pauseLock = new Object();
        private volatile boolean paused = true, quit;
        private final ConcurrentLinkedQueue<Runnable> jobs = new ConcurrentLinkedQueue<Runnable>();
        private int fw, fh;
        private final ByteBuffer px = ByteBuffer.allocateDirect(Gba.WIDE_W * 160 * 2).order(ByteOrder.nativeOrder());
        private final short[] samples = new short[16384];
        private AudioOut audio;
        final VSync vsync = new VSync();
        volatile String stats = "";
        private long frame;
        private boolean comboHeld;
        private boolean rwFast, rwWas;               // the states taken every third frame (fast); REWIND held last refresh
        private String rwMsg = "";
        private boolean batteryError;
        private long rwMsgAt;

        Emu() { super("emu"); }

        void setPaused(boolean p) {
            paused = p;
            if (p) vsync.stop(); else vsync.start();
            final AudioOut a = audio;
            if (a != null) { if (p) a.pause(); else { a.resync(); a.play(); } }
            synchronized (pauseLock) { pauseLock.notifyAll(); }
        }

        void quit() { quit = true; setPaused(true); }

        /** Positive deadlines are for synchronous bridge requests. Zero just enqueues. */
        boolean call(Runnable r, long timeoutMs) {
            if (timeoutMs <= 0 || Thread.currentThread() == this) {
                enqueue(r);
                return true;
            }
            EmuCommand command = new EmuCommand(r);
            enqueue(command);
            return command.await(timeoutMs);
        }

        void enqueue(Runnable r) {
            jobs.add(r);
            synchronized (pauseLock) { pauseLock.notifyAll(); }
        }

        void newSession() {
            frame = 0; batteryError = false; fw = fh = 0;
 game.over = null; game.overBosses = 0;
            double rate = Native.rate();
            if (audio != null) { audio.release(); audio = null; }
            audio = new AudioOut((int) Math.round(rate > 0 ? rate : 48000));
            if (!paused) audio.play();
        }

        /** The newest picture, for a state's slot picture (on this thread, between frames: px holds it), or null. */
        Bitmap lastFrame() {
            if (fw <= 0 || fh <= 0) return null;
            Bitmap b = Bitmap.createBitmap(fw, fh, Bitmap.Config.RGB_565);
            px.rewind(); b.copyPixelsFromBuffer(px); px.rewind();
            return b;
        }

        /*
         * Pacing: one emulated frame per display refresh (or per N refreshes on 120/144 Hz screens) when the
         * display is within 2% of the NES rate, so every frame is shown exactly once. Otherwise (e.g. 90 Hz) an
         * accumulator decides how many frames to run on each refresh. Audio is resampled to follow (AudioOut).
         * Without vsync ticks (window hidden) it falls back to a timer.
         */
        @Override public void run() {
            long seen = 0, next = System.nanoTime(), statT = System.nanoTime();
            double acc = 0;
            int statFrames = 0, vsyncsSinceRun = 0;
            while (!quit) {
                Runnable j;
                while ((j = jobs.poll()) != null) j.run();
                if (paused || !started) {
                    synchronized (pauseLock) {
                        if ((paused || !started) && jobs.isEmpty() && !quit) {
                            try { pauseLock.wait(200); } catch (InterruptedException ignored) {}
                        }
                    }
                    seen = vsync.count(); next = System.nanoTime(); acc = 0;
                    continue;
                }
                double coreFps = Native.fps(); if (coreFps <= 0) coreFps = Gba.FPS;
                double hz = vsync.hz();
                int runs;
                double effFps;
                long v = vsync.waitAfter(seen, 50);
                if (v < 0) {                                    // no vsync: timer pacing
                    next += (long) (1e9 / coreFps);
                    long wait = next - System.nanoTime();
                    if (wait > 0) { try { Thread.sleep(wait / 1000000, (int) (wait % 1000000)); } catch (InterruptedException ignored) {} }
                    else if (wait < -100000000) next = System.nanoTime();
                    runs = 1; effFps = coreFps;
                } else {
                    long ticks = Math.min(v - seen, 4);
                    seen = v;
                    next = System.nanoTime();
                    int m = (int) Math.round(hz / coreFps);
                    if (m >= 1 && Math.abs(hz / m - coreFps) / coreFps < 0.02) {
                        vsyncsSinceRun += ticks;
                        runs = vsyncsSinceRun / m;              // normally 1; 2 after a missed refresh
                        vsyncsSinceRun -= runs * m;
                        effFps = hz / m;
                    } else {
                        acc += ticks * coreFps / hz;
                        runs = (int) acc; acc -= runs;
                        effFps = coreFps;
                    }
                    if (runs > 2) runs = 2;
                }
                if (runs == 0) continue;
                boolean rew = rewinding();
                boolean fast = !rew && ffOn;
                if (fast) runs *= 3;
                // REWIND: while fast, a state every third frame, so a refresh's three frames take one
                if (fast != rwFast) { rwFast = fast; Native.rewindEvery(fast ? 3 : 1); }
                if (rew != rwWas) { rwWas = rew; rwMsg = ""; }
                boolean audioOn = prefs.getBoolean("audio", true);
                int r = 0;
                boolean lit = lookOn();
                for (int i = 0; i < runs; i++) {
                    if (lit) Native.setLook(!fast || i == runs - 1 ? 1 : 0);   // LOOKS: its pictures only for the frame that is shown
                    if (rew) {                                  // a step back (rewind.c), drawn by a frame with no buttons
                        int s = Native.rewindStep();
                        if (s < 0) break;                       // nothing kept yet (just loaded)
                        int rr = Native.runFrame(0, px);
                        if (rr != 0) r = rr;
                        frame++;
                        Native.audio(samples);                  // no sound going back
                        String m = s == 0 ? "No further back" : "Rewind";
                        if (!m.equals(rwMsg) || frame - rwMsgAt >= 60) { rwMsg = m; rwMsgAt = frame; osd(m); }
                        continue;
                    }
                    int turbo = ((frame >> 1) & 1) == 0 ? 0 : ((specialBits & 1) != 0 ? Gba.B : 0) | ((specialBits & 2) != 0 ? Gba.A : 0);
                    int bits = keyBits | axisBits | pad.bits | turbo;
                    boolean combo = (bits & (Gba.SELECT | Gba.START)) == (Gba.SELECT | Gba.START);
                    if (combo && !comboHeld) {                      // SELECT+START: pause menu (once per press)
                        comboHeld = true;
                        ui.post(new Runnable() { public void run() { openMenu(); } });
                        break;
                    }
                    if (!combo) comboHeld = false;
                    if (combo) bits &= ~(Gba.SELECT | Gba.START);   // still held after the menu: the game doesn't see it
                    int rr = Native.runFrame(bits, px);
                    if (codeHealth && frame % 30 == 0) applyCodes();
                    if (rr != 0) r = rr;
                    frame++;
                    int n = Native.audio(samples);
                    if (!fast && audioOn && audio != null) audio.write(samples, n, coreFps / effFps);
                    if (frame % 6 == 0) readOver();
                    if (frame % 1800 == 0) Native.watchSave(watchFile().getAbsolutePath());
                    if (frame % 600 == 0) {
                        boolean failed = Native.saveFlush() < 0;
                        if (failed && !batteryError) notice("Battery save failed. Will retry.");
                        batteryError = failed;
                    }         // the game save, when it changed
                }
                if (r != 0) publish(r >> 16, r & 0xFFFF);
                statFrames += runs;
                long now = System.nanoTime();
                if (now - statT >= 1000000000L) {
                    stats = String.format("%.1f FPS  %.0f HZ  AUD %d%%", statFrames * 1e9 / (now - statT), hz,
                            audio != null ? (int) (audio.fill * 100) : 0);
                    statFrames = 0; statT = now;
                    if (game.showStats) game.postInvalidate();
                }
            }
            if (audio != null) audio.release();
            vsync.stop();
        }

        /** The new picture to the screen (0.12: through GameView's FrameQueue, the bitmap written on the UI thread). */
        private void publish(int w, int h) {
            fw = w; fh = h;
            game.post(px, w, h);
            LookView l = look;
            if (l != null && lookOn()) l.frame();
        }

        private int[] overBuf = new int[17];
        private int overGot = -1;
        /** The bosses' HP and the tracked drop for the picture (GameView.drawOver). */
        private void readOver() {
            int[] o = new int[17];
            int n = Native.over(o);
            if (o[1] > 0 && o[4] >= 0 && overGot < 0 && overBuf[1] == o[1])
                osd("Got one: " + gfx.item(o[1]) + ", after " + o[4] + (o[4] == 1 ? " kill" : " kills"));
            overGot = o[1] > 0 ? o[4] : -1;
            overBuf = o;
            game.over = o; game.overBosses = n;
        }
    }

    static String md5(byte[] b) {
        try {
            MessageDigest d = MessageDigest.getInstance("MD5");
            StringBuilder sb = new StringBuilder();
            for (byte x : d.digest(b)) sb.append(String.format("%02x", x & 255));
            return sb.toString();
        } catch (Exception e) { return ""; }
    }

    Rect hingeRect() { return root.hinge; }

    // ------------------------------------------------------------------ RetroAchievements (0.12, softcore only)
    // Fire Emblem Dual 0.43's way (Dual Playbook 13): Ra.java drives native/ra.c (the login, the set at each game, the
    // network, the messages); this gives it the native calls, the preferences, the cards and the login box. The frames
    // are runFrame's own (gbajni.c), and progress goes beside each state there.

    Ra ra;
    /** The Activity is in front (rc_client's pings and retries run from raTick while not in play). */
    volatile boolean resumed;

    /** The ROM in play: the Dual takes one ROM, so its file is enough (a new pick gets a new time), and a set isn't
     *  fetched again for the same file. */
    String romKey() { return romFile.length() + ":" + romFile.lastModified(); }

    final Ra.Core raCore = new Ra.Core() {
        public boolean init() { return Native.raInit(); }
        public void login(byte[] u, byte[] s, boolean token) { Native.raLogin(u, s, token); }
        public void logout() { Native.raLogout(); }
        public void load(String rom) { Native.raLoad(rom); }
        public void unload() { Native.raUnload(); }
        public void reset() { Native.raReset(); }
        public void idle() { Native.raIdle(); }
        public String[] next(int ms) { return Native.raNext(ms); }
        public void reply(int id, int status, byte[] body) { Native.raReply(id, status, body); }
        public byte[] poll() { return Native.raPoll(); }
        public byte[] user() { return Native.raUser(); }
        public byte[] game() { return Native.raGame(); }
        public byte[] list() { return Native.raList(); }
        public String agentClause() { return Native.raUserAgent(); }
    };

    final Ra.Store raStore = new Ra.Store() {
        public boolean flag(String k) { return prefs.getBoolean(k, false); }
        public void flag(String k, boolean v) { prefs.edit().putBoolean(k, v).apply(); }
        public String str(String k) { return prefs.getString(k, null); }
        public void str(String k, String v) {
            if (v == null) prefs.edit().remove(k).apply(); else prefs.edit().putString(k, v).apply();
        }
    };

    final Ra.Ui raUi = new Ra.Ui() {
        /** Cards over the game: only while a game runs (the menu says the rest). The game view keeps them and
         *  draws them itself. */
        public void card(String head, String title, String desc, String image) {
            if (!started) return;
            game.showCard(head, title, desc, image);
        }
        public void say(String m) { evalMenu("window.say&&say(" + JSONObject.quote(Ra.plain(m)) + ")"); }
        public void refresh() { evalMenu("window.refresh&&refresh()"); }
    };

    /** Five times a second, the events as messages; once a second rc_client's pings and retries while no frames run
     *  (the menu, paused, the launcher, the app behind another). */
    int raTicks;
    final Runnable raTick = new Runnable() { public void run() {
        ra.pump();
        if (++raTicks % 5 == 0 && !(started && !menuOpen && resumed)) ra.idle();
        ui.postDelayed(this, 200);
    } };

    android.app.AlertDialog raDialog;

    /** SETTINGS > RETROACHIEVEMENTS > LOG IN: the player's RetroAchievements.org name and password, typed here (the
     *  password field never reaches the menu page). The password goes to Ra.login once and the field is cleared. */
    void showRaLogin() {
        if (raDialog != null) return;
        float dp = getResources().getDisplayMetrics().density;
        int padPx = (int) (20 * dp);
        android.widget.LinearLayout box = new android.widget.LinearLayout(this);
        box.setOrientation(android.widget.LinearLayout.VERTICAL);
        box.setPadding(padPx, padPx / 2, padPx, 0);
        android.widget.TextView note = new android.widget.TextView(this);
        note.setText("Your RetroAchievements.org account. The password is sent once, to retroachievements.org, and "
                + "not kept: the app keeps the login token it gets back. Softcore only.");
        note.setPadding(0, 0, 0, padPx / 2);
        final android.widget.EditText name = new android.widget.EditText(this);
        name.setHint("User name");
        name.setSingleLine(true);
        name.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        if (android.os.Build.VERSION.SDK_INT >= 26) name.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
        name.setText(ra.savedName());
        final android.widget.EditText pass = new android.widget.EditText(this);
        pass.setHint("Password");
        pass.setSingleLine(true);
        pass.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        if (android.os.Build.VERSION.SDK_INT >= 26) pass.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        box.addView(note);
        box.addView(name);
        box.addView(pass);
        final android.app.AlertDialog d = new android.app.AlertDialog.Builder(this,
                android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("RetroAchievements")
                .setView(box)
                .setPositiveButton("Log in", null)
                .setNegativeButton("Cancel", null)
                .create();
        d.setOnShowListener(new android.content.DialogInterface.OnShowListener() {
            public void onShow(android.content.DialogInterface di) {
                d.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener(new View.OnClickListener() {
                    public void onClick(View v) {
                        String n = name.getText().toString().trim();
                        android.text.Editable e = pass.getText();
                        if (n.isEmpty() || e.length() == 0) return;
                        char[] pw = new char[e.length()];
                        e.getChars(0, e.length(), pw, 0);
                        e.clear();
                        ra.login(n, pw);   // wipes pw
                        d.dismiss();
                    }
                });
                (name.length() == 0 ? name : pass).requestFocus();
            }
        });
        d.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
            public void onDismiss(android.content.DialogInterface di) {
                pass.getText().clear();
                raDialog = null;
                immersive();
                if (menuOpen) menu.requestFocus();
            }
        });
        d.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE);
        raDialog = d;
        d.show();
    }

    /** The menu's view of RetroAchievements (Host.info's "ra"), its text in the game's letters (Ra.plain). Any thread. */
    JSONObject raJson() throws Exception {
        JSONObject r = new JSONObject();
        if (ra == null) return r;
        r.put("on", ra.on());
        String[] u = ra.userInfo();
        r.put("user", u != null ? Ra.plain(u[0]) : "");
        r.put("points", u != null ? u[1] : "");
        r.put("saved", Ra.plain(ra.savedName()));
        r.put("state", ra.user == Ra.USER_LOGGING_IN ? "busy" : ra.user == Ra.USER_FAILED ? "failed"
                : ra.user == Ra.USER_IN ? "in" : "none");
        r.put("err", Ra.plain(ra.userErr));
        String[] g = ra.gameInfo();
        if (g != null) { r.put("game", Ra.plain(g[0])); r.put("unlocked", g[1]); r.put("total", g[2]); }
        r.put("loading", ra.game == Ra.GAME_LOADING);
        r.put("noSet", ra.game == Ra.GAME_NO_SET);
        r.put("noSetWhy", ra.game == Ra.GAME_NO_SET ? Ra.plain(ra.noSetWhy) : "");
        r.put("gameErr", ra.game == Ra.GAME_FAILED ? Ra.plain(ra.gameErr) : "");
        return r;
    }
}
