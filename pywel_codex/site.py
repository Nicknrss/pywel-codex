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

from . import __version__, steam, stores
from .data.extract import CATALOG_REV, CATALOG_VERSION, build_catalog
from .mapgen import MAP_VERSION, render
from .settings import SUPPORTED_LOCALES, app_dir

ROOT = Path(__file__).resolve().parent.parent
WEB = Path(__file__).parent / "web"
GUIDES = Path(__file__).parent / "guides"
SITE_URL = "https://pywel-codex.github.io/"
OLD_URL = "https://nicknrss.github.io/pywel-codex/"  # until 3.6.2: moved_page() is there now, next to the data that older apps still read
REPO_URL = "https://github.com/Nicknrss/pywel-codex"
AUTHOR = "Nicknrss"
GOOGLE_VERIFY = "HE1cOtlr7EZ00gfC6PZLwz2MVtFUTRsa6ruWdXT6QgU"  # proves to Search Console whose site this is: on every build, or the access is lost
TITLE = "Pywel Codex: the complete Crimson Desert companion, map and 100% guide"
DESCRIPTION = ("Free Crimson Desert 100% companion by Nicknrss: an interactive map with every chest, wanted "
               "poster, Abyss ruin and collectible, quest walkthroughs, all 41 achievements and progress "
               "tracking. Works in the browser on phones, for PC, PS5 and Xbox players.")
# what search engines (and anyone without JavaScript) read before the app takes over the page
INTRO = f"""<section class="seo-intro">
  <h1>Pywel Codex: the complete Crimson Desert companion</h1>
  <p>{DESCRIPTION}</p>
  <ul>
    <li><b>Interactive map</b> of Pywel drawn like the in-game map: chests, wanted criminals, Abyss ruins, sealed artifacts, constellations, labyrinths, the Abyss and the Great Ocean islands.</li>
    <li><b>100% guide</b>: story, factions, challenges, exploration and the journal, with what is left and where it is.</li>
    <li><b>All 41 achievements / trophies</b> with what to do and missable warnings.</li>
    <li><b>Wanted posters and board quests</b> of each region, with what you have not picked up yet.</li>
    <li>For <b>PC</b> (reads your save on its own), <b>PS5 and Xbox</b> (manual tracking) and <b>phones</b> (iPhone and Android).</li>
  </ul>
  <p lang="pt-BR">Guia 100% de Crimson Desert com mapa interativo, baús, procurados, conquistas e missões. Funciona no celular, no PC, no PS5 e no Xbox.</p>
  <p><a href="{REPO_URL}/releases/latest">Download for Windows and Linux</a> · <a href="{REPO_URL}">Source code on GitHub</a> · made by <a href="https://github.com/Nicknrss" rel="author"><b>{AUTHOR}</b></a></p>
</section>"""
SKIP_MAP = {"leaf.png"}  # the reveal-as-you-go veil needs a save: not on the web


def _catalog(game: Path, loc: str, log) -> Path:
    p = app_dir() / "cache" / f"catalog_{loc}.json"
    try:
        c = json.loads(p.read_text("utf-8"))
        ok = (c.get("version"), c.get("rev")) == (CATALOG_VERSION, CATALOG_REV)
    except (OSError, ValueError):
        ok = False
    if not ok:
        log(f"catálogo {loc}…")
        build_catalog(game, loc, p, log=lambda *_: None)
    return p


def _images(game: Path, catalog: Path, log) -> None:
    from .data import images
    from .gamefs.archive import GameFS
    out, used = app_dir() / "cache" / images.CACHE, images.used_in(json.loads(catalog.read_text("utf-8")))
    if not images.complete(out, used):
        log("imagens…")
        fs = GameFS(game)
        images.write(fs, images.index(fs), used, out)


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


