#!/usr/bin/env bash
# StudioAV-OS en una máquina virtual (QEMU, UEFI, gráfica virtio con aceleración), en una ventana con dos monitores virtuales.
#
#   imagen/probar.sh --instalar   arranca la ISO más reciente con un disco vacío (borra el de antes)
#   imagen/probar.sh --usb        arranca la ISO con el disco que ya hay, para actualizarlo
#   imagen/probar.sh              arranca el disco instalado
#
#   SSH:          ssh -p 2222 root@localhost   (con la contraseña que se ponga al instalar)
#   Actualizar:   scp -P 2222 …studioav root@localhost:/datos/ && studioav-actualizar /datos/…
set -euo pipefail
cd "$(dirname "$0")"
disco=mkosi.output/prueba.qcow2
vars=mkosi.output/prueba-efivars.fd
iso=$(ls mkosi.output/studioav-os_*.iso | sort -V | tail -1)

usb=()
case ${1:-} in
    --instalar)
        rm -f "$disco" "$vars"
        qemu-img create -q -f qcow2 "$disco" 40G ;&
    --usb)
        usb=(-drive "if=none,id=usb,format=raw,readonly=on,file=$iso" -device usb-storage,bus=usb.0,drive=usb,bootindex=1) ;;
esac
[[ -f $disco ]] || { echo "Aún no hay nada instalado: imagen/probar.sh --instalar"; exit 1; }
[[ -f $vars ]] || cp /usr/share/edk2/ovmf/OVMF_VARS.fd "$vars"

exec qemu-system-x86_64 -enable-kvm -machine q35 -cpu host -smp 4 -m 4G \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/ovmf/OVMF_CODE.fd \
    -drive if=pflash,format=raw,file="$vars" \
    -device qemu-xhci,id=usb -device usb-tablet,bus=usb.0 "${usb[@]}" \
    -drive "file=$disco,format=qcow2,if=none,id=disco" -device virtio-blk-pci,drive=disco,bootindex=2 \
    -device virtio-vga-gl,max_outputs=2 -display gtk,gl=on \
    -nic user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:2222-:22
