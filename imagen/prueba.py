#!/usr/bin/env python3
"""StudioAV-OS en una máquina virtual sin ventana, para comprobar cada versión sin estar delante.

  imagen/prueba.py instalar [ISO]     instala la ISO en un disco vacío, pulsando las teclas
  imagen/prueba.py arrancar           arranca lo instalado y lo deja en marcha
  imagen/prueba.py ssh ORDEN          ejecuta algo dentro, como root
  imagen/prueba.py actualizar FICHERO.studioav   la instala en marcha; se usa al reiniciar
  imagen/prueba.py foto FICHERO.png   lo que se ve en pantalla
  imagen/prueba.py programa ORDEN FICHERO.png   abre un programa como operador y le hace una foto
  imagen/prueba.py cortar             corta la corriente, sin apagar bien
  imagen/prueba.py apagar             apaga bien

Deja el disco y las fotos del instalador en mkosi.output/prueba/. Para verlo en una ventana, probar.sh.
"""
import base64, glob, json, os, re, shutil, socket, subprocess, sys, time

from PIL import Image, ImageChops

AQUI = os.path.dirname(os.path.abspath(__file__))
P = AQUI + "/mkosi.output/prueba"
QMP, DISCO, VARS = P + "/qmp", P + "/disco.qcow2", P + "/efivars.fd"
CLAVE = "prueba2026"  # solo de la máquina virtual
OVMF = "/usr/share/edk2/ovmf/"
PUERTO = "2223"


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
                    "-vga", "none", "-device", "virtio-vga", "-display", "none",
                    "-nic", f"user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:{PUERTO}-:22",
                    "-qmp", f"unix:{QMP},server,nowait", "-daemonize", *extra], check=True)


def foto(f):
    qmp("screendump", filename=os.path.abspath(f), format="png")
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


def escribir(texto):
    for c in texto:
        tecla(*(["shift"] if c.isupper() else []), c.lower())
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


def programa(orden, f, espera=9):
    """Lo abre en labwc, con la cuenta operador y una sesión de verdad en la consola 7."""
    unidad = "prueba-programa"
    r = ssh(f"""systemctl stop {unidad} 2>/dev/null; systemctl reset-failed {unidad} 2>/dev/null; chvt 7
systemd-run --quiet --unit={unidad} -p User=operador -p PAMName=login -p TTYPath=/dev/tty7 -p StandardInput=tty \\
  -p StandardOutput=journal -p StandardError=journal -p UtmpIdentifier=tty7 -p WorkingDirectory=/home/operador \\
  -E XDG_SESSION_TYPE=wayland -E XDG_SEAT=seat0 -E XDG_VTNR=7 -E WLR_RENDERER_ALLOW_SOFTWARE=1 labwc -s '{orden}'
sleep {espera}
echo "procesos: $(ps -u operador -o comm= | sort -u | tr '\\n' ' ')"
su operador -c 'XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim -' > /run/foto.png
journalctl -u {unidad} -b --no-pager -o cat --since -{espera + 3}s | grep -iE 'error|fail|panic|warn|no se' | head -12""")
    print(r.stdout + r.stderr, end="")
    with open(f, "wb") as h:
        h.write(base64.b64decode(ssh("base64 /run/foto.png").stdout))


def instalar(iso):
    shutil.rmtree(P, ignore_errors=True)
    os.makedirs(P)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", DISCO, "40G"], check=True)
    shutil.copy(OVMF + "OVMF_VARS.fd", VARS)
    lanzar(iso, ["-no-reboot"])
    time.sleep(16)  # el menú de GRUB espera 5 s, y el instalador carga y revisa el equipo
    # La gráfica virtual sale como «aviso»: basta Intro.
    pasos = [("equipo", ""), ("disco", "1"), ("red", ""), ("clave", CLAVE), ("repetir", CLAVE), ("resumen", "SI")]
    for i, (nombre, texto) in enumerate(pasos, 1):
        quieta(4.5 if nombre == "red" else 1.5)  # el instalador espera 3 s a ver qué tarjetas tienen cable
        shutil.copy(P + "/ahora.png", f"{P}/{i}-{nombre}.png")
        escribir(texto)
    # El Intro que pide al terminar, ya puesto: se reinicia solo al acabar, y ahí se cierra QEMU.
    tecla("ret")
    fin = time.time() + 180
    while viva():
        if time.time() > fin:
            sys.exit("El instalador no termina: mira " + P + "/7-final.png")
        try:
            foto(P + "/7-final.png")
        except (OSError, ValueError):
            break
        time.sleep(0.3)
    print("Instalado. Fotos en", P)


def main():
    a = sys.argv[1:] or [""]
    if a[0] == "instalar":
        isos = sorted(glob.glob(AQUI + "/mkosi.output/studioav-os_*.iso"), key=lambda f: [int(n) for n in re.findall(r"\d+", os.path.basename(f))])
        if not (a[1:] or isos):
            sys.exit("No hay ISO: imagen/construir-iso.sh")
        instalar(a[1] if a[1:] else isos[-1])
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
    elif a[0] == "programa" and a[2:]:
        programa(a[1], a[2])
    elif a[0] == "foto" and a[1:]:
        foto(a[1])
    elif a[0] == "cortar":
        qmp("quit")
    elif a[0] == "apagar":
        qmp("system_powerdown")
        for _ in range(60):
            if not viva():
                return
            time.sleep(0.5)
        sys.exit("No se apaga")
    else:
        sys.exit(__doc__)


main()
