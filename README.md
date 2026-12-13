# venbes-carplay

[Español](README.es.md)

Tools and patches that fix and redesign the firmware of a cheap 7" wireless CarPlay head unit sold under the VENBES brand (Allwinner F133, Melis RTOS, LVGL 8.3 interface). Nothing here contains the manufacturer's firmware: every script works on a dump you take from your own unit, and refuses to patch bytes it does not recognise.

> **Warning.** This is a personal reverse-engineering project, tested on one unit with one firmware version. Flashing can leave your screen unbootable. Only go ahead if you have a verified full dump of your own flash and the FEL recovery path working. Not affiliated with Apple, Google, Allwinner or the manufacturer.

## The unit

| Item | Value |
| --- | --- |
| Product | 7" touch screen, wireless CarPlay and Android Auto, Bluetooth, FM transmitter, AUX/USB/microSD |
| SoC | Allwinner F133 (RISC-V T-Head C906, 64 MB DDR2 in package) |
| Flash | 16 MiB SPI NOR, JEDEC ID `0x204018` (not in upstream `xfel`) |
| Display | 800×480, capacitive touch |
| Operating system | Melis RTOS, modules are RV64 code in ELF32 containers |
| Interface | LVGL 8.3, 32-bit colour, screens described by JSON layouts and PNG images |
| Bluetooth and audio | Separate microcontroller (MCU firmware `V088.157.83`), not modified here |
| Firmware this targets | `F133_PND_V002.03.13.003.03.001` (shown in Settings > Information) |

Flash layout: boot0, GPT, bootA (kernel), ROOTFS at `0x284000`–`0xF64000` (apps, modules, interface), UDISK at `0xF70000` (settings and paired-phone data). Only ROOTFS is ever written.

## What the modified firmware does

Fixes

- **No more silent CarPlay.** When the audio source switched while another switch was running, the amplifier stayed muted: Bluetooth looked connected but nothing played. The source switch in `desktop.mod` now always restores sound when nothing else blocks it.
- **Settings are saved.** The settings file checksum covered its own field, so it never matched and every boot reset everything to factory values. The range is corrected in `desktop.mod`.
- **Display settings apply at boot.** Brightness, contrast, saturation and backlight were stored but only applied after touching a control. A small hook added to `applets.axf` re-applies them a few seconds after boot.
- **Microphone gains can be saved.** In Setting factory > Microphone setting the Save button sat outside the 800×480 page; the layout now fits.

Redesign

- A dark, glass-style interface with one blue accent, redrawn for 800×480: home with a large CarPlay tile, a dock (brightness, volume, link, settings), pull-down panel, settings, Bluetooth phone and music, audio output, equalizer, phone-link page, dialogs and the overlay shown over CarPlay.
- Line icons drawn from one SVG set, opaque controls where they float over the CarPlay video.
- Boot animation and connecting screen with your own logo (a PNG you supply, never committed).
- About 300 English and Spanish texts rewritten; the stock Spanish was machine translated.
- Back and Home sit at the top right, away from the CarPlay sidebar.
- The clock is hidden (the unit has no RTC battery, so it was always wrong) and the hue control is removed (the display driver ignores it).

Prepared but not installed: `scripts/patch_carplay.py` lengthens the CarPlay connection timeouts and retries. The sound fix was enough on the test unit, so it was never flashed.

Measured, not changed: the interface already targets 50 fps; the blur when swiping comes from the slow LCD panel, and the stock firmware behaves the same.

## Requirements

