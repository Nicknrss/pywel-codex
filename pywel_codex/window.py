"""Native window (pywebview / WebView2) plus the always-on-top mini overlay."""

from __future__ import annotations

import threading
import time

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

    def pick_folder(self, start: str = "") -> str | None:
        import os
        import webview
        kind = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        got = webview.windows[0].create_file_dialog(kind, directory=start if start and os.path.isdir(start) else "")
        return str(got[0] if isinstance(got, (list, tuple)) else got) if got else None

    def open_external(self, url: str) -> None:
        import webbrowser
        if url.startswith(("http://", "https://")):
            webbrowser.open(url)


BG = {"stone": "#141513", "graphite": "#151515", "gold": "#0e0c09", "forest": "#0d1410", "crimson": "#140d0c", "ocean": "#0a1218"}


def _watch_start(main, url: str, waits=(12, 15, 20)) -> None:
    """Make sure the page appears: load it again if it did not, and in the browser as a last resort."""
    hooked = False
    for wait in waits:
        end = time.time() + wait
        while time.time() < end:
            time.sleep(1)
            try:
                if not hooked:
                    hooked = _on_crash(main)
                if main.evaluate_js("!!window.PYWEL_BOOTED"):
                    return
            except Exception:  # not loaded yet, or the engine did not start
                continue
        try:
            main.load_url(url)
        except Exception:
            pass
    import webbrowser
    webbrowser.open(url)


def _on_crash(main) -> bool:
    """The engine's page process can die (memory, graphics driver, a heavy game): draw the page again."""
    import os
    if os.name != "nt":
        return True
    view = main.native.browser.webview

    def failed(sender, args):
        kind = str(args.ProcessFailedKind)
        if "RenderProcess" in kind and "Frame" not in kind or "GpuProcess" in kind:
            try:
                sender.Reload()
            except Exception:
                pass

    def hook():
        if view.CoreWebView2 is None:
            return False
        view.CoreWebView2.ProcessFailed += failed
        return True

    from System import Func, Object
    done = []
    main.native.Invoke(Func[Object](lambda: done.append(hook())))
    return bool(done and done[0])


def run_window(url: str, settings, state) -> None:
    import os
    import webview
    api = Api(url, settings)
    webview.settings["ALLOW_DOWNLOADS"] = True  # saving the progress file asks where to put it
    bg = "#f3f1ec" if settings.get("theme") == "light" else BG.get(settings.get("palette"), "#151515")
    if os.name == "nt":  # keep drawing under other windows: some came back black after being covered
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = " ".join(filter(None, (
            os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"),
            "--disable-features=ElasticOverscroll,CalculateNativeWinOcclusion",
            "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding")))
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
    threading.Thread(target=_watch_start, args=(main, url), daemon=True, name="start").start()
    webview.start(gui="edgechromium" if os.name == "nt" else None, debug=False)
