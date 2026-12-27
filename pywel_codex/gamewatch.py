"""How each run of the game ended: closed by the player, or by itself.

The game is not touched for this. What is already written down is read:

* the game's own log, one file per run (`Pearl Abyss/log/Launcher_<date>_<process>.log`): a run that was
  closed the usual way ends with a "Terminate" line, one that broke off does not;
* the date of the last crash the game's crash reporter noted (`Pearl Abyss/DumpCache/last_crash`);
* Windows' event log: the program error (which module, which code), the graphics driver starting again,
  the memory running out.

To that the app adds its own notes: how long it was open next to the game and what it was doing. They exist
since 3.5.1; for older runs only the game's side is known.
"""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, gentle

LOG = re.compile(r"Launcher_(\d{4})_(\d\d)_(\d\d)_(\d\d)_(\d\d)_(\d\d)_(\d+)\.log\Z")
GAME = "CrimsonDesert.exe"
KEEP = 30           # notes of this many runs are kept
WAIT = 8            # seconds after the game closes until its log and Windows' are looked at
NOTE = 60           # seconds between two writes of the notes while the game runs
CODES = {"c0000005": "access violation", "c0000409": "fail fast", "e06d7363": "C++ exception", "c00000fd": "stack overflow",
         "c0000374": "heap corruption", "80000003": "breakpoint", "887a0005": "graphics device removed", "c0000017": "out of memory"}
SYSTEM = {("Display", 4101): "graphics driver stopped and came back", ("nvlddmkm", 13): "graphics driver error",
          ("nvlddmkm", 14): "graphics driver error", ("nvlddmkm", 153): "graphics driver reset",
          ("amdwddmg", 4101): "graphics driver reset", ("Microsoft-Windows-Resource-Exhaustion-Detector", 2004): "Windows ran out of memory"}


def home() -> Path | None:
    """The folder the game keeps its logs and saves in."""
    from .save.progress import SAVE_REL, proton_save_roots, save_root
    roots = [Path(os.environ["LOCALAPPDATA"]) / SAVE_REL] if os.name == "nt" and os.environ.get("LOCALAPPDATA") else [save_root()]
    if os.name != "nt":
        roots += proton_save_roots()
    return next((d for d in (r.parents[1] for r in roots) if (d / "log").is_dir()), None)


def clean(s: str) -> str:
    """Nothing that says who plays: accounts, session ids, addresses, folders of the user."""
    s = re.sub(r"(?i)((?:users|home)[\\/]+)[^\\/\]\s]+", r"\1…", s)
    s = re.sub(r"[\w.+-]+@[\w.-]+", "…", s)
    s = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "…", s)
    s = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{20,}\b", "…", s)
    return re.sub(r"\b(?:[0-9a-fA-F]{16,}|\d{7,})\b", "…", s)


def game_runs(root: Path | None) -> list[dict]:
    """The runs the game wrote a log of, oldest first."""
    out = []
    for f in (root / "log").glob("Launcher_*.log") if root else ():
        m = LOG.match(f.name)
        if not m:
            continue
        try:
            start = time.mktime((*map(int, m.groups()[:6]), 0, 0, -1))
            end, raw = f.stat().st_mtime, gentle.read_shared(f)
        except (OSError, ValueError, OverflowError):
            continue
        text = raw[:4096].decode("utf-8", "replace")
        v = re.search(r"GameVersion: ([\d.]+)", text)
        tail = [clean(x)[:200] for x in raw[-6000:].decode("utf-8", "replace").splitlines()[1:]]
        out.append({"start": start, "end": max(start, end), "pid": int(m[7]), "game": v[1] if v else "",
                    "closed": any("Terminate" in x for x in tail[-20:]), "tail": tail[-12:]})
    return sorted(out, key=lambda r: r["start"])


