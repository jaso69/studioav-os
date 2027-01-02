#!/usr/bin/env python3
"""Guarda el código fuente de las versiones exactas que lleva una ISO, para poder enviarlo si se pide.

  imagen/fuentes.py             cuánto ocupa y qué falta, sin descargar nada
  imagen/fuentes.py CARPETA     lo descarga en CARPETA (o sigue donde se quedó) y comprueba cada archivo

Con cada versión que se publique, después de imagen/licencias.py. Los paquetes de Ubuntu salen de sus índices y, los
que ya no estén allí, de Launchpad. En CARPETA quedan una carpeta por paquete, «nuestros» con nuestros programas y sus bibliotecas, y SHA256SUMS. Necesita git, cargo, go y npm.
"""
import concurrent.futures, gzip, hashlib, json, lzma, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

import licencias

UBUNTU = "https://archive.ubuntu.com/ubuntu/"
MINT = "http://packages.linuxmint.com/"
LAUNCHPAD = "https://api.launchpad.net/1.0/ubuntu/+archive/primary"


def abrir(url, **c):
    for intento in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "guardar-fuentes", **c}), timeout=60)
        except urllib.error.HTTPError as e:
            if e.code in (404, 416) or intento == 4:
                raise
        except OSError:
            if intento == 4:
                raise
        time.sleep(2 ** intento)


def indice(ruta, sitio=UBUNTU, tipo="xz"):
    """{(fuente, versión): [(url, tamaño, sha256)]} de un índice Sources."""
    r = {}
    datos = abrir(f"{sitio}dists/{ruta}/source/Sources.{tipo}").read()
    for b in (lzma if tipo == "xz" else gzip).decompress(datos).decode().split("\n\n"):
        f = dict(re.findall(r"^(Package|Version|Directory): (.*)$", b, re.M))
        sumas = re.search(r"^Checksums-Sha256:[ \t]*\n((?: .*\n?)+)", b, re.M)
        if f and sumas:
            r[f["Package"], f["Version"]] = [(f"{sitio}{f['Directory']}/{urllib.parse.quote(n)}", int(t), s)
                                             for s, t, n in map(str.split, sumas[1].strip().splitlines())]
    return r


def de_launchpad(clave):
    q = urllib.parse.urlencode({"ws.op": "getPublishedSources", "source_name": clave[0], "version": clave[1], "exact_match": "true"})
    e = json.load(abrir(f"{LAUNCHPAD}?{q}"))["entries"]
    if not e:
        return None
    return [(a["url"], a["size"], a["sha256"]) for a in json.load(abrir(e[0]["self_link"] + "?ws.op=sourceFileUrls&include_meta=true"))]


def de_chromium(clave):
    """El empaquetado de Linux Mint y el código de Chromium, con la suma que publica Google."""
    url = licencias.enlace(*clave)
    suma = re.search(r"^sha256 +([0-9a-f]{64})", abrir(url + ".hashes").read().decode(), re.M)[1]
    return indice("zena/upstream", MINT, "gz")[clave] + [(url, int(abrir(url).headers["Content-Length"]), suma)]


def de_firefox(clave):
    """El código de Firefox, con la suma que publica Mozilla."""
    url = licencias.enlace(*clave)
    base, nombre = url.split("/source/")
    suma = re.search(rf"^([0-9a-f]{{64}})  source/{re.escape(nombre)}$", abrir(base + "/SHA256SUMS").read().decode(), re.M)[1]
    return [(url, int(abrir(url).headers["Content-Length"]), suma)]


def incrustados(estado):
    """Lo que otros paquetes llevan dentro, compilado: Built-Using y Static-Built-Using."""
    for b in estado.split("\n\n"):
        for l in re.findall(r"^(?:Static-)?Built-Using: (.*)$", b, re.M):
            yield from re.findall(r"(\S+) \(= ([^)]+)\)", l)


def reunir(version):
    """Las claves (fuente, versión) de la ISO, con lo que va compilado dentro de otros paquetes."""
    dentro = set()
    original = licencias.paquetes

    def paquetes(estado):
        dentro.update(incrustados(estado))
        return original(estado)

    licencias.paquetes = paquetes
    try:
        todo = set(licencias.reunir(version))
    finally:
        licencias.paquetes = original
    return todo, dentro - todo


def bajar(url, tam, suma, destino):
    if destino.exists() and destino.stat().st_size == tam and resumen(destino) == suma:
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    for _ in range(5):
        hay = parcial.stat().st_size if parcial.exists() else 0
        if hay > tam:
            parcial.unlink()
            hay = 0
        try:
            if hay < tam:
                with abrir(url, **({"Range": f"bytes={hay}-"} if hay else {})) as r, open(parcial, "ab" if r.status == 206 else "wb") as f:
                    while t := r.read(1 << 20):
                        f.write(t)
        except OSError:
            continue
        if parcial.stat().st_size == tam:
            if resumen(parcial) == suma:
                parcial.rename(destino)
                return
            parcial.unlink()
    raise OSError(f"no se pudo bajar {url}")