def _seo_head() -> str:
    from html import escape
    ld = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Pywel Codex", "url": SITE_URL,
          "description": DESCRIPTION, "applicationCategory": "GameApplication", "operatingSystem": "Windows, macOS, Linux, iOS, Android, Web",
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "inLanguage": list(SUPPORTED_LOCALES),
          "author": {"@type": "Person", "name": AUTHOR, "url": "https://github.com/Nicknrss"},
          "image": SITE_URL + "og.png", "sameAs": [REPO_URL]}
    d, t = escape(DESCRIPTION), escape(TITLE)
    return (f'<meta name="description" content="{d}">\n'
            f'<meta name="author" content="{AUTHOR}">\n'
            '<meta name="keywords" content="Crimson Desert, Crimson Desert map, Crimson Desert interactive map, Crimson Desert 100%, '
            'Crimson Desert tracker, Crimson Desert achievements, Crimson Desert trophies, Crimson Desert chests, Crimson Desert wanted posters, '
            'Pywel, Pywel Codex, mapa Crimson Desert, guia Crimson Desert">\n'
            '<meta name="robots" content="index, follow">\n'
            f'<meta name="google-site-verification" content="{GOOGLE_VERIFY}">\n'
            f'<link rel="canonical" href="{SITE_URL}">\n'
            '<meta property="og:type" content="website">\n<meta property="og:site_name" content="Pywel Codex">\n'
            f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{d}">\n'
            f'<meta property="og:url" content="{SITE_URL}">\n<meta property="og:image" content="{SITE_URL}og.png">\n'
            '<meta property="og:image:width" content="1440">\n<meta property="og:image:height" content="900">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{t}">\n<meta name="twitter:description" content="{d}">\n'
            f'<meta name="twitter:image" content="{SITE_URL}og.png">\n'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
            # the name Google shows over the result: read only from the root of the address
            f'<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": "Pywel Codex", "url": SITE_URL})}</script>\n')


def moved_page() -> str:
    """The page at the address used until 3.6.2: takes the visitor to the new one, with the progress kept in the browser
    (static.js siteMoved). That address is shared with other projects: only this one's own keys, caches and worker are touched."""
    return MOVED.replace("%NEW%", SITE_URL).replace("%VERIFY%", GOOGLE_VERIFY)


