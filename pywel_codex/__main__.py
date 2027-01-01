"""Entry point: ``python -m pywel_codex`` (``--browser`` opens the default browser)."""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser

from . import APP_NAME, __version__, portable
from .server import start
from .settings import Settings, app_dir


def trust_store() -> None:
    """Off Windows the bundled OpenSSL looks for the system's certificates where the machine that built the app
    keeps them. On a player's Mac there is nothing there, and every secure connection failed as "no internet"."""
    import os
    import ssl
    if os.name == "nt":
        # Windows only fetches a root certificate when one of its own programs asks for it: a site that opens in the
        # browser could fail here (GarlicSaves, #5). The bundled list is added to the system's, never in its place
        import certifi
        system = ssl.create_default_context

        def both(*a, **k):
            ctx = system(*a, **k)
            try:
                ctx.load_verify_locations(certifi.where())
            except OSError:
                pass
            return ctx
        ssl._create_default_https_context = both
        return
    if os.environ.get("SSL_CERT_FILE"):
        return
    p = ssl.get_default_verify_paths()
    try:
        if p.cafile or (p.capath and any(os.scandir(p.capath))):
            return
    except OSError:
        pass
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()  # read by OpenSSL each time a connection is prepared


def _already_running(port) -> bool:
    """A second launch brings the open copy to the front instead of starting another one."""
    if not port:
        return False
    import json
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1.5) as r:
            if "version" not in json.loads(r.read()):
                return False
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/show", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).close()
        return True
    except Exception:
        return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pywel-codex", description=f"{APP_NAME} {__version__}")
    ap.add_argument("--browser", action="store_true", help="abrir no navegador em vez da janela própria")
    ap.add_argument("--server", action="store_true", help="só iniciar o servidor (para outro dispositivo)")
    ap.add_argument("--port", type=int, help="porta do servidor local")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--uninstall", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--quiet", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--swap", help=argparse.SUPPRESS)  # an update of the portable edition
    ap.add_argument("--wait", type=int, default=0, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.swap:
        from pathlib import Path
        from .portable import swap
        return swap(Path(args.swap), args.wait)
    if args.uninstall and sys.platform == "win32":
        from .winsetup import uninstall
        return uninstall(args.quiet)

    trust_store()
    settings = Settings()
    if args.port:
        settings.data["port"] = args.port
    elif not args.server and _already_running(settings.get("port")):
        return 0
    if portable.home():
        portable.tidy(app_dir())
    httpd, state = start(settings)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    state.on_show = lambda: webbrowser.open(url)
    print(f"{APP_NAME} {__version__}: {url}", flush=True)

    if args.server:
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0
    if not args.browser:
        try:
            from .window import run_window
            run_window(url, settings, state)
            return 0
        except Exception as e:  # no WebView2 / pywebview: fall back to the browser
            print(f"Janela própria indisponível ({e}); abrindo no navegador.", file=sys.stderr)
            state.windowed = False
            state.on_show = lambda: webbrowser.open(url)
    webbrowser.open(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
