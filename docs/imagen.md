# La imagen de StudioAV-OS

Ubuntu 26.04 LTS con escritorio KDE Plasma, de solo lectura. Parte de la técnica probada en RPG-Wall OS, que es un
producto aparte: no comparten marca, clave ni actualizaciones.

## Construir y probar

Hace falta `mkosi` 26 o posterior; las demás herramientas de construcción las descarga él.

```sh
imagen/construir.sh          # el paquete firmado: mkosi.output/studioav-os_VERSIÓN.studioav
imagen/construir-iso.sh      # la ISO que lo instala: mkosi.output/studioav-os_VERSIÓN.iso
imagen/prueba.py instalar    # la instala en una máquina virtual sin ventana, como lo haría una persona
imagen/prueba.py arrancar    # arranca lo instalado; después, prueba.py ssh ORDEN
imagen/prueba.py foto foto.png   # lo que se ve en pantalla
imagen/prueba.py cambios     # lleva mkosi.extra/usr a la máquina en marcha, sin construir otra imagen
imagen/probar.sh --instalar  # lo mismo a mano, en una ventana
```

La versión está en `imagen/VERSION`. `REVISION=1 imagen/construir.sh` hace la misma con el sistema al día (0.1.0.1).

mkosi va dentro de `unshare --map-auto`: sin eso, los archivos de la imagen quedan todos a nombre de root. Por eso la
caché no se puede borrar con `rm`: `cd imagen && mkosi -ff clean`.

## El disco

| Partición | Contenido |
|---|---|
| `studioav-esp` (1 GB) | systemd-boot y un `.efi` por versión instalada |
| `studioav_VERSIÓN` (8 GB) | El sistema, de solo lectura (erofs comprimido) |
| `_empty` (8 GB) | El hueco de la versión siguiente; se van turnando |
| `studioav-datos` (el resto) | Lo de este equipo. Ninguna actualización la toca |

Hacen falta 24 GB o más. Los datos se montan en el initrd (`imagen/initrd/`): `/var`, `/home`, `/root` y `/opt` están
enteros en esa partición, y `/etc` es el de la versión con los cambios del equipo por encima.

## La ISO

Arranca por UEFI, con Secure Boot desactivado, desde un USB o un DVD. La instalación es una ventana con pasos:

1. **Equipo:** si el hardware sirve, antes de tocar nada.
2. **Disco:** con su marca y tamaño. Si ya tiene StudioAV-OS, ofrece actualizarlo conservando todo.
3. **Red:** automática o con dirección fija.
4. **Nombre y contraseña** del equipo.
5. **Resumen,** con una casilla que hay que marcar para borrar el disco.

La ventana (`instalador/mkosi.extra/usr/libexec/studioav/ventana`) se dibuja con el procesador, así que no depende del
driver de la gráfica. Si aun así no se puede abrir, sale el instalador en modo texto, que también está en el menú de
arranque. Los dos graban con el mismo código (`grabar.sh`).

Para grabarla en un USB (**borra** el USB; `/dev/sdX` es el USB, no el disco del equipo):

```sh
sudo dd if=imagen/mkosi.output/studioav-os_VERSIÓN.iso of=/dev/sdX bs=4M conv=fsync status=progress
```

La etiqueta de la ISO es `STUDIOAV` y la de la partición de arranque instalada, `STUDIOAVEFI`: tienen que ser
distintas, porque el instalador busca su medio por la etiqueta. La ISO va además como partición 1
(`-partition_offset`): sin eso, el escritorio no abre el USB donde se graba.

## Actualizar

Con el equipo en marcha, desde la ventana **Actualizar StudioAV-OS** del menú: se conecta un USB y se pulsa
«Actualizar». Sirve el USB de instalación de la versión nueva o cualquiera con el archivo `.studioav`; también lo
encuentra en Descargas y el Escritorio, y se abre con doble clic. Desde ahí se vuelve además a la versión anterior. También
se puede arrancar con el USB de instalación.

La ventana es `usr/libexec/studioav/actualizador` y el trabajo lo hace `studioav-actualizar`. No pide contraseña a quien
está delante del equipo (`com.studioavos.actualizar.policy`): solo entran versiones firmadas y más nuevas. Por SSH, como
root:

```sh
studioav-actualizar ARCHIVO.studioav
studioav-actualizar --estado
studioav-actualizar --volver        # la versión anterior, desde el próximo arranque
```

