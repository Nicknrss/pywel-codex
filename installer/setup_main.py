"""Pywel Codex installer (built into PywelCodex-Setup.exe by build.ps1).

    setup.exe                         graphical install
    setup.exe /S                      silent install to the default folder
    setup.exe /update /wait=<pid> /dir=<folder>
                                      used by the in-app updater: waits for the app to close,
                                      installs silently and starts the new version

Per-user install: %LOCALAPPDATA%\\Programs\\PywelCodex, no administrator rights.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

from pywel_codex import APP_NAME, __version__
from pywel_codex.settings import Settings, system_locale
from pywel_codex.setup_texts import LANGS, text
from pywel_codex.winsetup import EXE, default_dir, desktop_dir, installed_dir, make_shortcut, own_folder, register, start_menu_dir

BG, PANEL, FIELD, LINE = "#161614", "#232321", "#3a3935", "#4a4843"
TEXT, MUTED, GOLD, ACCENT, INK, BAD = "#f1ebdd", "#bdb5a5", "#edbd70", "#c9823f", "#17120b", "#ef9484"


def resource(name: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def wait_pid(pid: int, timeout: float = 60) -> None:
    SYNCHRONIZE = 0x00100000
    h = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if h:
        ctypes.windll.kernel32.WaitForSingleObject(h, int(timeout * 1000))
        ctypes.windll.kernel32.CloseHandle(h)


def exe_busy(target: Path) -> bool:
    for exe in (target / EXE, target / "ps5" / "PywelPS5.exe"):  # the PS5 helper ends a few seconds after the app
        try:
            with open(exe, "r+b"):
                pass
        except PermissionError:
            return True
        except OSError:
            pass
    return False


def install(target: Path, desktop: bool, progress=lambda f: None) -> None:
    payload = resource("payload.zip")
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(payload) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        # replace the old program files; nothing else lives here (settings and cache are in %LOCALAPPDATA%\PywelCodex)
        internal = target / "_internal"
        if internal.is_dir() and (target / EXE).is_file():
            shutil.rmtree(internal, ignore_errors=True)
        size = 0
        for i, n in enumerate(names):
            rel = Path(n)
            if rel.is_absolute() or ".." in rel.parts:
                continue
            out = target / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            size += z.getinfo(n).file_size
            if i % 25 == 0:
                progress((i + 1) / len(names) * 0.9)
    exe = target / EXE
    make_shortcut(start_menu_dir() / f"{APP_NAME}.lnk", exe)
    if desktop:
        make_shortcut(desktop_dir() / f"{APP_NAME}.lnk", exe)
    register(target, size // 1024)
    progress(1.0)


def launch(target: Path) -> None:
    subprocess.Popen([str(target / EXE)], cwd=str(target), close_fds=True, creationflags=0x00000008)


def silent(args: list[str]) -> int:
    for a in args:
        if a.lower().startswith("/wait="):
            try:
                wait_pid(int(a.split("=", 1)[1]))
            except ValueError:
                pass
    # the copy that asked for the update is the one to replace, wherever it was installed
    asked = next((a.split("=", 1)[1].strip('"') for a in args if a.lower().startswith("/dir=")), "")
    target = Path(asked) if asked and (Path(asked) / EXE).is_file() else installed_dir() or default_dir()
    for _ in range(20):  # the old app may take a moment to release its files
        if not exe_busy(target):
            break
        time.sleep(0.5)
    desktop = (desktop_dir() / f"{APP_NAME}.lnk").exists() or "/update" not in [a.lower() for a in args]
    install(target, desktop)
    if "/update" in [a.lower() for a in args]:
        launch(target)
    return 0


def gui(scale: float | None = None, ready=None) -> int:
    """The install window. `scale` and `ready` are for the tests: a display scaling to imitate, and what to do once it is drawn."""
    import tkinter as tk
    from tkinter import filedialog, ttk

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    root.withdraw()
    root.configure(bg=BG)
    root.resizable(False, False)
    try:
        root.iconbitmap(default=str(resource("icon.ico")))
    except Exception:
        pass
    scale = scale or root.winfo_fpixels("1i") / 96  # 1.0 at 100%, 1.5 at 150%…
    try:
        settings = Settings()
        locale = settings.get("locale")  # the one already chosen in the app, or the language of Windows
    except Exception:
        settings, locale = None, system_locale()

    lang = tk.StringVar(value=locale)
    path = tk.StringVar(value=str(installed_dir() or default_dir()))
    desk, run = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
    st = ttk.Style(root)
    st.theme_use("clam")

    def draw(s: float):
        """Builds the whole window in the chosen language, with every size (letters too) in pixels times s."""
        for w in root.winfo_children():
            w.destroy()
        t = lambda k, **kw: text(lang.get(), k, **kw)
        line_dir = lambda x: f"\u202b{x}\u202c" if lang.get() == "ar" else x  # one-line texts that mix Arabic and names
        px = lambda n: max(1, round(n * s))
        font = lambda n, *more: ("Segoe UI", -px(n), *more)
        rtl = lang.get() == "ar"
        start, end, side, other = ("e", "w", "right", "left") if rtl else ("w", "e", "left", "right")
        just = "right" if rtl else "left"
        root.title(t("title"))
        st.configure("G.Horizontal.TProgressbar", troughcolor=BG, background=GOLD, bordercolor=BG, lightcolor=GOLD, darkcolor=GOLD)
        st.configure("L.TCombobox", fieldbackground=BG, background=FIELD, foreground=TEXT, arrowcolor=TEXT, bordercolor=BG,
                     lightcolor=BG, darkcolor=BG, arrowsize=px(15), padding=px(6))
        st.map("L.TCombobox", fieldbackground=[("readonly", BG)], foreground=[("readonly", TEXT)], background=[("active", LINE)],
               selectbackground=[("readonly", BG)], selectforeground=[("readonly", TEXT)])
        for k, v in (("background", BG), ("foreground", TEXT), ("selectBackground", ACCENT), ("selectForeground", INK), ("font", font(14))):
            root.option_add(f"*TCombobox*Listbox.{k}", v)

        # the buttons take their place first: whatever happens to the rest, they stay in sight
        foot = tk.Frame(root, bg=BG)
        foot.pack(side="bottom", fill="x", padx=px(28), pady=(px(4), px(22)))
        head = tk.Frame(root, bg=BG)
        head.pack(side="top", fill="x", padx=px(28), pady=(px(24), px(8)))
        try:
            logo = tk.PhotoImage(file=str(resource("icon.png")))
            logo = logo.subsample(max(1, round(logo.width() / px(60))))
            tk.Label(head, image=logo, bg=BG).pack(side=side)
            head.logo = logo
        except Exception:
            pass
        tt = tk.Frame(head, bg=BG)
        tt.pack(side=side, padx=px(14))
        tk.Label(tt, text=APP_NAME, fg=TEXT, bg=BG, font=("Georgia", -px(27), "bold")).pack(anchor=start)
        tk.Label(tt, text=line_dir(t("sub")), fg=GOLD, bg=BG, font=font(14)).pack(anchor=start)

        body = tk.Frame(root, bg=PANEL)
        body.pack(side="top", fill="both", expand=True, padx=px(28), pady=px(10))
        inner = px(564 - 36)

        lrow = tk.Frame(body, bg=PANEL)
        lrow.pack(fill="x", padx=px(18), pady=(px(16), px(10)))
        tk.Label(lrow, text=line_dir(t("lang") + ("" if lang.get() == "en" else "  ·  Language")), fg=TEXT, bg=PANEL, font=font(14, "bold")).pack(side=side)
        pick = ttk.Combobox(lrow, values=list(LANGS.values()), state="readonly", style="L.TCombobox", font=font(14), width=22)
        pick.set(LANGS[lang.get()])
        pick.pack(side=other)

        def chosen(_e=None):
            new = list(LANGS)[pick.current()]
            if new != lang.get():
                lang.set(new)
                show()
        pick.bind("<<ComboboxSelected>>", chosen)

        tk.Label(body, text=t("about"), fg=MUTED, bg=PANEL, justify=just, wraplength=inner, font=font(13)).pack(anchor=start, padx=px(18), pady=(0, px(12)))
        tk.Label(body, text=t("folder"), fg=TEXT, bg=PANEL, font=font(14, "bold")).pack(anchor=start, padx=px(18))
        row = tk.Frame(body, bg=PANEL)
        row.pack(fill="x", padx=px(18), pady=(px(4), px(10)))

        def browse():
            d = filedialog.askdirectory(initialdir=path.get(), parent=root)
            if d:
                p = Path(d)
                path.set(str(p if p.name.lower() == "pywelcodex" else p / "PywelCodex"))
        tk.Button(row, text=line_dir(t("browse")), command=browse, bg=FIELD, fg=TEXT, activebackground=LINE, activeforeground=TEXT,
                  relief="flat", bd=0, padx=px(12), pady=px(6), font=font(13)).pack(side=other, padx=(0, px(8)) if rtl else (px(8), 0))
        tk.Entry(row, textvariable=path, bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat", bd=px(4),
                 font=font(14)).pack(side=side, fill="both", expand=True)

        for var, key in ((desk, "desktop"), (run, "open")):  # drawn here: the system's own box does not grow with the scaling
            line = tk.Frame(body, bg=PANEL, cursor="hand2")
            line.pack(anchor=start, padx=px(18), pady=px(2))
            mark = tk.Label(line, bg=PANEL, fg=GOLD, font=font(17), takefocus=1)
            mark.pack(side=side)
            words = tk.Label(line, text=line_dir(t(key)), bg=PANEL, fg=TEXT, font=font(14))
            words.pack(side=side, padx=px(4))

            def paint(mark=mark, var=var):
                mark.config(text="\u2611" if var.get() else "\u2610")

            def flip(_e=None, var=var, paint=paint):
                if str(btn["state"]) == "normal":
                    var.set(not var.get())
                    paint()
            for w in (line, mark, words):
                w.bind("<Button-1>", flip)
            mark.bind("<space>", flip)
            paint()

        status = tk.Label(body, text=" ", fg=MUTED, bg=PANEL, justify=just, wraplength=inner, font=font(13))
        status.pack(anchor=start, padx=px(18), pady=(px(8), px(2)))
        bar = ttk.Progressbar(body, style="G.Horizontal.TProgressbar", maximum=1.0, length=inner)
        bar.pack(padx=px(18), pady=(0, px(16)), fill="x")

        btn = tk.Button(foot, text=t("install"), bg=ACCENT, fg=INK, activebackground=GOLD, activeforeground=INK, disabledforeground=INK,
                        relief="flat", bd=0, padx=px(28), pady=px(9), font=font(15, "bold"))
        btn.pack(side=other)
        cancel = tk.Button(foot, text=t("cancel"), command=root.destroy, bg=BG, fg=MUTED, activebackground=PANEL,
                           activeforeground=TEXT, relief="flat", bd=0, padx=px(16), pady=px(9), font=font(14))
        cancel.pack(side=other, padx=px(8))

        def done(ok: bool, err: str = ""):
            if not ok:
                status.config(text=err, fg=BAD)
                btn.config(state="normal", text=t("retry"))
                cancel.config(state="normal")
                pick.config(state="readonly")
                fit()  # a long message may need another line
                return
            status.config(text=t("ok"), fg=GOLD)
            bar["value"] = 1.0
            if run.get():
                launch(Path(path.get()))
                root.after(600, root.destroy)
            else:
                btn.config(state="normal", text=t("finish"), command=root.destroy)

        def work(target: Path, desktop: bool):
            try:
                install(target, desktop, lambda f: root.after(0, lambda: bar.configure(value=f)))
                if settings:
                    settings.set("locale", lang.get())  # the app opens in the language picked here
                root.after(0, done, True)
            except Exception as e:
                root.after(0, done, False, t("fail", e=e))

        def go():
            target = own_folder(Path(path.get().strip().strip('"') or default_dir()))
            path.set(str(target))
            if exe_busy(target):
                status.config(text=t("close_app"), fg=BAD)
                return
            for w in (btn, cancel, pick):
                w.config(state="disabled")
            status.config(text=t("installing"), fg=MUTED)
            threading.Thread(target=work, args=(target, desk.get()), daemon=True).start()
        btn.config(command=go)
        root.bind("<Return>", lambda e: str(btn["state"]) == "normal" and btn.invoke())
        root.controls = (btn, cancel, pick)

    def fit():
        """The window takes the size its contents ask for, in the middle of the screen."""
        root.update_idletasks()
        w, h = root.winfo_reqwidth(), root.winfo_reqheight()
        root.geometry(f"{w}x{h}+{max(0, (root.winfo_screenwidth() - w) // 2)}+{max(0, (root.winfo_screenheight() - h) // 3)}")
        return w, h

    def show():
        s = scale
        for _ in range(4):  # a small screen with a big scaling: a little smaller, never cut
            draw(s)
            w, h = fit()
            k = min(1, (root.winfo_screenheight() - 90) / h, (root.winfo_screenwidth() - 20) / w)
            if k == 1:
                break
            s *= k * 0.99

    show()
    root.deiconify()
    try:  # dark title bar (Windows 10 20H1+ / 11)
        root.update()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass
    if ready:
        ready(root, lang, show)
    root.mainloop()
    return 0


def main() -> int:
    args = sys.argv[1:]
    low = [a.lower() for a in args]
    if "/update" in low or "/s" in low:
        try:
            return silent(args)
        except Exception as e:
            ctypes.windll.user32.MessageBoxW(None, text(system_locale(), "fail", e=e), APP_NAME, 0x10)
            return 1
    return gui()


if __name__ == "__main__":
    raise SystemExit(main())
