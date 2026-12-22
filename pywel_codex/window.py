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


def run_window(url: str, settings, state) -> None:
    import webview
    api = Api(url, settings)
    webview.create_window(APP_NAME, url, js_api=api, width=1360, height=860, min_size=(960, 620),
                          background_color="#141414" if settings.get("theme") != "light" else "#f3f3f3")
    webview.start(gui="edgechromium" if __import__("os").name == "nt" else None, debug=False)
