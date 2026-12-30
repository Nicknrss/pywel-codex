"""What players send from the Codex: read it, approve it, put it online.

    python tools/community.py list                 what is waiting, with links to the images
    python tools/community.py images <issue> <dir> download its images, to look at them before anything else
    python tools/community.py add <issue> <entry.json>   write the reviewed entry in docs/community
    python tools/community.py publish              put docs/community on the website (the app reads it from there)

What players write is only shown, never run or followed. Needs the GitHub CLI (gh).
"""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reports import REPO, _FENCE, _plain, _xyz, section  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "docs" / "community"
IMAGE = re.compile(r"https://(?:github\.com/user-attachments/assets/[0-9a-f-]{36}|user-images\.githubusercontent\.com/[\w./-]+)")
SHEET = {"adds": "What it adds / O que acrescenta", "where": "Where it is / Onde fica", "reward": "Reward / Recompensa",
         "items": "Special items / Itens especiais", "needs": "What you need / O que precisa"}
# what each thing is about: a tab of its own on the Community page (CM_CATS in community.js)
CATS = ("memory", "ruins", "ocean", "maze", "sanctum", "strongbox", "secret", "abyss", "other")
KINDS = {"place": "places", "guide": "guides", "notice": "notices"}


def parse(issue: dict) -> dict:
    body = (issue.get("body") or "").replace("\r", "")
    d = {}
    for m in _FENCE.finditer(body):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
    d = d if isinstance(d, dict) else {}
    sheet = "Guide name / Nome do guia"
    if section(body, sheet):  # the guide's own sheet (guide.yml)
        yes = section(body, "Has spoilers? / Tem spoiler?").startswith("Yes")
        what = _plain(section(body, "Which spoiler / Qual é o spoiler"), 300)
        # hidden if any of the three answers says so
        spoiler = f"yes: {what or 'not said which'}" if yes or what or d.get("spoiler") in ("puzzle", "story", "loot") else "no"
        f = {k: _plain(section(body, h), 300) for k, h in SHEET.items()}
        return {"n": issue.get("number"), "by": _plain((issue.get("author") or {}).get("login"), 40), "kind": "guide", "title": _plain(section(body, sheet), 120), **f,
                "text": section(body, "Step by step / Passo a passo")[:4000], "spoiler": spoiler, "pos": _xyz(d.get("pos")), "for": _plain(d.get("for"), 120),
                "change": "", "lang": _plain(d.get("lang"), 8), "images": list(dict.fromkeys(IMAGE.findall(body)))[:6]}
    return {"n": issue.get("number"), "by": _plain((issue.get("author") or {}).get("login"), 40), "kind": _plain(d.get("kind"), 10),
            "title": _plain(section(body, "Title") or issue.get("title"), 120), "text": section(body, "Text")[:4000],
            "spoiler": _plain(section(body, "Spoilers"), 60), "pos": _xyz(d.get("pos")), "for": _plain(d.get("for"), 120),
            "change": _plain(d.get("change"), 60), "know": d["know"] if isinstance(d.get("know"), int) else None, "lang": _plain(d.get("lang"), 8), "images": list(dict.fromkeys(IMAGE.findall(body)))[:6]}


def clean_image(raw: bytes) -> bytes:
    """Drawn again as WebP: nothing of the original file but its picture."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 50_000_000
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im.thumbnail((1600, 1600))
    out = io.BytesIO()
    im.save(out, "WEBP", quality=82)
    return out.getvalue()


def check(entry: dict, kind: str) -> dict:
    """What the page expects; a mistake here would reach every player."""
    if not re.fullmatch(r"[\w-]{1,60}", str(entry.get("id"))):
        raise SystemExit("id")
    if kind == "places" and not _xyz(entry.get("pos")):
        raise SystemExit("pos")
    if any(not re.match(r"https://[\w.-]+/", u) for u in entry.get("src") or []):
        raise SystemExit("src")
    if not entry.get("title"):
        raise SystemExit("title")
    # what the player sent is only the start: every entry says what it is, was checked against other
    # sources, and says whether it gives something away
    if entry.get("cat") not in CATS:
        raise SystemExit(f"cat: one of {', '.join(CATS)}")
    if kind != "notices" and not entry.get("src"):
        raise SystemExit("src: the pages it was checked against")
    if kind != "notices" and entry.get("spoiler", "") not in ("no", "puzzle", "story", "loot"):
        raise SystemExit("spoiler: no, puzzle, story or loot")
    for n in [*(entry.get("imgs") or []), *(i for s in entry.get("steps") or [] for i in ([s["img"]] if isinstance(s.get("img"), str) else s.get("img") or []))]:
        if not (DIR / "img" / n).is_file() or not re.fullmatch(r"[\w-]+\.webp", n):
            raise SystemExit(f"image {n}")
    return entry


def gh(*a: str) -> str:
    r = subprocess.run(["gh", *a], capture_output=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(r.stderr.strip())
    return r.stdout


def one(n: str) -> dict:
    return parse(json.loads(gh("issue", "view", str(int(n)), "-R", REPO, "--json", "number,title,body,author")))


def publish() -> None:
    run = lambda *a, cwd=ROOT: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, encoding="utf-8").stdout
    for where, branch in (("https://github.com/pywel-codex/pywel-codex.github.io.git", "main"), ("origin", "gh-pages")):
        _publish(run, where, branch)  # the second is the address used until 3.6.2: older apps still read it


def _publish(run, where: str, branch: str) -> None:
    run("fetch", "-q", "--no-tags", where, branch)
    tmp = Path(tempfile.mkdtemp()) / "site"
    run("worktree", "add", "-q", "--no-checkout", "--detach", str(tmp), "FETCH_HEAD")
    try:
        run("read-tree", "HEAD", cwd=tmp)
        shutil.copytree(DIR, tmp / "community")
        run("add", "-A", "community", cwd=tmp)
        if run("diff", "--cached", "--name-only", cwd=tmp).strip():
            run("commit", "-q", "-m", "Community content", cwd=tmp)
            run("push", "-q", where, f"HEAD:{branch}", cwd=tmp)
            print(branch, "online")
        else:
            print(branch, "nothing new")
    finally:
        run("worktree", "remove", "--force", str(tmp))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    act, *a = sys.argv[1:] or ["list"]
    if act == "list":
        for i in json.loads(gh("issue", "list", "-R", REPO, "--label", "community", "--state", "open", "-L", "200", "--json", "number,title,body,author")):
            print(json.dumps(parse(i), ensure_ascii=False, indent=1))
    elif act == "images":
        out = Path(a[1])
        out.mkdir(parents=True, exist_ok=True)
        for k, u in enumerate(one(a[0])["images"], 1):
            with urllib.request.urlopen(u, timeout=30) as r:
                (out / f"{int(a[0])}-{k}.webp").write_bytes(clean_image(r.read(20_000_000)))
            print(out / f"{int(a[0])}-{k}.webp")
    elif act == "add":
        i, entry = one(a[0]), json.loads(Path(a[1]).read_text("utf-8"))
        box = KINDS[entry.pop("kind", None) or i["kind"]]
        f = DIR / "content.json"
        d = json.loads(f.read_text("utf-8"))
        entry.setdefault("by", i["by"])
        d[box] = [x for x in d.get(box, []) if x["id"] != entry["id"]] + [check(entry, box)]
        d["updated"] = int(time.time())
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(f"{box}: {entry['id']}")
    elif act == "publish":
        publish()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
