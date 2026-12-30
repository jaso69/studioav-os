# StudioAV-OS

Distribución de Linux para auditorios y centros de control, sobre Ubuntu 26.04 LTS. **En desarrollo: todavía no hay
imagen que descargar.**

Web: https://studioav-os.com

| Carpeta | Qué es |
|---|---|
| `imagen/` | El sistema y su ISO de instalación ([docs/imagen.md](docs/imagen.md)) |
| `web/` | La web del proyecto: HTML y CSS, sin compilación |

## Web

Para verla en local, abrir `web/index.html`. Para publicarla en Vercel:

```sh
cd web
npx vercel link --project studioav-os   # solo la primera vez en cada equipo
npx vercel deploy --prod
```

Subir cambios a GitHub no la publica.

La tipografía es [Archivo](https://github.com/Omnibus-Type/Archivo), con licencia OFL (`web/fuentes/LICENSE-archivo.txt`).