def resumen(ruta):
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def nuestros(version, carpeta):
    """Nuestros programas en su versión, con las bibliotecas que llevan dentro, y este repositorio."""
    carpeta.mkdir(parents=True, exist_ok=True)
    todos = [(p, v, *re.fullmatch(r"(.*)/tree/(.*)", u).groups()) for p, (_, v, u) in licencias.NUESTROS.items()]

    def uno(p, v, repo, rev):
        destino = carpeta / f"{p}_{v}.tar.xz"
        if destino.exists():
            return
        with tempfile.TemporaryDirectory(dir=carpeta) as t:
            def orden(*o, en):
                subprocess.run(o, cwd=en, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            d = Path(t) / f"{p}-{v}"
            orden("git", "clone", "-q", repo, d, en=t)
            orden("git", "checkout", "-q", rev, en=d)
            for f in list(d.rglob("Cargo.lock")):
                orden("cargo", "vendor", "--locked", "--quiet", "vendor", en=f.parent)
            for f in list(d.rglob("go.sum")):
                orden("go", "mod", "vendor", en=f.parent)
            for f in list(d.rglob("package-lock.json")):
                if "node_modules" not in f.parts:
                    orden("npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", en=f.parent)
            orden("tar", "--exclude=.git", "-cJf", f"{p}.parcial", d.name, en=t)
            (Path(t) / f"{p}.parcial").rename(destino)

    for x in todos:
        try:
            uno(*x)
        except subprocess.CalledProcessError as e:
            sys.exit(f"{x[0]}: {e.stderr}")
    # El commit que puso esta versión es el que la construyó.
    raiz = licencias.AQUI.parent
    rev = subprocess.run(["git", "log", "-1", "--format=%h", "--", "imagen/VERSION"], cwd=raiz, check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "archive", f"--prefix=studioav-os-{version}/", "-o", carpeta / f"studioav-os_{version}.tar.gz", rev], cwd=raiz, check=True)
    return sorted(f for f in carpeta.iterdir() if f.is_file())


def main():
    version = (licencias.AQUI / "VERSION").read_text().strip()
    todo, dentro = reunir(version)
    propios = {k for k in todo if k[0] in licencias.NUESTROS or k[0] == "videowall"}
    # El módulo de NVIDIA se declara con el nombre del paquete, no con el de su código, que ya está en la lista.
    dentro = {k for k in dentro if not (k[0].startswith("nvidia-dkms-") and
                                        ("nvidia-graphics-drivers-" + k[0].split("-")[2], k[1]) in todo)}
    pedir = sorted((todo | dentro) - propios)
    rutas = [f"resolute{b}/{c}" for b in ("", "-updates", "-security") for c in ("main", "restricted", "universe", "multiverse")]
    with concurrent.futures.ThreadPoolExecutor(6) as h:
        conocidos = {}
        for i in h.map(indice, rutas):
            conocidos.update(i)
        for k in pedir:
            if k[0] == "chromium":
                conocidos[k] = de_chromium(k)
            elif k[0] == "firefox-esr":
                conocidos[k] = de_firefox(k)
        faltan = [k for k in pedir if k not in conocidos]
        for k, a in zip(faltan, h.map(de_launchpad, faltan)):
            if a:
                conocidos[k] = a
    sin = [k for k in pedir if k not in conocidos]
    lista = {k: conocidos[k] for k in pedir if k in conocidos}
    tam = {k: sum(t for _, t, _ in a) for k, a in lista.items()}
    print(f"{version}: {len(lista)} paquetes ({len(dentro)} van compilados dentro de otros; {len(faltan) - len(sin)} "
          f"salen de Launchpad), {sum(map(len, lista.values()))} archivos, {sum(tam.values()) / 1e9:.1f} GB")
    print("Los mayores:", ", ".join(f"{k[0]} {t / 1e9:.2f}" for k, t in sorted(tam.items(), key=lambda x: -x[1])[:12]))
    print("Aparte, los nuestros:", *sorted(propios), sep="\n  ")
    print("Sin encontrar:", *sin or ["ninguno"], sep="\n  ")
    if len(sys.argv) < 2:
        sys.exit(bool(sin))
    carpeta = Path(sys.argv[1]).resolve()
    trabajos = [(u, t, s, carpeta / f"{f}_{v.replace(':', '%3a')}" / urllib.parse.unquote(u.rsplit("/", 1)[1]))
                for (f, v), a in lista.items() for u, t, s in a]
    fallos = []
    with concurrent.futures.ThreadPoolExecutor(4) as h:
        for n, (x, t) in enumerate([(h.submit(bajar, *t), t) for t in trabajos], 1):
            try:
                x.result()
            except OSError as e:
                fallos.append(t[0])
                print("Fallo:", e, flush=True)
            if n % 200 == 0:
                print(f"{n} de {len(trabajos)} archivos", flush=True)
    sumas = [(s, d) for _, _, s, d in trabajos if d.exists()] + [(resumen(f), f) for f in nuestros(version, carpeta / "nuestros")]
    (carpeta / "SHA256SUMS").write_text("".join(f"{s}  {d.relative_to(carpeta)}\n" for s, d in sumas))
    print(f"{len(trabajos) - len(fallos)} de {len(trabajos)} archivos guardados y comprobados en {carpeta}")
    sys.exit(bool(fallos or sin))


if __name__ == "__main__":
    main()
