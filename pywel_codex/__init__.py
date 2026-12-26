"""Pywel Codex: a 100% companion for Crimson Desert."""

__version__ = "3.0.10"
APP_NAME = "Pywel Codex"

import os as _os

# numpy's matrix library sets aside ~32 MB per core in every process that loads it, for work this app never does
_os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
