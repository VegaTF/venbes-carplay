# Diseño

Rediseño de la interfaz del dispositivo (pantalla 800×480). Decidido con el propietario el 2026-12-12 sobre bocetos estáticos (los bocetos viven en `contexto/bocetos/`, ignorados).

## Dirección elegida: C "Foco"
- Estilo: CarPlay oscuro con cristal, moderno. Fondo negro azulado (#07090D a #0D1117) con un resplandor azul arriba a la izquierda; acento azul eléctrico #0A84FF solo en el objetivo principal, el control activo y el indicador de página.
- Cristal sin desenfoque real: relleno blanco translúcido 4–12 %, borde de 1 px y borde superior más claro, radios 24–32 px. Se dibuja como PNG.
- Barra superior: atrás e inicio a la izquierda (zona táctil 64×64 px cada una), hora y fecha en UNA línea a la derecha ("21:07 sáb 12 dic"). Sin iconos de estado en medio.
- Página 1: CarPlay como bloque grande azul, Android Auto como bloque cristal más pequeño. Los títulos grandes van como PNG (nombres de marca iguales en ambos idiomas).
- Página 2: menú de apps de 4×2 con Ajustes primero (Ajustes, Salida audio, Bluetooth, USB, Tarjeta SD, Calendario, Calculadora, Hora y fecha). Fondos de icono oscuros.
- Dock inferior de 4 botones redondos de 64 px: Brillo, Volumen, Link, Ajustes. Sustituye al raíl izquierdo.
- Brillo y Volumen abren un panel de cristal sobre el dock con deslizador grande y valor.
- Ajustes: lista de pestañas a la izquierda (64 px por fila, con desplazamiento) y panel de contenido; filas de 64 px; interruptores con texto Sí/No.
- Puntos de página: centrados en la barra superior (decidido el 2026-12-12; antes estaban sobre el dock y quedaban raros).
- Barra superior desplegada: ya existe en el sistema (`pullmenu`). Se conserva con sus piezas reales: cinco accesos (pantalla apagada, Bluetooth, fondo, silencio, audio), brillo y tira de música (anterior, reproducir, siguiente); solo cambia el aspecto. Barra y panel son una sola superficie, sin corte visible, y el panel baja animado (ease-out al abrir, ease-in al cerrar). Pendiente comprobar el gesto que lo abre y si se puede animar: los layouts traen `inffect` y `outeffect` (hoy 0) y no se sabe qué valores admiten.
- Idiomas: solo español e inglés.
- Arranque y carga de CarPlay/Android Auto: logotipo propio (blanco) girando en horizontal con ease-in-out (giro de 1,1 s y pausa, ciclo de 4 s) y barra de carga azul; en la carga de CarPlay o Android Auto lleva un texto debajo. El giro 3D real solo sería posible como secuencia de imágenes; sin comprobar.

## Límites técnicos (sin tocar código)
- Una sola fuente (Microsoft YaHei, `font20_msyh.sft`), un tamaño (20 px) y un grosor para todo el texto dinámico. Sin tamaños ni pesos en los JSON.
- Se puede mover, ocultar, redimensionar y recolorear elementos existentes y cambiar PNG; no hay desenfoque real ni botones con comportamiento nuevo.
- Animación fluida: solo la que ya ofrece el sistema (deslizar de páginas). La del arranque está sin analizar: Pendiente comprobar el módulo del logo.

## Pendiente
- Textos reales en `lang.bin` (los de los bocetos son provisionales).
- Logos de CarPlay y Android Auto: reutilizar los glifos blancos de `img/desktop/cpl.png` y `aoa.png` del propio dispositivo (extraer el blanco sobre transparente); no inventar versiones.

## Alcance
El rediseño aplica a TODAS las pantallas (decidido el 2026-12-12): home, barra superior, panel desplegado, dock y sus paneles, Ajustes, Salida de audio (FM/AUX), Bluetooth (llamadas, marcador, agenda, registro, música, ajustes), USB y SD (explorador, música, vídeo, foto), Calendario, Calculadora, Hora y fecha, Link/CarPlay/Android Auto (pasos de conexión), avisos y diálogos, salvapantallas, actualización y menús de fábrica.

## Movimiento
Todo debe lucir dinámico y profesional, con animaciones con propósito. Cada animación se marca como viable o sin comprobar: sin código solo cuentan las que ya ofrece el sistema (deslizar páginas, pulsación de botones `clickeffect`, efectos de página `inffect`/`outeffect` por probar).

## Cambio forzado por el firmware (2026-12-13)

- El home pasa de 2 a 3 páginas: el código de serie exige 3 (ver `arquitectura.md`). Página 1: CarPlay y Android Auto. Página 2: Ajustes, Salida de audio, Bluetooth, USB. Página 3: Tarjeta SD, Calendario, Calculadora, Hora y fecha. Teselas de 168×136 en una fila alineada con los botones del dock; 3 puntos de página.
- Fondo por defecto: casi negro con halo azul suave (sustituye la textura con ruido de serie).
