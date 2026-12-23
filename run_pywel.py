import multiprocessing

from pywel_codex.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()  # the catalog decodes level files in worker processes
    raise SystemExit(main())
