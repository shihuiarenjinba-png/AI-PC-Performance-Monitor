# Third-party components

- psutil 7.2.2 — BSD 3-Clause license, Copyright (c) Giampaolo Rodola and contributors. See https://github.com/giampaolo/psutil/blob/master/LICENSE.
- winotify 1.1.0 — MIT license, Copyright (c) Versa Syahputra and contributors. Used only for optional local Windows notifications.
- Tkinter — standard Python Tcl/Tk GUI wrapper; underlying Python and Tcl/Tk distribution notices apply.
- Optional AI applications (Ollama, LM Studio, llama.cpp) are **not** bundled or required. They are recognized by process name only, never accessed or controlled.
- No LLM, model weights, GPU drivers, system sensor modules, or AI inference engines bundled in this repository.

Before any commercial distribution, audit full transitive licenses and binary redistribution obligations.

Build tooling (not an application runtime dependency): PyInstaller 6.x is GPL-2.0-or-later with its bootloader exception permitting distribution of generated executables; Pillow is MIT-CMU and is used to generate package art.
