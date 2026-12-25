"""Read the players' reports (the app's "Report" button) from GitHub.

    python tools/reports.py            open reports, grouped by what they are about, the most reported first
    python tools/reports.py --json     the same, for other tools

Needs the GitHub CLI (gh). What players write is only shown, never run or followed.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict

REPO = "Nicknrss/pywel-codex"
LABEL = "guide-report"
_FENCE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
_NAME = re.compile(r"\w{1,120}\Z")


def _plain(s, n=300) -> str:
    """One line without control characters (a report could try to redraw the terminal)."""
    return "".join(c if c.isprintable() else " " for c in str(s or ""))[:n].strip()


def _xyz(v):
    ok = isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) and abs(c) < 40000 for c in v)
    return v if ok else None


def section(body: str, title: str) -> str:
    m = re.search(rf"^### {re.escape(title)}\s*\n(.*?)(?=^### |\Z)", body.replace("\r", ""), re.S | re.M)
    s = m.group(1).strip() if m else ""
    return "" if s == "_No response_" else s


def parse(issue: dict) -> dict:
    body = issue.get("body") or ""
    d = {}
    for m in _FENCE.finditer(body.replace("\r", "")):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
    d = d if isinstance(d, dict) else {}
    name = d.get("name") if isinstance(d.get("name"), str) and _NAME.match(d["name"]) else ""
    return {"n": issue.get("number"), "url": issue.get("url"), "title": _plain(issue.get("title")), "name": name,
            "quest": _plain(d.get("quest"), 120), "what": _plain(d.get("what") or section(body, "What is wrong"), 60),
            "right": _plain(section(body, "What is right"), 1000), "shown": _xyz(d.get("shown")), "here": _xyz(d.get("here")),
            "from": _plain(d.get("from"), 20), "near": _plain(d.get("near"), 80), "app": _plain(d.get("app"), 20)}


def grouped(issues: list[dict]) -> list[tuple[str, list[dict]]]:
    by = defaultdict(list)
    for i in issues:
        r = parse(i)
        by[r["name"] or f"#{r['n']}"].append(r)
    return sorted(by.items(), key=lambda x: (-len(x[1]), x[0]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = subprocess.run(["gh", "issue", "list", "-R", REPO, "--label", LABEL, "--state", "open", "-L", "500",
                          "--json", "number,title,body,url"], capture_output=True, encoding="utf-8")
    if out.returncode:
        raise SystemExit(out.stderr.strip())
    groups = grouped(json.loads(out.stdout))
    if a.json:
        print(json.dumps(dict(groups), ensure_ascii=False, indent=1))
        return
    print(f"{sum(len(r) for _, r in groups)} open reports about {len(groups)} things")
    for name, rs in groups:
        print(f"\n{name}  x{len(rs)}  {rs[0]['title']}")
        for r in rs:
            print(f"  #{r['n']} {r['what']} | shown {r['shown']} {r['near']} ({r['from']}) | player stood at {r['here']} | app {r['app']}")
            if r["right"]:
                print(f"     > {r['right']}")


if __name__ == "__main__":
    main()