MOVED = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pywel Codex</title>
<link rel="canonical" href="%NEW%">
<meta name="google-site-verification" content="%VERIFY%">
<noscript><meta http-equiv="refresh" content="0; url=%NEW%"></noscript>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#121212;color:#eee;font:18px/1.5 system-ui,sans-serif;text-align:center}a{color:#e0a04a}</style>
</head>
<body>
<p>Pywel Codex<br><a id="go" href="%NEW%">pywel-codex.github.io</a></p>
<script>
(async () => {
  const NEW = '%NEW%', rest = location.hash.slice(1);
  let to = NEW + location.search + (rest ? '#' + rest : '');
  try {
    const get = k => JSON.parse(localStorage.getItem('pywel.site.' + k) || 'null'), all = { manual: get('manual'), settings: get('settings'), place: get('place') };
    if (all.manual || all.settings || all.place) {
      let by = new TextEncoder().encode(JSON.stringify(all)), kind = 'j', s = '';
      if (window.CompressionStream) { by = new Uint8Array(await new Response(new Blob([by]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer()); kind = 'z'; }
      for (let i = 0; i < by.length; i += 8192) s += String.fromCharCode(...by.subarray(i, i + 8192));
      to = NEW + location.search + '#moved=' + kind + btoa(s).replace(/\\+/g, '-').replace(/\\//g, '_').replace(/=+$/, '') + ';' + rest;
    }
  } catch (e) { console.error(e); }
  document.getElementById('go').href = to;
  const clean = async () => {
    const r = await navigator.serviceWorker?.getRegistration(); if (r && /\\/pywel-codex\\/$/.test(r.scope)) await r.unregister();
    for (const k of await caches.keys()) if (/^(shell|map|data)-\\d{12}$/.test(k)) await caches.delete(k);
  };
  await Promise.race([clean().catch(() => {}), new Promise(r => setTimeout(r, 1200))]);
  location.replace(to);
})();
</script>
</body>
</html>
"""


def _art(out: Path, log) -> dict:
    """The game's library artwork (the same pictures the app's home screen shows), as small WebP files."""
    try:
        from PIL import Image
        from . import steam
    except Exception:
        return {}
    got = {}
    (out / "art").mkdir(exist_ok=True)
    for kind, width in (("hero", 1920), ("logo", 640), ("capsule", 600)):
        try:
            f = steam.art_file(kind)
            if not f:
                continue
            im = Image.open(f)
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            if im.width > width:
                im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            im.save(out / "art" / f"{kind}.webp", "WEBP", quality=82, method=6)
            got[kind] = True
        except Exception as e:
            log(f"arte {kind}: {e}")
    return got


def _index(build: str, locales: list[str], art: dict | None = None) -> str:
    html = (WEB / "index.html").read_text("utf-8")
    cfg = json.dumps({"version": __version__, "build": build, "locales": locales, "art": art or {}})
    head = ('<link rel="manifest" href="manifest.webmanifest">\n'
            '<link rel="apple-touch-icon" href="icon-192.png">\n'
            '<meta name="apple-mobile-web-app-capable" content="yes">\n'
            '<meta name="mobile-web-app-capable" content="yes">\n'
            '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
            + _seo_head())
    html = html.replace("</head>", head + "</head>")
    html = html.replace("<title>Pywel Codex</title>", f"<title>{TITLE}</title>")
    html = html.replace("</main>", INTRO + "</main>", 1)  # after the loading picture; the app replaces both
    html = html.replace('<script src="core.js"></script>',
                        f'<script>window.PYWEL_SITE = {cfg};</script>\n<script src="core.js"></script>\n<script src="savefile.js"></script>\n<script src="static.js"></script>')
    html = html.replace('<link rel="icon" href="icon.svg" type="image/svg+xml">', '<link rel="icon" href="icon-192.png" type="image/png" sizes="192x192">')  # Google takes no SVG
    # cache-bust the app's own files
    return re.sub(r'(src|href)="((?!vendor/)[a-z0-9]+\.(?:js|css))"', rf'\1="\2?v={build}"', html)


SW = """/* Pywel Codex web: works offline once opened; map tiles are kept as they are seen. */
const V = '%s';
const SHELL = ['./', 'index.html', 'app.css', 'vollkorn-latin.woff2', 'brush.webp', 'worn.webp', 'stone.webp', 'i18n.js', 'core.js', 'savefile.js', 'static.js', 'mapview.js', 'pages.js', 'items.js', 'manual.js', 'report.js', 'community.js', 'remote.js', 'app.js',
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
  } else {  // the app (the language files too): fresh when online, cached when not
    e.respondWith(fetch(e.request).then(r => { if (r.ok) caches.open(box).then(c => c.put(e.request, r.clone())); return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
  }
});
"""


def build(out: Path, game: Path | None = None, locales: list[str] | None = None, log=print,
          google_verify: str | None = None) -> None:
    game = game or stores.find_game_dir()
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
        cat = json.loads(cats[loc].read_text("utf-8"))
        cat["order"] = {k: [int(x) for x in cat[k]] for k in ("quests", "knowledgeGroups")}  # browsers sort numeric keys
        (data / f"catalog_{loc}.json").write_text(json.dumps(cat, ensure_ascii=False, separators=(",", ":")), "utf-8")
        (data / f"achievements_{loc}.json").write_text(json.dumps(_achievements(loc), ensure_ascii=False), "utf-8")
        g = GUIDES / f"{loc}.json"
        if not g.is_file():  # other languages read the English text
            g = GUIDES / ("pt-BR.json" if loc.startswith("pt") else "en.json")
        if g.is_file():
            shutil.copyfile(g, data / f"guides_{loc}.json")
    try:  # every language's names, for search
        from .data import aliases as aliases_mod
        from .gamefs.archive import GameFS
        nf = app_dir() / "cache" / "search_names.json"
        first = json.loads(Path(next(iter(cats.values()))).read_text("utf-8"))
        if not aliases_mod.fresh(nf, first.get("fingerprint")):
            log("nomes em todos os idiomas…")
            aliases_mod.build(GameFS(game), first, nf, log)
        shutil.copyfile(nf, data / "search_names.json")
    except Exception as e:
        log(f"nomes para a busca indisponíveis: {e}")
    if not (data / "guides_pt-BR.json").is_file() and (GUIDES / "pt-BR.json").is_file():
        shutil.copyfile(GUIDES / "pt-BR.json", data / "guides_pt-BR.json")

    md = _map(game, cats.get("pt-BR") or next(iter(cats.values())), log)
    log("copiando o mapa…")
    shutil.copytree(md, out / "map", ignore=lambda d, names: [n for n in names if n in SKIP_MAP])
    meta = json.loads((out / "map" / "map.json").read_text("utf-8"))
    meta.pop("fogFrame", None)
    (out / "map" / "map.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")

    _images(game, next(iter(cats.values())), log)
    from .data.items import WEB_ICONS
    for name in WEB_ICONS.values():  # pictures that only the website has: carried over from the live one
        f = app_dir() / "cache" / "itemicons" / f"{name}.webp"
        if not f.is_file():
            import urllib.request
            f.write_bytes(urllib.request.urlopen(f"{SITE_URL}itemicons/{name}.webp", timeout=30).read())
    for pre, src in (("itemicons", "itemicons"), ("images", "images512")):
        ic = app_dir() / "cache" / src
        if ic.is_dir():
            log(f"copiando {pre}…")
            shutil.copytree(ic, out / pre, ignore=shutil.ignore_patterns(".*", "*.tmp"))

    art = _art(out, log)
    log("copiando o app…")
    shutil.copytree(WEB, out, dirs_exist_ok=True, ignore=lambda d, names: [n for n in names if n in ("index.html", "icon.ico")])
    (out / "index.html").write_text(_index(build_id, locales, art), "utf-8")
    shutil.copyfile(WEB / "icon.ico", out / "favicon.ico")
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
        "description": DESCRIPTION,
        "start_url": "./#/overview", "scope": "./", "display": "standalone",
        "background_color": "#121212", "theme_color": "#121212",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }, ensure_ascii=False), "utf-8")
    (out / ".nojekyll").write_text("")
    note = ROOT / "docs" / "notice.json"  # the greeting on screen, in the app too: gone when the file is
    if note.is_file():
        shutil.copyfile(note, out / "notice.json")
    shutil.copytree(ROOT / "docs" / "community", out / "community", ignore=shutil.ignore_patterns(".*"))  # the app reads it from here
    # search engines: where the site is and that it may be indexed
    shot = ROOT / "docs" / "screenshots" / "map.png"
    if shot.is_file():
        shutil.copyfile(shot, out / "og.png")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", "utf-8")
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url><loc>{SITE_URL}</loc><lastmod>{time.strftime("%Y-%m-%d")}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>\n'
        '</urlset>\n', "utf-8")
    if google_verify and google_verify != GOOGLE_VERIFY:
        (out / "index.html").write_text((out / "index.html").read_text("utf-8").replace(
            "</head>", f'<meta name="google-site-verification" content="{google_verify}">\n</head>'), "utf-8")
    log(f"site pronto em {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--game", type=Path)
    ap.add_argument("--locales", help="lista separada por vírgulas (padrão: todos)")
    ap.add_argument("--google-verify", help="código de verificação do Google Search Console")
    a = ap.parse_args()
    build(a.out, a.game, a.locales.split(",") if a.locales else None, google_verify=a.google_verify)


if __name__ == "__main__":
    main()
