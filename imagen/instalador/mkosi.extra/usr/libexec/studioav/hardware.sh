# Qué hardware lleva el equipo y si StudioAV-OS puede con él, antes de tocar ningún disco.
# Se carga con «source» desde el instalador.
#
# No hace falta tener los drivers cargados: Linux da el fabricante y el modelo de cada tarjeta PCI, y
# modprobe dice qué driver le toca en el sistema que se va a instalar (se monta desde el paquete).
# Con NVIDIA eso no vale, porque su driver dice que sirve para todas: sus modelos van en
# nvidia-modelos, que saca construir-iso.sh del paquete de Ubuntu.

PCI=${PCI:-/sys/bus/pci/devices}
PCI_IDS=${PCI_IDS:-/usr/share/misc/pci.ids}
NVIDIA_MODELOS=${NVIDIA_MODELOS:-/usr/lib/studioav/nvidia-modelos}

# Monta en $2, de solo lectura, el sistema que lleva el paquete $1.
montar_sistema() {
    local bloque
    mountpoint -q "$2" && return 0
    # «block 123: raiz.erofs» es su cabecera; el contenido empieza en el bloque siguiente.
    bloque=$(tar -tRf "$1" --occurrence=1 raiz.erofs 2>/dev/null | sed -n 's/^block \([0-9]*\): .*/\1/p')
    [[ -n $bloque ]] || return 1
    mkdir -p "$2" && mount -t erofs -o "ro,loop,offset=$(( (bloque + 1) * 512 ))" "$1" "$2" 2>/dev/null
}

# Drivers del sistema montado en $1 para la tarjeta de modalias $2. Falla si no se puede saber.
drivers() {
    local kernel mods modelo
    kernel=$(ls "$1/usr/lib/modules" 2>/dev/null | grep '^[0-9]' | sort -V | tail -1)
    [[ -n $kernel && -s $1/usr/lib/modules/$kernel/modules.alias.bin ]] || return 1
    mods=$(modprobe -C /dev/null -d "$1" -S "$kernel" -R "$2" 2>/dev/null | xargs)
    # amdgpu dice que sirve para cualquier AMD. En las que también son de radeon solo cuenta si
    # tiene ese modelo en su lista: las anteriores a 2012 no están.
    if [[ " $mods " == *" radeon "* ]]; then
        modelo=${2%%sv*}
        grep -q "^alias $modelo.* amdgpu\$" "$1/usr/lib/modules/$kernel/modules.alias" ||
            mods=$(xargs <<<" ${mods//amdgpu/} ")
    fi
    echo "$mods"
}

# Nombre de la tarjeta de fabricante $1 y modelo $2 (en hexadecimal): «NVIDIA Quadro M2000M».
nombre_pci() {
    local marca modelo
    IFS=$'\t' read -r marca modelo < <(awk -v v="$1" -v d="$2" '
        /^[0-9a-f]/ { if (marca) exit; if (substr($0, 1, 4) == v) marca = substr($0, 7) }
        marca && /^\t[0-9a-f]/ && substr($0, 2, 4) == d { modelo = substr($0, 8); exit }
        END { print marca "\t" modelo }' "$PCI_IDS" 2>/dev/null)
    case $1 in
        10de) marca=NVIDIA ;;
        8086) marca=Intel ;;
        1002) marca=AMD ;;
        dada) marca=Datapath ;;
    esac
    # Lo comercial va entre corchetes: «GM107GLM [Quadro M2000M]».
    [[ $modelo =~ \[(.+)\] ]] && modelo=${BASH_REMATCH[1]}
    [[ -n $modelo ]] || modelo="modelo $1:$2"
    echo "${marca:+$marca }$modelo"
}

