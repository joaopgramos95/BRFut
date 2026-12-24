# BRFut

A football management game with men's and women's careers, club and national teams, live tactics, transfers, scouting and youth development. Play in English, Brazilian Portuguese or Spanish.

## Download BRFut

[![Download Mac for Apple silicon](docs/downloads/mac-arm64-dmg.svg)](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-mac-arm64.dmg)
[![Download Mac for Intel](docs/downloads/mac-x64-dmg.svg)](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-mac-x64.dmg)
[![Download Windows for 64-bit](docs/downloads/win-x64-exe.svg)](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-win-x64.exe)
[![Download Linux for Ubuntu / Debian](docs/downloads/linux-amd64-deb.svg)](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-linux-amd64.deb)
[![Download Linux for AppImage](docs/downloads/linux-x86_64-AppImage.svg)](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-linux-x86_64.AppImage)

[All releases and checksums](https://github.com/joaopgramos95/BRFut/releases/latest) · [Play in a browser](https://brfut-ae9b5ffcb669.maia-elo-analysis.workers.dev/)

![BRFut stadium artwork](game/lescano.png)

## Install the game

Choose your system above to download the installer directly.

| System | Download | Install |
| --- | --- | --- |
| Mac with an M-series chip | [Apple silicon DMG](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-mac-arm64.dmg) | Open the disk image and drag BRFut into Applications. |
| Intel Mac | [Intel DMG](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-mac-x64.dmg) | Open the disk image and drag BRFut into Applications. |
| Windows 10 or 11, 64-bit | [Windows installer](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-win-x64.exe) | Run the EXE. Launch BRFut from the Start menu. |
| Debian or Ubuntu, 64-bit | [Debian package](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-linux-amd64.deb) | Open the DEB in your software installer. |
| Other x64 desktop Linux | [AppImage](https://github.com/joaopgramos95/BRFut/releases/download/v1.0.3/BRFut-1.0.3-linux-x86_64.AppImage) | Enable execution in file properties, then launch. Requires FUSE and support for sandboxed Electron apps. |

On a Mac, **Apple menu → About This Mac** identifies the chip. Keep the earlier Mac app if you have careers there. Choose **Keep Both** if Finder asks, or put the new app in another folder.

These builds have no commercial signing certificates or Apple notarization. macOS or Windows may show an unknown publisher warning or prevent opening the app. Only use packages from this repository. Release checksums are in SHA256SUMS.txt.

## Playing and saving

The game engine, database, images and runtime are bundled. Normal careers work offline. Music opens in the external playlist service. Optional AI narration needs a compatible GPU and an initial model download.

Use **Save game** before quitting. Careers are stored on the current computer in the desktop app's own profile. Browser saves and earlier Python/Mac saves stay separate. Installing the same desktop edition on another computer does not copy a career.

## Build from source

Use Node.js 24 with npm. From a checkout run the following commands.

```sh
npm ci
npm start
```

Run `npm test` to create a temporary Petrópolis career and verify the title screen, manager setup, prompt, save and reload. On a Linux build machine, configure the Electron sandbox and a display first. See the [workflow](.github/workflows/release.yml).

| Directory or file | Purpose |
| --- | --- |
| game/ | Bundled game interface, local database and Pyodide runtime |
| engine/ | Python sources of the bundled game engine and desktop bridge |
| desktop.cjs | Isolated Electron window and local resource protocol |
| electron-builder.yml | Native package formats and filenames |

After editing Python code, run `python3 rebuild.py` to recompile the bundled engine, then rerun the smoke test. The database is distributed as a prepared snapshot. The original research archives, local saves, editor changes and publishing credentials are excluded.

Use **Actions → Desktop installers → Run workflow** to build all platforms or a single artifact. Before a new release update the package version, release tag, Mac filenames and release notes. Review all five installers and checksums before publishing the draft.

Club identities, player photography and third-party assets retain their respective owners' rights. See [flag credits](game/flags/CREDITS.txt) and [WebLLM license](game/web-llm-license.txt).
