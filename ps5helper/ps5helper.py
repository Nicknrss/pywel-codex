"""PS5 Data Transfer helper: a separate command-line program that Pywel Codex starts.

Copyright (C) 2026 Nicknrss. Licensed under the GNU General Public License v3 (see LICENSE in this folder),
like the GarlicTransfer and Save Garage modules in ``poc`` that it runs. It receives saves from a PS5; it
never sends any.

    ps5helper discover [ip]     prints {"consoles": [...]}
    ps5helper pair              JSON options on standard input, JSON events on standard output
    ps5helper download          the same; then {"entryIds": [...]} and {"action": "finish"} lines
"""

import ipaddress
import json
import os
import queue
import socket
import sys
import threading
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import psutil  # noqa: E402

from poc import dt_backend, dt_discovery, dt_pair  # noqa: E402

dt_pair.HOST_NAME = b"Pywel Codex"  # the name the PS5 lists


def routes():
    """Ask on every network this computer is in: with virtual adapters the general broadcast leaves by the wrong one."""
    out = [("", "255.255.255.255")]
    for rows in psutil.net_if_addrs().values():
        for a in rows:
            if a.family != socket.AF_INET or not a.netmask:
                continue
            ip = ipaddress.ip_address(a.address)
            if ip.is_loopback or ip.is_link_local:
                continue
            net = ipaddress.ip_network(f"{a.address}/{a.netmask}", strict=False)
            out.append((a.address, str(net.broadcast_address)))
    return out


class Orders:
    """Standard input for the modules. When the app closes, the PS5 is let go and this program ends."""

    def __init__(self, stream):
        self.q = queue.Queue()
        threading.Thread(target=self._read, args=(stream,), daemon=True).start()

    def _read(self, stream):
        for line in stream:
            self.q.put(line)
        self.q.put('{"action": "finish"}\n')
        self.q.put("")
        timer = threading.Timer(5, os._exit, (1,))
        timer.daemon = True
        timer.start()

    def readline(self):
        return self.q.get()

    def __iter__(self):
        return iter(self.readline, "")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # a console can be named in any language
    verb = sys.argv[1] if len(sys.argv) > 1 else ""
    if verb == "discover":
        where = [("", h) for h in sys.argv[2:]] or routes()
        print(json.dumps({"consoles": dt_discovery.discover_routes(where, 3.0)}), flush=True)
        return
    if verb not in ("pair", "download"):
        raise SystemExit(__doc__)
    sys.stdin = Orders(sys.stdin)
    if verb == "pair":
        sys.argv = [sys.argv[0], "-"]
        dt_pair.main()
    else:
        sys.argv = [sys.argv[0], "download", "-"]
        dt_backend.main()


if __name__ == "__main__":
    main()
