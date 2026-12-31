#!/usr/bin/env python3
"""StudioAV-OS en una máquina virtual sin ventana, para comprobar cada versión sin estar delante.

  imagen/prueba.py instalar [ISO]     instala la ISO en un disco vacío, como lo haría una persona
  imagen/prueba.py arrancar           arranca lo instalado y lo deja en marcha
  imagen/prueba.py ssh ORDEN          ejecuta algo dentro, como root
  imagen/prueba.py actualizar FICHERO.studioav   la instala en marcha; se usa al reiniciar
  imagen/prueba.py usb IMAGEN         conecta un USB con esa imagen de disco; sin IMAGEN, lo quita
  imagen/prueba.py foto FICHERO.png [1]   lo que se ve en pantalla; con 1, en el segundo monitor
  imagen/prueba.py pulsar X Y         un clic en ese punto de la pantalla (de 1280×800)
  imagen/prueba.py tecla TECLAS       por ejemplo, meta_l-1 o esc
  imagen/prueba.py cambios            pone encima lo de mkosi.extra/usr, hasta que se apague
  imagen/prueba.py cortar             corta la corriente, sin apagar bien
  imagen/prueba.py apagar             apaga bien

Deja el disco y las fotos del instalador en mkosi.output/prueba/. Para verlo en una ventana, probar.sh.
Con MONITORES=2 en «arrancar», la máquina tiene un segundo monitor a la derecha.
"""
import base64, glob, json, os, re, shutil, socket, struct, subprocess, sys, time

from PIL import Image, ImageChops

AQUI = os.path.dirname(os.path.abspath(__file__))
P = AQUI + "/mkosi.output/prueba"
QMP, DISCO, VARS = P + "/qmp", P + "/disco.qcow2", P + "/efivars.fd"
CLAVE = "prueba2026"  # solo de la máquina virtual
OVMF = "/usr/share/edk2/ovmf/"
PUERTO, WEB = "2223", "2280"  # SSH, y los mandos de Regidor
VNC = P + "/vnc"
DOS = os.environ.get("MONITORES") == "2"


def qmp(orden, **args):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(20)
    s.connect(QMP)
    f = s.makefile("rw")
    f.readline()
    for m in ({"execute": "qmp_capabilities"}, {"execute": orden, "arguments": args}):
        f.write(json.dumps(m) + "\n")
        f.flush()
        while "event" in (r := json.loads(f.readline())):
            pass
    s.close()
    if "error" in r:
        sys.exit(f"{orden}: {r['error']['desc']}")
    return r["return"]


def viva():
    try:
        qmp("query-status")
        return True
    except OSError:
        return False


def lanzar(iso=None, extra=()):
    if viva():
        sys.exit("Ya hay una máquina de prueba en marcha: imagen/prueba.py cortar")
    if os.path.exists(VNC):
        os.remove(VNC)
    usb = ["-drive", f"if=none,id=usb,format=raw,readonly=on,file={iso}",
           "-device", "usb-storage,bus=usb.0,drive=usb,bootindex=1"] if iso else []
    subprocess.run(["qemu-system-x86_64", "-enable-kvm", "-machine", "q35", "-cpu", "host", "-smp", "2", "-m", "4G",
                    "-drive", f"if=pflash,format=raw,readonly=on,file={OVMF}OVMF_CODE.fd",
                    "-drive", f"if=pflash,format=raw,file={VARS}",
                    "-device", "qemu-xhci,id=usb", *usb,
                    # Un chip FTDI, como el de las interfaces DMX por USB. Lo que reciba queda en dmx.bin.
                    "-chardev", f"file,id=dmx,path={P}/dmx.bin", "-device", "usb-serial,bus=usb.0,chardev=dmx",
                    "-drive", f"file={DISCO},format=qcow2,if=none,id=disco,cache=writeback",
                    "-device", "virtio-blk-pci,drive=disco,bootindex=2",
                    "-vga", "none", "-device", "virtio-vga,id=gpu0,max_outputs=2", "-display", "none",
                    *(["-vnc", f"unix:{VNC},display=gpu0,head=1"] if DOS else []),
                    "-device", "usb-tablet,bus=usb.0",
                    "-nic", f"user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:{PUERTO}-:22,hostfwd=tcp:127.0.0.1:{WEB}-:80",
                    "-qmp", f"unix:{QMP},server,nowait", "-daemonize", *extra], check=True)
    if DOS:
        segundo_monitor()


