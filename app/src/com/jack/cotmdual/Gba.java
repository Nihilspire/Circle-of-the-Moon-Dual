package com.jack.cotmdual;

/** GBA constants: libretro joypad bits, and Castlevania: Circle of the Moon (USA, AAME) RAM and ROM addresses. See RAM-MAP.md. */
final class Gba {
    private Gba() {}
    /** GBA BGR555 -> ARGB */
    static int color(int c) {
        int r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
        return 0xFF000000 | ((r << 3 | r >> 2) << 16) | ((g << 3 | g >> 2) << 8) | (b << 3 | b >> 2);
    }

    // RETRO_DEVICE_ID_JOYPAD_* bits
    static final int B = 1, Y = 1 << 1, SELECT = 1 << 2, START = 1 << 3, UP = 1 << 4, DOWN = 1 << 5,
            LEFT = 1 << 6, RIGHT = 1 << 7, A = 1 << 8, X = 1 << 9, L = 1 << 10, R = 1 << 11;
    /** Bindable functions, by Keymap's index (stored, so new ones go at the end). */
    static final String[] BUTTON_NAMES = { "Up", "Down", "Left", "Right", "B", "A", "SELECT", "START", "Turbo B", "Turbo A",
            "Pause menu", "Fast-forward", "Quick save", "Quick load", "L", "R", "Link map", "Rewind", "Link panel" };
    static final int[] BUTTON_BITS = { UP, DOWN, LEFT, RIGHT, B, A, SELECT, START, 0, 0, 0, 0, 0, 0, L, R, 0, 0, 0 };
    static int bit(int btn) { return btn >= 0 && btn < BUTTON_BITS.length ? BUTTON_BITS[btn] : 0; }
    /** The turbo buttons' bits in specialBits (held). */
    static int special(int btn) { return btn == 8 || btn == 9 ? 1 << (btn - 8) : 0; }

    /** WIDE: 16:9 at the game's own pixel size. */
    static final int WIDE_W = 284;

    // ---- EWRAM
    static final int PLAY = 0x02025858;           // u32, 1 while a game is on (the game's menus too)
    static final int SCENE = 0x02025846;          // 1 while a scene or a talk runs
    static final int AREA = 0x020253FC, ROOM = 0x020253FD;
    static final int TIMER = 0x020253F8;          // u32, frames
    static final int HP = 0x0202562E, HP_MAX = 0x02025632, MP = 0x02025636, MP_MAX = 0x0202563A, HEARTS = 0x0202563C, HEARTS_MAX = 0x0202563E;
    static final int CARDS = 0x02025674;          // u8[20]: 10 attribute, 10 action
    static final int ITEMS = 0x020256ED;          // u8[54]: items 1 to 54
    static final int RELICS = 0x0202572F;         // u8[9]
    static final int MAIN_LAYER = 0x02027898;     // the background layer the room stands on, less one
    static final int BG_CNT = 0x04000008;

    // ---- ROM (file offsets)
    static final long ROM_CRC = 0x1CC059A4L;      // the whole 8 MB file, game code AAME
    static final int ROM_STRINGS = 0x6707D8, ROM_FONT = 0x6711E8;
    static final int STR_ITEMS = 182;
    static final int[] STR_AREAS = { 291, 292, 293, 295, 297, 299, 301, 303, 304, 306, 308, 310, 311, 313, 315 };

    static final double FPS = 59.7275;

    static int u16(int a) { return Native.peek(a) | Native.peek(a + 1) << 8; }
    static int s16(int a) { return (short) u16(a); }
    static int u32(int a) { return u16(a) | u16(a + 2) << 16; }

    /** True while a game is on (its own menus included), not at the title. */
    static boolean inGame() { return u32(PLAY) == 1; }

    static String bossName(int id) {
        switch (id) {
            case 68: return "Cerberus"; case 76: return "Necromancer"; case 84: return "Iron Golem"; case 89: return "Adramelech";
            case 95: return "Dragon Zombies"; case 100: return "Death"; case 101: return "Camilla"; case 102: return "Hugh";
            case 103: case 104: return "Dracula"; default: return "";
        }
    }
}
