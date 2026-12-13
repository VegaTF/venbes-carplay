# Tareas

**Cerrado el 2026-12-13.** Instalado y comprobado en la pantalla: sonido de CarPlay, ajustes que se guardan y se aplican al arrancar, botón Guardar del micrófono y rediseño completo (incluidas Link, el menú sobre CarPlay, Bluetooth y la pantalla de conexión). Descartado: reloj (sin pila de RTC), tono (el controlador lo ignora) y más fps (límite del panel). Sin grabar: `patch_carplay.py`. Las fases de abajo quedan como registro.

## Fase 0 · Sin riesgo
- [x] Probar si "Interface setting" pide código de fábrica y qué contiene (código 888888; todas las interfaces activadas)
- [x] Listar y fotografiar las opciones exactas de Interface setting y de los demás submenús que abre 888888 (en `contenido.md`)
- [ ] Comprobar si los ajustes y la hora persisten tras apagar y encender
- [ ] Probar la recomendación del manual: Basic configuration > Restore settings, borrar la pantalla en el iPhone (Ajustes > Bluetooth y Ajustes > General > CarPlay) y emparejar de cero
- [ ] Abrir a mano el PDF de fotos internas de la ficha FCC del 7090P e identificar chips (F133, micro auxiliar, MFi, Wi-Fi)
- [x] Averiguar dónde se teclean los códigos de fábrica en esta unidad (Setting factory; los del otro modelo dan invalid)

## Fase 1 · Volcado de la flash (obligatorio antes de nada más)
- [ ] Confirmar cable USB-C a USB-A de datos y decidir el driver libusb para FEL en Windows (justificar antes de instalar)
- [x] Clonar `d1s-melis-tools` en `repos/` y revisar sus scripts antes de ejecutar nada (release v0.7.0 Windows, hash verificado)
- [x] Preparar la microSD con `sd_fel_switcher.bin` (escritura raw en PhysicalDrive2 desde PowerShell elevado, verificada)
- [x] Comprobar que la unidad entra en modo FEL (confirmado, driver WinUSB instalado)
- [ ] Retirar la SD y comprobar que la unidad vuelve al arranque normal
- [x] Volcar la flash y guardar el original sin tocar (`dumps/nor_16m_a.bin`, 16 MiB, validado con `dump_tool extract`; ver arquitectura.md)
- [ ] Copiar el volcado a dos sitios distintos y comprobar hashes

## Fase 2 · Análisis sin modificar nada
- [x] `dump_tool extract` y revisar `app_config.fex`, `sys_config.fex`, módulos de ROOTFS (primera pasada en arquitectura.md)
- [x] Buscar el micro auxiliar y la configuración de Bluetooth/audio; comparar con el HZ-B500 (localizado el vigilante del enlace CarPlay en carplay.mod, ver arquitectura.md)
- [x] Localizar el tope de reintentos (dos puntos, `e7a21e48` y `e7a21952`) y preparar la tabla de parche
- [ ] Verificar la unidad de 12000/20000 (no resuelta: callback `+0x60` de `desktop.mod`); un parche relativo vale igual en ms o en ticks
- [ ] Decisión explícita: ¿el fallo es del MCU (no tocable) o de Melis (tocable)?

## Fase 2b · Antes de cualquier escritura
- [ ] Herramienta de escritura de flash correcta para el chip `0x204018` (arreglar `xfel_spi_nor` o añadir el chip a `xfel` y compilarlo con clang), probada sin riesgo
- [x] Detección del chip y lectura completa con el `xfel` parcheado (diferencias solo en UDISK y fallos aleatorios del enlace; ver arquitectura.md)
- [x] Prueba de escritura en zona vacía (`0x200000`, 4 KiB) con lectura de verificación doble (superada, sin cambios netos en la flash)
- [x] Recuperación: la escritura verificada funciona; el original de boot0/bootA/ROOTFS coincide con la flash actual
- [ ] Decisión explícita go/no-go de la Fase 2 (el fallo es tocable en Melis: parche candidato = subir tiempos y reintentos)

## Fase 2c · Pipeline de parche
- [x] Script de parche con comprobación de bytes originales (`scripts/patch_carplay.py`)
- [x] Repaquetado fiel en contenido y diff exacto de 6 bytes (verificado offline)
- [ ] Escribir solo ROOTFS con el repaquetado SIN parche y comprobar que la pantalla arranca igual (primera escritura real en una partición de firmware)
- [ ] Escribir ROOTFS parcheado y probar el CarPlay varios arranques

## Fase 2d · Parche de sonido (candidato principal)
- [x] Localizar la fuga de silencio en el cambio de fuente (`desktop.mod`) y preparar `scripts/patch_desktop.py`, validado offline
- [x] Escribir ROOTFS parcheado (`work/pack/d_repack.bin`) con confirmación explícita del propietario; verificado por hash, dos lecturas completas
- [~] Probar unos 20 arranques con CarPlay (2026-12-12: 20 arranques, sin fallo de sonido; seguir observando unos días); si no falla ninguno, dar por bueno; si falla, reponer el original y pasar a la segunda hipótesis

