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
- 2026-12-12 · FEL confirmed on this unit: `1F3A:EFE8` seen with WinUSB (Zadig), `xfel_spi_nor version` answers `AWUSBFEX ID=0x00185900` (F133). The flash starts with an Allwinner `eGON.BT0` boot0 header. Nothing was written to the screen.
- 2026-12-12 · First dump (16 MiB, `dumps/nor_dump_20261212.bin`, sha256 B58DC4F3...878B80, repeated twice with the same hash) is NOT usable: `dump_tool extract` rejects it (no boot0 magic at 0x4), reads at offsets 0-3 return identical bytes, and `xfel_spi_nor` reports an absurd capacity (2^60 bytes). Data also appears past 16 MiB (`unxi-package`/`melis-lzma` at 16 MiB, random-looking data up to 256 MiB, 0xFF at 512 MiB), so the flash may be larger than the 16 MB assumed from the other model. Cause unknown: bug of the Rust port on Windows, or a chip this port does not handle. Unverified.
- 2026-12-12 · RESOLVED, valid dump: chip JEDEC ID `0x204018` (last byte 0x18 = 16 MiB), not in upstream `xfel` table (it refuses to read it). Root cause of the bad first dump: `xfel_spi_nor` (v0.7.0 Windows) misparses SFDP capacity (2^60), so it sends 4-byte addresses to a 3-byte-address chip; the chip reads at `a >> 8` and drops the first byte. Workaround: to read flash byte X request address `((X-1) & 0xFFFFFF) << 8`; for X=0 use `0xFFFFFF00` (reads wrap at the end of the array). Reads and even chip detection are intermittently flaky (a 4 KiB block once read all-FF; one run failed with "SFDP failed"), so every 64 KiB block is read twice and accepted only if both reads match, with retries.
- 2026-12-12 · VALID DUMP: `dumps/nor_16m_a.bin` and `dumps/nor_16m_b.bin` (two independent runs, identical), 16777216 bytes, sha256 `4DD8072E494B97531FDD39B8B6BD9090076485C1FD11AA8105D50DB93E7A450E`. `dump_tool extract` opens it: boot0 (48 KiB), gpt, bootA 2.5 MiB (Melis/RT-Thread kernel, LZMA), ROOTFS 12.9 MiB, UDISK 576 KiB. Confirmed on this unit: F133, Melis RTOS, 16 MiB SPI NOR. Output in `extracted/run2/`.
- Pendiente: second copy of the dump in a different place (rule: two places before any flash). Candidates: a home server, external drive.
- Pendiente (obsolete, see above): cross-check with upstream C `xfel` (`spinor` / `spinor read`) on the same FEL device, read-only; new third-party tool, ask first. Do not flash anything until a dump passes `dump_tool extract`.
- Pendiente: whether the USB-C to USB-A cable supports the data and host/OTG role needed by FEL, and the Windows equivalent of the Linux `dd` step for the SD.
