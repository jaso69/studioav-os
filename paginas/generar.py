#!/usr/bin/env python3
"""Hace la página de cada programa (web/PROGRAMA/ y, en inglés, web/en/PROGRAMA/) y pone en las portadas sus botones de descarga.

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
from programas_en import en_ingles

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
e = html.escape

# Lo que es igual en todas las páginas, en cada idioma. «raiz» va delante de las direcciones
TEXTOS = {
    "es": dict(
        raiz="", local="es_ES", para="para Linux", coma=",", fuente="paginas/programas.py", otro="English",
        saltar="Saltar al contenido", principal="Principal", hace="Qué hace", detalles="Detalles", descargar="Descargar", programas="Programas",
        boton="Descargar para", nota="Capturas reales del programa, con contenido de demostración.", detalle="En detalle",
        version="Versión {}. Software libre y gratuito.", dos=("", " En español e inglés."), equipos="Versión {}, para equipos de 64 bits (x86_64).",
        abrir="Abre el fichero descargado con doble clic, o instálalo desde el terminal:", carpeta="Descargas",
        licencia="Licencia GPL-3.0.", codigo="Código fuente", fallo="Avisar de un fallo", otros="Otros programas",
        licencias="Código fuente y licencias", marcas="Las demás marcas son de sus dueños.", todo="Todo sobre"),
    "en": dict(
        raiz="/en", local="en_US", para="for Linux", coma=".", fuente="paginas/programas_en.py", otro="Español",
        saltar="Skip to content", principal="Main", hace="What it does", detalles="Details", descargar="Download", programas="Programs",
        boton="Download for", nota="Real screenshots of the program, with demo content. They show the Spanish interface.", detalle="In detail",
        version="Version {}. Free and open source.", dos=(" In Spanish only for now.", " In English and Spanish."), equipos="Version {}, for 64-bit computers (x86_64).",
        abrir="Double-click the downloaded file, or install it from the terminal:", carpeta="Downloads",
        licencia="GPL-3.0 license.", codigo="Source code", fallo="Report a problem", otros="Other programs",
        licencias="Source code and licenses (in Spanish)", marcas="All other trademarks belong to their owners.", todo="More about"),
}


def pedir(url, metodo="GET"):
    return urllib.request.urlopen(urllib.request.Request(url, method=metodo, headers={"User-Agent": "studioav-os-web"}), timeout=20)


def publicada(repo):
    """La versión y los paquetes: {"deb": (dirección, MB), "rpm": …}."""
    datos = json.load(pedir(f"https://api.github.com/repos/jaso69/{repo}/releases/latest"))
    paquetes = {}
    for a in datos["assets"]:
        tipo = a["name"].rsplit(".", 1)[-1]
        if tipo in ("deb", "rpm"):
            paquetes[tipo] = (a["browser_download_url"], f"{a['size'] / 1e6:.1f}")
    if set(paquetes) != {"deb", "rpm"}:
        sys.exit(f"{repo}: a la última publicación le falta el .deb o el .rpm")
    return datos["tag_name"].removeprefix("v"), paquetes


def botones(p, paquetes, t):
    def uno(tipo, sistema):
        url, mb = paquetes[tipo]
        mb = mb.replace(".", t["coma"])
        return f'<a class="boton" href="{e(url)}" aria-label="{t["descargar"]} {e(p["nombre"])} {t["boton"].split()[-1]} {sistema}, .{tipo}, {mb} MB">{t["boton"]} {sistema}<small>.{tipo} · {mb} MB</small></a>'
    return f'<p class="botones">{uno("deb", "Ubuntu")}{uno("rpm", "Fedora")}</p>'


def captura(fichero, alt, clase="cap", primera=False):
    ancho, alto = Image.open(WEB / "capturas" / fichero).size
    carga = 'fetchpriority="high"' if primera else 'loading="lazy"'
    return f'<a class="{clase}" href="/capturas/{fichero}"><img src="/capturas/{fichero}" alt="{e(alt)}" width="{ancho}" height="{alto}" {carga}></a>'


def lista(pares):
    return "".join(f"<div><dt>{e(a)}</dt><dd>{b}</dd></div>" for a, b in pares)


def alternativas(ruta):
    """La misma página en cada idioma, para los buscadores. Si no hay la de quien busca, la inglesa."""
    return "\n".join(f'<link rel="alternate" hreflang="{i}" href="https://studioav-os.com{r}{ruta}">' for i, r in (("es", ""), ("en", "/en"), ("x-default", "/en")))


def datos(p, version, idioma):
    """Los datos estructurados para los buscadores (schema.org)."""
    url = f"https://studioav-os.com{TEXTOS[idioma]['raiz']}/{p['id']}/"
    d = {
        "@context": "https://schema.org", "@type": "SoftwareApplication", "name": p["nombre"], "description": p["resumen"], "url": url,
        "applicationCategory": "MultimediaApplication", "operatingSystem": "Linux", "softwareVersion": version, "downloadUrl": url + "#descargar",
        "image": f"https://studioav-os.com/tarjetas{TEXTOS[idioma]['raiz']}/{p['id']}.jpg", "screenshot": f"https://studioav-os.com/capturas/{p['foto'][0]}",
        "license": "https://www.gnu.org/licenses/gpl-3.0.html", "isAccessibleForFree": True, "inLanguage": ["es", "en"] if p.get("dos_idiomas") else "es",  # el del programa, no el de la página
        "sameAs": f"https://github.com/jaso69/{p['repo']}", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
    }
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + "</script>"


def pagina(p, version, paquetes, idioma):
    t = TEXTOS[idioma]
    raiz = t["raiz"]
    contraria = TEXTOS["en" if idioma == "es" else "es"]
    que = f'{p["que"]} {t["para"]}'
    deb, rpm = (paquetes[x][0].rsplit("/", 1)[-1] for x in ("deb", "rpm"))
    apartados = "".join(
        f'<article{" class=alta" if c.get("alta") else ""}>{captura(c["foto"], c["alt"], c.get("clase", "cap"))}<div class="ficha"><h2>{e(c["titulo"])}</h2>{"".join(f"<p>{x}</p>" for x in c["texto"])}</div></article>\n'
        for c in p["apartados"])
    otros = "".join(f'<a href="{raiz}/{o["id"]}/">{e(o["nombre"])}</a>' for o in PROGRAMAS if o["id"] != p["id"]) + '<a href="https://www.rpg-wall.eu/">RPG-Wall</a>'
    avisos = "".join(f"<p>{a}</p>" for a in p.get("avisos", []))
    return f"""<!DOCTYPE html>
