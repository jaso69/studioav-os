#!/usr/bin/env python3
"""Hace la página de cada programa (web/PROGRAMA/) y pone en la portada sus botones de descarga.

La versión, los ficheros y su tamaño salen de la última publicación de cada proyecto en GitHub: después de
publicar una versión nueva basta con volver a ejecutarlo. Necesita Pillow, para el tamaño de las capturas.

    paginas/generar.py                hace las páginas
    paginas/generar.py --comprobar    además, comprueba que cada descarga existe
"""
import html
import json
import pathlib
import re
import sys
import urllib.request

from PIL import Image

from programas import PROGRAMAS

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
e = html.escape


def pedir(url, metodo="GET"):
    return urllib.request.urlopen(urllib.request.Request(url, method=metodo, headers={"User-Agent": "studioav-os-web"}), timeout=20)


def publicada(repo):
    """La versión y los paquetes: {"deb": (dirección, MB), "rpm": …}."""
    datos = json.load(pedir(f"https://api.github.com/repos/jaso69/{repo}/releases/latest"))
    paquetes = {}
    for a in datos["assets"]:
        tipo = a["name"].rsplit(".", 1)[-1]
        if tipo in ("deb", "rpm"):
            paquetes[tipo] = (a["browser_download_url"], f"{a['size'] / 1e6:.1f}".replace(".", ","))
    if set(paquetes) != {"deb", "rpm"}:
        sys.exit(f"{repo}: a la última publicación le falta el .deb o el .rpm")
    return datos["tag_name"].removeprefix("v"), paquetes


def botones(p, paquetes):
    def uno(tipo, sistema):
        url, mb = paquetes[tipo]
        return f'<a class="boton" href="{e(url)}" aria-label="Descargar {e(p["nombre"])} para {sistema}, .{tipo}, {mb} MB">Descargar para {sistema}<small>.{tipo} · {mb} MB</small></a>'
    return f'<p class="botones">{uno("deb", "Ubuntu")}{uno("rpm", "Fedora")}</p>'


def captura(fichero, alt, clase="cap", primera=False):
    ancho, alto = Image.open(WEB / "capturas" / fichero).size
    carga = 'fetchpriority="high"' if primera else 'loading="lazy"'
    return f'<a class="{clase}" href="/capturas/{fichero}"><img src="/capturas/{fichero}" alt="{e(alt)}" width="{ancho}" height="{alto}" {carga}></a>'


def lista(pares):
    return "".join(f"<div><dt>{e(a)}</dt><dd>{b}</dd></div>" for a, b in pares)


def datos(p, version):
    """Los datos estructurados para los buscadores (schema.org)."""
    url = f"https://studioav-os.com/{p['id']}/"
    d = {
        "@context": "https://schema.org", "@type": "SoftwareApplication", "name": p["nombre"], "description": p["resumen"], "url": url,
        "applicationCategory": "MultimediaApplication", "operatingSystem": "Linux", "softwareVersion": version, "downloadUrl": url + "#descargar",
        "image": f"https://studioav-os.com/tarjetas/{p['id']}.jpg", "screenshot": f"https://studioav-os.com/capturas/{p['foto'][0]}",
        "license": "https://www.gnu.org/licenses/gpl-3.0.html", "isAccessibleForFree": True, "inLanguage": "es",
        "sameAs": f"https://github.com/jaso69/{p['repo']}", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
    }
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + "</script>"


