# PS5 helper

A separate program (`PywelPS5.exe`) that receives save files from a PS5 on the local network through the console's own
**Data Transfer** feature. Pywel Codex starts it as its own process and talks to it with lines of JSON.

**Licence: GNU GPL v3** (see [LICENSE](LICENSE)), unlike the rest of Pywel Codex, which is MIT. Source:
https://github.com/Nicknrss/pywel-codex/tree/main/ps5helper

- `poc/`: unmodified modules of [GarlicTransfer](https://github.com/earthonion/GarlicTransfer) 0.4.30 by earthonion, except
  `poc/dt_pair.py`, which is Save Garage's version of that module, also unmodified (commit `d0eb3fda`).
- `ps5helper.py`: the command line around them. When it runs, it changes the name shown on the PS5 to "Pywel Codex".

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

This is not Save Garage and not an official or supported version of it: only the pairing module comes from there. Its
notice and additional terms are in [NOTICE-save-garage.txt](NOTICE-save-garage.txt).

It only downloads: the modules that send saves to a console are not included.