<html lang="{idioma}">
<!-- La hace paginas/generar.py: los cambios, en {t["fuente"]} -->
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(p["nombre"])} · {e(que)}</title>
<meta name="description" content="{e(p["resumen"])}">
<meta property="og:title" content="{e(p["nombre"])} · {e(que)}">
<meta property="og:description" content="{e(p["resumen"])}">
<meta property="og:type" content="website">
<meta property="og:url" content="https://studioav-os.com{raiz}/{p["id"]}/">
<meta property="og:site_name" content="StudioAV-OS">
<meta property="og:locale" content="{t["local"]}">
<meta property="og:image" content="https://studioav-os.com/tarjetas{raiz}/{p["id"]}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(p["nombre"])}, {e(que if que[1].isupper() else que[0].lower() + que[1:])}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://studioav-os.com{raiz}/{p["id"]}/">
{alternativas(f'/{p["id"]}/')}
<meta name="theme-color" content="#0c0d0f">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/iconos/studioav-os.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/fuentes/archivo.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/estilos.css">
{datos(p, version, idioma)}
</head>
<body>
<a class="saltar" href="#contenido">{t["saltar"]}</a>
<header class="banda">
  <a class="marca" href="{raiz}/"><img src="/iconos/studioav-os.svg" alt="" width="30" height="30">StudioAV-OS</a>
  <nav aria-label="{t["principal"]}"><a href="#funciones">{t["hace"]}</a><a href="#detalles">{t["detalles"]}</a><a href="#descargar">{t["descargar"]}</a><a href="{raiz}/#programas">{t["programas"]}</a><a href="{contraria["raiz"]}/{p["id"]}/" lang="{"en" if idioma == "es" else "es"}" hreflang="{"en" if idioma == "es" else "es"}">{t["otro"]}</a></nav>
