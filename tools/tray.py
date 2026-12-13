#!/usr/bin/env python3
"""OpenMAD system-tray app for Madlions HE keyboards.

Runs the app-aware profile switcher in the background and exposes it from the
tray: current profile, manual override, auto-switch toggle, and a live view of
what the foreground window resolved to.

    python tools/tray.py                # normal: tray icon, and open the configurator
    python tools/tray.py --background   # tray icon only (what start-at-sign-in runs)
    python tools/tray.py --dry-run      # watch and log decisions, write nothing

Only one copy runs per Windows session. Starting it again while it is running
opens the configurator of the copy already running, then exits.

The icon comes from assets/icon.ico when present. A corner dot marks the
switcher's state: none when auto-switching is on, amber when paused, red on
error.
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pystray  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from mad68 import changelog, devices  # noqa: E402
from mad68.paths import assets_dir, data_dir, seed_user_data  # noqa: E402
from mad68.version import APP_VERSION  # noqa: E402
from mad68.switcher import (  # noqa: E402
    SwitchEvent,
    Switcher,
    SwitcherConfig,
    foreground_app,
)

# Bundled resources and the user's data are different places in a packaged
# build; see mad68.paths. Writing the config beside the resources put it in a
# directory PyInstaller deletes on exit, which is why no setting survived a
# reboot.
DATA_DIR = data_dir()
PROFILE_DIR = seed_user_data()
CONFIG_PATH = DATA_DIR / "switcher.json"
LOG_PATH = DATA_DIR / "switcher.log"
HUD_PORT = 8787

# Which boards the user unlocked for writing despite unverified firmware.
#
# Loaded here as well as in hud.serve(), because the switcher writes to the
# keyboard on its own -- it does not go through the HUD. Without this, someone
# on an unconfirmed board who unlocked writing would find auto-switching had
# silently stopped after a reboot: the tray starts, they never open the
# configurator, so nothing ever read the unlock file and every apply was
# refused as read-only.
devices.load_unlocked(DATA_DIR / "unlocked_boards.json")

def server_is_current(port: int) -> bool:
    """True only if our HUD is on that port AND running the same code we are."""
    try:
        import json as _json
        import urllib.request
        from mad68.hud import build_stamp
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/version", timeout=1.5) as r:
            remote = _json.loads(r.read())
        return (remote.get("app") == "openmad-hud"
                and remote.get("build") == build_stamp()["build"])
    except Exception:
        return False


def stop_stale_server(port: int) -> None:
    """Shut down an out-of-date HUD holding the port, so a fresh one can bind."""
    try:
        import json as _json
        import urllib.request
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown",
                                     data=b"{}",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).read()
        print(f"replaced an out-of-date HUD on port {port}")
    except Exception:
        pass
    # Wait for the socket to be released, but not for long: this used to allow
    # twenty rounds of a fifth of a second each, which is most of the delay
    # people saw when opening the configurator.
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                time.sleep(0.1)
        except OSError:
            return


# One OpenMAD per Windows session. A second copy has nothing to add, and does
# harm: two switchers fight over the keyboard, and opening the configurator
# from the second one shuts the first one's server down (stop_stale_server),
# which takes that whole process with it. 1.1.x installs started two copies at
# every sign-in -- a Startup-folder shortcut and a Run key -- and a second
# launch by hand was common too, since a tray-only app looks as if it did not
# start (Windows 11 hides new tray icons behind the ^ arrow).
_INSTANCE_MUTEX = "Local\\OpenMAD.Tray"
# Set by a later launch to ask the running copy to open its configurator.
_SHOW_EVENT = "Local\\OpenMAD.Show"
_ERROR_ALREADY_EXISTS = 183


def _kernel32():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k32.CreateEventW.restype = wintypes.HANDLE
    k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL,
                                 wintypes.LPCWSTR]
    k32.SetEvent.argtypes = [wintypes.HANDLE]
    k32.WaitForSingleObject.restype = wintypes.DWORD
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    return ctypes, k32


def claim_instance(show_running: bool):
    """Become the one running copy, or hand over to the one already running.

    Returns the show event to watch when this is the first copy. Returns None
    when another copy holds the mutex; with show_running it is first asked to
    open its configurator, which is what someone launching the app again wants.
    The mutex handle is kept for the life of the process on purpose: Windows
    releases it when the process ends, however it ends.
    """
    try:
        ctypes, k32 = _kernel32()
    except (ImportError, OSError, AttributeError):
        return 0  # not Windows: no guard, but not "already running" either
    mutex = k32.CreateMutexW(None, False, _INSTANCE_MUTEX)
    already = ctypes.get_last_error() == _ERROR_ALREADY_EXISTS
    event = k32.CreateEventW(None, False, False, _SHOW_EVENT)  # auto-reset
    if already:
        if show_running and event:
            k32.SetEvent(event)
        return None
    _INSTANCE_HANDLES.append(mutex)
    return event or 0


_INSTANCE_HANDLES: list = []


COLOURS = {
    "active": (56, 142, 60),   # green  - auto-switching on
    "paused": (245, 152, 32),  # amber  - paused
    "error": (198, 40, 40),    # red    - last action failed
}


# Drop an icon.ico here and the tray uses it. Loaded once and cached, because
# pystray re-reads the icon on every state change. A resource, not user data:
# it ships inside the executable.
ICON_PATH = assets_dir() / "icon.ico"
_icon_cache: dict[str, Image.Image] = {}


def make_icon(state: str) -> Image.Image:
    """The tray icon, tinted by a small dot for the switcher's state.

    Uses assets/icon.ico when present. The profile's initial is deliberately
    not drawn on it, a tray icon should be recognisably the app, and the
    active profile is already named in the tooltip and the menu.
    """
    if state in _icon_cache:
        return _icon_cache[state]

    size = 64
    if ICON_PATH.exists():
        try:
            img = Image.open(ICON_PATH).convert("RGBA").resize(
                (size, size), Image.LANCZOS)
        except Exception:
            img = None
    else:
        img = None

    if img is None:
        # Placeholder until an icon.ico is supplied: a plain accent tile, no
        # lettering.
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle(
            [2, 2, size - 3, size - 3], radius=14, fill=COLOURS["active"])

    # State dot in the corner, so paused/error is visible without a tooltip.
    if state != "active":
        d = ImageDraw.Draw(img)
        r = 11
        d.ellipse([size - 2 * r - 3, size - 2 * r - 3, size - 3, size - 3],
                  fill=COLOURS.get(state, COLOURS["paused"]),
                  outline=(0, 0, 0, 190), width=2)

    _icon_cache[state] = img
    return img


class TrayApp:
    def __init__(self, dry_run: bool = False, just_updated: bool = False,
                 background: bool = False, show_event: int = 0):
        # True on the first run after an update, which is when What's new is
        # shown. Decided by main() before anything here can create
        # switcher.json, which is part of how that is worked out.
        self.just_updated = just_updated
        # Started at sign-in: stay in the tray. Started by hand: open the
        # configurator, or the launch looks as if nothing happened.
        self.background = background
        # Signalled by a later launch asking this copy to open its window.
        self._show_event = show_event
        self._cfg_mtime = 0.0
        self.config = self._load_config()
        self.state = "active" if self.config.enabled else "paused"
        self.last_note = ""
        self.manual_override: str | None = None

        self.switcher = Switcher(
            self.config, PROFILE_DIR, on_event=self._on_event, dry_run=dry_run
        )
        self.switcher.on_restored = self._on_restored
        self.dry_run = dry_run
        # The configurator's HTTP server, served from this process.
        self._httpd = None
        self._sampler = None
        # Set once the startup check finds a newer release, so the menu can
        # offer it and the tooltip can mention it.
        self.update_info: dict | None = None
        self.icon = pystray.Icon(
            "mad68",
            make_icon(self.state),
            "OpenMAD",
            menu=self._menu(),
        )
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # config

    def _load_config(self) -> SwitcherConfig:
        if CONFIG_PATH.exists():
            try:
                cfg = SwitcherConfig.load(CONFIG_PATH)
                self._cfg_mtime = self._config_mtime()
                return cfg
            except Exception as exc:
                # Deliberately NOT overwritten with defaults: a file we could
                # not parse may still be the user's only copy of their rules.
                print(f"config unreadable ({exc}); using defaults", file=sys.stderr)
                return SwitcherConfig()
        cfg = SwitcherConfig()
        cfg.save(CONFIG_PATH)
        self._cfg_mtime = self._config_mtime()
        return cfg

    @staticmethod
    def _config_mtime() -> float:
        try:
            return CONFIG_PATH.stat().st_mtime
        except OSError:
            return 0.0

    def _save_config(self) -> None:
        """Persist only the settings the tray owns.

        enabled is the tray's; rules and default_profile belong to the
        HUD, which writes the same file. The tray's copy is a snapshot taken at
        startup, so saving it wholesale reverted every HUD edit made since, toggling auto-switch was enough to delete an app rule added minutes
        earlier, which then looked like auto-switching simply not working.
        Re-read, change the one field, write back.
        """
        try:
            on_disk = (SwitcherConfig.load(CONFIG_PATH) if CONFIG_PATH.exists()
                       else SwitcherConfig())
        except Exception as exc:
            # The file is there but will not parse. self.config is whatever
            # _load_config fell back to, which is the defaults -- writing it
            # here would replace the user's only copy of their rules with an
            # empty one, the exact thing _load_config refuses to do. Toggling
            # auto-switch was enough to trigger it. Keep the file instead; the
            # one setting this method owns is not worth losing the rest for.
            print(f"config unreadable ({exc}); leaving it untouched rather than "
                  f"overwriting it with defaults", file=sys.stderr)
            return
        on_disk.enabled = self.config.enabled
        try:
            on_disk.save(CONFIG_PATH)
        except Exception as exc:
            print(f"could not save config: {exc}", file=sys.stderr)
            return
        # Adopt whatever else was on disk, so the in-memory copy the switcher
        # holds a reference to matches the file.
        self.config.rules = on_disk.rules
        self.config.default_profile = on_disk.default_profile
        self._cfg_mtime = self._config_mtime()

    # events

    def _on_restored(self, name: str) -> None:
        # The configurator reconnected on its own and matched the board against
        # its profiles before the settings were back, so tell it what is loaded.
        if self._sampler is not None:
            self._sampler.active_profile = name

    def _on_event(self, event: SwitchEvent) -> None:
        if "failed" in event.note or "not found" in event.note or "unreadable" in event.note:
            self.state = "error"
        elif self.config.enabled:
            self.state = "active"
        self.last_note = event.note

        if event.writes or event.note:
            line = (
                f"{time.strftime('%Y-%m-%d %H:%M:%S')}  "
                f"app={event.app.exe if event.app else '-':<24} "
                f"profile={event.profile:<12} writes={event.writes:<4} {event.note}"
            )
            print(line)
            try:
                with LOG_PATH.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except Exception:
                pass  # logging must never take the tray down

        self._refresh()

    def _refresh(self) -> None:
        name = self.switcher.active_profile or "?"
        self.icon.icon = make_icon(self.state)
        app = self.switcher.current_app
        parts = [f"OpenMAD - {name}"]
        if self.dry_run:
            parts.append("(dry run)")
        if app and app.exe:
            parts.append(f"fg: {app.exe}")
        if not self.config.enabled:
            parts.append("auto-switch paused")
        if self.last_note:
            parts.append(self.last_note)
        self.icon.title = "\n".join(parts)[:127]  # Windows tooltip limit
        self.icon.menu = self._menu()
        try:
            # Required for a replaced menu to take effect on some backends.
            self.icon.update_menu()
        except Exception:
            pass  # a cosmetic refresh must never take the tray down

    # menu

    def _menu(self) -> pystray.Menu:
        items: list = []

        active = self.switcher.active_profile or "unknown"
        items.append(pystray.MenuItem(f"Active: {active}", None, enabled=False))
        app = self.switcher.current_app
        if app and app.exe:
            items.append(pystray.MenuItem(f"Foreground: {app.exe}", None, enabled=False))
        items.append(pystray.Menu.SEPARATOR)

        items.append(
            pystray.MenuItem(
                "Auto-switch",
                self._toggle_auto,
                checked=lambda _i: self.config.enabled,
            )
        )
        items.append(pystray.Menu.SEPARATOR)

        for name in self.switcher.available_profiles():
            items.append(
                pystray.MenuItem(
                    f"Apply '{name}'",
                    self._make_apply(name),
                    checked=lambda _i, n=name: self.switcher.active_profile == n,
                    radio=True,
                )
            )

        # Only offered when the active profile actually carries key bindings.
        # Switching profiles never applies them, since that is the one setting
        # that cannot be written without spending the keyboard's permanent
        # memory, so this is the way to do it without opening the configurator.
        if self._active_profile_has_keymap():
            items.append(pystray.Menu.SEPARATOR)
            items.append(pystray.MenuItem("Apply this profile's key bindings",
                                          self._apply_keymap))

        items.append(pystray.Menu.SEPARATOR)
        # Only present when there is actually something newer. The click opens
        # the configurator, which is where the download and install live.
        if self.update_info:
            items.append(pystray.MenuItem(
                f"Update to {self.update_info.get('latest', '')}…",
                self._open_hud))
        items.append(pystray.MenuItem("Open", self._open_hud, default=True))
        items.append(pystray.MenuItem("Re-read config", self._reload_config))
        items.append(pystray.MenuItem("Quit", self._quit))
        return pystray.Menu(*items)

    def _check_for_update(self) -> None:
        """Ask GitHub once, a few seconds after startup.

        Deferred rather than run inline: the tray icon should appear
        immediately, and a network call on a machine that wakes up without a
        connection would otherwise hold that up for the whole timeout. Silent
        unless there is something to say -- a balloon on every launch saying
        "up to date" is noise.
        """
        self._stop.wait(8.0)
        if self._stop.is_set():
            return
        try:
            settings_path = DATA_DIR / "settings.json"
            from mad68.settings import AppSettings
            if not AppSettings.load(settings_path).check_updates:
                return
            from mad68.hud import check_for_update
            info = check_for_update()
        except Exception:
            return  # an update check must never take the tray down
        if not (info.get("checked") and info.get("update")):
            return

        self.update_info = info
        self.last_note = f"update {info.get('latest', '')} available"
        self._refresh()
        try:
            self.icon.notify(
                f"Version {info.get('latest', '')} is available. "
                f"Open OpenMAD to install it.", "OpenMAD update")
        except Exception:
            pass  # balloon notifications are not available on every desktop

    def _active_profile_has_keymap(self) -> bool:
        """Whether the active profile stores key bindings of its own.

        Deliberately a file read and nothing more. Comparing against the board
        would need a device round trip, and this runs every time the menu is
        built.
        """
        name = self.switcher.active_profile
        if not name:
            return False
        path = PROFILE_DIR / f"{name}.json"
        try:
            import json as _json
            doc = _json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return False
        return bool(doc.get("keymap_hex"))

    def _apply_keymap(self, _icon=None, _item=None) -> None:
        """Write the active profile's key bindings to the keyboard."""
        name = self.switcher.active_profile
        if not name:
            return

        def run() -> None:
            try:
                from mad68.device import Mad68
                from mad68.profile import Profile
                prof = Profile.load(PROFILE_DIR / f"{name}.json")
                with Mad68(writes=True) as kb:
                    written = prof.apply_keymap(kb)
                self.last_note = (f"key bindings applied from '{name}'" if written
                                  else f"'{name}' key bindings already active")
            except Exception as exc:
                self.state = "error"
                self.last_note = f"could not apply key bindings: {exc}"
            self._refresh()

        threading.Thread(target=run, daemon=True).start()

    def _ensure_server(self, announce: bool = True) -> bool:
        """Start the configurator's server unless one is already current.

        True once something of ours is serving the current code on HUD_PORT.
        Safe to run alongside the switcher: Windows delivers input reports to
        every open HID handle, and reply matching is channel- and sub-command
        aware, so the two do not confuse each other's replies.
        """
        # Already serving from this process: nothing to start.
        if self._httpd is not None:
            return True

        # "Something is listening" is not good enough. A server started
        # before the code changed keeps its page and settings in memory for
        # as long as it runs, so reusing it silently serves stale UI and
        # stale configuration. Compare build stamps and replace it if it
        # does not match what this process would produce.
        if server_is_current(HUD_PORT):
            return True

        self.last_note = "starting the configurator..."
        self._refresh()
        if announce:
            try:
                self.icon.notify("Starting the configurator...", "OpenMAD")
            except Exception:
                # Balloon notifications are not available on every desktop.
                pass
        stop_stale_server(HUD_PORT)

        # Served from this process rather than a second one. Spawning a
        # fresh interpreter meant paying for process creation, importing
        # everything again and opening the device again before the port
        # even bound, which is where the five to ten second wait came from.
        # Everything needed is already loaded here.
        try:
            from mad68 import hud as _hud
            from mad68.hud import serve
            # Installing an update has to close this process before the
            # installer can replace OpenMAD.exe. Quitting properly, rather
            # than the module's hard-exit fallback, stops the switcher and
            # releases the keyboard first.
            _hud.EXIT_HOOK = self._quit
            httpd, sampler = serve(PROFILE_DIR, port=HUD_PORT)
        except Exception as exc:
            self.state = "error"
            self.last_note = f"could not start the configurator: {exc}"
            self._refresh()
            return False

        self._httpd, self._sampler = httpd, sampler
        threading.Thread(target=httpd.serve_forever, daemon=True,
                         name="hud-server").start()
        return True

    def _open_hud(self, _icon=None, _item=None) -> None:
        """Launch the local server if needed, then open the home page.

        Marked as the menu default, so a double-click on the tray icon opens it
        too. The home page detects the keyboard and links through to the HUD.
        """
        url = f"http://127.0.0.1:{HUD_PORT}/"

        def go() -> None:
            if not self._ensure_server():
                return
            webbrowser.open(url)
            self.last_note = f"configurator at {url}"
            self._refresh()

        threading.Thread(target=go, daemon=True).start()

    def _announce_update(self) -> None:
        """First run after an update: show What's new.

        The window lives in the configurator, so the server is started straight
        away. A configurator tab left open across the update notices the
        restart, reloads and asks for the notes by itself, and a second tab
        would only repeat them -- so the browser is opened only if no page has
        asked within a few seconds. Either way the server forgets the notes
        once they are dismissed, so they are shown once.
        """
        self._stop.wait(1.5)  # let the icon settle before the balloon
        if self._stop.is_set():
            return
        if not changelog.pending(DATA_DIR).get("pending"):
            return
        try:
            self.icon.notify(f"OpenMAD was updated to {APP_VERSION}.",
                             "OpenMAD updated")
        except Exception:
            pass  # balloon notifications are not available on every desktop
        if not self._ensure_server(announce=False):
            return
        try:
            from mad68.hud import WHATSNEW_REQUESTED
            asked = WHATSNEW_REQUESTED.wait(8.0)
        except Exception:
            asked = False
        if self._stop.is_set() or asked:
            return
        webbrowser.open(f"http://127.0.0.1:{HUD_PORT}/")
        self.last_note = f"updated to {APP_VERSION}"
        self._refresh()

    def _make_apply(self, name: str):
        def handler(_icon=None, _item=None) -> None:
            # A manual pick pauses auto-switching, otherwise the next poll would
            # immediately undo the user's choice, which would read as a bug.
            if self.config.enabled:
                self.config.enabled = False
                self.state = "paused"
                self.last_note = f"auto-switch paused by manual pick of '{name}'"
                self._save_config()
            self.manual_override = name
            threading.Thread(
                target=lambda: self.switcher.apply_profile(name, force=True), daemon=True
            ).start()

        return handler

    def _toggle_auto(self, _icon=None, _item=None) -> None:
        self.config.enabled = not self.config.enabled
        self.state = "active" if self.config.enabled else "paused"
        self.last_note = "" if self.config.enabled else "auto-switch paused"
        self._save_config()
        self._refresh()

    def _reload_config(self, _icon=None, _item=None) -> None:
        self.config = self._load_config()
        self.switcher.config = self.config
        self.state = "active" if self.config.enabled else "paused"
        self.last_note = "config reloaded"
        self._refresh()

    def _quit(self, _icon=None, _item=None) -> None:
        self._stop.set()
        self.switcher.stop()
        # Only tear down a configurator this tray started; one launched
        # separately is the user's to close.
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
            except Exception:
                pass
        if self._sampler is not None:
            try:
                self._sampler.stop()
            except Exception:
                pass
        self.icon.stop()

    # run

    def _loop(self) -> None:
        # Establish the starting profile once so the first real switch has a
        # baseline to compare against.
        try:
            app = foreground_app()
            self.switcher.current_app = app
            want = self.config.resolve(app)
            # None means no rule matched and no default is set, leave the
            # keyboard on whatever it already has.
            if want is not None:
                self.switcher.apply_profile(want)
        except Exception as exc:
            self.state = "error"
            self.last_note = f"startup: {exc}"
            self._refresh()

        while not self._stop.is_set():
            try:
                self._reload_if_changed()
                self.switcher.poll_once()
            except Exception as exc:
                self.state = "error"
                self.last_note = f"poll: {exc}"
                self._refresh()
            self._stop.wait(self.config.poll_interval_ms / 1000)

    def _reload_if_changed(self) -> None:
        """Pick up edits the HUD made to switcher.json.

        Binding an app in the HUD writes the rule straight to disk, but the
        tray was only re-reading the file when "Reload config" was clicked by
        hand. So a trigger set while the tray was running did nothing, and the
        obvious conclusion was that auto-switching was broken.
        """
        mtime = self._config_mtime()
        if not mtime or mtime == self._cfg_mtime:
            return
        try:
            fresh = SwitcherConfig.load(CONFIG_PATH)
        except Exception:
            self._cfg_mtime = mtime  # don't retry a bad file every poll
            return
        self._cfg_mtime = mtime
        # Mutated in place: the Switcher holds a reference to this object.
        self.config.rules = fresh.rules
        self.config.default_profile = fresh.default_profile
        self.config.poll_interval_ms = fresh.poll_interval_ms
        self.config.debounce_ms = fresh.debounce_ms
        self.config.min_dwell_ms = fresh.min_dwell_ms
        # enabled is the tray's own switch, and pausing from the menu must not
        # be undone by an unrelated HUD write.
        self.last_note = "config reloaded"
        self._refresh()

    def _setup(self, icon: pystray.Icon) -> None:
        """pystray setup callback.

        Passing a custom setup= to Icon.run() REPLACES pystray's default
        handler, and that default is the only thing that sets visible = True
        (see pystray/_base.py _start_setup). Forgetting it here means the
        background thread runs happily while no icon ever appears in the tray.
        """
        icon.visible = True
        print("tray icon visible; watching foreground window")
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        threading.Thread(target=self._check_for_update, daemon=True,
                         name="update-check").start()
        if self.just_updated:
            # Opens What's new, which is the configurator; a second tab from
            # the branch below would only repeat it.
            threading.Thread(target=self._announce_update, daemon=True,
                             name="whats-new").start()
        elif not self.background:
            self._open_hud()
        if self._show_event:
            threading.Thread(target=self._watch_show_requests, daemon=True,
                             name="show-requests").start()

    def _watch_show_requests(self) -> None:
        """Open the configurator whenever another launch asks for it."""
        try:
            _ctypes, k32 = _kernel32()
        except (ImportError, OSError, AttributeError):
            return
        while not self._stop.is_set():
            if k32.WaitForSingleObject(self._show_event, 500) == 0:  # WAIT_OBJECT_0
                self._open_hud()

    def run(self) -> None:
        self.icon.run(setup=self._setup)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true",
                    help="log switching decisions without writing to the keyboard")
    ap.add_argument("--background", action="store_true",
                    help="start in the tray without opening the configurator "
                         "(what start-at-sign-in uses)")
    args = ap.parse_args()

    if sys.platform != "win32":
        print("the tray app requires Windows", file=sys.stderr)
        return 2

    show_event = claim_instance(show_running=not args.background)
    if show_event is None:
        print("OpenMAD is already running"
              + ("" if args.background else "; asked it to open the configurator"))
        return 0
    # Start-at-sign-in entries written by 1.1.x have no --background, and
    # would now open the configurator at every sign-in. Bring the entry up to
    # date; the installer does the same for its own.
    try:
        from mad68 import settings as _settings
        _settings.refresh_start_at_login()
    except Exception:
        pass

    print(f"profiles: {PROFILE_DIR}")
    print(f"config:   {CONFIG_PATH}")
    print(f"log:      {LOG_PATH}")
    if args.dry_run:
        print("DRY RUN: no writes will be issued")
    # Before TrayApp: constructing it creates switcher.json on a fresh install,
    # and whether that file already existed is how an upgrade from a version
    # that never recorded itself is told apart from a first install.
    just_updated = changelog.note_startup(DATA_DIR)
    TrayApp(dry_run=args.dry_run, just_updated=just_updated,
            background=args.background, show_event=show_event).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
