#!/usr/bin/env bash
# Rehace el fondo del escritorio. Solo al cambiarlo. Sin logo ni letras: también se ve en los
# monitores del público cuando no hay nada en ellos.
set -euo pipefail
cd "$(dirname "$0")"
# Tres luces suaves sobre azul casi negro: centro (en alturas de pantalla), radio y su parte de color.
luz() { echo "$4*exp(-((i/h-($1))^2+(j/h-($2))^2)/($3^2))"; }
canal() { echo "($1+$(luz 0.15 1.15 0.72 "$2")+$(luz 1.75 -0.2 0.66 "$3")+$(luz 1.05 1.3 0.5 "$4"))/255"; }
# El ruido, de menos de un nivel, evita que se vean bandas.
magick -size 480x270 xc: -depth 16 -channel R -fx "$(canal 13 20 44 10)" -channel G -fx "$(canal 17 62 40 58)" \
    -channel B -fx "$(canal 24 96 84 66)" +channel -filter Cubic -resize 3840x2160\! \
    -attenuate 0.03 +noise Uniform -depth 8 -quality 93 \
    mkosi.extra/usr/share/wallpapers/StudioAV/contents/images/3840x2160.jpg
