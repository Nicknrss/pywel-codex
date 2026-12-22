"""Entry point: ``python -m pywel_codex`` (``--browser`` opens the default browser)."""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser

from . import APP_NAME, __version__
from .server import start
from .settings import Settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pywel-codex", description=f"{APP_NAME} {__version__}")
    ap.add_argument("--browser", action="store_true", help="abrir no navegador em vez da janela própria")
    ap.add_argument("--server", action="store_true", help="só iniciar o servidor (para outro dispositivo)")
    ap.add_argument("--port", type=int, help="porta do servidor local")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)

    settings = Settings()
    if args.port:
        settings.data["port"] = args.port
    httpd, state = start(settings)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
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
    webbrowser.open(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
