CivilLabPro OS {version} for the desktop: the whole platform on one computer, without a network. The server, the web client and the database (SQLite) run inside the app, and the data stays in your own folder.

What this version does, with its worked examples, screenshots and sample reports: [the README at this release](https://github.com/penpaper0878/offline-toolkit/blob/civillabpro-v{version}/civillabpro/README.md).

## Install

**Windows 10 or 11 (64-bit):** download `CivilLabPro-OS-{version}-win-x64.exe` and run it. Install it for yourself alone (no administrator rights needed) or for everyone on the computer, in the folder you choose; it adds CivilLabPro OS to the Start menu and the desktop. The installer is not code-signed, so Windows SmartScreen warns on the first run: choose **More info**, then **Run anyway**.

**Linux (64-bit, x86_64):** download `CivilLabPro-OS-{version}-linux-x86_64.AppImage`, make it executable and run it:

```bash
chmod +x CivilLabPro-OS-{version}-linux-x86_64.AppImage
./CivilLabPro-OS-{version}-linux-x86_64.AppImage
```

An AppImage needs FUSE 2: on Ubuntu, `sudo apt install libfuse2` (`libfuse2t64` on 24.04), or run it with `--appimage-extract-and-run`. On Ubuntu 24.04 and later, if the window does not open, add `--no-sandbox`: the system's AppArmor rules keep an AppImage from starting Chromium's sandbox.

`SHA256SUMS.txt` lists each file's checksum: `sha256sum -c SHA256SUMS.txt --ignore-missing` on Linux, or `Get-FileHash <file>` in PowerShell.

## First start

1. Create your organisation and your own account, as on the web. You are its owner.
2. Make a project, then design in it from **Structural design** or **Water engineering**, and estimate from **Quantity estimation**. Every new design opens on its worked example, to change to your own figures.
3. Approving a design needs a second person (the four-eyes rule): add a reviewer under **Users and roles**.
4. Back up with **File, Back up data**: one `.db` file that holds your projects, designs and files. Restore it with **File, Restore from backup**.

The data folder is `%APPDATA%\CivilLabPro OS` on Windows and `~/.config/CivilLabPro OS` on Linux.

## Upgrading

Install the new version over the old one. The data folder is kept, and its database is brought to the new version when the app starts. Back up first.

## Limits

* No automatic updates: each version is downloaded from this page.
* No macOS build yet.
* One computer, one database: no sync with a server.
* The engines are design aids, each checked by an independent hand calculation. The code register lists the values not compared with a printed, fully amended copy of the code. Results must be reviewed by a qualified engineer before they are built from.
