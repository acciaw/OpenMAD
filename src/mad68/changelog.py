"""What's new: the bundled CHANGELOG.md, and whether this user has seen it yet.

Two halves.

Parsing. CHANGELOG.md ships inside the build (packaging/mad68.spec) and sits at
the repository root in a checkout, so resource_dir() finds it either way. Each
release is a `## <version> - <date>` heading followed by optional `### section`
headings and `- ` bullets. Bullets keep their inline markdown (**bold** and
`code`), which the page renders after escaping everything else.

Remembering. The app has to notice, on its first start after an update, that
the version changed, and show what changed since the version that ran before.
That needs the previous version written down somewhere that outlives the
update, so it goes in whatsnew.json in the data directory, beside settings.json:

    {"last_run_version": "1.2.0", "pending_from": "1.1.4"}

pending_from is set when an update is detected and cleared once the user has
dismissed the window, so an update noticed at sign-in -- with nobody looking --
still shows the next time the configurator is opened.

Versions before 1.2.0 never wrote this file. An existing user upgrading from
one of them is told apart from a fresh install by switcher.json, which the tray
creates on its very first run: present before this run means OpenMAD has run
here before. A fresh install gets no window; there is nothing it changed from.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .paths import resource_dir
from .version import APP_VERSION

CHANGELOG_NAME = "CHANGELOG.md"
STATE_NAME = "whatsnew.json"

_RELEASE = re.compile(r"^##\s+v?(\d+(?:\.\d+)*)\s*(?:[-\u2013\u2014]\s*(.*?))?\s*$")
_SECTION = re.compile(r"^###\s+(.*?)\s*$")
_BULLET = re.compile(r"^\s*[-*]\s+(.*)$")


@dataclass
class Release:
    version: str
    date: str = ""
    # [{"title": "Fixes", "items": ["...", ...]}, ...]; a release with bullets
    # but no ### heading gets one untitled section.
    sections: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return asdict(self)


def version_tuple(v: str) -> tuple[int, ...]:
    """'v1.2.3' -> (1, 2, 3). Missing parts compare as zero: 1.2 == 1.2.0."""
    parts = [int(p) for p in re.findall(r"\d+", v or "")] or [0]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def changelog_path() -> Path:
    return resource_dir() / CHANGELOG_NAME


def parse(text: str) -> list[Release]:
    """Every release in the changelog, in file order (newest first)."""
    releases: list[Release] = []
    cur: Release | None = None
    section: dict | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        m = _RELEASE.match(line)
        if m:
            cur = Release(version=m.group(1), date=(m.group(2) or "").strip())
            releases.append(cur)
            section = None
            continue
        if cur is None:
            continue  # the preamble above the first release
        m = _SECTION.match(line)
        if m:
            section = {"title": m.group(1), "items": []}
            cur.sections.append(section)
            continue
        m = _BULLET.match(line)
        if m:
            if section is None:
                section = {"title": "", "items": []}
                cur.sections.append(section)
            section["items"].append(m.group(1).strip())
            continue
        # A wrapped bullet continues on an indented line.
        if line.startswith((" ", "\t")) and line.strip() and section and section["items"]:
            section["items"][-1] += " " + line.strip()
    return releases


def load(path: Path | None = None) -> list[Release]:
    """The bundled changelog, or nothing if it is missing or unreadable."""
    try:
        return parse(Path(path or changelog_path()).read_text(encoding="utf-8-sig"))
    except Exception:
        return []


def between(releases: list[Release], after: str | None,
            upto: str = APP_VERSION) -> list[Release]:
    """Releases newer than `after`, up to and including `upto`, newest first.

    With no `after` -- an upgrade from a version too old to have recorded
    itself -- only the `upto` release is returned; listing every release ever
    made would bury the one the user just got.
    """
    top = version_tuple(upto)
    if after is None:
        return [r for r in releases if version_tuple(r.version) == top][:1]
    low = version_tuple(after)
    picked = [r for r in releases if low < version_tuple(r.version) <= top]
    return sorted(picked, key=lambda r: version_tuple(r.version), reverse=True)


def section_markdown(version: str, path: Path | None = None) -> str:
    """One release's body as markdown, for the GitHub release notes."""
    for r in load(path):
        if version_tuple(r.version) == version_tuple(version):
            out: list[str] = []
            for s in r.sections:
                if s["title"]:
                    out.append(f"### {s['title']}")
                out.extend(f"- {item}" for item in s["items"])
                out.append("")
            return "\n".join(out).strip() + "\n"
    return ""


# state


def _state_path(data_dir: Path) -> Path:
    return Path(data_dir) / STATE_NAME


def _read_state(data_dir: Path) -> dict | None:
    try:
        d = json.loads(_state_path(data_dir).read_text(encoding="utf-8-sig"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _write_state(data_dir: Path, state: dict) -> None:
    try:
        p = _state_path(data_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        pass  # failing to remember must never stop the app starting


def note_startup(data_dir: Path, current: str = APP_VERSION) -> bool:
    """Record this run's version; return True if an update just happened.

    Call once per process, early -- before anything creates switcher.json, which
    is how a pre-1.2.0 user is told apart from a fresh install.
    """
    state = _read_state(data_dir)
    if state is None:
        upgraded = (Path(data_dir) / "switcher.json").exists()
        state = {"last_run_version": current,
                 # "" rather than None: there was a previous version, it just
                 # never said which.
                 "pending_from": "" if upgraded else None}
        _write_state(data_dir, state)
        return upgraded

    last = str(state.get("last_run_version") or "")
    updated = bool(last) and version_tuple(current) > version_tuple(last)
    if updated:
        # If an earlier update is still unseen, keep its starting point, so a
        # user who skipped the window once is shown both releases' changes.
        if state.get("pending_from") is None:
            state["pending_from"] = last
    if last != current:
        state["last_run_version"] = current
        _write_state(data_dir, state)
    return updated


def pending(data_dir: Path, current: str = APP_VERSION) -> dict:
    """What the What's new window should show, if anything."""
    state = _read_state(data_dir) or {}
    frm = state.get("pending_from")
    releases = load()
    if frm is None:
        return {"pending": False, "current": current, "releases": []}
    shown = between(releases, frm or None, current)
    return {
        "pending": bool(shown),
        "current": current,
        "from": frm or None,
        "releases": [r.to_json() for r in shown],
    }


def acknowledge(data_dir: Path) -> None:
    """The user has seen it: do not show it again until the next update."""
    state = _read_state(data_dir) or {"last_run_version": APP_VERSION}
    state["pending_from"] = None
    _write_state(data_dir, state)


def recent(count: int = 5) -> list[dict]:
    """The newest releases, for the window opened by hand from Settings."""
    return [r.to_json() for r in load()[:count]]
