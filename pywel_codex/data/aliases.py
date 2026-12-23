"""Names of things in every language the game ships, for search.

Someone using the app in Portuguese may type an armour's English name (or Japanese, or…): the
search looks a name up in every language and shows the result in the app's own language. One
file serves every app language; it is built from the game's text tables, after the catalog.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..gamefs.archive import checksum
from ..gamefs.tables import GAME_LANG, Strings

NS_QUEST, NS_KNOW_TITLE, NS_KNOW_TITLE2, NS_ITEM = 0x100, 0x490, 0x49D, 0x70


def build(fs, cat: dict, out: Path, log=lambda *_: None) -> bool:
    from .extract import clean

    named = lambda n, ns: (checksum(n.encode()) << 32) | ns
    want = {
        "q": [(int(k), [named(q["name"], NS_QUEST)]) for k, q in cat["quests"].items() if q.get("title")],
        "k": [(int(k), [named(x["name"], NS_KNOW_TITLE), named(x["name"], NS_KNOW_TITLE2)]) for k, x in cat["knowledge"].items() if x.get("title")],
        "n": [(n["key"], [named("Knowledge_" + n["name"], NS_KNOW_TITLE)]) for n in cat.get("nodes") or [] if n.get("title")],
        "i": [(it["key"], [(it["key"] << 32) | NS_ITEM]) for it in cat.get("items") or []],
    }
    names: dict[str, dict[int, set]] = {kind: {} for kind in want}
    langs = 0
    for lang in sorted(set(GAME_LANG.values())):
        try:
            smap = Strings(fs, lang).map
        except Exception:
            continue
        if not smap:
            continue
        langs += 1
        for kind, rows in want.items():
            box = names[kind]
            for key, ids in rows:
                for i in ids:
                    s = smap.get(i)
                    if s:
                        s = clean(s).strip().lower()
                        if s:
                            box.setdefault(key, set()).add(s)
                        break
    if not langs:
        return False
    data = {"fingerprint": cat.get("fingerprint"), "langs": langs,
            **{kind: {str(k): "\u0001".join(sorted(v)) for k, v in box.items()} for kind, box in names.items()}}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    tmp.replace(out)
    log(f"Nomes em {langs} idiomas para a busca")
    return True


def fresh(out: Path, fingerprint: str | None) -> bool:
    try:
        return json.loads(out.read_text("utf-8")).get("fingerprint") == fingerprint
    except (OSError, ValueError):
        return False
