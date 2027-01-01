#!/usr/bin/env python3
"""Hace la imagen que sale al compartir cada página (web/tarjetas) y los iconos que no son SVG.

Hay que volver a ejecutarlo si cambia una captura principal, un nombre o el logotipo. Necesita Pillow.
"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

from programas import PROGRAMAS
from programas_en import en_ingles

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
FONDO, LINEA, TEXTO, SUAVE, ACENTO = "#0c0d0f", "#2a2d32", "#eceef0", "#a4a9b0", "#6db9e2"


def letra(cuerpo, peso):
    f = ImageFont.truetype(str(WEB / "fuentes/archivo.woff2"), cuerpo)
    f.set_variation_by_axes([{b"Weight": peso, b"Width": 100}.get(eje["name"], eje["default"]) for eje in f.get_variation_axes()])
    return f


def logotipo(lado, redondo=True):
    """El dibujo de iconos/studioav-os.svg. Para el iPhone, sin redondear: lo recorta el sistema."""
    k = 16
    im = Image.new("RGBA", (64 * k, 64 * k), (0, 0, 0, 0) if redondo else TEXTO)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 64 * k - 1, 64 * k - 1), (13 if redondo else 0) * k, fill=TEXTO)
    for color, *caja in ((FONDO, 13, 17, 51, 47), (ACENTO, 20, 31, 26, 41), (ACENTO, 29, 23, 35, 41), (ACENTO, 38, 27, 44, 41)):
        x0, y0, x1, y1 = (v * k for v in caja)
        d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=color)
    return im.resize((lado, lado), Image.LANCZOS)


def tarjeta(nombre, titulo, texto, foto):
    im = Image.new("RGB", (1200, 630), FONDO)
    d = ImageDraw.Draw(im)
    d.text((56, 92), titulo, font=letra(64, 600), fill=TEXTO, anchor="ls")
    d.text((56, 142), texto, font=letra(32, 400), fill=SUAVE, anchor="ls")
    marca = logotipo(44)
    im.paste(marca, (1100, 48), marca)
    if titulo != "StudioAV-OS":
        d.text((1086, 70), "StudioAV-OS", font=letra(26, 500), fill=TEXTO, anchor="rm")
    captura = Image.open(WEB / "capturas" / foto).convert("RGB")
    captura = captura.resize((1088, round(captura.height * 1088 / captura.width)), Image.LANCZOS)
    mascara = Image.new("L", captura.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, 1087, captura.height + 20), 12, fill=255)
    im.paste(captura, (56, 184), mascara)
    d.rounded_rectangle((55, 183, 1144, 660), 13, outline=LINEA, width=2)
    im.save(WEB / "tarjetas" / f"{nombre}.jpg", quality=86, optimize=True, progressive=True)


def main():
    (WEB / "tarjetas/en").mkdir(parents=True, exist_ok=True)
    tarjeta("studioav-os", "StudioAV-OS", "Linux para auditorios y centros de control", "pixelswitch.webp")
    tarjeta("en/studioav-os", "StudioAV-OS", "Linux for auditoriums and control rooms", "en/pixelswitch.webp")
    for p in PROGRAMAS:
        tarjeta(p["id"], p["nombre"], f'{p["que"]} para Linux', p["foto"][0])
        tarjeta(f'en/{p["id"]}', p["nombre"], f'{en_ingles(p)["que"]} for Linux', en_ingles(p)["foto"][0])
    logotipo(256).save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    logotipo(180, redondo=False).convert("RGB").save(WEB / "apple-touch-icon.png", optimize=True)


main()
