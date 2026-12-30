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

## Gráficas

Intel y AMD con Mesa. NVIDIA con el driver 620 de módulos abiertos: Turing (2018) y posteriores. El driver de NVIDIA
solo se carga si hay una NVIDIA (`71-studioav-nvidia.rules`).

## Sin incluir

El driver de las capturadoras Datapath: su licencia no deja entregarlo a terceros sin permiso por escrito.

## Estado

Fase 1 (la base), probada en máquina virtual el 30 de diciembre de 2026 con las versiones 0.1.0 y 0.1.0.1:

- Instalación desde cero y arranque en 6,6 s, sin errores en el registro. Entra por SSH y rechaza una contraseña mala.
- Actualización en marcha, confirmada al arrancar, y vuelta a la anterior con `--volver`, conservando `/etc`, `/home` y el
  nombre del equipo.
- Un paquete manipulado se rechaza. Uno firmado con el sistema estropeado gasta sus tres intentos y vuelve la versión
  anterior, en 78 s.
- Corte de corriente a media actualización: arranca la de siempre.

**Sin probar:** un equipo real, gráficas de verdad (NVIDIA incluida), actualizar con la ISO y la IP fija del instalador.