## Fase 2e · Ajustes que no se guardan
- [x] Localizar la causa (CRC que cubre su propio campo) y preparar el parche, validado offline
- [x] Grabar `work/pack/e_repack.bin` (verificado por hash)
- [x] Comprobar que los ajustes persisten tras cortar la alimentación (2026-12-12: el brillo se guarda; confirmado el parche de la suma)
- [ ] El brillo guardado no se aplica al arrancar hasta que se toca el control
- [~] Setting factory > Microphone setting: el botón Guardar no se ve (fuera de la página); botón visible pero Guardar no guarda (la función parece no implementada; valores iniciales de una tabla estática en `leopard.mod`); pendiente decidir entre parchear los valores por defecto o implementar el guardado
- [ ] La fecha vuelve a 01/01/2024 hasta que el móvil la sincroniza (¿sin RTC con pila?)
- [ ] Ver si fecha y hora persisten; si no, investigar el RTC

## Fase 3 · Modificaciones pequeñas y reversibles (solo si la decisión de Fase 2 lo permite)
- [ ] Logo de arranque (código 112233, SD con carpeta `Logo`, sin tocar la imagen del firmware)
- [ ] Cambios de `Config.ini`, uno cada vez
- [ ] Repaquetado (`dump_tool pack` o `img_tool from-dump`) y `LTTF133.img` en `\Update\` de una SD FAT32, con alimentación estable

## Fase 4 · Interfaz y funciones (objetivo del propietario, sin definir)
- [ ] Pendiente: decidir qué se quiere mejorar (diseño de pantallas, nuevas opciones, ajustes de sonido, otras funciones). Preguntar al propietario antes de empezar; es estética y alcance suyos
- [ ] Inventariar lo modificable sin parchear código: `appres/layout`, `appres/img`, `appres/lang` en ROOTFS, `.data` de la interfaz (`data_renderer`), `app_config.fex`
- [ ] Probar un cambio mínimo y reversible (por ejemplo un texto o imagen) para validar la cadena completa: editar, repaquetar, instalar por SD
- [ ] Antes de la primera instalación: recordar que el volcado original existe en un solo sitio

## Sobre la marcha
- [ ] Confirmar si el USB-A admite FEL y si la microSD tiene prioridad de arranque
- [ ] Confirmar si el MCU V088 es el firmware de un micro tipo AB5301B
- [ ] Confirmar si la placa tiene un coprocesador MFi accesible por I2C

## Fase 5 · Rediseño de la interfaz (dirección C elegida el 2026-12-12)
- [x] Brief, preguntas y bocetos estáticos (home, dock, paneles, Ajustes, idioma, diálogo, arranque)
- [ ] Revisión del propietario de Ajustes y el resto de pantallas (Bluetooth, audio, USB, SD, calendario, calculadora, hora)
- [ ] Parte 1: barra superior y home (JSON + PNG + textos ES/EN)
- [ ] Parte 2: paneles de Brillo y Volumen y Ajustes
- [ ] Parte 3: resto de pantallas
- [ ] Logotipo de arranque y analizar si la barra puede animarse
- [ ] Deshacer el gancho de brillo en el primer flasheo de interfaz (partir de `work/pack/g_tree`)

### Pantallas del rediseño (84 layouts en `appres/layout`, agrupadas)
- [x] Núcleo (construido y revisado en el PC, sin grabar): `headbar`, `desktop`, `pullmenu`, `dialog/*`; falta `spinner_dlg`
- [ ] Grabar la imagen `ui_repack.bin` y comprobar en la pantalla (necesita confirmación del propietario)
- [ ] Ajustes: `setting/*` (19), `calibrate`
- [ ] Audio: `audio/*` (FM, AUX, teléfono, altavoz), `eq`, `eq_balance`, `videoin`
- [ ] Bluetooth: `bt/*` (marcador, agenda, registro, llamadas, música, ajustes, carga)
- [ ] USB y SD: `explorer/*`, `music`, `photo/*`, `movie/*`
- [ ] Calendario, calculadora (`calendar`, `calculator/*`), hora y fecha (`setting/time`)
- [ ] Link: `link/*`, `cpl/*`, `aoa/*`, `mir/*`
- [ ] Otros: `standby`, `update/fw_update`, menús de fábrica
- [x] Herramienta de vista previa (`scripts/ui/preview.py`)

- [x] Ajustes re-maquetado (pestañas 64 px, general/pantalla/salvapantallas/info/hora) y reskin por reglas de todas las imágenes stock; imagen `ui_repack.bin` compilada y verificada en PC.
- [ ] Revisar en pantalla (tras flasheo confirmado) y afinar: Audio, Bluetooth, USB/SD, Calendario, Calculadora, Link, logo de arranque animado.
