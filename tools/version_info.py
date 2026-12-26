"""The name, version and maker Windows shows in a program's properties (PyInstaller --version-file).

    python tools/version_info.py <out.txt> <file name> <description>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pywel_codex import __version__  # noqa: E402

out, name, what = sys.argv[1:4]
nums = tuple(int(x) for x in (__version__.split("-")[0] + ".0.0.0").split(".")[:4])
rows = {"CompanyName": "Nicknrss", "FileDescription": what, "FileVersion": __version__, "InternalName": name, "OriginalFilename": name + ".exe",
        "ProductName": "Pywel Codex", "ProductVersion": __version__, "Comments": "https://github.com/Nicknrss/pywel-codex"}
Path(out).write_text(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [{', '.join(f"StringStruct({k!r}, {v!r})" for k, v in rows.items())}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""", "utf-8")
