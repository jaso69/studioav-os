#!/usr/bin/env bash
# La ISO de instalación: arranca por UEFI (USB grabado con dd o Ventoy, DVD o soporte virtual)
# un instalador en memoria que instala StudioAV-OS en el disco que se elija, o lo actualiza. GRUB
# está solo en la ISO: el equipo instalado arranca con systemd-boot.
#
#   imagen/construir.sh        primero, el paquete (mkosi.output/studioav-os_VERSIÓN.studioav)
#   imagen/construir-iso.sh    deja mkosi.output/studioav-os_VERSIÓN.iso
#
# Solo UEFI (sin BIOS antiguo) y con Secure Boot desactivado, de momento.
set -euo pipefail
cd "$(dirname "$0")"
# La imagen y la ISO comparten la caché de paquetes: de una en una.
mkdir -p mkosi.output
exec 8> mkosi.output/.construyendo
flock -n 8 || { echo "Ya hay otra construcción en marcha."; exit 1; }

paquete=${1:-$(ls mkosi.output/studioav-os_*.studioav | sort -V | tail -1)}
version=$(basename "$paquete" .studioav); version=${version#studioav-os_}
[[ -d mkosi.tools ]] || { echo "Falta mkosi.tools: ejecuta antes imagen/construir.sh"; exit 1; }

# Los modelos de NVIDIA que admite el driver de la imagen, para que el instalador avise antes de
# borrar el disco: los da el paquete de Ubuntu de ese driver. Sin internet vale la lista anterior.
modelos=instalador/mkosi.extra/usr/lib/studioav/nvidia-modelos
driver=$(sed -n 's/^ *linux-modules-nvidia-\([0-9]*\)-open-generic$/\1/p' mkosi.conf)
[[ -n $driver ]] || { echo "No encuentro el driver de NVIDIA en mkosi.conf"; exit 1; }
nuevos=$(for r in resolute-updates resolute-security resolute; do
    curl -fsSL "https://archive.ubuntu.com/ubuntu/dists/$r/restricted/binary-amd64/Packages.xz" | xz -dc |
        awk -v p="nvidia-driver-$driver-open" '/^Package: / {si = ($2 == p)} si && /^Modaliases: /' || true
done | grep -oE 'v000010DEd0000[0-9A-F]{4}' | sed 's/.*d0000//' | sort -u || true)
if (( $(wc -w <<<"$nuevos") >= 100 )); then
    mkdir -p "$(dirname "$modelos")"
    { echo "# Driver $driver"; echo "$nuevos"; } > "$modelos"
elif [[ $(head -1 "$modelos" 2>/dev/null) == "# Driver $driver" ]]; then
    echo "Aviso: no se ha podido descargar la lista de modelos de NVIDIA; se usa la anterior."
else
    echo "No se ha podido descargar la lista de modelos de NVIDIA del driver $driver"; exit 1
fi

# El instalador (mkosi.output/studioav-instalador_VERSIÓN.efi) y GRUB (studioav-grub.efi),
# con las mismas herramientas y caché que la imagen, y por la misma razón dentro de unshare (ver
# construir.sh).
uid=$(id -u) gid=$(id -g)
unshare --map-auto --map-current-user --setuid 0 --setgid 0 -- sh -c "
    cd instalador && mkosi --tools-tree=../mkosi.tools --image-version='$version' --force build
    status=\$?
    chown -R $uid:$gid ../mkosi.output
    exit \$status
"
uki=mkosi.output/studioav-instalador_$version.efi
grub=mkosi.output/studioav-grub.efi
for f in "$uki" "$grub"; do [[ -s $f ]] || { echo "Falta $f"; exit 1; }; done

work=$(mktemp -d -p mkosi.output)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/iso/arranque"
ln "$paquete" "$work/iso/studioav-os.studioav"
echo "$version" > "$work/iso/VERSION"
cp mkosi.extra/usr/share/doc/studioav-os/LEEME.txt "$work/iso/LICENCIAS.txt"

# El kernel, el initrd y el microcódigo, sueltos para GRUB. Hay UEFI que se reinician al cargar la
# UKI entera, de casi 200 MB (HP ZBook 15 G3).
seccion() { objcopy -O binary --only-section="$1" "$uki" "$2" && [[ -s $2 ]]; }
initrd=/arranque/initrd
seccion .linux "$work/iso/arranque/linux" || { echo "No hay kernel en $uki"; exit 1; }
seccion .initrd "$work/iso/arranque/initrd" || { echo "No hay initrd en $uki"; exit 1; }
if seccion .ucode "$work/iso/arranque/ucode"; then
    initrd="/arranque/ucode $initrd"
else
    rm -f "$work/iso/arranque/ucode"
fi
seccion .cmdline "$work/cmdline" || { echo "No hay parámetros del kernel en $uki"; exit 1; }
cmdline=$(tr -d '\0' < "$work/cmdline")

# El menú: sin tocar nada arranca el instalador. Sin acentos, que no todas las UEFI los pintan.
cat > "$work/iso/arranque/grub.cfg" <<EOF
insmod all_video
set gfxpayload=keep
set default=0
set timeout=5
menuentry "Instalar o actualizar StudioAV-OS $version" {
    echo "Cargando el instalador..."
    linux /arranque/linux $cmdline
    initrd $initrd
}
menuentry "Si la pantalla se queda en negro: en modo texto" {
    echo "Cargando el instalador..."
    linux /arranque/linux $cmdline systemd.mask=studioav-instalar.service systemd.wants=studioav-instalar-texto.service
    initrd $initrd
}
menuentry "Si falla: en modo texto y con los mensajes a la vista" {
    echo "Cargando el instalador, con los mensajes a la vista..."
    linux /arranque/linux console=tty1 earlycon=efifb ignore_loglevel systemd.show_status=true fbcon=font:TER16x32 systemd.mask=studioav-instalar.service systemd.wants=studioav-instalar-texto.service
    initrd $initrd
}
EOF

# Partición EFI, solo con GRUB (EFI/BOOT/BOOTX64.EFI). Menos de 32 MB: el arranque como DVD no
# admite más.
truncate -s 16M "$work/efiboot.img"
mkfs.vfat -F 16 -n SAV_ISO_EFI "$work/efiboot.img" >/dev/null
mmd -i "$work/efiboot.img" ::/EFI ::/EFI/BOOT
mcopy -i "$work/efiboot.img" "$grub" ::/EFI/BOOT/BOOTX64.EFI

iso=mkosi.output/studioav-os_$version.iso
# -partition_offset: la ISO sale también como partición 1; sin eso, el escritorio no abre el USB donde se
# graba, y es una de las formas de actualizar.
# Primero con otro nombre: si una máquina virtual usa la ISO anterior, libvirt la hace suya y no
# se puede escribir encima, pero sí sustituirla.
xorriso -as mkisofs -o "$iso.nueva" -iso-level 3 -V STUDIOAV -J -joliet-long -r -partition_offset 16 \
    -append_partition 2 0xef "$work/efiboot.img" -appended_part_as_gpt \
    -e --interval:appended_partition_2:all:: -no-emul-boot \
    "$work/iso" 2> >(grep -vE "^xorriso : (UPDATE|NOTE)" >&2)
mv -f "$iso.nueva" "$iso"
ls -lh "$iso"
