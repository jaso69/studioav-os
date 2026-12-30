# Lo que hace el instalador, sin preguntar nada: lo usan la ventana (ventana, con «orden») y el modo
# texto (instalar). Se carga con «source» después de sistema.sh.
# Cada paso se anuncia con «paso»; al fallar, FALLO dice por qué y se devuelve 1.

FALLO=""
fallo() { FALLO=$1; return 1; }
type paso >/dev/null 2>&1 || paso() { echo "   $1..."; }

# Monta el USB o DVD y comprueba el paquete. Deja MEDIO, PAQUETE y VERSION.
abrir_medio() {
    local _
    for _ in $(seq 30); do [[ -e /dev/disk/by-label/STUDIOAV ]] && break; sleep 1; done
    MEDIO=$(readlink -f /dev/disk/by-label/STUDIOAV 2>/dev/null)
    [[ -n $MEDIO ]] || { fallo "No encuentro el USB o DVD de instalación"; return; }
    mkdir -p /run/medio
    mountpoint -q /run/medio || mount -o ro "$MEDIO" /run/medio || { fallo "No se puede leer el USB o DVD"; return; }
    PAQUETE=/run/medio/studioav-os.studioav
    abrir_paquete "$PAQUETE" || fallo "El USB o DVD de instalación está dañado: vuelve a grabarlo"
}

# Los discos donde se puede instalar; el del propio medio no se ofrece.
listar_discos() {
    local del_medio
    del_medio=$(lsblk -no PKNAME "$MEDIO" 2>/dev/null | head -1)
    [[ -n $del_medio ]] || del_medio=$(basename "$MEDIO")
    lsblk -dnpo NAME,TYPE | awk '$2=="disk"{print $1}' | grep -v "/$del_medio\$" | grep -vE "/dev/(zram|loop|ram)"
}

