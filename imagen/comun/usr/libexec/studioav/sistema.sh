# Lo que comparten el instalador y el actualizador de StudioAV-OS: el disco y el paquete.
# Se carga con «source», con pipefail. Los errores se devuelven; quien llama los explica.
#
# El disco (docs/imagen.md):
#   1  studioav-esp      arranque: systemd-boot y un .efi por versión instalada
#   2  studioav_VERSIÓN  el sistema, solo lectura (erofs)
#   3  _empty            el hueco de la versión siguiente (se van turnando)
#   4  studioav-datos    lo del equipo: configuración, vídeos, registros. No se toca al actualizar.
#
# El paquete (.studioav) es un tar sin comprimir: manifiesto, firma, studioav.efi, raiz.erofs.

CLAVE_PUBLICA=/usr/lib/studioav/actualizaciones.pub
RANURA_MIB=8192

# Partición número $2 del disco $1 (sda → sda2, nvme0n1 → nvme0n1p2).
particion() { if [[ $1 =~ [0-9]$ ]]; then echo "${1}p$2"; else echo "$1$2"; fi; }
etiqueta() { lsblk -dno PARTLABEL "$1" 2>/dev/null; }

# Lee y comprueba el manifiesto del paquete $1. Deja VERSION, RAIZ_BYTES, RAIZ_SHA256, EFI_SHA256.
abrir_paquete() {
    local t clave valor
    t=$(mktemp -d) || return 1
    if ! tar -xf "$1" -C "$t" --occurrence=1 manifiesto firma 2>/dev/null ||
        ! openssl pkeyutl -verify -pubin -inkey "$CLAVE_PUBLICA" -rawin -in "$t/manifiesto" -sigfile "$t/firma" >/dev/null 2>&1; then
        rm -rf "$t"
        return 1
    fi
    VERSION="" RAIZ_BYTES="" RAIZ_SHA256="" EFI_SHA256="" FORMATO=""
    while IFS='=' read -r clave valor; do
        case $clave in
            formato) FORMATO=$valor ;;
            version) VERSION=$valor ;;
            raiz_bytes) RAIZ_BYTES=$valor ;;
            raiz_sha256) RAIZ_SHA256=$valor ;;
            efi_sha256) EFI_SHA256=$valor ;;
        esac
    done < "$t/manifiesto"
    rm -rf "$t"
    [[ $FORMATO == 1 && $VERSION =~ ^[0-9][0-9.]*$ && $RAIZ_BYTES =~ ^[0-9]+$ ]] &&
        (( RAIZ_BYTES > 0 && RAIZ_BYTES % 512 == 0 && RAIZ_BYTES <= RANURA_MIB * 1048576 ))
}

# Escribe el sistema del paquete $1 en la ranura $3 (2 o 3) del disco $2, y lo comprueba
# leyéndolo del disco. La ranura solo lleva el nombre de la versión cuando está entera.
escribir_raiz() {
    local p
    p=$(particion "$2" "$3")
    poner_etiqueta "$2" "$3" _empty || return 1
    tar -xOf "$1" --occurrence=1 raiz.erofs | dd of="$p" bs=4M iflag=fullblock oflag=direct conv=fsync status=progress || return 1
    blockdev --flushbufs "$p"
    [[ $(head -c "$RAIZ_BYTES" "$p" | sha256sum | cut -d' ' -f1) == "$RAIZ_SHA256" ]] || return 1
    poner_etiqueta "$2" "$3" "studioav_$VERSION"
}

poner_etiqueta() {
    sfdisk --quiet --no-reread --no-tell-kernel --part-label "$1" "$2" "$3" || return 1
    partx -u --nr "$2" "$1" 2>/dev/null
    udevadm settle
    return 0
}

# Pone el arranque del paquete $1 en la ESP montada en $2. $3: «+3» para que tenga tres
# intentos de arrancar bien antes de volver a la versión anterior.
escribir_efi() {
    local d=$2/EFI/Linux
    mkdir -p "$d" || return 1
    tar -xOf "$1" --occurrence=1 studioav.efi > "$d/nuevo.tmp" || return 1
    sync -f "$d"
    if [[ $(sha256sum < "$d/nuevo.tmp" | cut -d' ' -f1) != "$EFI_SHA256" ]]; then
        rm -f "$d/nuevo.tmp"
        return 1
    fi
    rm -f "$d/studioav_$VERSION.efi" "$d/studioav_$VERSION"+*.efi
    mv "$d/nuevo.tmp" "$d/studioav_$VERSION$3.efi" && sync -f "$d"
}

# Reparte el disco $1 y crea la ESP y los datos. BORRA todo lo que hubiera.
repartir_disco() {
    wipefs -aq "$1" 2>/dev/null
    sfdisk --quiet --wipe always --wipe-partitions always "$1" <<FIN || return 1
label: gpt
size=1GiB, type=uefi, name=studioav-esp
size=${RANURA_MIB}MiB, type=4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709, name=_empty
size=${RANURA_MIB}MiB, type=4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709, name=_empty
type=linux, name=studioav-datos
FIN
    partx -u "$1" 2>/dev/null
    udevadm settle
    # La etiqueta no puede ser la de la ISO (STUDIOAV): el instalador busca su medio por ella.
    mkfs.vfat -F 32 -n STUDIOAVEFI "$(particion "$1" 1)" >/dev/null &&
        mkfs.ext4 -q -F -m 1 -L studioav-datos "$(particion "$1" 4)"
}

# La versión $2 ha demostrado que arranca, según la ESP montada en $1 (su .efi ya no lleva contador).
confirmada() { [[ -n $2 && -e $1/EFI/Linux/studioav_$2.efi ]]; }

ELEGIDA=/sys/firmware/efi/efivars/LoaderEntryDefault-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f

# La versión elegida a mano es la $1. (La variable: 4 bytes de atributos y el nombre en UTF-16.)
elegida() { [[ $(tail -c +5 "$ELEGIDA" 2>/dev/null | tr -d '\0') == "studioav_$1.efi" ]]; }

# Olvida la versión elegida a mano con «studioav-actualizar --volver»: arranca la más nueva.
olvidar_eleccion() {
    [[ -e $ELEGIDA ]] || return 0
    chattr -i "$ELEGIDA" 2>/dev/null
    rm -f "$ELEGIDA"
}

# $1 es una versión más nueva que $2.
mas_nueva() { [[ $1 != "$2" && $(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -1) == "$1" ]]; }
