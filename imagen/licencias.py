#!/usr/bin/env python3
"""La lista de licencias y del código fuente de una versión: la página web/codigo/.

  imagen/licencias.py               la versión de imagen/VERSION, ya construida (imagen y ISO)
  imagen/licencias.py --comprobar   además, comprueba que cada enlace existe (1 o 2 minutos)

Lee los paquetes y sus avisos de la propia imagen y del instalador. Hay que ejecutarlo con cada versión que
se publique, justo después de construirla. Necesita erofsfuse, zstd y cpio.
"""
import collections, concurrent.futures, html, os, re, subprocess, sys, tarfile, tempfile, urllib.error, urllib.parse, urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "mkosi.output"
PAGINA = AQUI.parent / "web/codigo/index.html"
GITHUB = "https://github.com/jaso69/"
# Los nuestros: nombre, versión y su código en esa versión.
NUESTROS = {
    "pixelswitch": ("PixelSwitch 4K", "0.18.1", GITHUB + "PixelSwitch-4K/tree/v0.18.1"),
    "candela": ("Candela", "0.4.0", GITHUB + "candela/tree/v0.4.0"),
    "patchred": ("PatchRed", "0.2.0", GITHUB + "dante-linux/tree/v0.2.0"),
    "regidor": ("Regidor", "0.19.0", GITHUB + "regidor/tree/v0.19.0"),
}
# Sin código fuente completo: se reparten tal como los da el fabricante, con sus condiciones.
CERRADOS = r"nvidia-graphics-drivers|linux-restricted|.*-microcode$|linux-firmware"


def paquetes(status):
    """Los paquetes instalados: (fuente, versión) y nombre."""
    for b in status.strip().split("\n\n"):
        f = dict(re.findall(r"^(\S+): (.*)$", b, re.M))
        if "installed" not in f.get("Status", "").split():
            continue
        m = re.match(r"(\S+)(?: \((.*)\))?", f.get("Source", f["Package"]))
        fuente = "firefox-esr" if m[1].startswith("firefox-esr") else m[1]  # sus idiomas salen del mismo código
        yield (fuente, m[2] or f["Version"]), f["Package"]


NOMBRES = {"expat": "MIT", "apache-2": "Apache-2.0", "x11": "MIT", "mit/x11": "MIT", "psf": "PSF-2.0", "public-domain": "dominio público"}


def corta(l):
    l = re.sub(r"\s+", " ", l.strip().rstrip(",;."))
    l = re.sub(r"^((?:L|A)?GPL)[- ]?v?(\d)", r"\1-\2", l)
    l = re.sub(r"^((?:L|A)?GPL-\d)\.0", r"\1", l).replace("-or-later", "+").replace("-only", "").replace("-Clause", "-clause")
    return NOMBRES.get(l.lower(), l)


def licencias(aviso):
    """Los nombres de las licencias de un aviso «copyright», la principal primero."""
    if re.search(r"^Format(-Specification)?:", aviso, re.M | re.I):
        todas = []
        general = re.search(r"^Files: *\*[ \t]*\n(?:(?!Files:|License:).*\n)*License: *(\S.*)$", aviso, re.M)
        for l in ([general[1]] if general else []) + re.findall(r"^License: *(\S.*)$", aviso, re.M):
            trozos = [corta(x) for x in re.split(r",? +(?:and/or|and|or) +|, *| *[|&/] *", l)]
            todas += [x for x in trozos if re.fullmatch(r"[A-Za-z][\w.+~-]*( with [\w.+ -]{1,40})?|dominio público", x)]
        if todas:
            return todas
    r = [corta(x) for x in re.findall(r"/usr/share/common-licenses/([A-Za-z]+(?:-\d(?:\.\d)?)?)", aviso)]
    if re.search(r"Permission\s+(is\s+hereby\s+granted,\s+free|to\s+use,\s+copy,\s+modify)", aviso):
        r.append("MIT")
    if re.search(r"Redistribution\s+and\s+use\s+in\s+source\s+and\s+binary", aviso):
        r.append("BSD")
    if "PYTHON SOFTWARE FOUNDATION LICENSE" in aviso:
        r.insert(0, "PSF-2.0")
    if re.search(r"Info-ZIP\s+license", aviso, re.I):
        r.insert(0, "Info-ZIP")
    return r


def enlace(fuente, version):
    if fuente == "chromium":
        return f"https://commondatastorage.googleapis.com/chromium-browser-official/chromium-{version.split('~')[0]}.tar.xz"
    if fuente == "firefox-esr":
        v = version.split("~")[0]
        return f"https://archive.mozilla.org/pub/firefox/releases/{v}/source/firefox-{v}.source.tar.xz"
    return f"https://launchpad.net/ubuntu/+source/{fuente}/{urllib.parse.quote(version, safe=':~+.-')}"


