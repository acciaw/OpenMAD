"""Every keyboard on the DuckBread controller, and what makes each one differ.

The driver was written against one board, the MAD68 HE, but the protocol is not
that board's -- it is the controller's. The vendor's web configurator pairs each
keyboard with a controller class and a small per-board config object, and 25 of
its entries name the same `DuckBread` controller this driver reverse engineered.
The packet layouts, the vendor sub-commands and the flash semantics are shared
by all of them; only the matrix geometry changes.

That is what this table is. It came out of the vendor's own registry (see
research/notes/protocol.md), not from guesswork:

    { controller: DuckBread, digital: Qc, filters: [ { vendorId: 0x373b,
      productId: 0x1058, custom: { layer: 4, row: 5, col: 15, ... } } ] }

Note the `filters` array. One controller entry can list several product IDs --
a revision, a regional SKU, a "Limited" colourway -- and the first pass over the
bundle only ever took the first filter of each entry. That is how 29 of the 54
DuckBread boards went missing, among them the MAD68 HE 0x105C, the MAD60 HE
0x105D, the MAD68 HE V2 0x1125 and the MAD60 HE 0x1202 that owners then had to
report one by one. Every filter is listed below now.

Two things are worth noticing in the numbers below. Every board is five rows and
four layers without exception, so only the column count varies -- 14 for the 60%
boards, 15 for the 65%/68 boards, and 6 for the macropad. And a board being
listed here means the vendor ships it on this controller, not that anyone has
run this driver against it. `verified` is the honest record of which ones have
actually been exercised on hardware.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

VENDOR_ID = 0x373B


@dataclass(frozen=True)
class BoardSpec:
    """One keyboard: how to find it, and how big its matrix is."""

    product_id: int
    name: str
    rows: int
    cols: int
    layers: int
    bootloader_id: int
    # True only for hardware this driver has actually been run against. Anything
    # false is supported on the strength of a shared controller, which is a good
    # bet but not a tested one -- the UI says so, and writes stay gated until the
    # board's own protocol version confirms it.
    verified: bool = False

    @property
    def total_keys(self) -> int:
        return self.rows * self.cols

    @property
    def form_factor(self) -> str:
        """Rough physical class, used to pick which layout the HUD draws."""
        if self.cols <= 8:
            return "macropad"
        return "60" if self.cols <= 14 else "65"


# Ordered as the vendor lists them. Names follow the `name`/`title` strings in
# each filter's `custom` block, so they match what the official tool calls the
# board; where a model has several product IDs they share a name.
#
# Verified boards, and the evidence each one rests on. A board is verified once
# an owner's diagnostic report on firmware protocol 9 read back the right
# number of keys AND ran the write probe (write key 0, read it back, restore):
#
#   0x1058 MAD68 HE RGB      the development board.
#   0x1053 MAD60 HE          issue #1: 70 entries, a 61-switch calibration mask
#                            (the origin of the 60% layout in hud.py), and a
#                            1.00 -> 1.50 -> 1.00 mm write probe.
#   0x1054 MAD60 HE RGB      issues #3, #11 and #12: three owners, three passed
#                            write probes; #12's calibration mask is identical
#                            to the 0x1053's.
#   0x1202 MAD60 HE RGB      issue #16: write probe passed. The owner reports an
#          (ISO)             ISO board; the vendor files it beside the 0x1054.
#   0x105C MAD68 HE Limited  issue #6: write probe passed, 75 entries.
#   0x10A7 MAD68 R           issue #10: write probe passed, and its calibration
#                            mask matches the 65% layout key for key.
#
# 0x1057 has a report too (issue #9), but a read-only one. Reading proved the
# geometry; nothing has proved writing yet, so it stays unverified.
BOARDS: tuple[BoardSpec, ...] = (
    # -- 60% family, 5x14 --------------------------------------------------
    BoardSpec(0x1053, "MAD60 HE",             5, 14, 4, 0x201F, verified=True),
    BoardSpec(0x1054, "MAD60 HE RGB",         5, 14, 4, 0x2020, verified=True),
    BoardSpec(0x11C2, "MAD60 HE RGB V2",      5, 14, 4, 0x2179),
    BoardSpec(0x1202, "MAD60 HE RGB (ISO)",   5, 14, 4, 0x2195, verified=True),
    BoardSpec(0x1055, "MAD60 HE Ultra",       5, 14, 4, 0x2021),
    BoardSpec(0x1056, "MAD60 HE Limited",     5, 14, 4, 0x2022),
    # Reported in issues #14 and #15 with iProduct "MAD_HE", which says nothing
    # about size; the vendor's entry is the one that settles it as a 60%.
    BoardSpec(0x105D, "MAD60 HE Limited",     5, 14, 4, 0x2028),
    BoardSpec(0x10AD, "MAD60 Pro",            5, 14, 4, 0x2053),
    BoardSpec(0x1103, "MAD60 Pro",            5, 14, 4, 0x208E),
    BoardSpec(0x1104, "MAD60 Pro",            5, 14, 4, 0x208F),
    BoardSpec(0x1105, "MAD60 Pro",            5, 14, 4, 0x2090),
    BoardSpec(0x110A, "MAD60 Pro",            5, 14, 4, 0x2101),
    # The vendor really does give this MAD60 Pro revision 15 columns. Taken as
    # written: the geometry comes from the vendor, and the readback lengths in a
    # board report would show it immediately if it were wrong.
    BoardSpec(0x10BC, "MAD60 Pro",            5, 15, 4, 0x2063),
    # "MAD 60 LIGH" is the vendor's own string, cut short in the bundle.
    BoardSpec(0x10BA, "MAD60 Light",          5, 14, 4, 0x205E),
    BoardSpec(0x10BB, "MAD60 Light",          5, 14, 4, 0x2060),
    BoardSpec(0x110B, "MAD63 HE",             5, 14, 4, 0x2102),
    # The vendor gives all three V2 60s bootloader 0x210B, but its separate
    # bootloader list also carries 0x210C and 0x210D, which is where the
    # sequence (0x1123 -> 0x210E, 0x1124 -> 0x210F, ...) puts the other two.
    BoardSpec(0x1120, "MAD60 HE V2",          5, 14, 4, 0x210B),
    BoardSpec(0x1121, "MAD60 HE V2 RGB",      5, 14, 4, 0x210C),
    BoardSpec(0x1122, "MAD60 HE V2 Ultra",    5, 14, 4, 0x210D),
    BoardSpec(0x10F6, "MAD Light 60 HE",      5, 14, 4, 0x2085),
    BoardSpec(0x112A, "Z60",                  5, 14, 4, 0x2115),
    BoardSpec(0x112B, "Z60",                  5, 14, 4, 0x2116),
    BoardSpec(0x112C, "Z60",                  5, 14, 4, 0x2117),

    # -- 65% / 68 family, 5x15 ---------------------------------------------
    # The vendor calls 0x1057 "MAD 68 Lightless": the base MAD68 HE.
    BoardSpec(0x1057, "MAD68 HE",             5, 15, 4, 0x2023),
    BoardSpec(0x1058, "MAD68 HE RGB",         5, 15, 4, 0x2024, verified=True),
    BoardSpec(0x1059, "MAD68 HE Ultra",       5, 15, 4, 0x2025),
    BoardSpec(0x105A, "MAD68 HE Limited",     5, 15, 4, 0x2026),
    BoardSpec(0x105C, "MAD68 HE Limited",     5, 15, 4, 0x2027, verified=True),
    BoardSpec(0x10D6, "MAD68 Pro",            5, 15, 4, 0x2075),
    BoardSpec(0x10D7, "MAD68 Pro",            5, 15, 4, 0x2076),
    BoardSpec(0x10AE, "MAD68 Pro",            5, 15, 4, 0x2054),
    BoardSpec(0x10BD, "MAD68 Pro",            5, 15, 4, 0x2064),
    BoardSpec(0x1108, "MAD68 Pro",            5, 15, 4, 0x2091),
    BoardSpec(0x10B8, "MAD68 Light",          5, 15, 4, 0x2061),
    BoardSpec(0x10B9, "MAD68 Light",          5, 15, 4, 0x2062),
    BoardSpec(0x10A7, "MAD68 R",              5, 15, 4, 0x204E, verified=True),
    BoardSpec(0x1123, "MAD68 HE V2",          5, 15, 4, 0x210E),
    BoardSpec(0x1124, "MAD68 HE V2 RGB",      5, 15, 4, 0x210F),
    # Issue #13: an owner's "MAD68 HE V2" that was never detected.
    BoardSpec(0x1125, "MAD68 HE V2 Ultra",    5, 15, 4, 0x2110),
    BoardSpec(0x1144, "MAD Light 68 HE",      5, 15, 4, 0x212D),
    BoardSpec(0x1139, "MAG68",                5, 15, 4, 0x2124),
    BoardSpec(0x1136, "Z68",                  5, 15, 4, 0x2121),
    BoardSpec(0x1137, "Z68",                  5, 15, 4, 0x2122),
    BoardSpec(0x1138, "Z68",                  5, 15, 4, 0x2123),
    BoardSpec(0x10A9, "FIRE68",               5, 15, 4, 0x2050),
    BoardSpec(0x10AA, "FIRE68 Pro",           5, 15, 4, 0x2051),
    BoardSpec(0x10AB, "FIRE68 Ultra",         5, 15, 4, 0x2052),
    BoardSpec(0x1077, "FIRE68 Ultra Limited", 5, 15, 4, 0x2031),
    # 0x10A3 and 0x10A4 were listed here as FIRE68 and FIRE68 Ultra, because
    # they reuse the FIRE68's config class. Their own entries name them NANO 68.
    BoardSpec(0x10A3, "NANO68",               5, 15, 4, 0x204A),
    BoardSpec(0x10C5, "NANO68",               5, 15, 4, 0x206A),
    BoardSpec(0x10A4, "NANO68 Pro",           5, 15, 4, 0x204B),
    BoardSpec(0x10A5, "NANO68 Pro",           5, 15, 4, 0x204C),

    # -- macropad, 5x6 -----------------------------------------------------
    BoardSpec(0x107D, "MAD Smart",            5,  6, 4, 0x2035),
    BoardSpec(0x107E, "MAD Smart",            5,  6, 4, 0x2036),
)

BY_PRODUCT_ID: dict[int, BoardSpec] = {b.product_id: b for b in BOARDS}

# Between them the entries above cover every ID in the vendor's own bootloader
# list, so this is the whole set its flasher knows about.
BOOTLOADER_IDS: frozenset[int] = frozenset(
    b.bootloader_id for b in BOARDS if b.bootloader_id)

# The board this driver was developed and confirmed against. Used as the
# fallback geometry when nothing is connected and something still has to render.
DEFAULT_BOARD: BoardSpec = BY_PRODUCT_ID[0x1058]


# Boards the user has explicitly unlocked for writing despite unverified
# firmware.
#
# Kept here rather than in settings.py so the transport can consult it without
# depending on the app's settings or path modules -- device.py has no business
# knowing where the data directory is. Whoever owns the data directory calls
# load_unlocked() once at startup.
_UNLOCKED: set[int] = set()


def is_unlocked(product_id: int) -> bool:
    return product_id in _UNLOCKED


def unlock(product_id: int, on: bool = True) -> None:
    if on:
        _UNLOCKED.add(product_id)
    else:
        _UNLOCKED.discard(product_id)


def unlocked_ids() -> list[int]:
    return sorted(_UNLOCKED)


def load_unlocked(path) -> None:
    """Read the unlock list. A missing or unreadable file means nothing is."""
    import json
    from pathlib import Path
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        _UNLOCKED.clear()
        _UNLOCKED.update(int(x, 0) if isinstance(x, str) else int(x)
                         for x in raw.get("unlocked", []))
    except Exception:
        _UNLOCKED.clear()


def save_unlocked(path) -> None:
    import json
    from pathlib import Path
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(
        {"unlocked": [f"{pid:#06x}" for pid in sorted(_UNLOCKED)]}, indent=2),
        encoding="utf-8")


def lookup(product_id: int) -> BoardSpec | None:
    """The spec for a product ID, or None if it is not a DuckBread board."""
    return BY_PRODUCT_ID.get(product_id)


def guess_cols(product_string: str | None) -> int:
    """Matrix width for a board the registry does not know, from its USB name.

    The vendor's product strings carry the size -- "MAD60", "MAD68R", "MAD63" --
    and the size fixes the column count: every 60%-class board in the registry
    is 14 wide and every 65%/68 one 15. Getting this right matters more than it
    looks. The keymap and every per-key buffer are row-major over the column
    count, so a 60% read as 15 wide decodes every row after the first one key
    out of place, which is exactly the "keys in the wrong place" a report is
    filed for.

    A name that says nothing ("MAD_HE") gets the 65% default.
    """
    p = (product_string or "").upper()
    if "SMART" in p:
        return 6
    if re.search(r"(?<!\d)6[03](?!\d)", p):
        return 14
    if re.search(r"(?<!\d)6[58](?!\d)", p):
        return 15
    return DEFAULT_BOARD.cols


def describe(product_id: int, product_string: str | None = None) -> BoardSpec:
    """Like lookup(), but never None.

    An unrecognised product ID on the vendor's VID that answers on the config
    interface is still worth talking to -- it is far more likely to be a newer
    board than something hostile. It gets the geometry its USB name implies
    (see guess_cols) and is reported as unverified, which keeps writes gated
    until someone confirms it.
    """
    spec = BY_PRODUCT_ID.get(product_id)
    if spec is not None:
        return spec
    return BoardSpec(
        product_id=product_id,
        name=f"Unrecognised board ({product_id:#06x})",
        rows=DEFAULT_BOARD.rows,
        cols=guess_cols(product_string),
        layers=DEFAULT_BOARD.layers,
        bootloader_id=0,
        verified=False,
    )