def segundo_monitor():
    """QEMU solo conecta la segunda salida cuando alguien le pide un tamaño: se hace por VNC."""
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(10)
    s.connect(VNC)
    f = s.makefile("rwb")
    f.read(12); f.write(b"RFB 003.008\n"); f.flush()
    f.read(f.read(1)[0]); f.write(b"\1"); f.flush()  # sin contraseña
    f.read(4); f.write(b"\1"); f.flush()
    _, _, _, n = struct.unpack(">HH16sI", f.read(24))
    f.read(n)
    f.write(struct.pack(">BxHi", 2, 1, -308))  # sabe cambiar de tamaño
    f.write(struct.pack(">BxHHBxIHHHHI", 251, 1280, 800, 1, 0, 0, 0, 1280, 800, 0)); f.flush()
    time.sleep(1)
    s.close()


def foto(f, monitor=0):
    qmp("screendump", filename=os.path.abspath(f), format="png", device="gpu0", head=monitor)
    return Image.open(f).convert("RGB")


def distintas(a, b):
    """Si dos fotos cambian en algo más que el cursor, que parpadea."""
    if a is None or a.size != b.size:
        return True
    caja = ImageChops.difference(a, b).getbbox()
    return caja is not None and (caja[2] - caja[0] > 20 or caja[3] - caja[1] > 40)


def quieta(segundos=5, tope=60):
    """Espera a que la pantalla deje de cambiar."""
    f, antes, desde, fin = P + "/ahora.png", None, time.time(), time.time() + tope
    while time.time() < fin:
        if distintas(antes, ahora := foto(f)):
            antes, desde = ahora, time.time()
        elif time.time() - desde >= segundos:
            return
        time.sleep(0.4)
    sys.exit("La pantalla no para de cambiar: mira " + f)


def tecla(*t):
    qmp("send-key", keys=[{"type": "qcode", "data": x} for x in t])
    time.sleep(0.12)


def escribir(texto, intro=True):
    for c in texto:
        tecla(*(["shift"] if c.isupper() else []), c.lower())
    if intro:
        tecla("ret")


def ssh(orden, espera=60, entrada=None):
    pide = P + "/clave.sh"
    with open(pide, "w") as h:
        h.write(f"#!/bin/sh\necho {CLAVE}\n")
    os.chmod(pide, 0o700)
    fin = time.time() + espera
    while True:
        r = subprocess.run(["ssh", "-p", PUERTO, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                            "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=3", "-o", "PubkeyAuthentication=no",
                            "root@127.0.0.1", orden], env={**os.environ, "SSH_ASKPASS": pide, "SSH_ASKPASS_REQUIRE": "force"},
                           stdin=entrada or subprocess.DEVNULL, capture_output=True, text=True)
        if r.returncode != 255 or time.time() > fin:
            return r
        time.sleep(1)


def pulsar(x, y):
    ancho = 1280 * (1 + os.path.exists(VNC))  # el ratón recorre los dos monitores
    def raton(*eventos):
        qmp("input-send-event", events=list(eventos))
    raton(*({"type": "abs", "data": {"axis": e, "value": round(v * 32767 / m)}} for e, v, m in (("x", x, ancho), ("y", y, 800))))
    for bajo in (True, False):
        time.sleep(0.1)
        raton({"type": "btn", "data": {"button": "left", "down": bajo}})


def instalar(iso):
    shutil.rmtree(P, ignore_errors=True)
    os.makedirs(P)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", DISCO, "40G"], check=True)
    shutil.copy(OVMF + "OVMF_VARS.fd", VARS)
    lanzar(iso, ["-no-reboot"])
    recorrer()


