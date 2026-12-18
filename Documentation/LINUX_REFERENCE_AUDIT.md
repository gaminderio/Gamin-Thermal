# Linux Golden Reference — private development snapshot

This preserves the 12 GUI files and 23 backend/service files received from the working Lenovo installation on 2026-12-17. Original file bytes and SHA-256 digests are recorded in linux-reference-manifest.json. It is a source snapshot, not an installer; do not copy its privileged helpers into a running system.

## Verified
- All 35 original file lengths and hashes matched their source manifests.
- All 24 Python sources parsed successfully; 7 systemd service definitions and 4 drop-ins inventoried, not started.
- 18 backend logic tests and 15 GUI/logic checks passed in an isolated Linux environment. External GUI subprocesses were blocked. No hardware settings were written, no power action was triggered, and no physical fan or GPU was tested. GTK tray runtime was unavailable (missing gi).

## Distribution blockers
- The AMD controller, adaptive engine and CPU guard use k10temp; the RyzenAdj binary at /usr/local/bin/ryzenadj and its version/source provenance are not included. The captured source currently contains LIMIT = 82. It is a snapshot, not a universal recommended default.
- Fan Lab explicitly restricts writes to Lenovo product 82JY / BIOS GKCN44WW, and requires a trusted kernel-matched legion-laptop.ko at /usr/local/lib/gamin-thermal/. Neither module nor its source/license/build instructions were supplied. The source checks competing fan controllers, readback and recovery. The reported Fan Lab service failure remains undiagnosed. Do not weaken the hardware gate.
- GPU emergency and guard expect one NVIDIA device, and the emergency path needs supported power limit writes. No multi-GPU support is established.
- The GUI uses a pkexec pipe session for privileged operations; Power Timer invokes pkexec separately. Desktop entry, any local authorization rules, and dependency package metadata are not captured. No credentials or machine-specific state files should be shipped.
- BYPASS fails closed on missing/corrupt persistent state. The fresh-install baseline and activation/rollback lifecycle must be tested before a distributable installer is made. Hardware protections provided by firmware must remain in place.
- The repository is intended for Windows, Linux and macOS. This snapshot establishes Linux only; do not claim support for other devices or platforms based on these tests.
- Review third-party licenses, source provenance and privileged code security before public release. No new license is assigned here. This is not a full security audit.

## Reproduce the logic checks
From repository root, with Python 3 and tkinter installed:
```
PYTHONDONTWRITEBYTECODE=1 python3 Tests/test_linux_backends_reference.py
H=$(mktemp -d)
HOME="$H" XDG_RUNTIME_DIR="$H" PYTHONDONTWRITEBYTECODE=1 xvfb-run -a python3 Tests/test_linux_gui_reference.py
```
