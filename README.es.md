# venbes-carplay

[English](README.md)

Herramientas y parches que arreglan y rediseñan el firmware de una pantalla barata de 7" con CarPlay inalámbrico vendida con la marca VENBES (Allwinner F133, Melis RTOS, interfaz LVGL 8.3). Aquí no hay firmware del fabricante: cada script trabaja sobre un volcado que sacas de tu propia unidad y se niega a parchear bytes que no reconoce.

> **Aviso.** Es un proyecto personal de ingeniería inversa, probado en una unidad con una versión de firmware. Flashear puede dejar la pantalla sin arrancar. Sigue solo si tienes un volcado completo y verificado de tu flash y la recuperación por FEL funcionando. Sin relación con Apple, Google, Allwinner ni el fabricante.

## La unidad

| Dato | Valor |
| --- | --- |
| Producto | Pantalla táctil de 7", CarPlay y Android Auto inalámbricos, Bluetooth, transmisor FM, AUX/USB/microSD |
| SoC | Allwinner F133 (RISC-V T-Head C906, 64 MB de DDR2 integrada) |
| Flash | SPI NOR de 16 MiB, JEDEC ID `0x204018` (no está en el `xfel` original) |
| Pantalla | 800×480, táctil capacitiva |
| Sistema | Melis RTOS; los módulos son código RV64 en contenedores ELF32 |
| Interfaz | LVGL 8.3, color de 32 bits, pantallas descritas con layouts JSON e imágenes PNG |
| Bluetooth y audio | Microcontrolador aparte (firmware MCU `V088.157.83`), no se modifica |
| Firmware objetivo | `F133_PND_V002.03.13.003.03.001` (en Ajustes > Información) |

Mapa de la flash: boot0, GPT, bootA (núcleo), ROOTFS en `0x284000`–`0xF64000` (apps, módulos, interfaz) y UDISK en `0xF70000` (ajustes y datos del móvil emparejado). Solo se escribe ROOTFS.

## Qué hace el firmware modificado

Arreglos

- **CarPlay ya no se queda mudo.** Si la fuente de audio cambiaba mientras otro cambio estaba en marcha, el amplificador se quedaba silenciado: el Bluetooth aparecía conectado pero no sonaba nada. El cambio de fuente de `desktop.mod` ahora siempre devuelve el sonido cuando nada lo impide.
- **Los ajustes se guardan.** La suma de comprobación del archivo de ajustes incluía su propio campo, así que nunca cuadraba y cada arranque volvía a los valores de fábrica. El rango está corregido en `desktop.mod`.
- **Los ajustes de pantalla se aplican al arrancar.** Brillo, contraste, saturación y retroiluminación se guardaban pero solo se aplicaban al tocar un control. Un pequeño gancho añadido a `applets.axf` los vuelve a aplicar unos segundos después del arranque.
- **Las ganancias del micrófono se pueden guardar.** En Setting factory > Microphone setting el botón Guardar quedaba fuera de la página de 800×480; ahora cabe.

Rediseño

- Interfaz oscura de estilo cristal con un único acento azul, redibujada para 800×480: inicio con una tarjeta grande de CarPlay, dock (brillo, volumen, Link, ajustes), panel desplegable, ajustes, teléfono y música Bluetooth, salida de audio, ecualizador, página Link, diálogos y el menú que aparece sobre CarPlay.
- Iconos de línea de un único juego SVG y controles opacos donde flotan sobre el vídeo de CarPlay.
- Animación de arranque y pantalla de conexión con tu propio logo (un PNG que pones tú y que nunca se sube).
- Unos 300 textos en inglés y español reescritos; el español de serie era traducción automática.
- Atrás e Inicio van arriba a la derecha, lejos de la barra lateral de CarPlay.
- El reloj está oculto (la unidad no tiene pila para el reloj, así que siempre marcaba mal) y el control de tono se quita (el controlador de pantalla lo ignora).

Preparado pero no instalado: `scripts/patch_carplay.py` alarga los tiempos de espera y reintentos de la conexión CarPlay. En la unidad de prueba bastó con el arreglo del sonido, así que nunca se grabó.

Medido, sin cambios: la interfaz ya apunta a 50 fps; el emborronado al deslizar viene del panel LCD lento, y el firmware de serie se comporta igual.

## Requisitos

