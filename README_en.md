<!-- markdownlint-disable MD033 MD041 -->
<p align="center">
  <img alt="MaaPTCGP Logo" src="assets/locales/MaaPTCGP-Tiny.png" width="160" height="160" />
</p>

<div align="center">

# MaaPTCGP

Automation helper for PTCG Pocket, based on MaaFramework. Image recognition + simulated controls, so your hands can rest.  
Powered by [MaaFramework](https://github.com/MaaXYZ/MaaFramework)

[简体中文](README.md) | **English**

</div>

> ⚠️ Internal testing stage - features are incomplete and still under active development.

## Main Features

### 🚀 Launch

- 🚀 Launch the game and return to the home screen

### 📆 Daily

- 📬 Claim gift box mail rewards

- 🎴 Open daily packs<br>
  <sub>Supports favorite pack selection and automatic opening of the weekly First Partners special pack</sub>

- 🎟️ Claim the daily free shop ticket

- 🔮 Wonder Picks<br>
  <sub>Search for 2-star card and Want It targets</sub>

- ⚔️ Event, random, and step-up battles<br>
  <sub>Supports rerun PROMO drop events, Random Battle mission rewards and Elite PROMO repeat battles, event battle point recovery, and recommended deck selection</sub>

- 🎁 Share cards<br>
  <sub>Prioritize wanted cards and latest Card Dex completion, with a 4-diamond fallback and an option to keep at least 2 copies</sub>

- 📋 Claim daily mission rewards

### 🛠️ Utility

- ⚔️ Repeat battles<br>
  <sub>Start from the battle preparation screen and repeatedly challenge the current opponent until manually stopped</sub>

- ⏩ Skip pack opening<br>
  <sub>Skip animations and register cards</sub>

- 📌 Auto-claim task rewards<br>
  <sub>In development and may be unstable</sub>

## Requirements

- [MXU](https://github.com/MistEO/MXU) is the recommended graphical client
- Packages use the latest stable MaaFramework and MXU releases available at build time; see `runtime-versions.json` for the actual versions
- Android emulator or Android device connected through MaaFramework ADB controller
- Game display short side configured around 720 px
- Current recognition resources are primarily developed against Chinese game UI

## Language Support

MaaPTCGP's MXU interface supports multiple languages, including Chinese and English, but the automation scripts are currently developed and tested mainly against the Chinese game UI.

If you use English, Japanese, or another in-game language, recognition errors, stuck flows, or task failures may occur. If an error happens, switch the game to Chinese first and try again. If the issue still happens after switching, please report it.

Game updates may change the UI layout and temporarily affect recognition. If a task fails after an update, stop that task and report it with logs and screenshots.

## Quick Start

1. Download the package for your system from GitHub Releases. On macOS, use tar.gz or dmg.
2. Open MaaPTCGP with MXU.
3. Select an available ADB device in connection settings and confirm screenshots work.
4. Use the default resource for normal runs.
5. Select the tasks you need, or run `Basic Daily Tasks`.
6. For first-time use, run a small number of tasks first and confirm emulator resolution, game language, and recognition stability before combining more tasks.

The macOS build is not Apple-notarized yet. Whether you download tar.gz or dmg, macOS may say it cannot check the app for malware on first launch. If you trust the GitHub Release source, go to `System Settings -> Privacy & Security` and choose `Open Anyway` within one hour, or run `xattr -dr com.apple.quarantine <MaaPTCGP directory>` on the extracted directory before opening it again.

## Planned Features And Direction

- Continue adapting to the game UI changes released on October 29, 2026
- Continue improving battle and other automation flows
- Add owned-card count checks for Want It targets to reduce duplicate picks
- Improve daily-task stability and recovery

## Feedback

Please report issues through [GitHub Issues](https://github.com/vki1024gs/MaaPTCGP/issues).

When reporting task failures, include:

- Task name
- Device or emulator
- Game language
- MXU debug logs
- Screenshots when useful

## Development

This project’s `tools/` directory contains scripts for local utilities, MXU management, development checks, and CI packaging. See the [Tools guide](tools/README_en.md) for their purposes and usage.

For more documentation, see the [MaaFramework](https://github.com/MaaXYZ/MaaFramework) repository.

## Acknowledgements

- [MaaFramework](https://github.com/MaaXYZ/MaaFramework)
- [MXU](https://github.com/MistEO/MXU)
- [MPE / MaaPipelineEditor](https://github.com/kqcoxn/MaaPipelineEditor)
