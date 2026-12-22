"""Pywel Codex installer (built into PywelCodex-Setup-<versão>.exe by build.ps1).

    setup.exe                         graphical install
    setup.exe /S                      silent install to the default folder
    setup.exe /update /wait=<pid>     used by the in-app updater: waits for the app to close,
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
from pywel_codex.winsetup import EXE, default_dir, desktop_dir, installed_dir, make_shortcut, register, start_menu_dir

BG, PANEL, LINE, TEXT, MUTED, GOLD, RED = "#0f0c0a", "#1a1512", "#3a2d22", "#efe6d6", "#a8998a", "#d4a64a", "#c8402f"


def resource(name: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def wait_pid(pid: int, timeout: float = 60) -> None:
    SYNCHRONIZE = 0x00100000
    h = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if h:
        ctypes.windll.kernel32.WaitForSingleObject(h, int(timeout * 1000))
        ctypes.windll.kernel32.CloseHandle(h)


def exe_busy(target: Path) -> bool:
    exe = target / EXE
    if not exe.exists():
        return False
    try:
        with open(exe, "r+b"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def install(target: Path, desktop: bool, progress=lambda f: None) -> None:
    payload = resource("payload.zip")
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(payload) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        # replace the old program files; nothing else lives here (settings and cache are in %LOCALAPPDATA%\PywelCodex)
        internal = target / "_internal"
        if internal.is_dir():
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
    target = installed_dir() or default_dir()
    for _ in range(20):  # the old app may take a moment to release its files
        if not exe_busy(target):
            break
        time.sleep(0.5)
    desktop = (desktop_dir() / f"{APP_NAME}.lnk").exists() or "/update" not in [a.lower() for a in args]
    install(target, desktop)
    if "/update" in [a.lower() for a in args]:
        launch(target)
    return 0


def gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, ttk

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    root.title(f"Instalar {APP_NAME}")
    root.configure(bg=BG)
    root.resizable(False, False)
    try:
        root.iconbitmap(default=str(resource("icon.ico")))
    except Exception:
        pass
    try:  # dark title bar (Windows 10 20H1+ / 11)
        root.update()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass
    W, H = 620, 430
    root.geometry(f"{W}x{H}+{(root.winfo_screenwidth() - W) // 2}+{(root.winfo_screenheight() - H) // 3}")

    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure("G.Horizontal.TProgressbar", troughcolor=PANEL, background=GOLD, bordercolor=LINE, lightcolor=GOLD, darkcolor=GOLD)

    head = tk.Frame(root, bg=BG)
    head.pack(fill="x", padx=28, pady=(26, 8))
    try:
        logo = tk.PhotoImage(file=str(resource("icon.png"))).subsample(4)
        tk.Label(head, image=logo, bg=BG).pack(side="left")
        head.logo = logo
    except Exception:
        pass
    tt = tk.Frame(head, bg=BG)
    tt.pack(side="left", padx=14)
    tk.Label(tt, text=APP_NAME.upper(), fg=TEXT, bg=BG, font=("Georgia", 20, "bold")).pack(anchor="w")
    tk.Label(tt, text=f"Guia 100% de Crimson Desert · versão {__version__} · made by NickNrss", fg=GOLD, bg=BG, font=("Segoe UI", 10)).pack(anchor="w")

    body = tk.Frame(root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
    body.pack(fill="both", expand=True, padx=28, pady=10)
    tk.Label(body, text="Mapa ao vivo, missões passo a passo, conquistas e o que falta para os 100%,\n"
                        "tudo lido do seu save. O jogo e os saves nunca são alterados.",
             fg=MUTED, bg=PANEL, justify="left", font=("Segoe UI", 10)).pack(anchor="w", padx=18, pady=(16, 12))

    tk.Label(body, text="Pasta de instalação", fg=TEXT, bg=PANEL, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18)
    row = tk.Frame(body, bg=PANEL)
    row.pack(fill="x", padx=18, pady=(4, 10))
    path = tk.StringVar(value=str(installed_dir() or default_dir()))
    ent = tk.Entry(row, textvariable=path, bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat",
                   highlightbackground=LINE, highlightthickness=1, font=("Segoe UI", 10))
    ent.pack(side="left", fill="x", expand=True, ipady=6)

    def browse():
        d = filedialog.askdirectory(initialdir=path.get())
        if d:
            p = Path(d)
            path.set(str(p if p.name.lower() == "pywelcodex" else p / "PywelCodex"))
    tk.Button(row, text="Procurar…", command=browse, bg=BG, fg=TEXT, activebackground=LINE, activeforeground=TEXT,
              relief="flat", padx=12, font=("Segoe UI", 9)).pack(side="left", padx=(8, 0), ipady=3)

    desk = tk.BooleanVar(value=True)
    run = tk.BooleanVar(value=True)
    for var, txt in ((desk, "Criar atalho na área de trabalho"), (run, f"Abrir o {APP_NAME} ao terminar")):
        tk.Checkbutton(body, text=txt, variable=var, bg=PANEL, fg=TEXT, selectcolor=BG, activebackground=PANEL,
                       activeforeground=TEXT, font=("Segoe UI", 10), anchor="w").pack(anchor="w", padx=14)

    status = tk.Label(body, text="", fg=MUTED, bg=PANEL, font=("Segoe UI", 9))
    status.pack(anchor="w", padx=18, pady=(10, 2))
    bar = ttk.Progressbar(body, style="G.Horizontal.TProgressbar", maximum=1.0, length=540)
    bar.pack(padx=18, pady=(0, 14), fill="x")

    foot = tk.Frame(root, bg=BG)
    foot.pack(fill="x", padx=28, pady=(4, 22))
    btn = tk.Button(foot, text="Instalar", bg=RED, fg="white", activebackground="#a83526", activeforeground="white",
                    relief="flat", padx=26, pady=8, font=("Segoe UI", 10, "bold"))
    btn.pack(side="right")
    cancel = tk.Button(foot, text="Cancelar", command=root.destroy, bg=BG, fg=MUTED, activebackground=PANEL,
                       activeforeground=TEXT, relief="flat", padx=16, pady=8, font=("Segoe UI", 10))
    cancel.pack(side="right", padx=8)

    def done(ok: bool, err: str = ""):
        if not ok:
            status.config(text=err, fg="#e07a6a")
            btn.config(state="normal", text="Tentar de novo")
            cancel.config(state="normal")
            return
        status.config(text="Instalado com sucesso.", fg=GOLD)
        bar["value"] = 1.0
        if run.get():
            launch(Path(path.get()))
            root.after(600, root.destroy)
        else:
            btn.config(state="normal", text="Concluir", command=root.destroy)

    def work(target: Path):
        try:
            install(target, desk.get(), lambda f: root.after(0, lambda: bar.configure(value=f)))
            root.after(0, done, True)
        except Exception as e:
            root.after(0, done, False, f"Falha ao instalar: {e}")

    def go():
        target = Path(path.get().strip() or default_dir())
        if exe_busy(target):
            status.config(text=f"Feche o {APP_NAME} antes de instalar.", fg="#e07a6a")
            return
        btn.config(state="disabled")
        cancel.config(state="disabled")
        status.config(text="Instalando…", fg=MUTED)
        threading.Thread(target=work, args=(target,), daemon=True).start()
    btn.config(command=go)
    root.bind("<Return>", lambda e: btn["state"] == "normal" and btn.invoke())
    root.mainloop()
    return 0


def main() -> int:
    args = sys.argv[1:]
    low = [a.lower() for a in args]
    if "/update" in low or "/s" in low:
        try:
            return silent(args)
        except Exception as e:
            ctypes.windll.user32.MessageBoxW(None, f"Falha ao atualizar o {APP_NAME}:\n{e}", APP_NAME, 0x10)
            return 1
    return gui()


if __name__ == "__main__":
    raise SystemExit(main())
