# Changelog

What changed in each OpenMAD release.

The app shows the entries newer than the version you updated from, once, the
first time it starts after an update. The same text becomes the GitHub release
notes. Write entries for the people using the app, newest version first, as
`## <version> - <date>` followed by `### <section>` headings and `- ` bullets.

## 1.2.2 - 2026-12-19

### Changes
- The developer now goes by **Axiren** (previously Acciaw). OpenMAD's home is now github.com/axiren/OpenMAD, and updates are checked there.

## 1.2.1 - 2026-12-13

### Fixes
- **Rapid trigger was lost after unplugging the keyboard**, even after "Save to keyboard". Saving only stored the settings that differed from what the keyboard was already using, which usually left rapid trigger and lighting out. It now stores everything. If this happened to you, click "Save to keyboard" once more.
- Saving to the keyboard now writes its memory the same way the manufacturer's tool does, with far fewer erase cycles.
- After a replug, or after your PC wakes from sleep, the keyboard fell back to its stored settings while OpenMAD still showed your profile as active. OpenMAD now puts the profile back by itself. This does not write to the keyboard's memory.

### New
- A privacy policy, shown during setup.

## 1.2.0 - 2026-12-13

### More keyboards
- OpenMAD now knows **all 54 keyboards** on the DuckBread controller, up from 25. New: MAD60 HE RGB V2, MAD60 Pro and MAD68 Pro revisions, MAD60/68 Light, MAD60 HE V2 RGB and Ultra, MAD68 HE V2 RGB and Ultra, Z60 and Z68 revisions, FIRE68 Ultra Limited, NANO68 and NANO68 Pro, and the second MAD Smart.
- Boards that were never detected now are: **MAD68 HE `0x105C`**, **MAD60 HE `0x105D`**, **MAD68 HE V2 `0x1125`** and **MAD60 HE `0x1202`**.
- Writing is now enabled on the **MAD60 HE RGB**, **MAD68 R**, **MAD68 HE `0x105C`** and **MAD60 HE `0x1202`**, all confirmed by owners' board reports. Thank you to everyone who sent one.
- A Madlions keyboard OpenMAD does not recognise yet is no longer ignored. It opens read-only, so you can send a board report from Other Settings.
- The two keyboards listed as FIRE68 that are really the NANO68 and NANO68 Pro now carry their real names.

### Fixes
- Keyboards that had never been fully calibrated were drawn as a plain grid with a "layout not known" warning. They now show their real shape.
- On those same keyboards, "Select all" only selected the few keys that had been calibrated, and per-key lighting was not re-applied when a profile switched. Both fixed.
- ISO keyboards show the key next to Left Shift and the key next to Enter.
- On 60% keyboards, remapping a key could change the wrong key, and Rappy Snappy and SOCD pairs could bind the wrong keys. Both fixed.
- **RGB keys you assigned in OpenMAD did nothing.** The Light Effect keys were given the wrong codes, so the keyboard ignored them. They are correct now, and if your keyboard still has any of the old ones, Change Key Setting offers a one-click repair (it fixes your saved profiles too).
- Keys on the Fn layers showed as codes such as `0x7820`. They now show what they do (RGB, Hue+, Swap WASD, Win lock, 6KRO, Launchpad...), and hovering a key describes it.
- Recording a macro by typing captured the keypad version of digits, Enter, minus and slash (with Num Lock off keypad 1 is End), and dropped Space, the arrow keys, Backspace and the modifiers. It now records the key you press.
- Keypad keys are labelled "Num 1", "Num Enter" and so on, so they no longer look like the main keys.
- Long lighting effect names are no longer cut off.
- OpenMAD could run twice, for example once from the installer's Startup shortcut and once from sign-in, and the two copies interfered with each other. Only one copy runs now, and the duplicate start-at-sign-in entry is removed.

### New
- This window. After an update, OpenMAD shows what changed. You can open it again any time from Settings.
- Starting OpenMAD now opens the configurator, instead of only adding an icon that Windows 11 hides behind the ^ arrow. Starting it again while it runs brings the configurator back. At sign-in it still starts quietly in the tray.
- The Expand tab in Change Key Setting: mouse keys, transparent, Win/Mac Fn, Mission Control and Launchpad, and the keyboard's own toggles (Swap WASD, Win/Mac mode, Win lock, 6-key rollover). NANO68 owners also get the side-light keys.
- The app now carries its name, publisher and version in its file details, which helps Windows recognise it.

## 1.1.4 - 2026-08-10

### Fixes
- Simpler installation, and the last in-app updater bug fixed.

## 1.1.3 - 2026-08-10

### Keyboards
- Writing enabled on the MAD60 HE, confirmed by an owner's board report.

## 1.1.2 - 2026-08-10

### Fixes
- MAD60 HE: settings now read correctly.
- In-app updater fixes.

## 1.1.1 - 2026-08-09

### New
- Keyboards and firmware OpenMAD has not been tested on open read-only, so nothing is written until the board is confirmed.
- Board reports: a diagnostic tool in Other Settings that collects what is needed to support your keyboard.

### Fixes
- In-app updater fixes.

## 1.1.0 - 2026-08-08

### New
- First OpenMAD release.
- Updates download and install from inside the app.