def existe(url):
    for intento in range(3):
        try:
            p = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "comprobar-enlaces"})
            return urllib.request.urlopen(p, timeout=30).status == 200
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
        except OSError:
            pass
    return False


def reunir(version):
    """{(fuente, versión): (paquetes, licencias)} de todo lo que va en la ISO."""
    r = collections.defaultdict(lambda: (set(), []))

    def sumar(raiz, solo=None):
        for clave, nombre in paquetes((raiz / "var/lib/dpkg/status").read_text()):
            if solo and clave[0] != solo:
                continue
            nombres, avisos = r[clave]
            nombres.add(nombre)
            aviso = raiz / "usr/share/doc" / nombre / "copyright"
            if nombre == "chromium":  # su aviso, de Linux Mint, es el de otro programa
                avisos += ["BSD-3-clause", "LGPL-2.1+", "MIT", "Apache-2.0"]
            elif nombre.startswith("firefox-esr"):
                avisos.append("MPL-2.0")
            elif aviso.exists():
                avisos += licencias(aviso.read_text(errors="replace"))

    paquete = SALIDA / f"studioav-os_{version}.studioav"
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "raiz").mkdir()
        with tarfile.open(paquete) as tar:
            donde = tar.getmember("raiz.erofs").offset_data
        subprocess.run(["erofsfuse", f"--offset={donde}", paquete, t / "raiz"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            sumar(t / "raiz")
        finally:
            subprocess.run(["fusermount3", "-u", t / "raiz"], check=True)
        (t / "instalador").mkdir()
        subprocess.run(["sh", "-c", "zstd -dcq \"$1\" | cpio -id --quiet var/lib/dpkg/status 'usr/share/doc/*/copyright'", "sh",
                        SALIDA / f"studioav-instalador_{version}.initrd"], cwd=t / "instalador", check=True)
        sumar(t / "instalador")
    # El arranque del sistema instalado y el GRUB de la ISO no guardan su lista: está en la caché de la construcción.
    sumar(next(AQUI.glob("mkosi.cache/*default-initrd.cache")))
    sumar(next(AQUI.glob("mkosi.cache/*main.build.cache")), "grub2-unsigned")
    return r


def fila(clave, datos):
    (fuente, version), (nombres, todas) = clave, datos
    vistas = list(dict.fromkeys(todas))
    texto = ", ".join(vistas[:4]) + (f" y {len(vistas) - 4} más" if len(vistas) > 4 else "") or "Ver su aviso"
    e = html.escape
    return (f'<tr><th scope="row"><a href="{e(enlace(fuente, version))}">{e(fuente)}</a></th><td>{e(version)}</td>'
            f'<td title="{e(", ".join(vistas))}">{e(texto)}</td></tr>')


def main():
    version = (AQUI / "VERSION").read_text().strip()
    todo = reunir(version)
    for p, (_, v, _) in NUESTROS.items():
        if (p, v) not in todo:
            sys.exit(f"{p} ya no es el {v}: pon en NUESTROS su versión y el enlace a su código")
    rpg = next(v for f, v in todo if f == "videowall").split("-")[0]
    resto = {k: d for k, d in sorted(todo.items()) if k[0] not in NUESTROS and k[0] != "videowall"}
    cerrados = {k: d for k, d in resto.items() if re.match(CERRADOS, k[0])}
    for (fuente, _), (_, todas) in cerrados.items():
        if fuente == "linux-firmware" or fuente.endswith("-microcode"):
            todas[:] = ["Condiciones del fabricante"]  # su aviso habla sobre todo del empaquetado
    libres = {k: d for k, d in resto.items() if k not in cerrados}
    if sin := [k[0] for k, d in resto.items() if not d[1]]:
        print("Sin licencia reconocida (la página remite a su aviso):", *sin)
    propios = "".join(f'<div><dt>{n}</dt><dd>Versión {v}. GPL-3.0 o posterior. <a href="{u}">Código de esta versión</a></dd></div>'
                      for n, v, u in NUESTROS.values())
    cabeza = '<thead><tr><th scope="col">Paquete</th><th scope="col">Versión</th><th scope="col">Licencias</th></tr></thead>'
    pagina = PLANTILLA
    for k, x in {"VERSION": version, "PROPIOS": propios, "RPG": rpg, "TOTAL": str(len(libres)), "CABEZA": cabeza,
                 "CERRADOS": "\n".join(fila(*x) for x in cerrados.items()), "LIBRES": "\n".join(fila(*x) for x in libres.items())}.items():
        pagina = pagina.replace("{{" + k + "}}", x)
    PAGINA.parent.mkdir(exist_ok=True)
    PAGINA.write_text(pagina)
    print(f"{PAGINA}: {len(libres)} de código abierto y {len(cerrados)} de fabricantes")
    if "--comprobar" in sys.argv:
        urls = [u for _, _, u in NUESTROS.values()] + [enlace(*k) for k in resto]
        with concurrent.futures.ThreadPoolExecutor(8) as h:
            mal = [u for u, bien in zip(urls, h.map(existe, urls)) if not bien]
        print(f"{len(urls) - len(mal)} de {len(urls)} enlaces bien", *mal, sep="\n")
        sys.exit(bool(mal))


PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Código fuente y licencias · StudioAV-OS</title>
<meta name="description" content="Los programas que lleva StudioAV-OS, sus licencias y dónde está el código fuente de cada versión.">
<meta property="og:title" content="Código fuente y licencias · StudioAV-OS">
<meta property="og:description" content="Los programas que lleva StudioAV-OS, sus licencias y dónde está el código fuente de cada versión.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://studioav-os.com/codigo/">
<meta property="og:site_name" content="StudioAV-OS">
<meta property="og:locale" content="es_ES">
<meta property="og:image" content="https://studioav-os.com/tarjetas/studioav-os.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="StudioAV-OS, Linux para auditorios y centros de control">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://studioav-os.com/codigo/">
<meta name="theme-color" content="#0c0d0f">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/iconos/studioav-os.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/estilos.css">
</head>
<body>
<!-- La genera imagen/licencias.py: los cambios se hacen allí. -->
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="banda">
  <a class="marca" href="/"><img src="/iconos/studioav-os.svg" alt="" width="30" height="30">StudioAV-OS</a>
  <nav aria-label="Principal"><a href="#programas">Programas</a><a href="#fabricantes">Fabricantes</a><a href="#abierto">Código abierto</a></nav>
</header>

<main id="contenido">
<section class="banda portada">
  <h1>Código fuente y licencias</h1>
  <div>
    <p>StudioAV-OS reúne programas de muchos autores, cada uno con su licencia. Aquí está el código fuente de las versiones exactas que lleva.</p>
    <p class="estado">Versión {{VERSION}}</p>
  </div>
</section>

<section class="banda partida">
  <div><h2>Si falta algo</h2></div>
  <p>Los enlaces llevan a donde cada proyecto publica su código. Si alguno falla, escribe a <a href="mailto:info@studioav-os.com">info@studioav-os.com</a> y te enviamos ese código sin coste. El aviso completo de cada paquete está en el propio sistema, en <code>/usr/share/doc</code>.</p>
</section>

<section id="programas" class="banda partida">
  <div><h2>Nuestros programas</h2></div>
  <dl class="lista">
    {{PROPIOS}}
    <div><dt>RPG-Wall</dt><dd>Versión {{RPG}}. Programa propietario: se incluye sin su código y funciona en modo DEMO sin licencia.</dd></div>
    <div><dt>StudioAV-OS</dt><dd>Versión {{VERSION}}. GPL-3.0 o posterior. <a href="https://github.com/jaso69/studioav-os">Código en GitHub</a></dd></div>
  </dl>
</section>

<section id="fabricantes" class="banda partida">
  <div><h2>De fabricantes</h2><p class="suave">Drivers, firmware y microcódigo. Algunos, o parte de ellos, no tienen código fuente público: se incluyen como los entrega el fabricante, con sus condiciones.</p></div>
  <div class="tabla"><table>{{CABEZA}}<tbody>
{{CERRADOS}}
</tbody></table></div>
</section>

<section id="abierto" class="banda partida">
  <div><h2>De código abierto</h2><p class="suave">{{TOTAL}} paquetes. Casi todos son de Ubuntu, y el enlace lleva a su código en Launchpad, con los cambios de Ubuntu incluidos. Chromium lo empaqueta Linux Mint, y Firefox, Mozilla.</p></div>
  <div class="tabla"><table>{{CABEZA}}<tbody>
{{LIBRES}}
</tbody></table></div>
</section>
</main>

<footer class="banda">
  <p class="correo"><a href="mailto:info@studioav-os.com">info@studioav-os.com</a></p>
  <p>Proyecto independiente, sin relación con Canonical. Ubuntu es una marca de Canonical. Las demás marcas son de sus dueños.</p>
</footer>
</body>
</html>
"""

if __name__ == "__main__":
    main()