</header>

<main id="contenido">
<section class="banda portada">
  <h1>{e(p["nombre"])} <span class="lema">{e(que)}</span></h1>
  <div>
    <p>{p["entrada"]}</p>
    {botones(p, paquetes, t)}
    <p class="menor">{t["version"].format(version)}{t["dos"][p.get("dos_idiomas", False)]}</p>
  </div>
</section>
<div class="banda">{captura(*p["foto"], clase=p.get("clase", "cap"), primera=True)}</div>

<section id="funciones" class="banda programas funciones">
{apartados}<p class="nota">{t["nota"]}</p>
</section>

<section id="detalles" class="banda partida">
  <div><h2>{t["detalle"]}</h2></div>
  <dl class="lista">{lista(p["detalles"])}</dl>
</section>

<section id="descargar" class="regidor"><div class="banda descarga">
  <div><h2>{t["descargar"]} {e(p["nombre"])}</h2><p class="suave">{t["equipos"].format(version)}{t["dos"][p.get("dos_idiomas", False)]}</p>{botones(p, paquetes, t)}</div>
  <div>
    <dl class="lista">{lista(p["sistemas"])}</dl>
    <p>{t["abrir"]}</p>
    <pre><code>sudo apt install ~/{t["carpeta"]}/{e(deb)}</code></pre>
    <pre><code>sudo dnf install ~/{t["carpeta"]}/{e(rpm)}</code></pre>
    {avisos}
    <p>{t["licencia"]} <a href="https://github.com/jaso69/{p["repo"]}">{t["codigo"]}</a> · <a href="https://github.com/jaso69/{p["repo"]}/issues">{t["fallo"]}</a></p>
  </div>
</div></section>
<nav class="banda otros" aria-label="{t["otros"]}"><span>{t["otros"]}</span>{otros}</nav>
</main>

<footer class="banda">
  <div><p class="correo"><a href="mailto:info@studioav-os.com">info@studioav-os.com</a></p><p><a href="/codigo/">{t["licencias"]}</a></p></div>
  <p>{p["marcas"]} {t["marcas"]}</p>
</footer>
</body>
</html>
"""


def main():
    portadas = {"es": WEB / "index.html", "en": WEB / "en/index.html"}
    inicios = {i: f.read_text(encoding="utf-8") for i, f in portadas.items()}
    enlaces = []
    for p in PROGRAMAS:
        version, paquetes = publicada(p["repo"])
        marca = re.compile(rf'<!-- {p["id"]} -->.*?<!-- / -->', re.S)
        for idioma, t in TEXTOS.items():
            q = p if idioma == "es" else en_ingles(p)
            carpeta = portadas[idioma].parent / p["id"]
            carpeta.mkdir(exist_ok=True)
            (carpeta / "index.html").write_text(pagina(q, version, paquetes, idioma), encoding="utf-8")
            if len(marca.findall(inicios[idioma])) != 1:
                sys.exit(f'{portadas[idioma]}: falta el sitio de los botones de {p["id"]}')
            nuevo = f'<!-- {p["id"]} -->{botones(q, paquetes, t)}<p class="mas"><a href="{t["raiz"]}/{p["id"]}/">{t["todo"]} {e(p["nombre"])}</a></p><!-- / -->'
            inicios[idioma] = marca.sub(lambda _: nuevo, inicios[idioma])
        enlaces += [u for u, _ in paquetes.values()]
        print(p["nombre"], version)
    for idioma, f in portadas.items():
        f.write_text(inicios[idioma], encoding="utf-8")
    if "--comprobar" in sys.argv:
        for u in enlaces:
            with pedir(u, "HEAD") as r:
                print(r.status, r.headers["Content-Length"], u.rsplit("/", 1)[-1])


main()