- Windows with PowerShell. Python 3 with Pillow. LLVM (clang, ld.lld, llvm-objcopy) in `C:\Program Files\LLVM\bin`. The interface build uses the Microsoft YaHei font that ships with Windows.
- [d1s-melis-tools](https://github.com/Gamadril/d1s-melis-tools) v0.7.0 for Windows (`dump_tool`, `sd_fel_switcher.bin`).
- [xfel](https://github.com/xboot/xfel) 1.4.0 source and [libusb](https://libusb.info) 1.0.30, built with the patch in `patches/` so `xfel` knows this flash chip.
- [Zadig](https://zadig.akeo.ie) to bind the WinUSB driver to the device in FEL mode (`1F3A:EFE8`).
- A microSD card and a USB-C to USB-A data cable.

Third-party code goes in `repos/` and every output in `work/` and `dumps/`; all three folders are ignored by git.

## Steps

1. **FEL mode.** Write `sd_fel_switcher.bin` to the microSD at offset 8 KiB (raw write, not to a partition), insert it and connect the screen's USB-A port to the PC. Bind WinUSB with Zadig the first time.
2. **Build xfel.** Apply `patches/xfel-1.4.0-add-jedec-204018.patch` to the xfel source in `repos/xfel-src`, then run `tools\build-xfel.ps1`. Check with `work\xfel-build\xfel.exe version`.
3. **Dump the flash, twice.** `xfel.exe spinor read 0 16777216 dumps\nor_a.bin` and again to `nor_b.bin`. The FEL link is flaky: the two SHA-256 hashes must match. Keep this dump in two places; it is your only way back.
4. **Extract.** `dump_tool extract dumps\nor_a.bin work\pack\g_tree`
5. **Apply the binary patches** to the extracted ROOTFS (`work\pack\g_tree\gpt.bin.out\2_ROOTFS.bin.out`):
   - `python -I scripts\patch_desktop.py <rootfs>\apps\desktop.mod <rootfs>\apps\desktop.mod`
   - `python -I scripts\patch_ui_mic.py <rootfs>`

   Both stop without writing if the original bytes differ from the firmware above.
6. **Build the interface.** Put your logo at `work\ui\logo.png` (or set `UI_LOGO`), then `python -B -I scripts\ui\build_ui.py`. It copies `g_tree` to `work\pack\ui_tree`, draws every image, edits the layouts and texts, and adds the settings hook to `applets.axf`.
7. **Pack.** `dump_tool pack work\pack\ui_tree work\pack\ui_repack.bin`
8. **Flash ROOTFS.** `tools\flash-rootfs.ps1 -Image work\pack\ui_repack.bin -Baseline dumps\nor_a.bin`. It writes only the 64 KiB chunks that differ and accepts each one after two matching reads.
9. Remove the microSD and power-cycle the unit.

**Restore the original:** `tools\flash-rootfs.ps1 -Image dumps\nor_a.bin -Baseline work\pack\ui_repack.bin` with the screen in FEL mode.

Preview a screen on the PC without flashing: `python -B -I scripts\ui\preview.py <appres> out.png headbar/headbar.json,desktop/desktop.json --lang Spanish`.

## Repository layout

- `scripts/patch_desktop.py`, `patch_ui_mic.py`, `patch_carplay.py`: byte patches with original-byte checks.
- `scripts/build_applets_hook.py` and `scripts/hooks/`: the boot-time settings hook (RISC-V assembly).
- `scripts/ui/`: interface build (`build_ui.py`), image drawing (`assets.py`, `skin.py`, `svgicons.py`, `icons.svg`), design tokens (`theme.py`) and the preview tool.
- `scripts/ghidra/`: Ghidra scripts used for the analysis.
- `tools/`: xfel build and flashing scripts for Windows.
- `patches/`: the xfel patch for the `0x204018` flash chip.
- `contexto/`: working notes in Spanish and English (findings, addresses, decisions).

## Credits

- [Gamadril/d1s-melis-tools](https://github.com/Gamadril/d1s-melis-tools) and the [Hackaday project](https://hackaday.io/project/205793-reverse-engineering-f133d1s-device) on reverse engineering F133/D1s units: flash format, MinFS packing, FEL switcher.
- [xboot/xfel](https://github.com/xboot/xfel): the FEL tool this project patches.
- [Ghidra](https://github.com/NationalSecurityAgency/ghidra), [LLVM](https://llvm.org), [libusb](https://libusb.info), [Zadig](https://zadig.akeo.ie) and [Pillow](https://python-pillow.org).

## License

MIT, see [LICENSE](LICENSE). CarPlay is a trademark of Apple Inc. and Android Auto of Google LLC.
