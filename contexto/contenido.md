# Contenido

## Público

Only me, in the car, with an iPhone; unit powered through USB-C.

## Síntoma

On power-on Bluetooth connects and audio plays. An intermediate "loading Bluetooth" screen appears between the native UI and CarPlay. Sometimes it hangs there; when CarPlay does appear it does not work: Bluetooth shows connected but no sound (plays briefly, then cuts). Current workaround: power-cycle several times.

Similar reports from other users in public comments of a sibling model's manual: Wi-Fi drops at ~90 s, freezes, settings not saved. A clue, not a confirmation.

## Dispositivo (confirmado en esta unidad)

| Dato | Valor |
|---|---|
| Marca | VENBES (Temu seller "VENBES Car Life"), 7" HD touch, ~48 EUR |
| Fabricante (pegatina) | Shenzhen Jingshirui Digital Technology Co., Ltd. |
| Lote / serie | Batch 202502P / Serial (not published). Only CE mark, no model code, no FCC ID |
| OS | Apr 16 2025 13:53:31 |
| APP | F133_PND_V002.03.13.003.03.001 |
| MCU | V088.157.83 |
| WIFI | D40L-250329 |
| BT MAC | locally administered address (does not identify the chip maker; not published) |
| Bluetooth name | BT_CAR_XXXXXX |

Side ports: USB-C (power), microSD, one USB-A, AV IN jack, AUDIO 3.5 mm jack.

Menus seen: Vehicle (Basic configuration with only "Restore settings"; Setting factory with Microphone setting, Touch learning, Interface setting, opens without a code), Equipment (display, wallpaper, screensaver), System (languages, time/date, information). Home has three tiles: Apple CarPlay, Android Auto, PhoneLink. No firmware update option in any visible menu.

## Modelo exacto: sin confirmar

- Temu manual names models 7023, 9003D, 7018, 7001C-D. Declares Bluetooth 5.0, Wi-Fi 2.4/5 GHz, 12-24 V.
- FCC: grantee 2A4WQ registered the 7090P (PND). Its test report lists ~21 model names (7090P, 7094P, 9001P, 9003D, 7001D...) sharing circuit and radio module. Bluetooth 5.0, printed antenna.
- A user cites "FCC ID 2A4WQ-7090P, Batch 202502P" and the batch matches this unit: an indication, not proof.
- The FCC internal-photos PDF could show the chips without opening the unit; the site blocks automated download, open it by hand.
- The Temu manual says firmware comes from support for the exact model. Ruled out by the owner.

## Menú de fábrica (código 888888, valores de fábrica de esta unidad)

Fotos en `contexto/referencias/menu-fabrica/` (ignoradas). Valores anotados antes de tocar nada, para poder restaurarlos.

Vehicle > Setting factory contiene tres entradas: Microphone setting, Touch learning, Interface setting.

**Interface setting** (interruptores, con botón `save`):

| Opción | Estado |
|---|---|
| Apple Carplay | ON |
| AndroidAuto | ON |
| PhoneLink | ON |
| Audio Output | ON |
| BT | ON |
| USB | ON |
| USB2 | OFF |
| SD | ON |
| AirPlay | ON |
| Wireless link | OFF |
| RearCamera | OFF |
| DVR | OFF |
| Calendar | ON |
| Calculator | ON |
| Time/date | ON |
| Basic configuration | ON |

**Microphone setting** (deslizadores): Mic 70, Radio 88, DVD 88, Media 88, BT music 90, AUX 85, IPOD 0, Ringtone 88, GPS 80, BT call 90.

**Touch learning**: aprendizaje de teclas del panel (Pre, Play, Next, Band, Vol+, Mute, Vol-, Return, Mode, Dial, Reject, TFT Off, Power, Disc, Menu, GPS, Enter, Default). No aporta al fallo.

### Observaciones (hipótesis, sin verificar)

- "Wireless link" OFF con CarPlay inalámbrico funcionando: probablemente no controla el CarPlay inalámbrico, pero no se sabe qué controla.
- IPOD gain a 0 es el único valor raro. El audio suena un momento antes de cortarse, así que no explica el síntoma por sí solo.
- La fecha del equipo es 01/01/2024: el reloj no se conserva entre arranques. Encaja con "ajustes que no se guardan" de los reportes de otros usuarios; falta comprobar si los ajustes sí persisten.
- No hay entradas de MCU, Update, Export ni Debug en este menú.

## Idiomas, tono, legal y SEO

Not applicable (personal project). Notes in English where they go into code or commits; context in the language already used.
