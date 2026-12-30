#!/usr/bin/env bash
# Construye StudioAV-OS, una sola imagen para cualquier equipo: Ubuntu 26.04 con gráficas Intel,
# AMD y NVIDIA, y los programas de la lista imagen/programas.
#
#   imagen/construir.sh                 la versión de imagen/VERSION
#   REVISION=1 imagen/construir.sh      la misma versión con el sistema al día: 0.1.0.1
#
# Deja imagen/mkosi.output/studioav-os_VERSIÓN.studioav, el paquete firmado con el sistema: es la
# actualización que se lleva a los equipos, y lo que instala la ISO (construir-iso.sh).
#
# La clave que firma está en ~/.config/StudioAV-OS/actualizaciones.pem, fuera del repositorio.
# Hay que tener copia: los equipos instalados solo aceptan actualizaciones firmadas con ella.
set -euo pipefail
cd "$(dirname "$0")"
# La imagen y la ISO comparten la caché de paquetes: de una en una.
mkdir -p mkosi.output
exec 8> mkosi.output/.construyendo
flock -n 8 || { echo "Ya hay otra construcción en marcha."; exit 1; }

version=$(<VERSION)

# Los programas, de la lista «programas»: la versión escrita ahí y ninguna otra.
origen=$(realpath "${PROGRAMAS:-../..}")
rm -rf mkosi.packages mkosi.avisos && mkdir mkosi.packages mkosi.avisos
while read -r paquete ver carpeta; do
    [[ -n $paquete && $paquete != \#* ]] || continue
    deb=$origen/$carpeta/${paquete}_${ver}_amd64.deb
    [[ -f $deb ]] || { echo "Falta $deb"; exit 1; }
    cp "$deb" mkosi.packages/
    # Los avisos de las bibliotecas que llevan dentro: mkosi solo conserva los «copyright».
    aviso=./usr/share/doc/$paquete/licencias-de-terceros.txt
    dpkg-deb --fsys-tarfile "$deb" | tar -x -C mkosi.avisos "$aviso" 2>/dev/null || echo "AVISO: $paquete no trae $aviso"
done < programas

# mkosi sin root deja todos los archivos de la imagen a nombre de root (también /home/operador
# y los grupos como shadow). Con un espacio de usuarios con el rango de /etc/subuid, se
# conservan; al final se devuelve lo generado al usuario que construye.
clave=${CLAVE:-$HOME/.config/StudioAV-OS/actualizaciones.pem}
publica=comun/usr/lib/studioav/actualizaciones.pub
if [[ ! -f $clave ]]; then
    [[ ! -f $publica ]] || { echo "Falta la clave que firma las actualizaciones: $clave"; exit 1; }
    mkdir -p "$(dirname "$clave")" "$(dirname "$publica")"
    (umask 077; openssl genpkey -algorithm ed25519 -out "$clave")
    openssl pkey -in "$clave" -pubout -out "$publica"
fi
openssl pkey -in "$clave" -pubout | cmp -s - "$publica" || { echo "$clave no es la pareja de $publica"; exit 1; }

version=$version${REVISION:+.$REVISION}
uid=$(id -u) gid=$(id -g)
unshare --map-auto --map-current-user --setuid 0 --setgid 0 -- sh -c "
    mkosi --image-version='$version' --force build
    status=\$?
    chown -R $uid:$gid mkosi.output
    exit \$status
"

# El paquete: el manifiesto con las sumas, su firma, el arranque y el sistema.
salida=mkosi.output/studioav_$version
raiz=$salida.root-x86-64.raw
[[ -f $raiz && -f $salida.efi ]] || { echo "Faltan $raiz o $salida.efi"; exit 1; }
work=$(mktemp -d -p mkosi.output)
trap 'rm -rf "$work"' EXIT
ln "$raiz" "$work/raiz.erofs"
ln "$salida.efi" "$work/studioav.efi"
cat > "$work/manifiesto" <<EOF
formato=1
version=$version
raiz_bytes=$(stat -c %s "$raiz")
raiz_sha256=$(sha256sum < "$raiz" | cut -d' ' -f1)
efi_sha256=$(sha256sum < "$salida.efi" | cut -d' ' -f1)
EOF
openssl pkeyutl -sign -inkey "$clave" -rawin -in "$work/manifiesto" -out "$work/firma"
paquete=mkosi.output/studioav-os_$version.studioav
tar -cf "$paquete" --owner=0 --group=0 -C "$work" manifiesto firma studioav.efi raiz.erofs
# El sistema ya está en el paquete; el .raw suelto no arranca sin las particiones del equipo.
rm -f "$raiz" "$salida.raw" "$salida"
ls -lh "$paquete"