- Windows con PowerShell. Python 3 con Pillow. LLVM (clang, ld.lld, llvm-objcopy) en `C:\Program Files\LLVM\bin`. La interfaz usa la fuente Microsoft YaHei que trae Windows.
- [d1s-melis-tools](https://github.com/Gamadril/d1s-melis-tools) v0.7.0 para Windows (`dump_tool`, `sd_fel_switcher.bin`).
- Código fuente de [xfel](https://github.com/xboot/xfel) 1.4.0 y [libusb](https://libusb.info) 1.0.30, compilados con el parche de `patches/` para que `xfel` reconozca este chip de flash.
- [Zadig](https://zadig.akeo.ie) para asociar el driver WinUSB al dispositivo en modo FEL (`1F3A:EFE8`).
- Una microSD y un cable de datos USB-C a USB-A.

El código de terceros va en `repos/` y todo lo generado en `work/` y `dumps/`; las tres carpetas están ignoradas por git.

## Pasos

1. **Modo FEL.** Escribe `sd_fel_switcher.bin` en la microSD a 8 KiB del inicio (escritura en bruto, no en una partición), métela y conecta el USB-A de la pantalla al PC. La primera vez, asocia WinUSB con Zadig.
2. **Compila xfel.** Aplica `patches/xfel-1.4.0-add-jedec-204018.patch` al código de xfel en `repos/xfel-src` y ejecuta `tools\build-xfel.ps1`. Compruébalo con `work\xfel-build\xfel.exe version`.
3. **Vuelca la flash dos veces.** `xfel.exe spinor read 0 16777216 dumps\nor_a.bin` y otra vez a `nor_b.bin`. El enlace FEL falla a veces: los dos SHA-256 tienen que coincidir. Guarda el volcado en dos sitios; es tu única vuelta atrás.
4. **Extrae.** `dump_tool extract dumps\nor_a.bin work\pack\g_tree`
5. **Aplica los parches binarios** a la ROOTFS extraída (`work\pack\g_tree\gpt.bin.out\2_ROOTFS.bin.out`):
   - `python -I scripts\patch_desktop.py <rootfs>\apps\desktop.mod <rootfs>\apps\desktop.mod`
   - `python -I scripts\patch_ui_mic.py <rootfs>`

   Los dos se detienen sin escribir si los bytes originales no son los del firmware indicado arriba.
6. **Genera la interfaz.** Pon tu logo en `work\ui\logo.png` (o define `UI_LOGO`) y ejecuta `python -B -I scripts\ui\build_ui.py`. Copia `g_tree` a `work\pack\ui_tree`, dibuja todas las imágenes, edita layouts y textos y añade el gancho de ajustes a `applets.axf`.
7. **Empaqueta.** `dump_tool pack work\pack\ui_tree work\pack\ui_repack.bin`
8. **Flashea ROOTFS.** `tools\flash-rootfs.ps1 -Image work\pack\ui_repack.bin -Baseline dumps\nor_a.bin`. Escribe solo los bloques de 64 KiB que cambian y acepta cada uno tras dos lecturas iguales.
9. Saca la microSD y apaga y enciende la pantalla.

**Volver al original:** `tools\flash-rootfs.ps1 -Image dumps\nor_a.bin -Baseline work\pack\ui_repack.bin` con la pantalla en modo FEL.

Vista previa de una pantalla en el PC sin flashear: `python -B -I scripts\ui\preview.py <appres> salida.png headbar/headbar.json,desktop/desktop.json --lang Spanish`.

## Estructura

- `scripts/patch_desktop.py`, `patch_ui_mic.py`, `patch_carplay.py`: parches de bytes que comprueban los originales.
- `scripts/build_applets_hook.py` y `scripts/hooks/`: el gancho que aplica los ajustes al arrancar (ensamblador RISC-V).
- `scripts/ui/`: generación de la interfaz (`build_ui.py`), dibujo de imágenes (`assets.py`, `skin.py`, `svgicons.py`, `icons.svg`), tokens de diseño (`theme.py`) y vista previa.
- `scripts/ghidra/`: scripts de Ghidra usados en el análisis.
- `tools/`: compilación de xfel y flasheo para Windows.
- `patches/`: el parche de xfel para el chip `0x204018`.
- `contexto/`: notas de trabajo en español e inglés (hallazgos, direcciones, decisiones).

## Créditos

- [Gamadril/d1s-melis-tools](https://github.com/Gamadril/d1s-melis-tools) y el [proyecto de Hackaday](https://hackaday.io/project/205793-reverse-engineering-f133d1s-device) sobre ingeniería inversa de equipos F133/D1s: formato de la flash, empaquetado MinFS, conmutador FEL.
- [xboot/xfel](https://github.com/xboot/xfel): la herramienta FEL que este proyecto parchea.
- [Ghidra](https://github.com/NationalSecurityAgency/ghidra), [LLVM](https://llvm.org), [libusb](https://libusb.info), [Zadig](https://zadig.akeo.ie) y [Pillow](https://python-pillow.org).

## Licencia

MIT, ver [LICENSE](LICENSE). CarPlay es una marca de Apple Inc. y Android Auto de Google LLC.