# Si la gráfica $1 (fabricante) $2 (modelo), con los drivers $3, sirve: «estado|explicación».
# $3 es «?» si no se ha podido mirar. Estados: bien, aviso, no, duda.
valorar_grafica() {
    if [[ $1 == 10de ]]; then
        if [[ ! -s $NVIDIA_MODELOS ]]; then echo "duda|no se ha podido comprobar"
        elif grep -qix "$2" "$NVIDIA_MODELOS"; then echo "bien|compatible"
        else echo "no|hace falta Turing (2018) o posterior"; fi
        return
    fi
    case " $3 " in
        " ? ") echo "duda|no se ha podido comprobar" ;;
        *" i915 "*|*" xe "*)
            # Las Intel anteriores a Broadwell (2014) no tienen el driver de vídeo de la imagen.
            case $2 in
                00??|2[5-9a-e]??|35??|a0[01]1) echo "no|demasiado antigua" ;;
                01??|04??|0a[0-3]?|0c??|0d??|0f3?) echo "aviso|antigua: el vídeo irá por la CPU" ;;
                *) echo "bien|compatible" ;;
            esac ;;
        *" amdgpu "*) echo "bien|compatible" ;;
        *" radeon "*) echo "no|demasiado antigua" ;;
        *" virtio_gpu "*|*" virtio_pci "*|*" vmwgfx "*|*" qxl "*|*" bochs "*|*" vboxvideo "*|*" hyperv_drm "*)
            echo "aviso|de máquina virtual, solo para pruebas" ;;
        *" ast "*|*" mgag200 "*) echo "no|solo sirve para administrar el servidor" ;;
        *) echo "no|no hay driver para ella" ;;
    esac
}

# Una línea del informe: $1 qué es (ya con 12 letras: printf cuenta mal los acentos), $2 nombre,
# $3 «estado|explicación». La explicación solo sale si hay algo que decir.
linea_hardware() {
    local color=0 estado="" texto=${3#*|}
    case ${3%%|*} in
        bien) color=32 estado=bien texto="" ;;
        aviso) color=33 estado=aviso ;;
        duda) color=33 estado='?' ;;
        no) color='1;31' estado=NO ;;
    esac
    printf '   %s \e[%sm%-6s\e[0m %s\n' "$1" "$color" "$estado" "$2"
    [[ -z $texto ]] || printf '   %-12s %-6s \e[%sm%s\e[0m\n' "" "" "$color" "$texto"
}

# Escribe el informe con los drivers del sistema montado en $1. Deja en GRAFICAS_BIEN y
# GRAFICAS_MAL cuántas gráficas sirven y cuántas no (o no se sabe).
revisar_hardware() {
    local t clase marca modelo mods valor nombre capturadoras=0 kb
    GRAFICAS_BIEN=0 GRAFICAS_MAL=0
    linea_hardware "Procesador  " "$(sed -n 's/^model name[[:space:]]*: //p' /proc/cpuinfo | head -1 | xargs)" "|"
    kb=$(awk '/^MemTotal/ {print $2}' /proc/meminfo)
    linea_hardware "Memoria     " "$(( (kb + 524288) / 1048576 )) GB" "|"
    for t in "$PCI"/*; do
        [[ -r $t/class ]] || continue
        clase=$(<"$t/class") marca=$(<"$t/vendor") modelo=$(<"$t/device")
        marca=${marca#0x} modelo=${modelo#0x}
        [[ $clase == 0x03* || $clase == 0x0400* || $clase == 0x0200* || $marca == dada ]] || continue
        mods=$(drivers "$1" "$(<"$t/modalias")") || mods="?"
        nombre=$(nombre_pci "$marca" "$modelo")
        case $mods in
            "") valor="no|no hay driver para ella" ;;
            "?") valor="duda|no se ha podido comprobar" ;;
            *) valor="bien|compatible" ;;
        esac
        if [[ $clase == 0x03* ]]; then
            valor=$(valorar_grafica "$marca" "$modelo" "$mods")
            case $valor in bien*|aviso*) ((++GRAFICAS_BIEN)) ;; *) ((++GRAFICAS_MAL)) ;; esac
            nombre=${nombre:0:60}
            [[ $(cat "$t/boot_vga" 2>/dev/null) == 1 ]] && nombre+=" (esta pantalla)"
            linea_hardware "Gráfica     " "$nombre" "$valor"
        elif [[ $clase == 0x0200* ]]; then
            # Las que sirven salen después, al preguntar por la red.
            [[ $valor == bien* ]] || linea_hardware "Red         " "$nombre" "$valor"
        else
            ((++capturadoras))
            linea_hardware "Capturadora " "$nombre" "$valor"
        fi
    done
    (( capturadoras > 0 )) || linea_hardware "Capturadora " "ninguna interna" "|"
}
