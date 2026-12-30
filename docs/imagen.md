# La imagen de StudioAV-OS

Ubuntu 26.04 LTS mínimo, sin escritorio, de solo lectura. Parte de la técnica probada en RPG-Wall OS, que es un
producto aparte: no comparten marca, clave ni actualizaciones.

## Construir y probar

Hace falta `mkosi` 26 o posterior; las demás herramientas de construcción las descarga él.

```sh
imagen/construir.sh          # el paquete firmado: mkosi.output/studioav-os_VERSIÓN.studioav
imagen/construir-iso.sh      # la ISO que lo instala: mkosi.output/studioav-os_VERSIÓN.iso
imagen/prueba.py instalar    # la instala en una máquina virtual sin ventana, pulsando las teclas
imagen/prueba.py arrancar    # arranca lo instalado; después, prueba.py ssh ORDEN
imagen/prueba.py programa "candela --demo" foto.png   # abre un programa y le hace una foto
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

Arranca por UEFI, con Secure Boot desactivado, desde un USB o un DVD. Enseña si el hardware sirve antes de tocar
nada, pregunta el disco, la red y la contraseña de root, y pide escribir `SI` para borrar. Si el disco ya tiene
StudioAV-OS, ofrece actualizarlo conservando todo.

Para grabarla en un USB (**borra** el USB; `/dev/sdX` es el USB, no el disco del equipo):

```sh
sudo dd if=imagen/mkosi.output/studioav-os_VERSIÓN.iso of=/dev/sdX bs=4M conv=fsync status=progress
```

La etiqueta de la ISO es `STUDIOAV` y la de la partición de arranque instalada, `STUDIOAVEFI`: tienen que ser
distintas, porque el instalador busca su medio por la etiqueta.

## Actualizar

Con la ISO en un USB, o en marcha, como root:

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
| RPG-Wall | Chromium para las páginas web y Remmina para los escritorios remotos |

Todos corren con la cuenta `operador`, sin contraseña ni permisos de administrador. Lo suyo queda en su carpeta, en la
partición de datos, y las actualizaciones no lo tocan.

**Chromium** sale del repositorio de Linux Mint, porque en Ubuntu es un *snap*. `mkosi.sandbox/` limita ese
repositorio a ese paquete. Huella de su clave: `302F 0738 F465 C153 5761 F965 A661 6109 451B BBF2`.

## La sesión

Al encender sale la pantalla de inicio, con los cuatro programas, y una barra para cambiar de uno a otro. Las dos están
solo en el monitor del operador; los demás se quedan en negro hasta que un programa los usa.

| Pieza | Qué hace |
|---|---|
| `studioav-sesion.service` | Abre `labwc` en la consola 1 con la cuenta `operador`. Si no puede, sale `studioav-inicio`, una pantalla de texto con la red |
| `studioav-barra.service` (del usuario) | La pantalla de inicio, la barra y el apagado: `usr/libexec/studioav/barra` |
| `studioav-programa@NOMBRE.service` (del usuario) | Cada programa. Si se cae, se abre otra vez; tras cinco caídas en un minuto, se deja y se avisa |
| `usr/share/studioav/labwc/` | Las ventanas: maximizadas, en el monitor del operador y sin gestos de escritorio |

- **Monitores.** El del operador se cambia con «Usar otro monitor», en la pantalla de inicio, con los programas cerrados.
  RPG-Wall usa los que no son del operador ni salida de PixelSwitch; si no queda ninguno, abre en una ventana.
- **Lo que está en el aire no depende de la ventana.** El motor de PixelSwitch y el videowall siguen si se cierra o se cae
  su interfaz. Se apagan desde la pantalla de inicio.
- **Teclado.** Super+1 a Super+4, los programas; Super+0, Inicio; Alt+F4, cerrar.
- **Sin suspensión, salvapantallas ni avisos.** El botón del equipo solo apaga si se mantiene pulsado.
- **Por SSH,** como `operador`: `studioav-ir candela`. Con `studioav.consola1` en la línea del kernel, no se abre la
  sesión.

## Gráficas

Intel y AMD con Mesa. NVIDIA con el driver 620 de módulos abiertos: Turing (2018) y posteriores. El driver de NVIDIA
solo se carga si hay una NVIDIA (`71-studioav-nvidia.rules`).

## Sin incluir

- **Datapath:** la licencia de su driver no deja entregarlo a terceros sin permiso por escrito.
- **NDI:** su librería es propietaria. PixelSwitch la encuentra si se deja el SDK extraído en `/home/operador/ndi`.
- **DeckLink:** el driver y la librería de Blackmagic. El sistema es de solo lectura, así que no se pueden instalar
  después: habría que incluirlos en la imagen, y antes mirar su licencia.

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

Fase 3 (la sesión), probada en máquina virtual el mismo día con la 0.3.0, con uno y dos monitores:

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

**Sin probar:** un equipo real, gráficas de verdad (NVIDIA incluida), Stream Deck, MIDI, capturadoras,
sonido, actualizar con la ISO y la IP fija del instalador.
