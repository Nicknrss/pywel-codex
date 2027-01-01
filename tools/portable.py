"""Pack the portable edition: a plain zip, no installer (see pywel_codex/portable.py).

    python tools/portable.py     build.ps1 runs it: dist/PywelCodex-Portable.zip, always this name
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pywel_codex import __version__, portable  # noqa: E402

NOTE = f"""Pywel Codex {__version__}, portable edition

ENGLISH
1. Extract the whole folder wherever you like, for example in Documents or on a USB drive. Not inside the game's folder.
2. Open PywelCodex.exe with the game closed. The first time, it reads the game's files and draws the map: a few minutes.
3. Your settings, marks and map stay in the folder "data", next to the program. Move the folder and they go along.
Updates are installed in this same folder (Settings > Updates turns them off).
To remove it, close the app and delete the folder. Keep this file: it is what makes the app portable.

PORTUGUÊS
1. Extraia a pasta inteira onde quiser, por exemplo em Documentos ou num pen drive. Não coloque dentro da pasta do jogo.
2. Abra o PywelCodex.exe com o jogo fechado. Na primeira vez ele lê os arquivos do jogo e desenha o mapa: alguns minutos.
3. Seus ajustes, marcações e o mapa ficam na pasta "data", ao lado do programa. Leve a pasta e eles vão junto.
As atualizações são instaladas nesta mesma pasta (Ajustes > Atualizações desliga).
Para remover, feche o app e apague a pasta. Não apague este arquivo: é ele que torna o app portátil.

https://github.com/Nicknrss/pywel-codex
"""


def main() -> None:
    src, out = ROOT / "dist" / "PywelCodex", ROOT / "dist" / portable.ASSET
    files = {f.relative_to(src).as_posix(): f.read_bytes() for p in portable.PARTS for f in ([src / p] if (src / p).is_file() else sorted((src / p).rglob("*"))) if f.is_file()}
    assert portable.EXE in files and any(n.startswith("ps5/") for n in files), "run build.ps1 first"
    files |= {portable.MARK: NOTE.replace("\n", "\r\n").encode("utf-8-sig"), **{n: (ROOT / n).read_bytes() for n in portable.NOTES[1:]}}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n, raw in files.items():
            z.writestr(f"PywelCodex/{n}", raw)
    print(out, round(out.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
