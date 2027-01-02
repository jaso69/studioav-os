# StudioAV-OS

Vídeo, luces, sonido y videowall en un solo equipo. Una distribución de Linux para auditorios y centros de control,
sobre Ubuntu 26.04 LTS.

**En desarrollo.** Hay una versión preliminar para probarlo en [studioav-os.com](https://studioav-os.com/#descargar).

![PixelSwitch 4K, la mesa de vídeo de StudioAV-OS](web/capturas/pixelswitch.webp)

## English

StudioAV-OS is a Linux distribution for auditoriums and control rooms, based on Ubuntu 26.04 LTS. It brings together a video
switcher, a DMX lighting console, a Dante audio routing matrix, room control from a tablet and a video wall on a single
computer. Everything is open source except RPG-Wall, which has its own license, and some manufacturers' components.

- **Status:** in development. There is a preview for testing, not for use at events: [download](https://studioav-os.com/en/#descargar).
- **More information and screenshots:** [studioav-os.com/en](https://studioav-os.com/en/)
- **Language:** the five programs are in English and Spanish. The installer, the desktop and the rest of this README are in Spanish only for now.

Issues in English are welcome.

## Programas

| Programa | Para qué |
|---|---|
| [PixelSwitch 4K](https://github.com/jaso69/PixelSwitch-4K) | Mesa de mezclas de vídeo |
| [Candela](https://github.com/jaso69/candela) | Mesa de luces DMX |
| [PatchRed](https://github.com/jaso69/dante-linux) | Matriz para redes de audio Dante |
| [Regidor](https://github.com/jaso69/regidor) | Control de sala desde una tablet |
| [RPG-Wall](https://www.rpg-wall.eu/) | Control de videowall, con licencia propia |

## El sistema

- De solo lectura, con dos copias: si una actualización no arranca bien, vuelve la anterior.
- Se actualiza sin internet, con un paquete firmado.
- La configuración y los archivos de cada equipo van aparte y no se tocan al actualizar.

Cómo se construye y se prueba la imagen: [docs/imagen.md](docs/imagen.md).

## Licencia

GPL-3.0 o posterior ([LICENSE](LICENSE)). Cada programa incluido en el sistema tiene la suya: están todas, con su código
fuente, en [studioav-os.com/codigo](https://studioav-os.com/codigo/).

## Contacto

[info@studioav-os.com](mailto:info@studioav-os.com)

Proyecto independiente, sin relación con Canonical ni Audinate. Ubuntu es una marca de Canonical; Dante, de Audinate.