def _events(log: str, where: str, since: float) -> list[dict]:
    iso = datetime.fromtimestamp(since, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    try:
        raw = subprocess.run(["wevtutil", "qe", log, f"/q:*[System[{where} and TimeCreated[@SystemTime>='{iso}']]]", "/c:300", "/rd:true", "/f:xml"],
                             capture_output=True, timeout=20, creationflags=0x08000000).stdout
        return parse_events(raw.decode("utf-8", "replace"))
    except (OSError, subprocess.SubprocessError):
        return []


def parse_events(xml: str) -> list[dict]:
    out = []
    for e in re.findall(r"<Event .*?</Event>", xml, re.S):
        try:
            r = ET.fromstring(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", e))
        except ET.ParseError:
            continue
        g = lambda tag: next((x for x in r.iter() if x.tag.rsplit("}", 1)[-1] == tag), None)
        when, who, num = g("TimeCreated"), g("Provider"), g("EventID")
        if when is None or who is None or num is None:
            continue
        try:
            at = datetime.fromisoformat(when.get("SystemTime")[:19] + "+00:00").timestamp()
            out.append({"at": at, "by": who.get("Name"), "id": int(num.text),
                        "data": [x.text or "" for x in r.iter() if x.tag.rsplit("}", 1)[-1] == "Data"]})
        except (TypeError, ValueError):
            continue
    return out


def windows_errors(since: float) -> tuple[list[dict], list[dict]]:
    """(errors of the game, trouble of the whole computer) since then."""
    if os.name != "nt":
        return [], []
    game = []
    for e in _events("Application", "(EventID=1000 or EventID=1002)", since):
        d = e["data"]
        if not d or d[0].lower() != GAME.lower():
            continue
        if e["id"] == 1002:
            game.append({"at": e["at"], "what": "stopped responding"})
        elif len(d) > 7:
            code = d[6].lower().removeprefix("0x")
            game.append({"at": e["at"], "what": f"{code}{f' ({CODES[code]})' if code in CODES else ''} in {clean(d[3])[:60]} +{d[7].lstrip('0')[:16]}"})
    ids = " or ".join(f"EventID={i}" for i in sorted({i for _, i in SYSTEM}))
    pc = [{"at": e["at"], "what": SYSTEM[(e["by"], e["id"])]} for e in _events("System", f"({ids})", since) if (e["by"], e["id"]) in SYSTEM]
    return game, pc


def last_crash(root: Path | None) -> float | None:
    try:
        return datetime.fromisoformat((root / "DumpCache" / "last_crash").read_text("ascii").strip()[:19] + "+00:00").timestamp()
    except (OSError, ValueError, AttributeError):
        return None


def judge(runs: list[dict], notes: list[dict], pid: int | None, crash: float | None, errors: list[dict], pc: list[dict]) -> list[dict]:
    """Every run with how it ended (`running` | `closed` | `crash` | `sudden`), newest first."""
    out = []
    for i, r in enumerate(runs):
        until = runs[i + 1]["start"] if i + 1 < len(runs) else float("inf")  # the next run starts: this one is over
        # the notes of the same minutes; the log's last line may be much older than the end, the notes are not
        mine = [n for n in notes if n["to"] >= r["start"] and n["from"] < (min(until, r["end"] + 1) if r["closed"] else until)]
        end = r["end"] if r["closed"] else max([r["end"], *(n["to"] for n in mine)])
        err = [e["what"] for e in errors if r["start"] <= e["at"] < min(until, end + 7 * 86400)]
        fell = crash is not None and r["start"] <= crash < until
        at = max([end, *([crash] if fell else []), *(e["at"] for e in errors if r["start"] <= e["at"] < until)]) if not r["closed"] else end
        last = i + 1 == len(runs)
        state = ("running" if last and pid and (r["pid"] == pid or os.name != "nt") else "closed" if r["closed"] else "crash" if err or fell else "sudden")
        add = lambda k: round(sum(n.get(k, 0) for n in mine))
        out.append({"start": r["start"], "end": at, "game": r["game"], "state": state, "errors": sorted(set(err))[:3] if state != "closed" else [],
                    "pc": sorted({e["what"] for e in pc if at - 300 <= e["at"] <= at + 60}) if state in ("crash", "sudden") else [],
                    "app": round(sum(n["to"] - n["from"] for n in mine)) if mine else None, "live": add("live"), "other": add("other"),
                    "searches": add("searches"), "ram": min((n["ram"] for n in mine if n.get("ram")), default=None),
                    "version": mine[-1].get("v") if mine else None, "tail": r["tail"]})
    return out[::-1]


def machine() -> str:
    """What the players are asked for anyway: Windows, processor, memory, graphics card and its driver."""
    out = [f"{platform.system()} {platform.version() if os.name == 'nt' else platform.release()}"]
    if os.name == "nt":
        import winreg

        def reg(path, name):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
                    return str(winreg.QueryValueEx(k, name)[0]).strip()
            except OSError:
                return ""
        out.append(reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"))
        gb = gentle.total_memory()
        out.append(f"{gb / 2 ** 30:.0f} GB RAM" if gb else "")
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        cards = [f"{n} (driver {reg(f'{base}\\{i:04d}', 'DriverVersion')})" for i in range(6) if (n := reg(f"{base}\\{i:04d}", "DriverDesc"))]
        out += list(dict.fromkeys(cards))
    return " · ".join(x for x in out if x)


def _line(r: dict) -> str:
    t = lambda s, f="%Y-%m-%d %H:%M": time.strftime(f, time.localtime(s))
    mins = lambda s: f"{s / 60:.0f} min"
    how = {"running": "still open", "closed": "closed normally", "crash": "CRASHED", "sudden": "ENDED SUDDENLY"}[r["state"]]
    app = "app: no notes" if r["app"] is None else f"app {r['version']} open {mins(r['app'])}, real-time position {mins(r['live'])}, other device {mins(r['other'])}, memory searches {r['searches']}"
    ram = f", lowest free memory {r['ram'] / 1024:.1f} GB" if r["ram"] else ""
    return f"{t(r['start'])}-{t(r['end'], '%H:%M')} ({mins(r['end'] - r['start'])}) game {r['game'] or '?'}: {how}; {app}{ram}" + "".join(
        f"; {x}" for x in [*r["errors"], *r["pc"]])


def report(runs: list[dict]) -> dict:
    """The text for us, in English: a short one, and the last lines of the game's log of the run that broke off."""
    bad = next((r for r in runs if r["state"] in ("crash", "sudden")), None)
    text = "\n".join([f"Pywel Codex {__version__}", machine(), "", *map(_line, runs[:12])])
    return {"text": text, "tail": "\n".join(bad["tail"]) if bad else ""}


class GameWatch:
    """Notes next to the running game; `on_end(run)` when it did not close the usual way."""

    def __init__(self, path: Path, facts, on_end):
        self.path, self.facts, self.on_end = path, facts, on_end
        self.now: dict | None = None
        self.pid: int | None = None
        self._at = self._wrote = 0.0
        self._lock = threading.Lock()
        try:
            self.notes = [n for n in json.loads(path.read_text("utf-8")) if isinstance(n, dict) and n["to"] >= n["from"]]
        except (OSError, ValueError, KeyError, TypeError):
            self.notes = []

    def _save(self) -> None:
        self._wrote = time.monotonic()
        with self._lock:
            try:
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.notes[-KEEP:]), "utf-8")
                os.replace(tmp, self.path)
            except OSError:
                pass

    def tick(self, pid: int | None) -> None:
        """Every second or so, with the game's process id (None: closed)."""
        mono, t = time.monotonic(), time.time()
        if self.now and pid != self.pid:
            end, self.now = self.now, None
            self._save()
            threading.Thread(target=self._ended, args=(end,), daemon=True, name="gamewatch").start()
        self.pid = pid
        if not pid:
            return
        f = self.facts()
        if not self.now:
            self.now = {"from": t, "to": t, "v": __version__, "live": 0.0, "other": 0.0, "searches": 0, "ram": None}
            self.notes = [*self.notes, self.now][-KEEP:]
            self._wrote = mono
        else:
            step = min(mono - self._at, 10)  # the computer slept: those hours are not play time
            for k in ("live", "other"):
                if f.get(k):
                    self.now[k] += step
        self._at = mono
        self.now["to"] = t
        self.now["searches"] = max(self.now["searches"], f.get("searches", 0))
        free = gentle.free_memory()
        if free:
            self.now["ram"] = min(self.now["ram"] or 1 << 40, free >> 20)
        if mono - self._wrote > NOTE:
            self._save()

    def _ended(self, note: dict) -> None:
        time.sleep(WAIT)
        try:
            r = next((r for r in self.runs() if r["start"] <= note["to"] and r["end"] >= note["from"]), None)
            if r and (r["state"] == "crash" or r["state"] == "sudden" and r["end"] - r["start"] > 120):
                self.on_end({k: r[k] for k in ("start", "end", "state", "live")})
        except Exception:
            import traceback
            traceback.print_exc()

    def runs(self) -> list[dict]:
        root = home()
        got = game_runs(root)
        if not got:
            return []
        return judge(got, [dict(n) for n in self.notes], gentle.game_pid(), last_crash(root), *windows_errors(got[0]["start"]))
