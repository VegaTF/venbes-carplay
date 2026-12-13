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

## Hallazgos de la Fase 2 (volcado `nor_16m_a.bin`, extraído en `extracted/run2/`)

Confirmed in the dump (not hypotheses):
- Firmware: `F133B-MP5`, `V002.03.13.003.03.001` (matches Information screen), image name `melis_f133-b-pnd-16M-board_uart0_16Mnor.img`. Kernel: Melis + RT-Thread + OpenSBI, LZMA in bootA.
- Boot flow: `startup.sh` only does `insmod d:\apps\desktop.mod`; the whole UI is `desktop.mod`.
- **CarPlay runs inside Melis**, in `mod/carplay.mod` (2.2 MB): AirPlay/iAP stack, MFi auth over I2C (`cpl_twi = 2` in `app_config.fex`, same bus as the other model), Wi-Fi handled on the F133. Its strings show explicit failure states: `iap_detect_fail`, `wifi_timeout_fail`, `conn_timeout_fail`, `feedback_timeout_fail`, and a log line `cpl timeout [%ld] retry [%d]`. CarPlay config blob: `carplay/AppleAirplay.conf` (binary plist, manufacturer string "ShenZhen BBA Automotive Col,Ltd").
- **Bluetooth goes through the MCU**: `drv/uart_com.drv` talks UART to the auxiliary MCU. Commands seen: `CMD_BT_CONNECT_STATA`, `CMD_BT_DELETE_STATA`, `uart_com_send_rfcomm_data`, `uart_com_reg_rfcomm_handle`, `uart_com_start_update`/`send_update_file` (MCU update path). `carplay.mod` complains if the rfcomm handlers are NULL: the wireless CarPlay handshake (iAP over Bluetooth RFCOMM, then the phone joins Wi-Fi) crosses MCU, uart_com and carplay.mod.
- `app_config.fex` (editable, GBK-encoded comments): `bt_name = BT_CAR` (the unit's `BT_CAR_XXXXXX` is that prefix plus a MAC suffix), `bt_volume`, `cpl_twi`, `cpl_speaking_volume = 160`, `power_off_save_memory = 0`. No CarPlay timeout or retry parameter is exposed here.
- UDISK holds `setting.bin` (21 KB, persisted settings), `mixture.bin`, network files.

Implications for the Phase 2 go/no-go (not yet decided):
- The fault could be in touchable Melis code (carplay.mod timeouts and retry logic, uart_com handling) and not only in the MCU. That raises the odds of a fix compared with the earlier hypothesis.
- But there is no config knob for it. Fixing means patching compiled RISC-V code in `carplay.mod` or `uart_com.drv`, which needs a disassembler and reverse engineering. Hard, not impossible, and it needs a way to observe the failure (logs). Pendiente: whether the UART debug console (uart0 in the image name) is reachable on the board.

### Estado del análisis con Ghidra (2026-12-12)

- Project `extracted/ghidra/` (name `venbes`): `carplay.mod` 4894 functions, `uart_com.drv` 183, language auto-picked `RISCV:LE:32:AndeStar_v5:gcc`; a few instructions are unrecognised ("Unable to resolve constructor"), so some decompilation is unreliable.
- Helper scripts versioned in `scripts/ghidra/` (run with `analyzeHeadless ... -process carplay.mod -noanalysis -scriptPath scripts/ghidra -postScript <name>.java <outfile>`); outputs go to `extracted/ghidra-out/`.
- Result so far: only the strings `g_cpl_conn_suc` and the rfcomm NULL warning have code references; they sit in logging wrappers (`FUN_ram_e7a066c0` is the logger), not in the decision logic. `iap_detect_fail`, `wifi_timeout_fail`, `conn_timeout_fail`, `feedback_timeout_fail` (strings at `e7b80810`-`e7b80970`) have no resolved code reference and no raw pointer in memory, so the code probably loads them with `lui/addi` pairs Ghidra did not link. Next lead: find callers of the logger near those string addresses, or link the references by hand in the Ghidra GUI.
- No timeout or retry value has been located yet. Nothing to patch yet.

### Corrección importante del análisis (2026-12-12)

- **The Melis modules are RV64 code inside an ELF32 container** (`e_machine` 0xF3, class 32, `e_flags` 0x5, but instructions `sd`, `ld`, `addiw` present). Ghidra's ELF loader picked a 32-bit processor (AndeStar), which broke disassembly: tiny fake functions and multi-KB gaps. Everything said earlier about "unresolved constructors" and the 4894-function count of the first project (`extracted/ghidra/`) is unreliable; the earlier "no references found" came from this.
- Raw-byte scan (`scripts/find_pcrel_refs.py`, independent of Ghidra) found the code that uses the failure strings: `iap_detect_fail` at `e7a2169a`, `wifi_timeout_fail` at `e7a21934`, `conn_timeout_fail` at `e7a219e8`, `feedback_timeout_fail` at `e7a21a42` (all in one block, `e7a2167c`-`e7a21aXX`, inside a 1.8 KB gap Ghidra never disassembled). Addresses are absolute (`p_vaddr` is already absolute, base `0xe7a00000` for `carplay.mod`, `0xe2900000` for `uart_com.drv`).
- Fix: carve the PT_LOAD segment (`scripts/carve_elf_segment.py`) to `extracted/raw/*.bin` and import as raw binary with `-loader BinaryLoader -loader-baseAddr <base> -processor RISCV:LE:64:default` into a new project `extracted/ghidra64/` (name `venbes64`). Use this project from now on.

### Hallazgo: el vigilante del enlace CarPlay (2026-12-12, proyecto `extracted/ghidra64/`, programa `carplay.bin`, base `0xe7a00000`)

`FUN_ram_e7a21768` (1842 bytes, thread named `carplay_event_thread`) is the CarPlay link watchdog and event dispatcher. Decompiled output: `extracted/ghidra64-out/carplay.bin.FUN_ram_e7a21768_ram_e7a21768.c`. Confirmed from the decompilation:
- Waits for events with a 2000 timeout (`li a1,2000` at `e7a217ba`), handles `LINK_EVENT_*` messages (IAP attach/detach, CPL start/stop, `CONN_RETRY` = event 0x65, `CONNECTFAIL` = 0x6d...).
- While CarPlay is running and the connection is not yet successful (`g_cpl_conn_suc == 0`): if more than **12000** has passed since the Wi-Fi start timestamp it closes CarPlay with `wifi_timeout_fail`; if more than **20000** since the attempt started and the retry counter is already above 1 it logs `cpl conn failed` and closes with `conn_timeout_fail`; otherwise it logs `cpl timeout ... retry` and retries.
- Once connected, if more than **20000** passes with no feedback it logs `### feedback timeout` and closes with `feedback_timeout_fail`.
- **Retry cap**: on `CONN_RETRY`, `if (g_try_count < 2) { g_try_count++; ... try conn ... }`: at most 2 retries.
- Loop tail calls `FUN_e7a20d80(10000)` (`c.lui a0,2` at `e7a219c6` + `addi a0,a0,0x710` at `e7a219c8`); purpose and units unknown.
- Unit of the 12000/20000 values is not verified (probably milliseconds from the kernel tick function at `+0x60` of the kernel API table); check before patching.

Patch sites (same-size edits, bytes read from `extracted/raw/carplay.bin`; file offset = address - `0xe7a00000`):
- 20000 = `c.lui s4,5` @`e7a21788` (`15 6a`) + `addi s4,s4,-0x1e0` @`e7a21798` (`13 0a 0a e2`).
- 12000 = `c.lui s6,3` @`e7a21792` (`0d 6b`) + `addi s6,s6,-288` @`e7a217ac` (`13 0b 0b ee`).
- Retry cap compare: not yet located.
- Hypothesis (unverified, no log of the real failure): the iPhone takes longer than 12 s to join the Wi-Fi or 20 s to complete the link; the watchdog then closes CarPlay and gives up after 2 retries, which would match "stuck at the loading screen". Raising these values is a candidate patch, not a proven fix.

Also found: `E:\BBADeviceConnected.dat` (paired devices list written by `writeDevicesInfoThread`), the AirPlay/iAP stack, and I2C helpers for the MFi chip (`ioctl I2C_SLAVE`, `write addr reg`).

Blocker before any flash: a correct write/recovery path. `xfel_spi_nor` write is broken for this chip (address bug) and upstream `xfel` does not know JEDEC `0x204018`. The FEL SD (`sd_fel_switcher`) always gives FEL access regardless of flash content, so a bad flash is recoverable only if a correct write tool exists and is tested first. Tools found on the PC: `clang` 23.1.5 at `C:\Program Files\LLVM\bin` (not on PATH) and `cmake`; no Rust, gcc or MSVC.

### Herramienta de flash correcta (2026-12-12)

- Patched upstream `xfel` v1.4.0 (source in `repos/xfel-src/`, ignored): adds JEDEC `0x204018` (16 MiB, 3-byte addressing) to the table and checks known JEDEC ids before SFDP (SFDP is flaky on this chip). Patch kept in `patches/xfel-1.4.0-add-jedec-204018.patch`.
- Built with the installed LLVM clang 23 against libusb 1.0.30 (VS2022 MS64 DLL; zip sha256 `7FB1DFEC...398C79`, signature `.asc` not checked, no gpg). Build script `tools/build-xfel.ps1`, Windows compatibility headers in `tools/win-shim/` (POSIX headers xfel expects). Output `work/xfel-build/xfel.exe` + `libusb-1.0.dll` (ignored).
- Trap avoided: without `BYTE_ORDER` defined, `x.h` picks the big-endian branch and byte-swaps every payload; `tools/win-shim/sys/param.h` defines little-endian and the build runs `endian_check.c` (static assertions) first.
- NOT yet tested on the device. Planned tests, in order: (1) `xfel spinor` detects the chip; (2) full read must hash to `4DD8072E...7A450E` (the verified dump); (3) write test on an erased region (candidate `0x200000`, 4 KiB, inside the 0xFF run `0x1c0000-0x290000` of bootA padding): write pattern, read back, erase, read back all 0xFF; (4) re-dump the whole flash and confirm the original hash. Step 3 is the first write to the device flash: announce and confirm before running.

### Pruebas del `xfel` parcheado (2026-12-12), pasos 1 y 2: solo lectura

- Step 1 OK: `xfel spinor` reports `Found spi nor flash 'JEDEC-204018' with 16777216 bytes`.
- Step 2: two full reads (40 s each) did not hash to the verified dump. Block-level comparison of read1, read2 and the verified dump (`nor_16m_a.bin` == `nor_16m_b.bin`):
  - read1 differs from the dump in exactly 10 blocks of 4 KiB, all at `0xF70000` or higher, and read2 repeats those same 10 blocks. `0xF70000`-`0xFFFFFF` is the UDISK partition (live FAT16: `setting.bin`, device list, etc.) and the screen booted and ran normally after the dump, so these changes are most likely real writes by the device (explanation strongly supported, not proven).
  - Outside UDISK, read1 equals the verified dump byte for byte, which supports the dump for the firmware partitions (boot0, bootA, ROOTFS).
  - read2 has 16 additional blocks that differ from read1: random read glitches (about 0.4 % of 4 KiB blocks in that run, 0 in read1). The link is flaky regardless of the tool (same behaviour with the Rust port and the C xfel), so **every read and every write must be verified by reading back at least twice and comparing**, never trusted once.
- Possible causes of the flaky link, not tested: USB-C to USB-A cable or adapter, port, power from the screen. Try a direct PC port and a different cable.
- Hash of the original dump stays `4DD8072E...7A450E`; for the partitions before `0xF70000` it matches the live flash.

### Prueba de escritura superada (2026-12-12)

- Write test with `tools/flash-region-test.ps1` at `0x200000`, 4 KiB (erased padding inside the bootA area): region confirmed 0xFF, pattern written and read back equal (two agreeing reads), erase back to 0xFF verified, neighbouring sectors unchanged. First and only write to the device flash so far; net effect on the flash: none.
- Post-test: three full reads, per-4 KiB 2-of-3 vote: no block without agreement, 0 glitched blocks in this run. Bytes `0x000000`-`0xF6FFFF` hash to `d53dbe4d8d279aa608d8d56f5a7f83d81a0d9bafd9ce50fa3f27d02484d475cf`, identical to the original dump (boot0, bootA, ROOTFS verified unchanged). Only the same 10 UDISK blocks differ (the screen writes there).
- Conclusion: `work/xfel-build/xfel.exe` (patched) reads and writes this chip correctly. Procedure for any future write: write, read back at least twice, compare; restore from `dumps/nor_16m_a.bin` (partitions below `0xF70000`) if anything is wrong. The owner still has no second copy of the dump: remind before the first real flash.

### Verificación de unidades y tope de reintentos (2026-12-12)

Confirmed in the code:
- Event wait `FUN_e7a27d58(sem, 2000)` converts its argument as milliseconds (`/1000` for seconds, remainder `*1000` for the timespec): that wait is 2000 ms.
- Retry cap, two places that must change together: `e7a21e48` `c.li a4,1` (CONN_RETRY handler: retry only while counter <= 1) and `e7a21952` `c.li a5,1` (watchdog: counter > 1 means `cpl conn failed` + `conn_timeout_fail`). Counter starts at 0, so today: 2 retries. With constant K the retries are K+1. `g_try_count` is read through register `s2` (`auipc`+`addi` at `e7a217a4`/`e7a217a8` = `0xe7c2b058`). Each retry only starts after a 20000 timeout, so today the link gets about 3 x 20000 before giving up.
- The time source is callback slot `+0x60` of the ops table returned by `FUN_e7a5fbd4` (`c.ld a5,0x60(a0); c.jalr a5` at `e7a21948`), filled by `desktop.mod`.

NOT verified:
- **Unit of 12000 / 20000** (callback `+0x60`) and of the loop delay `FUN_e7a20d80(10000)`; both are Melis `ecall` wrappers (syscall ids `0x10001960` delay, `0x10001920` log timestamp). The kernel name table is alphabetical, so it does not map ids to names. Milliseconds is the natural reading, but 10 ms ticks would make the same constants 10x longer. A patch scaled relative to the originals is correct in either case; the absolute wait is not known.
- Whether any of this is what fails on the real unit (no log of the failure).

Candidate patch table (NOT applied; bytes read from `carplay.mod` segment, encoders validated against the original bytes; file offset = address - `0xe7a00000` + `0x7ac`):

| Address | Original | Patched | Meaning |
|---|---|---|---|
| `e7a21792` | `0d 6b` | `1d 6b` | `c.lui s6,3` -> `c.lui s6,7` |
| `e7a217ac` | `13 0b 0b ee` | `13 0b 0b 53` | `addi s6,s6,-288` -> `+1328`: wifi timeout 12000 -> 30000 |
| `e7a21788` | `15 6a` | `29 6a` | `c.lui s4,5` -> `c.lui s4,10` |
| `e7a21798` | `13 0a 0a e2` | `13 0a 0a c4` | `addi s4,s4,-480` -> `-960`: conn/feedback timeout 20000 -> 40000 |
| `e7a21e48` | `05 47` | `11 47` | `c.li a4,1` -> `4`: retries 2 -> 5 |
| `e7a21952` | `85 47` | `91 47` | `c.li a5,1` -> `4`: fail threshold, must match the line above |

Trade-off to tell the owner: raising timeouts only changes how long CarPlay waits before closing and retrying. If the real fault is elsewhere (MCU, Bluetooth RFCOMM, MFi), the patch changes nothing, and a connection that is truly broken takes longer to be abandoned (worst case about 6 x 40000 instead of 3 x 20000).

### Pipeline de parche verificado offline (2026-12-12)

- MinFS stores module sections **LZMA-compressed**, so a byte patch inside the raw flash is impossible and a repack is never byte-identical to the original (clean repack: 1620 ROOTFS blocks differ, bootA identical). Judge fidelity by content, not bytes.
- Fidelity check, clean tree: `dump_tool pack` then `dump_tool extract` gives the same 584 ROOTFS files, and identical bootA and UDISK trees, as the original extraction.
- Patch check: `scripts/patch_carplay.py` (verifies original bytes, then edits the six sites) -> pack -> extract: exactly one file differs (`mod/carplay.mod`) with 6 changed bytes (`e7a21788` 15->29, `e7a21792` 0d->1d, `e7a2179b` e2->c4, `e7a217af` ee->53, `e7a21952` 85->91, `e7a21e48` 05->11). Same size, nothing else changed.
- Artifacts (ignored, in `work/pack/`): `clean_repack.bin` (repack without patch), `patched_repack.bin` (with patch). Both 16 MiB full images; ROOTFS partition is `0x284000`-`0xF64000`, bootA `0x004000`-`0x284000` (unchanged by the repack), UDISK `0xF64000`-`0xFF4000` (do not write; the device keeps changing it).
- Planned install, nothing written yet: write ONLY the ROOTFS region with `work/xfel-build/xfel.exe`, reading back twice and comparing; first the clean repack (isolates repack risk from patch risk, expected zero functional change), then the patched one. Restore path: original ROOTFS bytes from `dumps/nor_16m_a.bin`, written the same way. Open question: whether boot validates a ROOTFS checksum (MinFS `add_sum` is checked by the stock updater after burning); the clean-repack test answers it.

### Ruta de audio de CarPlay en carplay.mod (2026-12-12, leído en el código, sin probar en la unidad)

- `AudioStreamOutputThread` (`e7a246c6`) abre el flujo con el callback `+0x98` de la tabla del kernel (frecuencia, canales, bits; ese slot lo rellena `desktop.mod`), escribe con `+0x30` y cierra con `+0xa0`.
- Compuerta: el audio principal (stream distinto de `0x65`) solo se entrega si `AudioSetEnable` (`lVar+0x84`) es distinto de 0. El flujo `0x65` (probablemente avisos/Siri) se entrega siempre.
- `FUN_e7a20e9c(enable)` fija `+0x84` (audio) y `+0x88` (vídeo). Llamadas con 0: IAP_DETACH, MEDIA_STOP (`0x14`, seguido de `media delay play` mediante `FUN_e7a20ffc(2)`), evento `0x69` y `0x6a`. Llamadas con 1: `e7a211ba`, `e7a21248`, `e7a21b84` (no mapeadas a evento aún). Callers: `e7a211ba`(1) `e7a21248`(1) `e7a21afa`(0) `e7a21b84`(1) `e7a21cde`(0) `e7a21d34`(0) `e7a21d98`(0).
- Hipótesis de trabajo (NO verificada): una carrera entre MEDIA_STOP / retardo y el reactivado deja `AudioSetEnable` en 0 o el flujo abierto sin salida. Pero eso no explica por sí solo que el USB (otro módulo) tampoco suene: apunta también a un estado global (silencio o fuente) fuera de `carplay.mod`, en `desktop.mod` (callbacks `+0x98/+0x30/+0xa0`) o en el micro por `uart_com.drv`.

### Dónde salen los logs (2026-12-12)

- El logger de `carplay.mod` (`FUN_e7a066c0`) hace un `vfprintf` a un stream global (`e7c283b0`), la consola de Melis. `sys_config.fex` sección `[uart_para]`: `uart_debug_port = 1`, `uart_debug_tx = PG06`; la imagen se llama `..._board_uart0_...`. Hipótesis: los logs salen solo por el UART de depuración (pad PG06); no hay opción visible en `app_config.fex` ni `sys_config.fex` para guardarlos en SD o fichero.
- Consecuencia: ver el log del fallo exige abrir la carcasa y un adaptador USB-serie 3,3 V. Alternativa sin hardware: parches de prueba a ciegas, cada uno con un número de arranques suficiente porque el fallo es aleatorio.

### Anfitrión de CarPlay: `apps/applets.axf` (2026-12-12)

- `applets.axf` (RV64 en contenedor ELF32, base `0xe9200000`, importado en Ghidra como `applets.bin`) es el anfitrión real: contiene `app_root`, `carplay.c` (`carplay_start`, `cpl_phone_in_thread`, `__cpl_plug_in`, `__root_cpl_plugout`, `__proc_on_bt_rfcomm_status`), abre `/dev/audio_play3` y `/dev/audio_play6`, `/dev/audio_rec0`, y recibe los eventos `CARPLAY_DATA_*`. `desktop.mod` (base `0xe1f00000`) tiene los controles de silencio: `amp_power`, `mute_io`, `aux_mute_io`, `high_mute`, `dsk_radio_mute`.
- `FUN_e9218734`: el CarPlay inalámbrico se da por "attached" solo si `bt_new_status >= 2` y `p_sys_state->remote_type == 2`, ambos globales leídos en ese instante (posible carrera con el estado del Bluetooth).
- Pendiente: `audio[%d] init` (`e9220070`), `audio[%d] exit` (`e9220120`), `CARPLAY_DATA_MIC_INIT` (`e92201d4`) no están definidas como funciones en Ghidra; `scripts/ghidra/DecompileAt.java` intenta crearlas buscando el prólogo hacia atrás y aún no lo consigue (falta ajustar).

### Auditoría de la apertura de audio de CarPlay en `applets.axf` (2026-12-12, candidato, NO probado)

Direcciones del segmento (base `0xe9200000`). El callback `__cb_cpl` (`e921fde4`) despacha por jump table; los casos de audio están dentro de él:
- Caso init (`e9220070`): loguea `audio[%d] init ch,fs,bps`, llama a `FUN_e9226dc0` (abre `/dev/audio_play3`) o a `FUN_e922718e` (abre `/dev/audio_play6`), arranca el hilo `soft_vol` (`FUN_e9227250`), pide el estado de origen a `desktop.mod` (puntero en `e1f00c18`) y, si no es `0x49`, llama a `FUN_e921aed4(0x49)` (escribe `b:\USER\AUX`). **El resultado de la apertura se guarda y solo se loguea; nunca se comprueba ni se reintenta.**
- `FUN_e9226dc0`: `if (fd_play3 < 1) { fd = open(...); ioctl 0x17/0x2a/1; buffer = alloc(0x2800); hilo "lib_pcm"; flag_cierre = 0 } else return OK`. Si el open falla (<=0) devuelve -1 y `flag_cierre` (`e924a928`) se queda en 1 desde el cierre anterior. Si ya hay fd >0 devuelve OK sin reconfigurar.
- Escritura `FUN_e9226f86`: `if (flag_cierre != 0 || size == 0) return 0` -> descarta el audio en silencio mientras ese flag sea 1.
- Cierre `FUN_e9226eb4`: pone `flag_cierre = 1`, espera sin límite (`while ... FUN_e9221724(1)`) a que termine el escritor y el hilo, cierra el fd y pone `fd = -1`.
- Escenario candidato: el cierre de la sesión anterior (o el paso del audio Bluetooth a CarPlay) deja el dispositivo ocupado un instante; el open siguiente falla, nadie lo reintenta, `flag_cierre` queda en 1 y todo el audio de CarPlay se descarta mientras la pantalla de CarPlay funciona. Encaja con: aleatorio, CarPlay normal, sin sonido ni con pausa ni con volumen. Falta explicar por qué el USB también calla (¿silencio/amplificador de `desktop.mod` activado al iniciar CarPlay y no revertido?).
- Posibles segundos bugs de la misma zona: esperas sin tope en el cierre; apertura parcial (fd abierto pero sin buffer/hilo) que la siguiente init da por buena.
- Herramienta nueva: `scripts/ghidra/CreateAndDecompile.java` (crea la función en una entrada dada y la descompila).

### Candidato principal: el cambio de fuente deja el amplificador silenciado (2026-12-12, hipótesis fuerte, NO probada en la unidad)

`desktop.mod` (base `0xe1f00000`):
- `FUN_e1f0ba86(on)` = control de silencio del sistema: guarda `DAT_e1f1b83c = on`, envía `0x83` (silenciar) o `0x84` (activar) al micro y mueve los pines GPIO `mute_io` y `aux_mute_io` (`FUN_e1f0b6c8`, `FUN_e1f0b77e`; polaridad `high_mute`). `on=1` solo activa el sonido si no hay condiciones de bloqueo. `FUN_e1f0b834` (set_volume) vuelve a silenciar siempre que `DAT_e1f1b83c == 0`, aunque el volumen sea distinto de 0.
- `FUN_e1f038b6(?, nueva_fuente)` = cambio de fuente de audio (puntero exportado en `e1f00b98`): `s1 = (DAT_e1f1b83c == 1)`; `ba86(0)` silencia; espera 10; **si `*DAT_e1f1aea8` (handle de la ventana raíz) es nulo sale con -1 sin reactivar**; envía el mensaje de cambio; espera 5; **`if (s1) ba86(1)`** reactiva solo si el sonido estaba activo al entrar.
- Dos fugas: (1) handle nulo durante la pantalla negra intermedia, (2) dos cambios de fuente solapados (BT autoconectado y CarPlay al arrancar): el segundo lee "sonido apagado" y no restaura nunca. En ambos casos `DAT_e1f1b83c` queda en 0 y la salida entera calla, también el USB, y subir el volumen no la despierta (set_volume vuelve a silenciar). Un reinicio sin CarPlay funciona porque solo hay un cambio de fuente.
- Predicciones comprobables con el parche: tras aplicarlo, el fallo de sonido deja de aparecer (con tasa base ~1 de 5, ~20 arranques sin fallo para dar el parche por bueno).
- Parche `scripts/patch_desktop.py` (2 instrucciones, 4 bytes, mismo tamaño, validado offline: repack + re-extract = solo `apps/desktop.mod` cambia): `e1f03912` `45 dd` -> `11 c9` (el handle nulo cae en la cola de restauración) y `e1f03926` `dd d0` -> `01 00` (restauración siempre; `ba86(1)` ya respeta las condiciones de bloqueo). Artefacto: `work/pack/d_repack.bin` (ignorado).
- Efecto secundario posible: tras un cambio de fuente en un estado en que el sonido estuviera apagado a propósito por otra vía, `ba86(1)` lo reactivaría si ninguna condición de bloqueo lo impide. No se espera en uso normal.
- Descartado como causa principal (por ahora): el parche de tiempos de `carplay.mod` (no actúa si CarPlay conecta) y el reintento de apertura de `/dev/audio_play3` (queda como segunda hipótesis, `applets.axf`).

### Parche de sonido grabado en la flash (2026-12-12)

- `tools/flash-rootfs.ps1 -Image work\pack\d_repack.bin -Baseline dumps\nor_16m_a.bin` escribió 106 de 206 bloques de 64 KiB de ROOTFS (`0x284000`-`0xF64000`), cada uno con dos lecturas coincidentes; boot0, GPT, bootA y UDISK no se tocaron. Releyendo toda la partición dos veces, SHA-256 = `7b7afea3f55979c5f2e9d85fc27b7f030b732d7c97e7151b07531ac12c68dcd4` = el esperado.
- Contenido real instalado: ROOTFS repaquetado con `scripts/patch_desktop.py` aplicado (solo `apps/desktop.mod` difiere, 4 bytes). NO se grabó antes el repaquetado sin parche, así que si no arranca no se sabrá a priori si falla el repaquetado o el parche.
- Restaurar el original: `tools/flash-rootfs.ps1 -Image dumps\nor_16m_a.bin -Baseline work\pack\d_repack.bin` con la pantalla en FEL y la SD puesta.
- Pendiente: arranque normal sin SD y prueba de unos 20 arranques con CarPlay.

### Bug de los ajustes que no se guardan: CRC que cubre su propio campo (2026-12-12, causa localizada en el código, parche NO grabado aún)

`desktop.mod`, registro de ajustes `dsk_reg_*` (buffer RAM de `0x5248` bytes = `e:\setting.bin`):
- `FUN_e1f0a8d8(buf)` = CRC32 estándar (polinomio `0xedb88320`) sobre `0x5244` bytes. El campo de la suma está en `buf+0x5240`, es decir DENTRO de ese rango.
- Escritura: `FUN_e1f0ae5e` (tras cada cambio) hace `buf[0x5240] = CRC(buf)` con el valor viejo del campo dentro; `FUN_e1f0a948` (inicialización con valores de fábrica) hace lo mismo con el campo a 0.
- Lectura (`FUN_e1f0a948`, arranque): `if (buf[0x5240] == CRC(buf))` con el valor nuevo del campo dentro. Nunca coincide: se registra `check_sum not match`, se formatean los ajustes a valores de fábrica y se reescribe el fichero. Pasa en cada arranque.
- Evidencia en los datos: en el `setting.bin` que dejó el propio dispositivo (lectura posterior al volcado) la suma almacenada `0x0102d945` es el CRC32 de los primeros `0x5244` bytes con el campo a cero, y el CRC del fichero tal cual da `0x6aa12de1`, distinto. El `setting.bin` del volcado original tampoco cumple su propia comprobación.
- Parche: `e1f0a91e` `addi a2,a2,0x244` -> `0x240` (bytes `13 06 46 24` -> `13 06 06 24`), el CRC pasa a cubrir solo los datos (`0x5240` bytes). Escritura y lectura coinciden. El primer arranque tras grabarlo reconstruye valores de fábrica una vez; después los ajustes persisten. `scripts/patch_desktop.py` aplica ahora el parche de sonido y este (5 bytes en total, validado offline). Artefacto: `work/pack/e_repack.bin`, ROOTFS SHA-256 `c3aab2780a18fb13b41dace0ae3da81700eedb70992b86c825d6f5a23f3a40ca`.
- Fecha y hora: aún no se sabe si se guardan en este registro o dependen de un RTC; se comprobará tras el parche. Si hay RTC sin pila, la hora se perderá al cortar la alimentación aunque los ajustes persistan.
- Efecto posible: ajustes guardados antes por versiones distintas no se aprovechan (ninguno es válido hoy, nada que perder). Un corte de corriente justo tras cambiar un ajuste puede perderlo: el guardado es asíncrono (tarea `save_flash_task`).

### Parche de ajustes grabado (2026-12-12)

`tools/flash-rootfs.ps1 -Image work\pack\e_repack.bin -Baseline work\pack\d_repack.bin`: 100 bloques de 64 KiB escritos, dos lecturas coincidentes cada uno; relectura completa de ROOTFS dos veces = SHA-256 `c3aab2780a18fb13b41dace0ae3da81700eedb70992b86c825d6f5a23f3a40ca`, el esperado. Instalado ahora: parche de sonido + parche de la suma de ajustes (`desktop.mod`, 5 bytes). Restaurar el original: `-Image dumps\nor_16m_a.bin -Baseline work\pack\e_repack.bin`.

### Observaciones tras el parche de ajustes (2026-12-12, hipótesis sin cerrar)

- Los ajustes persisten (el brillo se guarda). El primer arranque restauró fábrica, como se esperaba.
- Microphone setting (`appres/layout/setting/fty_menu2_1.json`): la pantalla tiene un botón `btnSave` (`setting_set_save`) fuera de la lista de deslizadores. Hipótesis: los volúmenes solo se guardan al pulsarlo; salir sin pulsarlo los descarta. Pendiente de confirmar con el propietario.
- Brillo al arrancar: lo lee `mod/mixture.mod` de `e:\mixture.bin` (4 bytes; log `mixture backlight = %d`, por defecto 100 si falla). `dsk_display_set_lcd_brightness` (`e1f08dee`, nivel 0-15 -> código `0x10..0xff` por `ioctl 0x27`) y `dsk_display_set_lcd_backlight` (`e1f08fba`, 0-100 -> 50..255) escriben ambos en ese fichero con escalas distintas; el volcado original tiene `ff`. El registro `setting.bin` guarda el control del deslizador pero no hemos visto código que lo reaplique al arrancar. Para diagnosticar hace falta leer el `mixture.bin` y el `setting.bin` actuales de la flash (lectura, sin escribir).
- Fecha: no hay referencia a un RTC en `desktop.mod` ni `applets.axf` (en el kernel no se ha buscado). Hipótesis: sin RTC con pila, la hora arranca en 01/01/2024 y la fija el iPhone al conectar. Mejora posible, no urgente: guardar la última hora conocida y restaurarla al arrancar.
- La UI son JSON de maquetación en `appres/layout/**` y recursos en `appres/img`, `appres/lang`: ideal para el rediseño sin tocar código.

### Parche de interfaz 1: botón Guardar de Microphone setting (2026-12-12, preparado, NO grabado)

- El propietario confirma que esa pantalla no muestra botón de guardar. Causa: panel 800x480, página `fty_menu2_1.json` de 524x430 y `btnSave` en `y=450` (fuera, recortado). Sin él los volúmenes no se confirman y se pierden al salir del menú (sin reiniciar).
- `scripts/patch_ui_mic.py <dir ROOTFS extraída>` reduce las filas de 40 a 34 px (10 filas = 355 px) y sube el botón a `200,372,120,44` (dentro de la página). Solo edita `appres/layout/setting/fty_menu2_1.json` y `fty_menu2_1_list_item.json`; comprueba el texto original antes de cambiar.
- Validado offline: repack + re-extract abre sin errores, solo difieren esos dos JSON (y `desktop.mod`, que ya llevaba los parches previos), ambos JSON válidos. Artefacto `work/pack/f_repack.bin`, ROOTFS SHA-256 `468895faeac655f09b370d8f54d95a06b64ca062185b9f7790b22261c65fa1fa`.
- No verificable offline: cómo dibuja el motor de UI el fondo `item.png` (40 px) en filas de 34 px, y si la lista admite cambiar su alto. Si se ve mal se ajusta el JSON o se restaura.

### Parche de interfaz 1 grabado y lectura de UDISK (2026-12-12)

- `tools/flash-rootfs.ps1 -Image work\pack\f_repack.bin -Baseline work\pack\e_repack.bin`: 103 bloques escritos, dos lecturas coincidentes cada uno; relectura completa de ROOTFS dos veces = SHA-256 `468895faeac655f09b370d8f54d95a06b64ca062185b9f7790b22261c65fa1fa` (el esperado). Instalado: parche de sonido + ajustes (`desktop.mod`) + botón Guardar de micrófono (JSON). Restaurar el original: `-Image dumps\nor_16m_a.bin -Baseline work\pack\f_repack.bin`.
- Lectura (sin escribir) de UDISK en vivo, dos lecturas iguales: `setting.bin` válido con el parche (suma almacenada = CRC32 de `0x5240` bytes); `mixture.bin` = `ff 00 00 00` pese a haber cambiado el brillo; aparecen `AppleDefault.keychain`, `BBADeviceConnected.dat`, `cpl_cer.bin` (datos del iPhone emparejado, privados: no copiar al repo).
- Brillo: el manejador del deslizador está en `mod/leopard.mod` (base `0xe1800000`, importado en Ghidra como `leopard.bin`); referencias a `sldBright` en `e181566c`, `e181aee2`, `e181af4a`, `e181b38a`, `e181c094`, `e181cb7e`, `e181ce28`. Es una capa de UI con llamadas indirectas; análisis aparcado para la fase de interfaz.

### Microphone setting: los valores salen de una tabla estática y Guardar parece un esqueleto (2026-12-12, leído en el código, sin probar el efecto sobre el audio)

- Tras grabar el parche de maquetación, el botón Guardar se ve y se pulsa, pero al salir y volver a entrar los valores siguen como antes (confirmado por el propietario).
- `mod/leopard.mod` (base `0xe1800000`): al construir cada fila (`FUN_e181a804`) el valor inicial del deslizador sale de una tabla estática de 11 filas de `0x20` bytes en `e18b9ff0`, campo `+0x0c`: mic 70, radio 88, DVD 88, media 88, BT music 90, AUX 85, iPod 0, ringtone 88, GPS 80, BT call 90, min vol atten 39. Son los valores que se ven siempre en la foto.
- El manejador de Guardar (`FUN_e181a8e0` / `FUN_e181ab28`, idénticos) solo fija dos globales (`e18edb3c = 1`, `e18edb38 = 0x11`) y llama a dos funciones del framework de UI con el callback `e181c238` (atiende eventos de tecla `0x40/0x41/0x44/0x80/0x83/0x30`); no se ve ninguna escritura al registro ni a fichero. Hipótesis (no probada): el menú de fábrica nunca implementó el guardado, y por eso nadie notó que el botón estaba fuera de pantalla.
- Opciones: (a) cambiar los valores por defecto de la tabla en el propio módulo (parche de datos, persisten porque van en la imagen) si esos valores son los que usa el audio; (b) implementar el guardado de verdad (código nuevo, mucho más caro). Pendiente de saber si mover un deslizador cambia el volumen de la fuente en directo.

### Arranque y aplicación de ajustes guardados (2026-12-12, leído en el código; el efecto en la unidad no está probado)

- Volcado de todas las funciones a texto con `scripts/ghidra/DecompileAll.java` (desktop 679, applets 1138, leopard 3076; salida ignorada en `extracted/ghidra64-out/all/`).
- `leopard.mod` no llama a `desktop.mod` por la tabla exportada: manda mensajes a `applets` (`FUN_e181cfe0`) y es `applets.axf` quien aplica los cambios con `desktop.mod`.
- `applets_main` (`e920cbba`) arranca: registro (`dsk_reg_init_para`, slot 0x000) → drivers → `leopard.mod` → `FUN_e921af2e` (aplica al arrancar `slot 0xd60` = `FUN_e1f0a13a(0)`, volumen, FM TX, etc.).
- Brillo: el diálogo de brillo (`FUN_e921574e`) guarda el valor en el registro app 0 (`+0x20` día, `+0x24` noche) y llama a `set_lcd_backlight` (`FUN_e1f08fba`), que escribe el código en `e:\mixture.bin`. Al arrancar, `FUN_e1f0a13a` aplica el valor guardado con la misma función, pero esta **solo actúa si el driver de pantalla contesta "encendida"** (`FUN_e1f0dd6c(drv,2)==1`) y no avisa si no.
- Hipótesis (sin verificar): en el arranque esa llamada ocurre antes de que la pantalla figure como encendida y el valor se descarta; el arranque usa entonces el de `mixture.bin` (máximo). Para confirmar hace falta leer `mixture.bin` tras cambiar el brillo y reiniciar.
- `FUN_e1f0926a` (`dsk_display_lcd_on`, slot 0x88) aplica contraste, tono y saturación (`+0x34`, `+0x38`, `+0x3c`, `+0x40`) pero no la retroiluminación, y no aparece ninguna llamada a ella desde `applets` ni `leopard`; no sé quién la ejecuta (posible: el driver o el núcleo).
- No existe un "aplicar todo" genérico: cada ajuste tiene su ruta. Un parche genérico realista es una llamada extra a los aplicadores en un punto posterior del arranque.

### Brillo al arrancar: lectura de la flash y parche de prueba (2026-12-12; parche preparado, NO grabado)

- Prueba del propietario: brillo al mínimo y reinicio; arranca con el brillo de siempre. Lectura de UDISK (solo lectura, dos lecturas con el mismo SHA-256; el volumen FAT12 empieza en `0xF70000`): `setting.bin` guarda el brillo (campo `+0x74` del archivo = `+0x20` de la app 0, pasó de 73 a 0), pero `mixture.bin` sigue en `ff 00 00 00`.
- Por tanto el registro guarda bien el valor y el arranque no lo aplica. Dos causas posibles: (1) `set_lcd_backlight` (`e1f08fba`) no hace nada si el driver no contesta "encendida" (comprobación `bne` en `e1f0902a`), y la aplicación de arranque (`FUN_e921af2e` -> `e1f0a13a(0)`) ocurre demasiado pronto; (2) la escritura de `mixture.bin` no llega a la flash (no explicaría por sí sola que el arranque ignore el registro). Sin verificar.
- Parche de prueba: `scripts/patch_desktop.py` cambia ese `bne` por un `nop` (4 bytes, ahora 9 bytes en total en `desktop.mod`). Validado offline: repack + re-extract = solo cambia `apps/desktop.mod`. Artefacto `work/pack/g_repack.bin`, ROOTFS SHA-256 esperado `36ac0bc9f855cc2c71f015979e0e78216c0c00e28003dab47f6f341273b358a9`.
- Resultado esperado si la hipótesis 1 es cierta: tras grabarlo, el brillo guardado se aplica en el arranque. Si no cambia nada, la comprobación no era la causa y se descarta (se revierte con `-Image work\pack\f_repack.bin -Baseline work\pack\g_repack.bin`).

## Descartado

- Android: 64 MB RAM / 16 MB flash, no F133 RISC-V support.
- Linux replacing Melis: HZ-B500 port boots from SD, but Android Auto only, no CarPlay.
- LIVI OS: native CarPlay needs an MFi coprocessor reachable on the board. Long and doubtful; only revisit if I2C access is confirmed.
  - 2026-12-12 web search: LIVI's own site says it does not implement CarPlay and relies on a CarPlay USB dongle (Carlinkit-style). This contradicts the note above; neither version is verified. Either way it targets Linux hosts with real RAM, not this 64 MB Melis board.
- Alternative OS/firmware (asked 2026-12-12): searches found no F133/Melis CarPlay firmware besides the stock one. Open CarPlay receivers found (DiPlay, xcertplay) target Android head units.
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
- 2026-12-12 · The owner waived the second copy of the dump for now. Remind once, before the first flash (Phase 3), that the original exists in one place only.
- Pendiente (obsolete, see above): cross-check with upstream C `xfel` (`spinor` / `spinor read`) on the same FEL device, read-only; new third-party tool, ask first. Do not flash anything until a dump passes `dump_tool extract`.
- 2026-12-12 · WARNING before any flash: `xfel_spi_nor write` and `erase` share the 4-byte-address bug that broke reads, so on this chip they would act on wrong addresses. Do not use them until patched and tested on a safe region. The stock SD updater path (`Update\\LTTF133.img`) does not depend on that tool.
- 2026-12-12 · Ghidra 12.2 installed portable in `%USERPROFILE%\tools\ghidra\` (sha256 matches the release notes: 2C2CD776...7BE67) with Temurin JDK 25.0.5.1 in `%USERPROFILE%\tools\jdk\` (Authenticode valid, Eclipse Foundation). Outside the project, no PATH or system change, system Java 8 untouched. Launch with `%USERPROFILE%\tools\ghidra.bat`. Ghidra 12.2 requires JDK 25. Reason: locate the CarPlay timeouts/retries in `carplay.mod` offline, since there is no UART log access.
- 2026-12-12 · `mod/*.mod` and `drv/*.drv` are ELF32 RISC-V (`e_machine` 0xF3), so Ghidra imports them natively. Ghidra project: `extracted/ghidra/` (ignored), project name `venbes`.
- Pendiente: whether the USB-C to USB-A cable supports the data and host/OTG role needed by FEL, and the Windows equivalent of the Linux `dd` step for the SD.

- Grabado el parche de brillo (2026-12-12): `tools/flash-rootfs.ps1 -Image work\pack\g_repack.bin -Baseline work\pack\f_repack.bin`, 100 bloques con dos lecturas coincidentes. Relectura completa de ROOTFS: 3 de 4 lecturas = SHA-256 esperado `36ac0bc9…b358a9`; la primera difirió (65276 bytes, fallo transitorio del enlace FEL). Instalado: sonido + ajustes + Guardar de micrófono + brillo de arranque. Revertir: `-Image work\pack\f_repack.bin -Baseline work\pack\g_repack.bin`. Pendiente: que el propietario compruebe si el brillo guardado se aplica al arrancar.

### Brillo al arrancar: el parche `bne -> nop` no cambió nada; mixture.mod fija el brillo (2026-12-12)

- Resultado del propietario: tras grabar `g_repack` el brillo guardado sigue sin aplicarse al arrancar. La hipótesis "la comprobación de pantalla encendida descarta el valor" queda descartada como causa única (el parche se queda, es inocuo).
- `mod/mixture.mod` (base `0xe9b00000`, carve en `extracted/raw/mixture.bin`, volcado en `extracted/ghidra64-out/all/mixture.c`): al abrir la pantalla (`FUN_e9b02132`, caso 0) lee `e:\mixture.bin` (4 bytes; válido 1..255, si no, `backlight` de `d:\app_config.bin` x 0x11), hace `ioctl 0x27` (brillo) y `0x25` (encender). No consulta el registro de ajustes. Si esto ocurre después de nuestra llamada de `applets_main`, la sobrescribe (orden sin verificar).
- `mixture.bin` solo lo escribe `FUN_e1f08d76` (fwrite + fclose, sin `fflush` ni el ioctl `/dev/udisk_flush`), mientras que el guardado de `setting.bin` (`FUN_e1f0a722`) hace `fflush` y vacía el dispositivo. Tras mover el brillo, `mixture.bin` siguió en `ff`: o el deslizador no pasa por esa función, o la escritura no llega a la flash. Sin determinar.
- Efecto lateral: `mixture.mod` también lee `setting.bin` (`FUN_e9b01e18`, "link mode") y comprueba la suma con 0x5244 bytes (la fórmula original); con nuestro parche de CRC esa comprobación sigue fallando igual que antes del parche (devuelve -1). No sabemos para qué usa el modo de enlace al arrancar.
- Opciones para fijar el brillo de arranque: (A) sin código: elegir un valor por defecto en `d:\app_config.bin` y anular la lectura de `mixture.bin`; no es "guardado" (siempre el mismo valor); (B) código nuevo (cueva de código ampliando el segmento del módulo, compilada con clang de LLVM ya instalado) para que `mixture.mod` lea el brillo del registro o para añadir el vaciado a la escritura de `mixture.bin`; guarda de verdad, pero es más trabajo y más riesgo.

### Hilo de reaplicación de ajustes en applets.axf: cueva de código (2026-12-12; preparado, NO grabado)

- Formato real de los módulos en flash (leído en `repos/d1s-melis-tools/minfs/src/build.rs`): `dump_tool pack` no guarda el ELF, lo parte en secciones (`.text`, `.rodata`, `.data`, `.bss`, `MAGIC`) con su dirección virtual, y comprime las mayores de un umbral con LZMA. Las cabeceras de programa se ignoran. Un primer intento de ampliar el segmento fue recortado al tamaño original; la forma válida es añadir una sección nueva.
- `scripts/build_applets_hook.py` compila `scripts/hooks/applets_late_apply.S` con el LLVM instalado (clang, ld.lld, llvm-objcopy; riscv64, rv64imac) en `0xe9250c50` (justo tras `.bss`, 116 bytes), la añade como sección `.text2` y cambia la llamada `jal` de `e921b0f2` (dentro de `FUN_e921af2e`) para que salte a ella. El gancho crea un hilo (prio 6, pila 4 KiB) y ejecuta la llamada original.
- El hilo espera 300 ticks, llama 6 veces a `dsk_display_apply_backlight` (slot de `desktop.mod` `0xd48` = `FUN_e1f0a186`, que aplica el brillo guardado con el modo día/noche) y se borra. La unidad del tick (10 ms o 1 ms) no está verificada.
- No se reaplican los parámetros de imagen (`+0x34`..`+0x40`): sus valores (50, 39, 1, 0) no se interpretan con certeza y aplicarlos podría dejar la pantalla sin color.
- Validado offline: repack + re-extract = solo cambia `apps/applets.axf`; `.text` difiere únicamente en los 3 bytes del `jal`, `.rodata` y `.data` idénticos. Artefacto `work/pack/h_repack.bin`, ROOTFS SHA-256 esperado `64323b97b77e78958dea462bc5888f6b8d998c3938bef1eb3caf6b16c84afe1d`.
- Riesgos sin comprobar: que el cargador de Melis acepte una sección extra y reserve memoria para ella; que llamar al slot desde otro hilo sea seguro. Si el arranque falla, FEL permite volver a `g_repack` o al original.

- Grabado el gancho de brillo (2026-12-12): `tools/flash-rootfs.ps1 -Image work\pack\h_repack.bin -Baseline work\pack\g_repack.bin`, 101 bloques con dos lecturas coincidentes. Relectura de ROOTFS: 2 de 3 lecturas = SHA-256 esperado `64323b97…afe1d` (la primera difirió, fallo transitorio del enlace FEL ya visto). Pendiente: que el propietario compruebe que la pantalla arranca y si el brillo guardado se aplica. Revertir: `-Image work\pack\g_repack.bin -Baseline work\pack\h_repack.bin`.

## Home: despacho de clics por nombre (2026-12-13)
- El manejador de clics del escritorio (`ui_desktop`, `FUN_e181358e` en `leopard.mod`) recorre una tabla de 11 entradas de 0x18 bytes en 0xe18b8750 (id, puntero al nombre, puntero común) y compara el nombre del control pulsado: btnCpl=1, btnAoa=2, btnLink=3, btnBt=4, btnUsb=5, btnSd=6, btnTime=7, btnVolume=8, btnMute=9, btnBright=10 (y una 11.ª). No mira la página donde está el botón.
- Los botones del carril (Volumen, Brillo) viven en `desktop.json` y los de las tarjetas en `desktop_page*.json`, y los dos grupos usan esta misma tabla. Deducción (leída en código, sin probar en el dispositivo): un botón con uno de esos nombres funciona en cualquier layout del escritorio.
- Consecuencias para el rediseño sin código: Link puede ir al dock (definir `btnLink` en `desktop.json` y quitarlo de la página 1); las apps pueden reunirse en una sola página; se pueden quitar páginas (hay que reducir también la lista `layouts` del `slidepage` y la de los puntos). Sin probar: que el número de páginas no esté fijado en código.
- `actlayout` en un botón abre ese layout directamente (Ajustes y Audio del carril), sin código.
- `pullmenu.json` (panel desplegable): su manejador compara nombres igual (btnWallpaper, btnMute, btnTft, btnAudio, btnBt, btnPlay, btnPause, btnPrev, btnNext).
- `lang.bin` es una tabla de texto (columnas: ChineseS, ChineseT, English, Spanish, ...) con codificación mezclada; el español es de traducción automática y flojo. `langs.json` fija el idioma actual (`ChineseT`).

## Cadena de rediseño de la interfaz (2026-12-13)
- `scripts/ui/build_ui.py` copia `work/pack/g_tree` (sin el gancho de brillo) a `work/pack/ui_tree`, genera las imágenes (`assets.py`, `svgicons.py`, `icons.svg`, tokens en `theme.py`) y edita los layouts del original por nombre de elemento, sin guardar texto de firmware en el repo. Después: `dump_tool pack work/pack/ui_tree work/pack/ui_repack.bin`.
- `scripts/ui/preview.py` dibuja layouts con sus imágenes en el PC (`python -B -I scripts/ui/preview.py APPRES salida.png headbar/headbar.json,desktop/desktop.json [--page N] [--lang Spanish] [--set nombre=texto]`). Es una aproximación: texto en Microsoft YaHei a 20 px, imágenes estiradas al rectángulo del elemento.
- Grupo 1 hecho: barra superior, home (2 páginas), dock con Link, panel desplegable, paneles de brillo y volumen, cajas de aviso (solo imágenes). Imagen `work/pack/ui_repack.bin`, ROOTFS SHA-256 `35e644066508d1836a42825ce519bc582ff13b68d5c6a8568603647df62970b5`. Ida y vuelta de empaquetado: 607 archivos idénticos; solo cambian 114 de `appres`.
- Sin comprobar en el dispositivo: (1) que quitar las páginas 3 y 4 no rompa el número de páginas; (2) que `btnLink` en `desktop.json` se despache igual (deducido de la tabla de clics); (3) elementos ocultos fuera de pantalla (`900,0,1,1`) y con imágenes transparentes; (4) la propiedad `textcolor` en etiquetas; (5) filas nuevas añadidas a `lang.bin`; (6) que el panel desplegable quede bajo la barra.
- Formato de fecha y hora: lo compone el código (`01/01/2025  00:00` y el día en otra etiqueta); se dejan en una sola línea pero con el orden del original.

## Rediseño: estado de la imagen y hallazgos del logo de arranque

- Imagen `work/pack/ui_repack.bin` (no flasheada): reskin por reglas de 213 imágenes (`skin.py`), grupo del home, diálogos y Ajustes re-maquetados a filas de 64 px (`build_settings`), textos EN/ES reescritos en `lang.bin`. Ida y vuelta verificada (extract == árbol; solo cambia `appres`). Slice ROOTFS 0x284000–0xF64000 = 13.500.416 B, SHA-256 `1356568c4fa6d881b6d79360df130041d9324c71e62f41bd1d81b006cc11f500`.
- Logo de arranque (leído, sin probar): `res/stalogo0.bin` es un JPEG 800×480. El módulo `mixture` abre `stalogo%d.bin` (arranque) y `stologo%d.bin` (apagado) con un índice por fotograma; `sys_config.fex [mixture_para]` trae `startup_ani_total_frame = 5` y `startup_ani_inter_time = 100`. Hipótesis: una secuencia `stalogo0..N` con N fotogramas JPEG y el intervalo en ms permite el giro del logo; falta confirmar el significado de `startup_logo_type`/`app_config logo_type` y si el módulo reserva memoria para más de 5 fotogramas.
- Pendiente de ver en pantalla: `check` sin imagen de selección en la lista de pestañas, rollers de Hora/fecha, lista de idiomas (se rellena por código).

## Reglas del motor de interfaz (verificadas en la pantalla, 2026-12-13)

- **Imágenes a tamaño natural, recortadas por la caja del widget** (foto de la prueba v1): nunca se escalan. Regla: cada imagen mide exactamente lo que su caja; el build informa de cualquier discrepancia. Excepción: un `slider` centra su pista en vertical, solo debe coincidir el ancho.
- **El tipo de widget sale del prefijo de la clave JSON** (`button-001`, `backgd-004`…). Un prefijo desconocido cuelga el arranque (fallo real: `state-…`). El build rechaza tipos que no existan en los layouts de serie.
- **El escritorio necesita 3 páginas como mínimo**: la rutina de indicadores de `leopard.mod` (tabla de saltos en `0xe181710c`) pide `CSlidePage_getView(0/1/2)` y busca dentro con `CView_findControl` sin comprobar nulos. Con 2 páginas la pantalla se queda en la carga (pruebas v3 y v4). Los indicadores deben seguir en su página: 0 = `bgd/lbl Cpl/Aoa/Link Con`, 1 = `bgdFmOnoff lblFmtx bgd/lbl Bt/Usb Con`, 2 = `bgdSdCon lblSdCon`. El build lo comprueba (`check_desktop_pages`).
- Elementos ocultos con `visible: 0` y caja 1×1 fuera de pantalla: funcionan (barra superior en la prueba v2).
- Fondo de pantalla por defecto: `img/setting/bg0.jpg` (1024×600, JPEG baseline); miniaturas `small_bgN.png` 200×118.
- Ajustes, barra superior, menú desplegable, diálogos y textos nuevos arrancan y se ven en pantalla (prueba v2). Pestaña seleccionada: la imagen opaca tapaba la etiqueta; ahora es translúcida.
- Imagen candidata `work/pack/ui_repack.bin`, ROOTFS SHA-256 `4171ce2898a48df47f2ade147de35a87caa628157497da3a690e23e11b37628d` (sustituye al hash anterior, que colgaba).
- **Texto de la pestaña seleccionada**: `leopard.mod` lo pinta `#0055ff` y el resto `#ffffff` (cadenas fijas, `ui_tabhost set_check_lbl_color`). La imagen de selección tiene que ser clara.
- **Pestañas de Audio**: el código cambia a `img/audio/tab_*_sel.png` al seleccionar; no basta con `checkedimg` del layout.
- **Sobre el vídeo de CarPlay** la capa de interfaz se ve con los rellenos translúcidos lavados a blanco (fotos 2026-12-13): lo que flota sobre CarPlay (barra superior) va opaco.
- **Arranque**: `res/stalogo0..4.bin` (JPEG 800×480) son los 5 fotogramas de `startup_ani_total_frame` (100 ms cada uno). Más fotogramas o más tiempo exige tocar `sys_config.fex` en bootA (fuera de la ROOTFS): pendiente.
- **Carga de CarPlay**: la dibuja `carplay.mod` por código (cadena "Loading"), no hay layout ni imagen; cambiarla exige parchear el binario: pendiente.
- Imagen candidata actual: ver `contexto/tareas.md`.
- **Botones de multimedia** (`music`, `bt`, `explorer`, `audio`): son mosaicos opacos con brillo cian; la regla de "foto" los dejaba intactos. Se restilan siempre, salvo las ilustraciones (`icon`, `album`...).
- **Rueda de hora** (`roller`, `visiblecnt 3`, `linespace 16`): en la pantalla se ven 3 filas a ~38 px y la seleccionada es la del medio (centros a ~105, 145 y 183 px de la página); debajo de la tercera no pinta nada. Fondo y banda ajustados a esa medida.

## Auditoría de ajustes (2026-12-13, leído en el código y en `setting.bin` leído por FEL)
- `setting.bin` guarda bien (CRC correcto): Pantalla > Brillo 6 (`app0 +0x34`), fondo, pista en reproducción, etc. El fallo es de aplicación al arrancar, no de guardado.
- Secciones por app (offset en el archivo): 0=0x40, 1=0x140, 2=0x158, 3=0x2728, 4=0x275c, 5=0x2780, 6=0x283c, 7=0x27a4, 9=0x2864, 10=0x2884, 11=0x28a8, 13=0x2918; valores de fábrica en 0x2938.
- `app_config power_off_save_memory`: **0 = recordar**. Con 1, cada arranque llama a `FUN_e9219e54`, que restaura fábrica (`slot 0x40`) y aplica. No cambiar.
- Al arrancar solo se aplican retroiluminación (`+0x20`) y volumen. Brillo/contraste/tono/saturación de Pantalla (`+0x34..+0x40`, slots 0xb0/0xc0/0xd0/0xe0, `+0xb1` slot 0x120) no. El gancho anterior reaplicaba `+0x20`, no el campo que movía el propietario: por eso "nada".
- Gancho v2 (`scripts/hooks/applets_late_apply.S`): reaplica esos campos y la retroiluminación 3 veces tras 300 ticks. `build_ui.py` lo añade a `applets.axf`; tras empaquetar y extraer, las 6 secciones coinciden por dirección (el empaquetador renombra `.text2`). Imagen ROOTFS `501776ee…dff0`, grabada (102 bloques verificados) y **confirmada por el propietario el 2026-12-13: los ajustes de Pantalla se mantienen tras cortar la corriente**.
- Fecha: sin RTC con pila; el iPhone la fija al conectar. Restaurar la última hora guardada daría una hora falsa hasta conectar: pendiente de decisión.
- 20 fps: LVGL 8.3, temporizador de refresco a 20 ms (`lv_disp_drv_register`, `e182dda2 li a1,0x14`) y el bucle de la interfaz no duerme. Hipótesis: el límite es el coste de dibujo por CPU (mezcla alfa de imágenes grandes). Sin medir.
- **Reloj sin pila (decisión del propietario, 2026-12-13): restaurar la última hora.** El gancho guarda fecha y hora cada 5 min en `app0 +0x60` (u16 año, u8 mes, u8 día) y `+0x64` (u8 hora, minuto, segundo), los campos que usa la restauración de fábrica, y pide el guardado (`slot 0x10`). Al arrancar, si el reloj va por detrás de lo guardado, lo fija con `SetDate`/`SetTime` (`e9221968`/`e9221980`, syscalls `0x10000908`/`0x10000906`). Nunca guarda años anteriores a 2025. La hora queda retrasada lo que estuvo apagada hasta que el iPhone la corrige. Imagen ROOTFS `2efb6847…45ec`, sin probar.
- **Reloj: restaurar la última hora descartado (2026-12-13).** En la prueba volvía siempre a 01/02/2025 (el valor guardado en `+0x60`; no llegó a guardarse la hora nueva, causa sin aclarar) y el propietario prefiere no mostrar una hora con desfase. Se retira esa parte del gancho y se ocultan la fecha y el día de la barra superior y el reloj del salvapantallas. Imagen ROOTFS `62c9af63…11b4`.

## Fluidez de la interfaz (2026-12-13, leído en `leopard.mod`; sin medir en la pantalla)
- LVGL 8.3, color de 32 bits. Los tres temporizadores de LVGL (refresco de pantalla, lectura táctil y animaciones) se crean con 20 ms (`li a1,0x14` antes de `lv_timer_create` en `e182dda2`, `e182e056`, `e182e348`): objetivo de 50 fps.
- Bucle de la interfaz (`e181cf7c`): `lv_timer_handler()` y espera de 1 tick (`e181f3ee(1)`, 10 ms). No hay una espera de 50 ms.
- Caché de imágenes: 64 entradas (`lv_img_cache_set_size(0x40)` en `e182288a`); cada imagen se decodifica una vez.
- Conclusión: si va a ~20 fps, el límite es el coste de cada fotograma (dibujo por CPU de 800×480 a 32 bits, mezcla alfa y copia al framebuffer por una DDR2 de 16 bits), no un parámetro. Falta medirlo (vídeo a cámara lenta) y comparar con el diseño original.
- Medición con vídeo del propietario (2026-12-13, móvil a 30 fps, deslizando páginas del home): la imagen cambia en casi todos los fotogramas del movimiento, así que la interfaz dibuja al menos al ritmo de la cámara (~30 fps; el vídeo no permite ver más). Casi todos los fotogramas muestran una doble imagen (copia nítida y otra tenue desplazada): persistencia del panel LCD (respuesta lenta del píxel), no tirones de dibujo. El propietario confirma que el diseño original iba igual. Conclusión: la sensación de poca fluidez viene sobre todo del panel (hardware); no hay parámetro de software que la mejore. Se da por cerrado.

## Auditoría del audio de CarPlay (2026-12-13, leído en el código; ninguna hipótesis probada en la unidad)

Contexto nuevo: los 20 arranques sin fallo se hicieron en casa con fuente de enchufe; en el coche (USB de la radio o mechero, salida por cable AUX a la radio) ha fallado 2 de 3 veces.

Cadena de sonido leída:
- `desktop.mod` `FUN_e1f0ba86(on)` (slot `0x350`) es el único silenciador del sistema: pin `mute_io` PG12 (`sys_config [mute_para]`, `high_mute = 0`; `aux_mute_io` no está configurado, así que no actúa) y mensaje al micro auxiliar `0x83` (silenciar) / `0x84` (activar). Con `app0+0x58 == 0` (valor de esta unidad) el silencio es siempre el duro (pin + micro).
- `ba86(1)` solo activa si: volumen guardado (`app11[0]`, o `[1]` en llamada) distinto de 0, silencio de usuario `b7fc` apagado y modo de salida `app0+0xfc` fuera de {1,2,3}. Si no, vuelve a silenciar. En `setting.bin` (lectura del 13-12): `+0xfc = 0`, `+0x58 = 0`, volúmenes 18 y 25.
- Silencio de usuario `FUN_e1f09f7a` (slot `0xd30`): guarda el volumen y fija 0 con `c7d4`, que escribe ese 0 en `app11`, persistente desde el parche de la suma. El botón Silencio (`applets FUN_e92154f4`) alterna ese estado y llama `ba86(!muted)`: pulsarlo dos veces reenvía `0x84` y libera el pin.
- Volumen (`applets FUN_e9215254`): cambia el volumen sin llamar a `ba86(1)` salvo que el silencio de usuario estuviera activo. Por eso subir el volumen no despierta un silencio duro.
- Apertura del audio de CarPlay (`applets` caso init `e9220070`): abre `/dev/audio_play3` (`FUN_e9226dc0`) o `play6`, arranca `soft_vol`, y si la fuente no es `0x49` la fija por `b:\USER\AUX` ioctl 4. El resultado de la apertura no se comprueba. Si `play3` ya estaba abierto devuelve OK sin limpiar la marca de cierre `e924a928`; si falla, no reintenta. Con la marca a 1 `FUN_e9226f86` descarta todo el audio. El caso exit (`e92200f4`) solo cierra el dispositivo cuando su parámetro es 0.
- `carplay.mod`: el audio principal solo se entrega con `AudioSetEnable` (`+0x84`) a 1; MEDIA_STOP lo pone a 0 y un retardo lo reactiva (sin mapear del todo).
- Arranque (`applets FUN_e921af2e`): fija volumen, envía `0x82` al micro, fija la fuente (`slot 0xc68`, `0x49` o `0x40`) y no desilencia si `app0+0x58 == 0`; el sonido llega con el primer cambio de fuente (el parcheado). El gancho de ajustes de pantalla está en esta función pero solo toca pantalla y retroiluminación (`FUN_e1f0a186` no llama al silencio).

Hipótesis ordenadas (con la prueba que las separa):
- A. Silencio duro sin restaurar por un camino distinto del parcheado. Se arregla con Silencio dos veces.
- D. (Nueva, propia del coche) El micro auxiliar se reinicia por una caída de tensión (arranque del motor) y vuelve a su estado por defecto mientras el F133 sigue vivo: nadie le reenvía `0x84` ni la fuente. También se arregla con Silencio dos veces; se distingue de A arrancando el motor antes de encender la pantalla.
- B. Apertura de `play3` fallida o marca de cierre atascada en `applets.axf`. Solo afecta a CarPlay (el USB suena) y se arregla reconectando CarPlay.
- C. `AudioSetEnable` a 0 tras MEDIA_STOP en `carplay.mod`. Igual que B en las pruebas.
- Baja: el gancho de ajustes de pantalla (no toca audio) y la alimentación en sí (falla igual con dos fuentes).

Arreglos posibles según el resultado: A y D, un vigilante en el hilo del gancho que cada pocos segundos reafirme el estado (`ba86(1)` respeta sus propios bloqueos, y reenvía `0x84` y el pin); B, parche de `FUN_e9226dc0` para reintentar la apertura y limpiar la marca cuando el dispositivo ya está abierto; C, estudiar el reactivado en `carplay.mod`.
