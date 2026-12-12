# Arquitectura

## Estructura

```
venbes-carplay/
  AGENTS.md, CLAUDE.md, README.md
  contexto/        notes (versioned)
  repos/           third-party tools (ignored)
  dumps/           original flash dumps (ignored, two copies elsewhere)
  extracted/       output of dump_tool extract (ignored)
  work/            repacked images, SD contents (ignored)
```

## Plataforma

Confirmed: Allwinner F133 (APP string `F133_PND`).

Very likely (same family, other model HZ-B500-MB, unverified here):
- RISC-V T-Head C906, 64 MB DDR2, 16 MB SPI NOR flash without protection.
- Melis RTOS (closed; unrelated to Android or Linux).
- Bluetooth and audio handled by an auxiliary MCU over UART (AB5301B at UART4, 115200 on the other model), a black box with AT-style text messages.
- Wireless CarPlay needs an Apple MFi auth coprocessor (U31 on I2C TWI2 on the other model).
- Firmware looks on inserted cards for `Update\LTTF133.img` (system), `Update\LTTMcu.bin` (MCU), `Update\BtHeadset.bin`, `Update\Config.ini`.
- Factory menu codes on the other model: 112233 (boot logo), 113266 (factory settings, "Export config file"), 112345 (debug), 001106 (extended factory), 230762 (interface selection), 123579 (self-test), 000000 (firmware update). Where to type them on this unit is unknown.

Working hypothesis, unverified: "MCU V088.157.83" is the firmware of that auxiliary MCU. If so, the Bluetooth fault lives there and not in Melis, which is the main reason not to promise a fix.

## Qué se puede modificar (sistema original)

With `dump_tool`, `img_tool`, `compile_fex`, `data_renderer` (Windows x86_64 release exists; Linux is the best tested):
- Extract and repack the flash: boot0, bootA (kernel, `sys_config.fex`), ROOTFS (MinFS: modules, apps), UDISK (FAT16: `Config.ini`, resources).
- Edit `Config.ini` and `sys_config.fex`, boot logo, UI `.data` files, patch modules (documented: Android Auto volume raised from 60 % to 100 %).
- Build an `LTTF133.img` installable from SD (4 KiB padding, which `img_tool` applies).
- `btPairMode` exists in `Config.ini` on the other model.

## Descartado

- Android: 64 MB RAM / 16 MB flash, no F133 RISC-V support.
- Linux replacing Melis: HZ-B500 port boots from SD, but Android Auto only, no CarPlay.
- LIVI OS: native CarPlay needs an MFi coprocessor reachable on the board. Long and doubtful; only revisit if I2C access is confirmed.
- Patching the auxiliary MCU firmware: dumped and decrypted on another model, but modifying its Bluetooth stack is very costly.

## Referencias

- Hackaday: https://hackaday.io/project/205793-reverse-engineering-f133d1s-device
- Tools and docs: https://github.com/Gamadril/d1s-melis-tools (`docs/INFO.md`)
- FCC grantee: https://fccid.io/2A4WQ and https://fccid.io/2A4WQ-7090P
- Linux port: https://github.com/Gamadril/hz-b500-buildroot
- Mods for HZ-B500: https://github.com/Gamadril/hz-b500-mods
- LIVI: https://github.com/f-io/LIVI
- Other F133 screen reversing: skyfortress/ekiy-melis-re

## Decisiones

- 2026-12-12 · Flash dump from the Windows PC with a USB-C to USB-A cable: the server is remote and FEL needs a physical USB link; no USB-A to USB-A cable available. Requires a libusb driver, to justify before installing.
- 2026-12-12 · Repo private, with AGENTS.md and `contexto/` versioned; dumps, extracted firmware and third-party repos always ignored: the firmware is the manufacturer's.
- 2026-12-12 · Phase 2 ends with an explicit go/no-go on whether the fault is touchable (Melis) or not (MCU).
- 2026-12-12 · Factory menu in this unit: Vehicle > Setting factory asks for a code; `888888` works (confirmed). The other-model codes tried there return "invalid", so that code table does not apply here. Interface setting shows every interface enabled.
- 2026-12-12 · Tools: release v0.7.0 of `d1s-melis-tools` for Windows x86_64 (sha256 verified: dbbb718a...922af) unzipped in `repos/release-v0.7.0-win/x/`. It ships `xfel_spi_nor.exe`, `dump_tool.exe`, `img_tool.exe`, `mcu_tool.exe`, `mcu_dump.exe` and a prebuilt `sd_fel_switcher.bin`, so no Rust toolchain is needed. PowerShell scripts exist for dump and recovery. The FEL device `1f3a:efe8` needs a WinUSB/libusb driver on Windows (per `xfel_spinor_dump.ps1`).
- 2026-12-12 · The toolkit also covers the auxiliary MCU: `mcu_tool` decodes `LTTMcu.bin` and `mcu_dump` reads the AB5301B internal flash over UART (needs opening the unit and soldering to UART pins). Revisit the Phase 2 go/no-go with this in mind: the MCU is dumpable, not necessarily patchable.
- 2026-12-12 · FEL microSD prepared: `sd_fel_switcher.bin` (16 KiB, sha256 591BE84F...F4F424... verified after write) written at offset 8 KiB of the 128 GB card (drive E, PhysicalDrive2, partition starts at 16 MiB so the exFAT volume is untouched). Original first 32 KiB backed up outside the repo. Safe to pull and reformat the card later.
- 2026-12-12 · Driver: `repos/zadig/zadig-2.9.exe` (Authenticode valid, Akeo Consulting) downloaded, not yet run; it can only bind WinUSB once the screen shows up as `1f3a:efe8` in FEL mode.
- Pendiente: whether the USB-C to USB-A cable supports the data and host/OTG role needed by FEL, and the Windows equivalent of the Linux `dd` step for the SD.