# Si el disco $1 ya tiene StudioAV-OS, dónde iría esta versión (RANURA) y cuál se conserva
# (QUEDA, vacía si no hay otra). Falla si no lo tiene. Deja la partición de arranque en /run/efi.
# La nueva va en su propia ranura (repararla), en la vacía, sobre una que no ha llegado a arrancar
# bien o sobre la más antigua: nunca sobre la única que funciona.
elegir_ranura() {
    local v2 v3
    RANURA="" QUEDA=""
    [[ $(etiqueta "$(particion "$1" 4)") == studioav-datos ]] || return 1
    v2=$(etiqueta "$(particion "$1" 2)"); v2=${v2#studioav_}
    v3=$(etiqueta "$(particion "$1" 3)"); v3=${v3#studioav_}
    mkdir -p /run/efi
    umount /run/efi 2>/dev/null
    mount "$(particion "$1" 1)" /run/efi 2>/dev/null || return 1
    if [[ $v2 == "$VERSION" ]]; then RANURA=2 QUEDA=$v3
    elif [[ $v3 == "$VERSION" ]]; then RANURA=3 QUEDA=$v2
    elif [[ $v2 == _empty ]]; then RANURA=2 QUEDA=$v3
    elif [[ $v3 == _empty ]]; then RANURA=3 QUEDA=$v2
    elif ! confirmada /run/efi "$v2"; then RANURA=2 QUEDA=$v3
    elif ! confirmada /run/efi "$v3"; then RANURA=3 QUEDA=$v2
    elif mas_nueva "$v2" "$v3"; then RANURA=3 QUEDA=$v2
    else RANURA=2 QUEDA=$v3; fi
    [[ $QUEDA == _empty ]] && QUEDA=""
    return 0
}

# Por qué no se puede instalar en el disco $1, o nada si se puede.
pega_del_disco() {
    local d
    (( $(blockdev --getsize64 "$1") >= 24 * 1000000000 )) || { echo "Demasiado pequeño: hacen falta 24 GB o más"; return; }
    # Con dos discos de StudioAV-OS, el arranque podría coger las particiones del otro.
    for d in $(listar_discos); do
        [[ $d != "$1" ]] && lsblk -lno PARTLABEL "$d" | grep -qx studioav-datos &&
            { echo "El disco $d ya tiene StudioAV-OS: quítalo del equipo antes de instalar en otro"; return; }
    done
}

# Pone esta versión en el disco $1, que ya tiene StudioAV-OS, sin tocar lo del equipo.
actualizar_disco() {
    local f
    elegir_ranura "$1" || { fallo "No se puede abrir la partición de arranque"; return; }
    [[ -z $QUEDA ]] || ! confirmada /run/efi "$QUEDA" || mas_nueva "$VERSION" "$QUEDA" ||
        { fallo "El equipo tiene una versión más nueva, la $QUEDA"; return; }
    for f in /run/efi/EFI/Linux/*; do
        [[ -n $QUEDA && ( $f == "/run/efi/EFI/Linux/studioav_$QUEDA.efi" || $f == "/run/efi/EFI/Linux/studioav_$QUEDA+"*.efi ) ]] || rm -f "$f"
    done
    paso "Copiando el sistema"
    escribir_raiz "$PAQUETE" "$1" $RANURA || { fallo "Error al grabar el disco"; return; }
    paso "Preparando el arranque"
    # Con tres intentos si hay otra versión a la que volver.
    escribir_efi "$PAQUETE" /run/efi "${QUEDA:++3}" || { fallo "Error al preparar el arranque"; return; }
    olvidar_eleccion
    umount /run/efi
}

# Instala de cero en el disco $1: BORRA todo. Del entorno: NOMBRE, CLAVE, MAC, DIRECCION, PUERTA y DNS
# (vacíos: el nombre de fábrica, sin acceso de mantenimiento y red automática).
instalar_disco() {
    local s=/run/sistema efi=/usr/lib/systemd/boot/efi/systemd-bootx64.efi pega f
    pega=$(pega_del_disco "$1"); [[ -z $pega ]] || { fallo "$pega"; return; }
    paso "Preparando el disco"
    umount /run/efi 2>/dev/null
    repartir_disco "$1" || { fallo "No se puede preparar el disco"; return; }
    paso "Copiando el sistema"
    escribir_raiz "$PAQUETE" "$1" 2 || { fallo "Error al grabar el disco"; return; }
    paso "Preparando el arranque"
    mkdir -p /run/efi
    mount "$(particion "$1" 1)" /run/efi &&
        mkdir -p /run/efi/EFI/{BOOT,systemd,Linux} /run/efi/loader &&
        cp $efi /run/efi/EFI/BOOT/BOOTX64.EFI && cp $efi /run/efi/EFI/systemd/ &&
        echo "timeout 0" > /run/efi/loader/loader.conf &&
        escribir_efi "$PAQUETE" /run/efi "" || { fallo "Error al preparar el arranque"; return; }
    olvidar_eleccion
    umount /run/efi

    paso "Guardando la configuración"
    # El sistema es de solo lectura: lo de este equipo va en su partición de datos, por encima de
    # /etc, como lo montará él al arrancar (montar-datos).
    mkdir -p $s /run/datos
    mount -t erofs -o ro "$(particion "$1" 2)" $s && mount "$(particion "$1" 4)" /run/datos &&
        mkdir -p /run/datos/etc/capa /run/datos/etc/trabajo &&
        mount -t overlay -o lowerdir=$s/etc,upperdir=/run/datos/etc/capa,workdir=/run/datos/etc/trabajo etc $s/etc ||
        { fallo "No se puede abrir el sistema instalado"; return; }
    if [[ -n ${NOMBRE:-} ]]; then
        echo "$NOMBRE" > $s/etc/hostname
    fi
    if [[ -n ${DIRECCION:-} ]]; then
        # Se reconoce por la MAC, que no cambia. Se ve y se cambia en los ajustes de red.
        f=$s/etc/NetworkManager/system-connections/red-fija.nmconnection
        mkdir -p "$(dirname $f)"
        {
            printf '[connection]\nid=Red fija\ntype=ethernet\nautoconnect-priority=10\n\n'
            printf '[ethernet]\nmac-address=%s\n\n[ipv4]\nmethod=manual\n' "$MAC"
            echo "address1=$DIRECCION${PUERTA:+,$PUERTA}"
            [[ -z ${DNS:-} ]] || echo "dns=$DNS;"
            printf '\n[ipv6]\nmethod=auto\n'
        } > $f
        chmod 600 $f
    fi
    if [[ -n ${CLAVE:-} ]]; then
        printf 'root:%s\n' "$CLAVE" | chroot $s chpasswd || { fallo "No se puede poner la contraseña"; return; }
        mkdir -p $s/etc/ssh/sshd_config.d
        printf '# Puesto al instalar: root entra por SSH con su contraseña.\nPermitRootLogin yes\n' \
            > $s/etc/ssh/sshd_config.d/10-studioav.conf
        chroot $s systemctl enable ssh.service >/dev/null 2>&1
    else
        chroot $s passwd -l root >/dev/null 2>&1
        chroot $s systemctl disable ssh.service ssh.socket >/dev/null 2>&1
    fi
    sync
    umount $s/etc /run/datos $s
}
