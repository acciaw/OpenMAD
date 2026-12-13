"""QMK keycode names, enough to label a keymap readably.

Not exhaustive, it covers the basic HID usage range plus the QMK special ranges
these keyboards actually use (layer keys, modifiers, media, lighting, macros
and the vendor's own functions). Anything unrecognised is rendered as hex
rather than guessed at.
"""

from __future__ import annotations

from .protocol import MATRIX_COLS, MATRIX_ROWS

# Basic HID keyboard usages and the QMK names for them.
BASIC: dict[int, str] = {
    0x00: "----",   # KC_NO
    0x01: "XXXX",   # KC_TRNS / transparent
    0x28: "Enter",
    0x29: "Esc",
    0x2A: "Bspc",
    0x2B: "Tab",
    0x2C: "Space",
    0x2D: "-",
    0x2E: "=",
    0x2F: "[",
    0x30: "]",
    0x31: "\\",
    0x32: "#",
    0x33: ";",
    0x34: "'",
    0x35: "`",
    0x36: ",",
    0x37: ".",
    0x38: "/",
    0x39: "Caps",
    0x46: "PrtSc",
    0x47: "ScrLk",
    0x48: "Pause",
    0x49: "Ins",
    0x4A: "Home",
    0x4B: "PgUp",
    0x4C: "Del",
    0x4D: "End",
    0x4E: "PgDn",
    0x4F: "Rgt",
    0x50: "Lft",
    0x51: "Dn",
    0x52: "Up",
    # The ISO-only key between LShift and Z.
    0x64: "ISO\\",
    0x65: "App",
    0xE0: "LCtl",
    0xE1: "LSft",
    0xE2: "LAlt",
    0xE3: "LGui",
    0xE4: "RCtl",
    0xE5: "RSft",
    0xE6: "RAlt",
    0xE7: "RGui",
}
for _i in range(26):
    BASIC[0x04 + _i] = chr(ord("A") + _i)
for _i, _ch in enumerate("1234567890"):
    BASIC[0x1E + _i] = _ch
for _i in range(12):
    BASIC[0x3A + _i] = f"F{_i + 1}"
for _i in range(12):
    BASIC[0x68 + _i] = f"F{_i + 13}"

# QMK 16-bit layer ranges, modern (post-keycode-rework) layout, 0x20 apart.
# Confirmed against this device: the Fn key at row 4 col 10 reads 0x5221, which
# is MO(1) under this scheme. That also matches Tu.layer = 0x52 in the bundle.
_LAYER_RANGES: tuple[tuple[int, str], ...] = (
    (0x5200, "TO({})"),
    (0x5220, "MO({})"),
    (0x5240, "DF({})"),
    (0x5260, "TG({})"),
    (0x5280, "OSL({})"),
)
_LAYER_SPAN = 0x1F


# Media, system and mouse keys: the QMK basic range above the keyboard usages.
# These are the ones the stock web app offers on its System and Expand tabs.
BASIC.update({
    0xA5: "Power", 0xA6: "Sleep", 0xA7: "Wake", 0xA8: "Mute", 0xA9: "Vol+",
    0xAA: "Vol-", 0xAB: "Next", 0xAC: "Prev", 0xAD: "Stop", 0xAE: "Play",
    0xAF: "Media", 0xB0: "Eject", 0xB1: "Mail", 0xB2: "Calc", 0xB3: "MyPC",
    0xB4: "Search", 0xB5: "WHome", 0xB6: "WBack", 0xB7: "WFwd", 0xB8: "WStop",
    0xB9: "WRef", 0xBA: "WFav", 0xBB: "FFwd", 0xBC: "Rwnd", 0xBD: "Bri+",
    0xBE: "Bri-", 0xC1: "MCtl", 0xC2: "LPad",
    0xCD: "MsUp", 0xCE: "MsDn", 0xCF: "MsLft", 0xD0: "MsRgt",
    0xD1: "Btn1", 0xD2: "Btn2", 0xD3: "Btn3", 0xD4: "Btn4", 0xD5: "Btn5",
    0xD9: "WhUp", 0xDA: "WhDn", 0xDB: "WhLft", 0xDC: "WhRgt",
})

