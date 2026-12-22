"""Build the web version of Pywel Codex: a static site (a PWA) for phones and for PlayStation /
Xbox players, with no PC app behind it. It holds the same pages, the catalog of every language,
the guides, the achievement list and the map tiles, all made on this PC from the game files.
Progress is the manual one and stays in each browser.

    python -m pywel_codex.site OUT_DIR [--game DIR] [--locales pt-BR,en,...]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import time
from pathlib import Path

from . import __version__, steam
from .data.extract import CATALOG_VERSION, build_catalog
from .mapgen import MAP_VERSION, render
from .settings import SUPPORTED_LOCALES, app_dir

WEB = Path(__file__).parent / "web"
GUIDES = Path(__file__).parent / "guides"
SKIP_MAP = {"leaf.png"}  # the reveal-as-you-go veil needs a save: not on the web


def _catalog(game: Path, loc: str, log) -> Path:
    p = app_dir() / "cache" / f"catalog_{loc}.json"
    try:
        ok = json.loads(p.read_text("utf-8")).get("version") == CATALOG_VERSION
    except (OSError, ValueError):
        ok = False
    if not ok:
        log(f"catálogo {loc}…")
        build_catalog(game, loc, p, log=lambda *_: None)
    return p


def _map(game: Path, catalog: Path, log) -> Path:
    d = app_dir() / "cache" / "map"
    try:
        ok = json.loads((d / "map.json").read_text("utf-8")).get("version") == MAP_VERSION
    except (OSError, ValueError):
        ok = False
    if not ok:
        log("mapa…")
        render(game, d, log=log, catalog=json.loads(catalog.read_text("utf-8")))
    return d


def _achievements(loc: str) -> dict:
    try:
        st = steam.achievements(loc)
    except Exception:
        return {"items": []}
    keep = ("id", "name", "desc", "hidden", "icon", "icon_gray", "percent")
    return {"items": [{k: a[k] for k in keep if k in a} for a in st.get("items", [])]}


def _index(build: str, locales: list[str]) -> str:
    html = (WEB / "index.html").read_text("utf-8")
    cfg = json.dumps({"version": __version__, "build": build, "locales": locales})
    head = ('<link rel="manifest" href="manifest.webmanifest">\n'
            '<link rel="apple-touch-icon" href="icon-192.png">\n'
            '<meta name="apple-mobile-web-app-capable" content="yes">\n'
            '<meta name="mobile-web-app-capable" content="yes">\n'
            '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
            '<meta name="description" content="Guia 100% de Crimson Desert: missões, conquistas, mapa e progresso.">\n')
    html = html.replace("</head>", head + "</head>")
    html = html.replace('<script src="core.js"></script>',
                        f'<script>window.PYWEL_SITE = {cfg};</script>\n<script src="core.js"></script>\n<script src="static.js"></script>')
    # cache-bust the app's own files
    return re.sub(r'(src|href)="((?!vendor/)[a-z0-9]+\.(?:js|css))"', rf'\1="\2?v={build}"', html)


SW = """/* Pywel Codex web: works offline once opened; map tiles are kept as they are seen. */
const V = '%s';
const SHELL = ['./', 'index.html', 'app.css', 'i18n.js', 'core.js', 'static.js', 'mapview.js', 'pages.js', 'manual.js', 'app.js',
  'vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css', 'vendor/qrcode/qrcode.js', 'icon.svg'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open('shell-' + V).then(c => c.addAll(SHELL)).catch(() => {})); });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => !k.endsWith(V)).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const tiles = /\\/map\\//.test(u.pathname), data = /\\/data\\//.test(u.pathname);
  const box = tiles ? 'map-' + V : data ? 'data-' + V : 'shell-' + V;
  if (tiles || data) {  // cache first: these only change with a new version
    e.respondWith(caches.open(box).then(c => c.match(e.request).then(hit => hit || fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }))));
  } else {  // the app: fresh when online, cached when not
    e.respondWith(fetch(e.request).then(r => { if (r.ok) caches.open(box).then(c => c.put(e.request, r.clone())); return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
  }
});
"""


def build(out: Path, game: Path | None = None, locales: list[str] | None = None, log=print) -> None:
    game = game or steam.find_game_dir()
    if not game:
        raise SystemExit("Crimson Desert não encontrado: use --game")
    locales = [l for l in (locales or SUPPORTED_LOCALES) if l in SUPPORTED_LOCALES]
    build_id = time.strftime("%Y%m%d%H%M")
    if out.exists():
        shutil.rmtree(out)
    data = out / "data"
    data.mkdir(parents=True)

    cats = {}
    for loc in locales:
        cats[loc] = _catalog(game, loc, log)
        shutil.copyfile(cats[loc], data / f"catalog_{loc}.json")
        (data / f"achievements_{loc}.json").write_text(json.dumps(_achievements(loc), ensure_ascii=False), "utf-8")
        g = GUIDES / f"{loc}.json"
        if g.is_file():
            shutil.copyfile(g, data / f"guides_{loc}.json")
    if not (data / "guides_pt-BR.json").is_file() and (GUIDES / "pt-BR.json").is_file():
        shutil.copyfile(GUIDES / "pt-BR.json", data / "guides_pt-BR.json")

    md = _map(game, cats.get("pt-BR") or next(iter(cats.values())), log)
    log("copiando o mapa…")
    shutil.copytree(md, out / "map", ignore=lambda d, names: [n for n in names if n in SKIP_MAP])
    meta = json.loads((out / "map" / "map.json").read_text("utf-8"))
    meta.pop("fogFrame", None)
    (out / "map" / "map.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")

    log("copiando o app…")
    shutil.copytree(WEB, out, dirs_exist_ok=True, ignore=lambda d, names: [n for n in names if n in ("index.html", "icon.ico")])
    (out / "index.html").write_text(_index(build_id, locales), "utf-8")
    (out / "sw.js").write_text(SW % build_id, "utf-8")
    try:
        from PIL import Image
        im = Image.open(WEB / "icon.png").convert("RGBA")
        for n in (192, 512):
            bg = Image.new("RGBA", (n, n), (18, 18, 18, 255))
            ic = im.resize((int(n * 0.8),) * 2, Image.LANCZOS)
            bg.alpha_composite(ic, ((n - ic.width) // 2,) * 2)
            bg.convert("RGB").save(out / f"icon-{n}.png")
    except Exception as e:
        log(f"ícones: {e}")
    (out / "manifest.webmanifest").write_text(json.dumps({
        "name": "Pywel Codex", "short_name": "Pywel Codex",
        "description": "Guia 100% de Crimson Desert",
        "start_url": "./#/overview", "scope": "./", "display": "standalone",
        "background_color": "#121212", "theme_color": "#121212",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }, ensure_ascii=False), "utf-8")
    (out / ".nojekyll").write_text("")
    log(f"site pronto em {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--game", type=Path)
    ap.add_argument("--locales", help="lista separada por vírgulas (padrão: todos)")
    a = ap.parse_args()
    build(a.out, a.game, a.locales.split(",") if a.locales else None)


if __name__ == "__main__":
    main()
