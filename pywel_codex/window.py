"""Native window (pywebview / WebView2) plus the always-on-top mini overlay."""

from __future__ import annotations

from . import APP_NAME


class Api:
    """Exposed to the page as window.pywebview.api."""

    def __init__(self, url: str, settings):
        self.url = url
        self.settings = settings
        self.overlay = None

    def toggle_overlay(self) -> bool:
        import webview
        if self.overlay is not None:
            try:
                self.overlay.destroy()
            except Exception:
                pass
            self.overlay = None
            return False
        self.overlay = webview.create_window(
            f"{APP_NAME} · Overlay", self.url + "#/overlay", width=380, height=560,
            on_top=bool(self.settings.get("overlayOnTop")), frameless=False, easy_drag=True,
            background_color="#141414", min_size=(300, 320))
        self.overlay.events.closed += lambda: setattr(self, "overlay", None)
        return True

    def open_external(self, url: str) -> None:
        import webbrowser
        if url.startswith(("http://", "https://")):
            webbrowser.open(url)


BG = {"stone": "#141513", "graphite": "#151515", "gold": "#0e0c09", "forest": "#0d1410", "crimson": "#140d0c", "ocean": "#0a1218"}


def run_window(url: str, settings, state) -> None:
    import os
    import webview
    api = Api(url, settings)
    webview.settings["ALLOW_DOWNLOADS"] = True  # saving the progress file asks where to put it
    bg = "#f3f1ec" if settings.get("theme") == "light" else BG.get(settings.get("palette"), "#151515")
    main = webview.create_window(APP_NAME, url, js_api=api, width=1440, height=900, min_size=(980, 640),
                                 background_color=bg)

    def quit_app():
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass
        os._exit(0)

    def show():
        try:
            main.restore()
            main.show()
            main.on_top = True
            main.on_top = False
        except Exception:
            pass

    state.on_quit = quit_app
    state.on_show = show
    state.windowed = True
    main.events.closed += lambda: os._exit(0)
    webview.start(gui="edgechromium" if os.name == "nt" else None, debug=False)