Se escribe en el hueco libre y se comprueba antes de añadir su arranque. La versión nueva tiene tres intentos: si
`studioav-comprobar.service` no la da por buena, vuelve la anterior.

**La clave** que firma está en `~/.config/StudioAV-OS/actualizaciones.pem`, fuera del repositorio. **Hay que tener
copia en otro sitio**: sin ella, los equipos instalados no aceptan más actualizaciones.

## Los programas

La lista está en `imagen/programas`, con la versión exacta de cada uno. `construir.sh` copia los `.deb` de la carpeta
`dist/` de cada proyecto; si falta uno, no hay imagen. RPG-Wall no es de código abierto y necesita su licencia en cada
equipo: sin ella funciona en modo DEMO.

| Programa | Qué necesita del sistema |
|---|---|
| PixelSwitch 4K | Códecs de GStreamer, Vulkan, `avahi-daemon` para NDI, Stream Deck (`72-studioav-usb.rules`) |
| Candela | Interfaces DMX por USB (grupo `dialout`), MIDI (grupo `audio`) |
| PatchRed | Solo la red |
| RPG-Wall | Chromium o Firefox para las páginas web, `ffmpeg` y `poppler-utils` para cámaras y PDF, y Remmina para los escritorios remotos |
| Regidor | El puerto 80, para las tablets, y RS-232 (grupo `dialout`) |

Todos corren con la cuenta `operador`, sin contraseña ni permisos de administrador. Regidor es, además, tres servicios del
sistema con sus propias cuentas. Viene apagado (`00-studioav.preset`): se enciende al abrirlo por primera vez y desde
entonces arranca con el equipo, aunque nadie abra su ventana. Lo suyo queda en su carpeta, en la
partición de datos, y las actualizaciones no lo tocan.

**Los navegadores** salen de otros repositorios, porque en Ubuntu son *snaps*. `mkosi.sandbox/` los limita a esos paquetes.
El de fábrica es Chromium (`etc/xdg/mimeapps.list`).

| Navegador | Repositorio | Huella de su clave |
|---|---|---|
| Chromium | Linux Mint | `302F 0738 F465 C153 5761 F965 A661 6109 451B BBF2` |
| Firefox ESR | Mozilla | `35BA A0B3 3E9E B396 F59C A838 C0BA 5CE6 DC63 15A3` |

## El escritorio

Al encender sale el escritorio, KDE Plasma, sin pedir contraseña. Los cinco programas están en el escritorio, en la
barra y al abrir el menú. También hay gestor de ficheros, navegador, LibreOffice (Writer, Calc e Impress), visor de PDF y de
fotos, reproductor de vídeo y las Preferencias del sistema, donde se cambian los monitores, el sonido y la red.

| Pieza | Qué hace |
|---|---|
| `studioav-sesion.service` | Abre Plasma en la consola 1 con la cuenta `operador`. Si no puede, sale `studioav-inicio`, una pantalla de texto con la red |
| `studioav-abrir NOMBRE` | Lo que ejecutan los iconos: abre el programa o, si ya está abierto, trae su ventana |
| `studioav-programa@NOMBRE.service` (del usuario) | PixelSwitch, Candela y PatchRed. Si se caen, se abren otra vez; tras cinco caídas en un minuto, se dejan |
| `studioav-grabacion.service` (del usuario) | Al apagar, cierra antes la grabación de PixelSwitch |
| `etc/xdg/` | Los ajustes de fábrica de Plasma. Lo que cambie el operador queda en su carpeta |

- **Lo que está en el aire no depende de la ventana.** El motor de PixelSwitch sigue si se cierra o se cae su interfaz. Si se
  cae el escritorio entero, vuelve todo solo, pero la salida se corta unos segundos y la grabación en curso se pierde.
- **Las ventanas se abren en el monitor principal,** aunque el ratón esté en otro (`usr/share/kwin/scripts/studioav`).
- **Sin suspensión, bloqueo ni salvapantallas.** El botón del equipo solo apaga si se mantiene pulsado.
- **Sin contraseña** para la red, la hora, el nombre del equipo y los USB (`50-studioav.rules`), solo desde el propio
  equipo. Para lo demás hace falta la de administrador.
- **Las particiones del sistema** no salen en el gestor de ficheros.
- **Red:** NetworkManager. La dirección fija del instalador es la conexión `red-fija`.
- Con `studioav.consola1` en la línea del kernel, no se abre el escritorio.

## Gráficas

