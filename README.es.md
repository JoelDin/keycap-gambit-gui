<div align="center">

# ♞ Keycap Gambit, ahora con ventana

**Un roguelike de mecanografía en el que tu teclado es la baraja.**
Escribe manos contra el reloj, acumula fichas × multi, monta switches en tus teclas, compra gadgets
absurdos y vence a ocho jefes. Luego aprende a escribir bien en la escuela, o escribe sin más.

[![tests](https://github.com/JoelDin/keycap-gambit-gui/actions/workflows/tests.yml/badge.svg)](https://github.com/JoelDin/keycap-gambit-gui/actions/workflows/tests.yml)
![Windows · macOS · Linux](https://img.shields.io/badge/Windows%20·%20macOS%20·%20Linux-e8b04b?labelColor=130f1c)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3d7bff?labelColor=130f1c)
![MIT](https://img.shields.io/badge/licencia-MIT-7cf2b0?labelColor=130f1c)

[English](README.md) · [Versión de terminal](https://github.com/JoelDin/keycap-gambit)

<a href="docs/trailer.mp4"><img src="docs/trailer.webp" alt="Tráiler: el menú, una mano escrita a toda velocidad, la puntuación sumando, un jefe, la tienda, el curso, un récord personal y el taller de teclados" width="800"></a>

<sub><a href="docs/trailer.mp4">▶ Ver el tráiler en calidad completa (MP4, 33 s)</a></sub>

</div>

**Juega ahora mismo en el navegador** (sin instalar nada):

<p align="center">
<a href="https://joeldin.github.io/keycap-gambit-gui/"><img src="https://img.shields.io/badge/▶%20Jugar%20en%20el%20navegador-e8b04b?style=for-the-badge&labelColor=130f1c&logo=googlechrome&logoColor=e8b04b" alt="Jugar en el navegador" height="44"></a>
</p>

<sub>Funciona en Chrome, Edge y Firefox en cualquier ordenador (Safari debería ir, pero no está probado). Tu progreso se guarda en el navegador. Para todos los efectos (shaders OpenGL), descárgalo aquí abajo.</sub>

**O descárgalo y juega** (no hace falta Python):

<p align="center">
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-portable.zip"><img src="https://img.shields.io/badge/Windows%20(sin%20l%C3%ADos%20de%20antivirus)-e8b04b?style=for-the-badge&labelColor=130f1c" alt="Windows portable"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-x64.zip"><img src="https://img.shields.io/badge/Windows%20.exe-c9a24a?style=for-the-badge&labelColor=130f1c" alt="Windows"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-arm64.zip"><img src="https://img.shields.io/badge/macOS%20Apple%20Silicon-f4e8cc?style=for-the-badge&labelColor=130f1c" alt="macOS Apple Silicon"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-x64.zip"><img src="https://img.shields.io/badge/macOS%20Intel-8d81a0?style=for-the-badge&labelColor=130f1c" alt="macOS Intel"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-linux-x64.tar.gz"><img src="https://img.shields.io/badge/Linux-7cf2b0?style=for-the-badge&labelColor=130f1c" alt="Linux"></a>
</p>

<sub>Todas las versiones en la <a href="https://github.com/JoelDin/keycap-gambit-gui/releases">página de Releases</a>. La primera vez el sistema pregunta una vez, porque el juego no está firmado con un certificado de pago: mira <a href="#descarga">cómo abrirlo</a>.</sub>

O, si tienes Python 3.9+ y [pipx](#con-python), desde una terminal:

```bash
pipx install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

<sub>En Windows, <a href="#con-python">usa esta línea</a>.</sub>

| ♠ Jugar | ✎ Aprender | ≋ Escribir sin parar | ⌨ Mi teclado |
|---|---|---|---|
| Un roguelike: ciegas, jefes, tienda, fichas × multi | 22 lecciones, dedo a dedo, con estrellas | Textos sin fin y tests, con récords | Móntalo y elige entre 49 sonidos reales de switches |

## ¿Qué es esto?

Keycap Gambit nació como juego de terminal. Esta es la misma partida en una ventana de verdad: la
trastienda de un casino para frikis de los teclados, impresa en risografía, con shaders de tinta
jaspeada, animaciones con muelle, un teclado mecánico dibujado que se ilumina al escribir y sonidos
reales de switches grabados.

Es **el mismo juego, no una copia**: usa las reglas de la versión de terminal y las dos comparten
el mismo archivo de guardado. Empieza una partida en la terminal y síguela en la ventana, en mitad
de la mano que estabas escribiendo.

<table>
<tr>
<td><img src="docs/menu.jpg" alt="Menú principal"></td>
<td><img src="docs/typing.jpg" alt="Escribiendo una mano"></td>
</tr>
<tr>
<td align="center"><b>Inicio</b>: cuatro cosas que hacer, cada una con tu progreso</td>
<td align="center"><b>Una mano</b>: tu teclado, tus switches y la siguiente tecla iluminada</td>
</tr>
</table>

## ♠ Jugar: el roguelike

Cada ronda es una **ciega** con una puntuación que superar. Tienes unas cuantas **manos**: cada mano
es una línea de palabras que escribes lo más rápido y limpio que puedas.

- Tu velocidad y tu precisión deciden la **jugada** (Tropiezo, Racha, Velocista, Impecable…
  Mecanógrafo Divino), que da las **fichas × multi** base.
- Los **switches** instalados en letras suman fichas, multi o dinero cada vez que escribes esa
  letra. Los de cristal se pueden romper.
- Los **gadgets** (un patito de goma, una taza de café, una bebida energética…) cambian las reglas.
- Supera la ciega, cobra, gasta en la **tienda** y enfréntate a un **jefe** al final de cada ante:
  sin retroceso, texto en espejo, niebla, todo en mayúsculas, contrarreloj…
- Supera el ante 8 para ganar y sigue en modo infinito si te atreves.

Pulsa **Esc → Guardar y salir al menú** cuando quieras: *Continuar partida* te deja en la misma letra.

<div align="center">
<img src="docs/scoring.gif" alt="Una mano puntuando: se imprime el tique, suben las fichas y el multi y el total cae sobre la puntuación" width="720">
</div>

<table>
<tr>
<td><img src="docs/boss.jpg" alt="Ciega de jefe"></td>
<td><img src="docs/shop.jpg" alt="La tienda"></td>
</tr>
<tr>
<td><img src="docs/scoring.jpg" alt="El tique de la puntuación"></td>
<td><img src="docs/victory.jpg" alt="Victoria"></td>
</tr>
</table>

## ✎ Aprender a escribir

Un curso de 22 lecciones dispuesto como un tablero: fila central, fila de arriba, fila de abajo y
después palabras y textos reales. Cada lección te enseña qué dedo usar en un teclado coloreado por
dedos y te da hasta tres estrellas.

## ≋ Escribir sin parar

Textos sin fin, tests por tiempo o por número de palabras, en español, inglés, portugués, francés,
alemán, italiano o gallego. Los resultados muestran ppm, precisión, velocidad bruta, constancia y
una pequeña gráfica, y cada récord personal se celebra como toca.

<table>
<tr>
<td><img src="docs/learn.jpg" alt="El curso de mecanografía"></td>
<td><img src="docs/free_result.jpg" alt="Resultados de un test con récord"></td>
</tr>
</table>

## ⌨ Mi teclado

Un único sitio para tu teclado:

- **Aspecto**: elige un teclado famoso o monta el tuyo (del 60 % al completo, temas de color, dibujo
  pixel art y leyendas para tu distribución, o teclas lisas sin letras).
- **Sonido**: 49 grabaciones reales de switches (lineales, táctiles, clicky, topre, buckling spring,
  máquina de escribir…). Pulsa Enter en *Switches* para ver la lista completa: cada uno suena al
  pasar por él, Enter lo elige y Esc deja el que tenías.
- **En la partida**: juega con tu teclado y su sonido, o con el clásico.

Escribe en cualquier momento en estas pantallas para oír el switch y ver bajar la tecla.

<div align="center">
<img src="docs/workshop.gif" alt="Mi teclado: cambiando modelos, colores y switches, y escribiendo" width="720">
</div>

<table>
<tr>
<td><img src="docs/workshop.jpg" alt="Mi teclado"></td>
<td><img src="docs/switches.jpg" alt="La lista completa de switches"></td>
</tr>
</table>

## Instalación

### Descarga

| Sistema | Archivo | Cómo abrirlo la primera vez |
|---|---|---|
| **Windows** 10/11 · **recomendado** | [`KeycapGambit-windows-portable.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-portable.zip) | Descomprime y haz doble clic en **`Instalar - Install.bat`**: crea los accesos directos en el escritorio y en el menú Inicio y aparece en Configuración → Aplicaciones (desde ahí se desinstala). O **`Jugar - Play.bat`** para jugar directamente desde un pen USB. Los únicos programas que lleva son `python.exe`/`pythonw.exe` oficiales, firmados por la Python Software Foundation, así que el antivirus no tiene de qué quejarse. Si Windows avisa al abrir el .bat: clic derecho en el .zip → Propiedades → **Desbloquear** antes de descomprimir. Para actualizar, ejecuta el instalador de la versión nueva: tu progreso se conserva. |
| **Windows** 10/11 · app única | [`KeycapGambit-windows-x64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-x64.zip) | Descomprime y abre `KeycapGambit\KeycapGambit.exe` (deja la carpeta `_internal` a su lado). Si sale «Windows protegió su PC»: **Más información → Ejecutar de todas formas**. Si el antivirus lo bloquea, es un falso positivo: Seguridad de Windows → Historial de protección → **Permitir**. |
| **macOS** M1–M4 | [`KeycapGambit-macos-arm64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-arm64.zip) | Descomprime, arrástralo a Aplicaciones y haz **clic derecho → Abrir → Abrir**. O Ajustes del Sistema → Privacidad y seguridad → **Abrir igualmente**. |
| **macOS** Intel | [`KeycapGambit-macos-x64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-x64.zip) | Igual. |
| **Linux** x64 | [`KeycapGambit-linux-x64.tar.gz`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-linux-x64.tar.gz) | `tar xzf KeycapGambit-linux-x64.tar.gz` y ejecuta `./KeycapGambit`. |

Va todo dentro: Python, los sonidos y las fuentes. Tu progreso se comparte con la
[versión de terminal](https://github.com/JoelDin/keycap-gambit).

### Con Python

Necesitas **Python 3.9 o superior**. Con [pipx](https://pipx.pypa.io), en macOS y Linux:

```bash
pipx install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

En **Windows**, instálalo con esta otra línea. Usa Python 3.14 para el juego, y lo descarga si no lo tienes,
porque una de las librerías todavía no está lista para Python 3.15 en Windows:

```powershell
pipx install --python 3.14 --fetch-python missing https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

<details>
<summary><b>Todavía no tengo pipx</b></summary>

| Sistema | Comandos |
|---|---|
| Windows | Instala [Python](https://www.python.org/downloads/), luego `py -m pip install --user pipx` y `py -m pipx ensurepath`, y abre otra terminal |
| macOS | `brew install pipx` y `pipx ensurepath`, y abre otra terminal |
| Fedora | `sudo dnf install pipx` |
| Debian, Ubuntu | `sudo apt install pipx` y `pipx ensurepath`, y abre otra terminal |

</details>

O con pip en un entorno virtual:

```bash
python -m pip install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

Con pipx, se actualiza con `pipx upgrade keycap-gambit-gui`. Con pip, repite la línea de instalación
añadiendo `--upgrade`.

**Como una aplicación normal, con su icono.** Después de instalarlo, ejecuta esto una vez:

```bash
keycap-gambit-gui --install-shortcut
```

| Sistema | Qué aparece |
|---|---|
| **Windows** | Accesos directos en el escritorio y en el menú Inicio (sin ventana de consola; puedes anclarlo a la barra de tareas) |
| **macOS** | *Keycap Gambit* en `~/Aplicaciones` (Launchpad, Spotlight, el Dock) y un alias en el escritorio |
| **Linux** | Una entrada en tu menú de aplicaciones (GNOME, KDE, rofi, wofi, fuzzel…); también en el escritorio si el tuyo muestra iconos |

Se mantienen al día solos: después de `pipx upgrade keycap-gambit-gui`, la siguiente vez que abres el
juego pone el icono, el nombre o el lanzador nuevos. Para quitarlos:
`keycap-gambit-gui --uninstall-shortcut` (antes de `pipx uninstall`).

Para instalar Python en **Windows**: descárgalo de [python.org](https://www.python.org/downloads/)
(marca *Add python.exe to PATH*) y luego instala pipx como se explica arriba. Por esta vía el antivirus no avisa: se usa el
lanzador estándar de Python, no un `.exe` empaquetado.

Funciona en **Windows, macOS y Linux**. Usa OpenGL 3.3 para los shaders. En equipos sin una GPU
utilizable (máquinas virtuales, escritorio remoto, portátiles muy viejos) se da cuenta solo y pasa
a un renderizador por software que se ve casi igual. Puedes forzarlo con `--soft`,
y cambiarlo cuando quieras en **Opciones → Shaders (OpenGL)**.

### Opciones

| Opción | Qué hace |
|---|---|
| `--lang es\|en\|pt\|fr\|gl` | idioma de la interfaz (la primera vez te lo pregunta) |
| `--fullscreen` / `--windowed` | empezar en pantalla completa o en ventana (F11 o Alt+Enter cambia) |
| `--soft` | renderizador por software, sin OpenGL |
| `--mute` | empezar sin sonido |
| `--seed N` | semilla fija para la partida |

Todo lo demás (volúmenes, calidad de efectos, filtro CRT, temblor de pantalla) está en **Opciones**.

### Controles

| Tecla | |
|---|---|
| escribir | escribe las palabras (con tildes y ñ) |
| Espacio | siguiente palabra |
| Retroceso / Ctrl+W | borra una letra / una palabra |
| Tab | descarta la mano (antes de empezar a escribir) |
| Esc | pausa / volver |
| flechas, Enter, ratón | menús |

## Guardado

El juego se guarda solo todo el rato, en el mismo archivo que la versión de terminal:

| Sistema | Archivo |
|---|---|
| Linux / macOS | `~/.local/share/keycap-gambit/save.json` |
| Windows | `%APPDATA%\keycap-gambit\save.json` |

Si alguna vez el juego falla, primero guarda tu partida y apunta lo que pasó en `gui-crash.log`,
en la misma carpeta.

## Créditos

- Juego, código y diseño: [JoelDin](https://github.com/JoelDin). Licencia MIT.
- Grabaciones de switches: mira los
  [créditos de sonido](https://github.com/JoelDin/keycap-gambit/blob/main/keycap_gambit/sounds/CREDITS.md)
  de la versión de terminal.
- Fuentes (SIL Open Font License): [Bungee](https://github.com/djrrb/Bungee) de David Jonathan Ross,
  [Jersey 10](https://fonts.google.com/specimen/Jersey+10) de Sarah Cadigan-Fried,
  [JetBrains Mono](https://www.jetbrains.com/lp/mono/) de JetBrains.
- Hecho con [pygame-ce](https://pyga.me) y [ModernGL](https://github.com/moderngl/moderngl).

Hecho por diversión, y para gente a la que le gustan los teclados un poco demasiado.

## Desarrollo

```bash
python -m pip install -e .
python -m unittest discover -s tests -t .   # sin ventana, SDL_VIDEODRIVER=dummy
python tools/smoke.py                       # todas las pantallas, los dos renderizadores
python -m keycap_gambit_gui.shots --list    # captura cualquier pantalla sin ventana
python tools/trailer.py clips && python tools/trailer_edit.py clips docs   # regenera el tráiler
```