# Vendor and lighting keys, read from the stock app's key lists
# (ConfigPage-8DLKiHxJ.js: lists `zt` and `Wt`) and from the factory Fn layer
# of a MAD68 HE, which holds 0x7820, 0x7821, ... and 0x7E01-0x7E04.
SPECIAL: dict[int, str] = {
    # Tu.light = 0x78: QMK's RGB_TOG .. RGB_SPD.
    0x7820: "RGBTog", 0x7821: "RGBMd+", 0x7822: "RGBMd-", 0x7823: "Hue+",
    0x7824: "Hue-", 0x7825: "Sat+", 0x7826: "Sat-", 0x7827: "RGBBr+",
    0x7828: "RGBBr-", 0x7829: "Spd+", 0x782A: "Spd-",
    # Tu.kbAndUser = 0x7E: the firmware's own functions.
    0x7E01: "SwpWASD", 0x7E02: "WinMac", 0x7E03: "WinLock", 0x7E04: "6KRO",
    # Side light keys, offered by the stock app for the NANO68 boards only.
    0x7E1A: "Side+", 0x7E1B: "Side-", 0x7E1C: "SdSpd+", 0x7E1D: "SdSpd-",
    0x7E1E: "SdMd+", 0x7E1F: "SdMd-", 0x7E20: "SdRGB+", 0x7E21: "SdRGB-",
}
for _i in range(16):
    SPECIAL[0x7700 + _i] = f"M{_i + 1}"   # Tu.macro = 0x77

# OpenMAD 1.1.4 and earlier offered its RGB keys at 0x7800-0x780A. Those are
# QMK's single-colour *backlight* keycodes (BL_ON, BL_OFF, ...), which these
# RGB boards ignore, so a key bound that way did nothing. The right code is
# always 0x20 higher.
LEGACY_RGB: dict[int, int] = {
    old: old + 0x20
    for old in (0x7800, 0x7801, 0x7802, 0x7803, 0x7804,
                0x7807, 0x7808, 0x7809, 0x780A)
}


def fix_legacy_rgb(keymap: bytes) -> tuple[bytes, list[int]]:
    """Rewrite LEGACY_RGB keycodes in a raw keymap buffer.

    Returns the new buffer and the byte offsets of every keycode it changed.
    """
    out = bytearray(keymap)
    changed = []
    for off in range(0, len(out) - 1, 2):
        kc = int.from_bytes(out[off:off + 2], "big")
        if kc in LEGACY_RGB:
            out[off:off + 2] = LEGACY_RGB[kc].to_bytes(2, "big")
            changed.append(off)
    return bytes(out), changed


def label(keycode: int) -> str:
    """Short human-readable name for a 16-bit QMK keycode."""
    if keycode <= 0xFF:
        return BASIC.get(keycode, f"{keycode:#04x}")
    if keycode in SPECIAL:
        return SPECIAL[keycode]
    for base, fmt in _LAYER_RANGES:
        if base <= keycode <= base + _LAYER_SPAN:
            return fmt.format(keycode - base)
    return f"{keycode:#06x}"


def decode_keymap(keymap: bytes, layer: int, rows: int = MATRIX_ROWS,
                  cols: int = MATRIX_COLS) -> list[list[int]]:
    """Split a raw keymap buffer into rows of 16-bit keycodes for one layer.

    The row stride is the board's own column count, so callers holding a device
    must pass kb.matrix_rows / kb.matrix_cols. Reading a 14-column board's
    buffer with a stride of 15 shifts every row after the first.
    """
    out = []
    for row in range(rows):
        cells = []
        for col in range(cols):
            off = ((layer * rows + row) * cols + col) * 2
            cells.append(int.from_bytes(keymap[off:off + 2], "big"))
        out.append(cells)
    return out


def render_matrix(keymap: bytes, layer: int = 0, *,
                  annotate: dict[tuple[int, int], str] | None = None,
                  width: int = 8, rows: int = MATRIX_ROWS,
                  cols: int = MATRIX_COLS) -> str:
    """A text grid of one layer, optionally annotating specific positions."""
    grid = decode_keymap(keymap, layer, rows, cols)
    lines = ["      " + "".join(f"{c:>{width}}" for c in range(cols))]
    for r, cells in enumerate(grid):
        rendered = []
        for c, kc in enumerate(cells):
            text = label(kc)
            if annotate and (r, c) in annotate:
                text = f"{text}*"
            rendered.append(f"{text:>{width}}")
        lines.append(f"  r{r}  " + "".join(rendered))
    return "\n".join(lines)