Intel y AMD con Mesa. NVIDIA con el driver 620 de módulos abiertos: Turing (2018) y posteriores. El driver de NVIDIA
solo se carga si hay una NVIDIA (`71-studioav-nvidia.rules`).

## Sin incluir

- **Datapath:** la licencia de su driver no deja entregarlo a terceros sin permiso por escrito.
- **NDI:** su librería es propietaria. PixelSwitch la encuentra si se deja el SDK extraído en `/home/operador/ndi`.
- **DeckLink:** el driver y la librería de Blackmagic. El sistema es de solo lectura, así que no se pueden instalar
  después: habría que incluirlos en la imagen, y antes mirar su licencia.

## Licencias y código fuente

Quien recibe la ISO tiene derecho al código de las versiones exactas que lleva. Con cada versión que se publique, después
de construir la imagen y la ISO:

```sh
imagen/licencias.py --comprobar
```

Rehace `web/codigo/index.html` a partir de los avisos de la propia imagen y comprueba los enlaces. Al cambiar la versión de
un programa nuestro hay que poner allí el enlace a su código. Los avisos quedan en la imagen, en `/usr/share/doc`, junto
con los de las bibliotecas de nuestros programas; la ISO y el sistema llevan una nota con la dirección de la página.

Los enlaces pueden dejar de funcionar, así que de cada versión publicada se guarda además una copia:

```sh
imagen/fuentes.py             # cuánto ocupa y si falta algo, sin descargar
imagen/fuentes.py CARPETA     # la descarga, o sigue donde se quedó (unos 14 GB)
```

Lleva el código de todos los paquetes, Chromium y Firefox incluidos, y nuestros programas con sus bibliotecas, menos RPG-Wall. Cada
archivo se comprueba con su suma; para repasarlos, `sha256sum -c --quiet SHA256SUMS` dentro de la carpeta.

## Estado

Fase 1 (la base), probada en máquina virtual el 30 de diciembre de 2026 con las versiones 0.1.0 y 0.1.0.1:

- Instalación desde cero y arranque en 6,6 s, sin errores en el registro. Entra por SSH y rechaza una contraseña mala.
- Actualización en marcha, confirmada al arrancar, y vuelta a la anterior con `--volver`, conservando `/etc`, `/home` y el
  nombre del equipo.
- Un paquete manipulado se rechaza. Uno firmado con el sistema estropeado gasta sus tres intentos y vuelve la versión
  anterior, en 78 s.
- Corte de corriente a media actualización: arranca la de siempre.

Fase 2 (los programas), probada en máquina virtual el mismo día con la 0.2.0:

- Los cuatro abren en `labwc` con la cuenta `operador`. PixelSwitch graba un MP4 correcto y Chromium abre páginas.
- `operador` escribe en una interfaz USB con chip FTDI, simulada, como las de DMX.
- Actualización de la 0.1.0.1 a la 0.2.0, conservando lo del equipo y añadiendo las cuentas de sistema nuevas.
- Con una interfaz FTDI conectada al arrancar, el registro dice que falta `usbserial.ko`: es el initrd, que no lo lleva.
  El sistema lo carga bien un segundo después.
- RPG-Wall no descodifica H.264 en la máquina virtual: es un fallo suyo ya conocido cuando no hay ninguna gráfica
  reconocida.

Fase 3 (una pantalla de inicio propia, sustituida en la 0.4.0 por el escritorio), probada en máquina virtual el mismo día con la 0.3.0, con uno y dos monitores:

- Arranque hasta la pantalla de inicio en unos 7 s. Ocho reinicios seguidos de la sesión, ocho veces en menos de un
  segundo.
- Los cuatro programas, el cambio de uno a otro con ratón y teclado, y los diálogos de abrir archivo.
- PixelSwitch y RPG-Wall, cada uno a pantalla completa en el segundo monitor con el operador en el primero. En RPG-Wall,
  con la distribución escrita a mano: no reconoce la gráfica de la máquina virtual.
- Caídas de Candela, de la interfaz de PixelSwitch y de `labwc`: vuelve todo solo. Si se cae la interfaz de PixelSwitch,
  su motor no se corta; si se cae `labwc`, sí, y la grabación en curso se pierde.
- Apagar con una grabación en marcha: el vídeo queda completo. Lo cierra la barra antes de que se apague el equipo.
- Sin gráfica utilizable, la pantalla de texto.
- Actualización de la 0.2.0 a la 0.3.0, conservando lo del equipo.