def pagina(p, version, paquetes):
    deb, rpm = (paquetes[t][0].rsplit("/", 1)[-1] for t in ("deb", "rpm"))
    apartados = "".join(
        f'<article{" class=alta" if c.get("alta") else ""}>{captura(c["foto"], c["alt"], c.get("clase", "cap"))}<div class="ficha"><h2>{e(c["titulo"])}</h2>{"".join(f"<p>{t}</p>" for t in c["texto"])}</div></article>\n'
        for c in p["apartados"])
    otros = "".join(f'<a href="/{o["id"]}/">{e(o["nombre"])}</a>' for o in PROGRAMAS if o is not p) + '<a href="https://www.rpg-wall.eu/">RPG-Wall</a>'
    avisos = "".join(f"<p>{a}</p>" for a in p.get("avisos", []))
    return f"""<!DOCTYPE html>
<html lang="es">
<!-- La hace paginas/generar.py: los cambios, en paginas/programas.py -->
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(p["nombre"])} · {e(p["que"])} para Linux</title>
<meta name="description" content="{e(p["resumen"])}">
<meta property="og:title" content="{e(p["nombre"])} · {e(p["que"])} para Linux">
<meta property="og:description" content="{e(p["resumen"])}">
<meta property="og:type" content="website">
<meta property="og:url" content="https://studioav-os.com/{p["id"]}/">
<meta property="og:site_name" content="StudioAV-OS">
<meta property="og:locale" content="es_ES">
<meta property="og:image" content="https://studioav-os.com/tarjetas/{p["id"]}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(p["nombre"])}, {e(p["que"][0].lower() + p["que"][1:])} para Linux">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://studioav-os.com/{p["id"]}/">
<meta name="theme-color" content="#0c0d0f">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/iconos/studioav-os.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/fuentes/archivo.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/estilos.css">
{datos(p, version)}
</head>
<body>
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="banda">
  <a class="marca" href="/"><img src="/iconos/studioav-os.svg" alt="" width="30" height="30">StudioAV-OS</a>
  <nav aria-label="Principal"><a href="#funciones">Qué hace</a><a href="#detalles">Detalles</a><a href="#descargar">Descargar</a><a href="/#programas">Programas</a></nav>
</header>

<main id="contenido">
<section class="banda portada">
  <h1>{e(p["nombre"])} <span class="lema">{e(p["que"])} para Linux</span></h1>
  <div>
    <p>{p["entrada"]}</p>
    {botones(p, paquetes)}
    <p class="menor">Versión {version}. Software libre y gratuito.</p>
  </div>
</section>
<div class="banda">{captura(*p["foto"], clase=p.get("clase", "cap"), primera=True)}</div>

<section id="funciones" class="banda programas funciones">
{apartados}<p class="nota">Capturas reales del programa, con contenido de demostración.</p>
</section>

<section id="detalles" class="banda partida">
  <div><h2>En detalle</h2></div>
  <dl class="lista">{lista(p["detalles"])}</dl>
</section>

<section id="descargar" class="regidor"><div class="banda descarga">
  <div><h2>Descargar {e(p["nombre"])}</h2><p class="suave">Versión {version}, para equipos de 64 bits (x86_64).</p>{botones(p, paquetes)}</div>
  <div>
    <dl class="lista">{lista(p["sistemas"])}</dl>
    <p>Abre el fichero descargado con doble clic, o instálalo desde el terminal:</p>
    <pre><code>sudo apt install ~/Descargas/{e(deb)}</code></pre>
    <pre><code>sudo dnf install ~/Descargas/{e(rpm)}</code></pre>
    {avisos}
    <p>Licencia GPL-3.0. <a href="https://github.com/jaso69/{p["repo"]}">Código fuente</a> · <a href="https://github.com/jaso69/{p["repo"]}/issues">Avisar de un fallo</a></p>
  </div>
</div></section>
<nav class="banda otros" aria-label="Otros programas"><span>Otros programas</span>{otros}</nav>
</main>

<footer class="banda">
  <div><p class="correo"><a href="mailto:info@studioav-os.com">info@studioav-os.com</a></p><p><a href="/codigo/">Código fuente y licencias</a></p></div>
  <p>{p["marcas"]} Las demás marcas son de sus dueños.</p>
</footer>
</body>
</html>
"""


def main():
    portada = WEB / "index.html"
    inicio = portada.read_text(encoding="utf-8")
    enlaces = []
    for p in PROGRAMAS:
        version, paquetes = publicada(p["repo"])
        carpeta = WEB / p["id"]
        carpeta.mkdir(exist_ok=True)
        (carpeta / "index.html").write_text(pagina(p, version, paquetes), encoding="utf-8")
        marca = re.compile(rf'<!-- {p["id"]} -->.*?<!-- / -->', re.S)
        if len(marca.findall(inicio)) != 1:
            sys.exit(f'web/index.html: falta el sitio de los botones de {p["id"]}')
        nuevo = f'<!-- {p["id"]} -->{botones(p, paquetes)}<p class="mas"><a href="/{p["id"]}/">Todo sobre {e(p["nombre"])}</a></p><!-- / -->'
        inicio = marca.sub(lambda _: nuevo, inicio)
        enlaces += [u for u, _ in paquetes.values()]
        print(p["nombre"], version)
    portada.write_text(inicio, encoding="utf-8")
    if "--comprobar" in sys.argv:
        for u in enlaces:
            with pedir(u, "HEAD") as r:
                print(r.status, r.headers["Content-Length"], u.rsplit("/", 1)[-1])


main()