def recorrer():
    """Pulsa en la ventana del instalador lo que haría quien instala de cero, y espera a que reinicie."""
    def pagina(n, nombre, espera=1.0):
        quieta(espera)
        shutil.copy(P + "/ahora.png", f"{P}/{n}-{nombre}.png")
    def azul(x, y):
        f = foto(P + "/ahora.png")
        return f.getpixel((x, y))[2] if f.size == (1280, 800) else 0
    fin = time.time() + 60
    while azul(1172, 747) < 150:  # el botón azul de «Continuar»
        if time.time() > fin:
            sys.exit("La ventana del instalador no sale: mira " + P + "/ahora.png")
        time.sleep(0.5)
    for n, nombre in ((1, "equipo"), (2, "disco"), (3, "red")):
        pagina(n, nombre)
        tecla("ret")
    quieta(1)
    for _ in range(2):  # del nombre a la contraseña, y a repetirla
        tecla("tab")
        escribir(CLAVE, intro=False)
    pagina(4, "nombre")
    tecla("ret")
    quieta(1)
    tecla("spc")  # «Entiendo que se borra todo»
    pagina(5, "resumen")
    pulsar(1117, 747)
    time.sleep(4)
    foto(P + "/6-grabar.png")
    fin = time.time() + 180
    while azul(370, 178) < 150 or azul(1172, 747) > 60:  # «Reiniciar»
        if time.time() > fin:
            sys.exit("El instalador no termina: mira " + P + "/ahora.png")
        time.sleep(0.5)
    pagina(7, "final")
    tecla("ret")
    fin = time.time() + 40
    while viva():
        if time.time() > fin:
            sys.exit("El instalador no reinicia: mira " + P)
        time.sleep(0.3)
    print("Instalado. Fotos en", P)


def main():
    a = sys.argv[1:] or [""]
    if a[0] == "instalar":
        isos = sorted(glob.glob(AQUI + "/mkosi.output/studioav-os_*.iso"), key=lambda f: [int(n) for n in re.findall(r"\d+", os.path.basename(f))])
        if not (a[1:] or isos):
            sys.exit("No hay ISO: imagen/construir-iso.sh")
        instalar(a[1] if a[1:] else isos[-1])
    elif a == ["recorrer"]:
        recorrer()
    elif a[0] == "arrancar":
        lanzar()
    elif a[0] == "ssh" and a[1:]:
        r = ssh(" ".join(a[1:]))
        print(r.stdout + r.stderr, end="")
        sys.exit(r.returncode)
    elif a[0] == "actualizar" and a[1:]:
        ssh("true")
        with open(a[1], "rb") as h:
            r = ssh("cat > /datos/nueva.studioav", 0, h)
        r = r if r.returncode else ssh("studioav-actualizar /datos/nueva.studioav 2>&1 | grep -v copiados; e=${PIPESTATUS[0]}; rm /datos/nueva.studioav; exit $e")
        print(r.stdout + r.stderr, end="")
        sys.exit(r.returncode)
    elif a[0] == "usb":
        if a[1:]:
            qmp("blockdev-add", **{"driver": "raw", "node-name": "memoria", "read-only": a[1].endswith(".iso"),
                                   "file": {"driver": "file", "filename": os.path.abspath(a[1])}})
            qmp("device_add", driver="usb-storage", id="memoria", bus="usb.0", drive="memoria", removable=True)
        else:
            qmp("device_del", id="memoria")
            time.sleep(1)
            qmp("blockdev-del", **{"node-name": "memoria"})
    elif a == ["cambios"]:
        tar = subprocess.run(["tar", "-C", AQUI + "/mkosi.extra", "--owner=0", "--group=0", "--exclude=*.jpg", "-cz", "usr"], stdout=subprocess.PIPE, check=True).stdout
        r = ssh("""mountpoint -q /usr || { mkdir -p /run/encima/{a,b} && mount -t overlay -o lowerdir=/usr,upperdir=/run/encima/a,workdir=/run/encima/b encima /usr; }
base64 -d <<X | tar -C / -xz && systemctl daemon-reload && systemctl --user -M operador@ daemon-reload && systemctl --user -M operador@ restart studioav-grabacion; systemctl restart studioav-sesion
""" + base64.b64encode(tar).decode() + "\nX")
        print(r.stdout + r.stderr, end="")
    elif a[0] == "pulsar" and a[2:]:
        pulsar(int(a[1]), int(a[2]))
    elif a[0] == "tecla" and a[1:]:
        tecla(*a[1].split("-"))
    elif a[0] == "foto" and a[1:]:
        foto(a[1], int(a[2]) if a[2:] else 0)
    elif a[0] == "cortar":
        qmp("quit")
    elif a[0] == "apagar":
        ssh("systemctl poweroff")  # el botón del equipo no apaga con un toque
        for _ in range(60):
            if not viva():
                return
            time.sleep(0.5)
        sys.exit("No se apaga")
    else:
        sys.exit(__doc__)


try:
    main()
except (ConnectionRefusedError, FileNotFoundError) as e:
    sys.exit(f"La máquina de prueba no está en marcha ({e})")