El escritorio y el instalador gráfico, probados en máquina virtual el mismo día con la 0.4.0, con uno y dos monitores:

- Instalación desde cero en un minuto, con red automática y con dirección fija. Actualización de la 0.3.0 desde la ventana
  del instalador y en marcha, conservando nombre y ficheros. El modo texto entra solo si la ventana falla.
- Los cuatro programas desde la barra y el menú, el diálogo de abrir en español, y los ajustes de monitores, sonido, red
  y hora. Red, hora y nombre se cambian sin contraseña.
- Las ventanas se abren en el monitor principal; la salida de PixelSwitch llena el segundo. RPG-Wall, solo en una ventana:
  no reconoce el monitor de la máquina virtual.
- Apagar con una grabación en marcha, desde el menú y por SSH: el vídeo queda completo.
- Reinicios y caídas de la sesión, de KWin y de Plasma, también a medio arrancar: vuelve solo en menos de 9 s.
- Caída de Candela: se reabre.

**Sin probar:** un equipo real, gráficas de verdad (NVIDIA incluida), pantallas táctiles y 4K, Stream Deck, MIDI,
capturadoras y sonido.

La ventana de actualización, probada en máquina virtual el mismo día con la 0.5.0 y la 0.5.0.1:

- Actualización desde un USB con el archivo y desde el USB de instalación, sin contraseña, en medio minuto. Reinicio
  desde la ventana, versión nueva confirmada y vuelta a la anterior.
- Archivo dañado, archivo falso, versión repetida y USB quitado a mitad: lo explica y el equipo sigue con su versión.
- No se deja cerrar a mitad.

Regidor, probado en máquina virtual el 31 de diciembre de 2026 con la 0.6.0:

- Instalación desde cero: viene apagado y se abre desde su icono, sin contraseña. Un mando abierto desde fuera de la máquina
  maneja un monitor y una cámara simulados. Al reiniciar arranca solo, con lo que se había configurado.
- Actualización de la 0.5.2: aparecen su icono y sus cuentas de sistema, y no vuelve un icono que se había quitado.
- Sin `xdg-desktop-portal-gtk`, su ventana salía en blanco: los programas GTK recibían una escala de letra de 0.

La 0.6.1 lleva PixelSwitch 0.17.0 y Candela 0.3.1. Probada en máquina virtual el mismo día: instalación desde cero, y
actualización de la 0.6.0 conservando las entradas, los rótulos y un preset de PixelSwitch y un espectáculo de Candela.

La 0.6.2 lleva Regidor 0.18.0, con la matriz entera. Probada en máquina virtual el 1 de enero de 2027: instalación desde
cero, abriendo todos los programas menos RPG-Wall, y actualización de la 0.6.1 conservando los equipos, un mando y su tablet
ya conectada. El mando, hecho con un botón por cruce, se pasa a matriz y maneja una Kramer de 16×16 simulada.

La 0.6.3 lleva Regidor 0.18.2, con «Tapar imagen» dentro de la matriz. Probada en máquina virtual el mismo día: instalación
desde cero, abriendo los cinco programas, y actualización de la 0.6.2 conservando el equipo, el mando y su tablet. El mando, con
32 botones sueltos de tapar, se pasa al bloque nuevo y maneja una Extron de 16 salidas simulada.

La 0.7.0 lleva los cinco programas en español y en inglés (PixelSwitch 0.18.1, Candela 0.4.0, PatchRed 0.2.0, Regidor 0.19.0 y
RPG-Wall 0.1.37), y añade Firefox y LibreOffice. Probada en máquina virtual el 2 de enero de 2027: instalación desde cero, abriendo los
cinco programas en inglés y un documento de cada tipo de Office; en RPG-Wall, a la vez, una página con Chromium, otra con Firefox y un
escritorio remoto VNC. Actualización de la 0.6.3 conservando lo de Regidor y Candela, los ficheros y el nombre del equipo. La ISO
pasa de 4 GB: hace falta un USB de 8.

La 0.7.1 lleva Regidor 0.20.0, que graba presets manteniendo pulsado el botón. Probada en máquina virtual el mismo día: instalación
desde cero, abriendo los cinco programas, y actualización de la 0.7.0 conservando la mesa, el mando, su tablet y los ficheros. En los
dos casos, la orden de grabar que envía la tablet guarda una escena en una Midas M32R simulada, con su nombre y su nota.
