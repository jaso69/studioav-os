"""El aspecto de las ventanas de StudioAV-OS (el instalador y el actualizador) y lo que comparten."""
import re

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

CSS = """
window { background: #14171c; color: #e8ebf0; font-family: "Noto Sans"; font-size: 12pt; }
.lado { background: #0e1014; border-right: 1px solid #262c35; padding: 36px 30px; min-width: 250px; }
.marca { font-size: 17pt; font-weight: 600; color: #fff; }
.version, .suave { color: #98a2b0; }
.paso { color: #7d8794; padding: 9px 0; }
.paso.hecho { color: #b9c2ce; }
.paso.ahora { color: #fff; font-weight: 600; }
.titulo { font-size: 21pt; font-weight: 600; color: #fff; }
.pagina { padding: 40px 48px 20px 48px; }
.pie { padding: 18px 48px 30px 48px; }
button.b { min-height: 44px; padding: 0 26px; border-radius: 6px; background: #252b34; background-image: none; border: 1px solid #353d49;
           color: #e8ebf0; box-shadow: none; text-shadow: none; }
button.b:hover { background: #2d3540; }
button.b.fuerte { background: #2a7fb8; border-color: #2a7fb8; color: #fff; font-weight: 600; }
button.b.fuerte:hover { background: #338fcc; }
button.b.borra { background: #b02a2a; border-color: #b02a2a; color: #fff; font-weight: 600; }
button.b:disabled { opacity: .4; }
.caja { background: #1b1f26; border: 1px solid #2a313b; border-radius: 8px; padding: 18px 20px; }
.opcion { background: #1b1f26; border: 1px solid #2a313b; border-radius: 8px; padding: 16px 20px; }
.opcion:hover { border-color: #46566a; }
.opcion.elegida { border-color: #4aa3df; background: #1a2632; }
.fuerte-t { font-weight: 600; color: #fff; }
.bien { color: #56c988; } .aviso { color: #ffb547; } .no { color: #ff7a6b; }
entry, dropdown > button { min-height: 42px; border-radius: 6px; background: #0f1216; border: 1px solid #353d49; color: #fff; box-shadow: none; }
entry { padding: 0 12px; }
entry:focus-within { border-color: #4aa3df; outline: none; }
entry.error { border-color: #ff7a6b; }
progressbar trough { min-height: 12px; border-radius: 6px; background: #0f1216; border: none; }
progressbar progress { min-height: 12px; border-radius: 6px; background: #4aa3df; border: none; }
check, radio { min-width: 20px; min-height: 20px; }
"""


def letrero(texto="", *clases, **p):
    return Gtk.Label(label=texto, css_classes=list(clases), xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, **p)


def caja(vertical, sep, *hijos, clases=(), **p):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=sep, css_classes=list(clases), **p)
    for h in hijos:
        b.append(h)
    return b


def boton(texto, accion, *clases, **p):
    b = Gtk.Button(label=texto, css_classes=["b", *clases], **p)
    b.connect("clicked", lambda *_: accion())
    return b


def vaciar(b):
    while h := b.get_first_child():
        b.remove(h)


def vestir():
    estilo = Gtk.CssProvider()
    estilo.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), estilo, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)


def lanzar(orden, entorno, al_acabar, cada_linea=None):
    """Lee la salida de «orden» según llega; dd escribe su avance separado por retornos."""
    l = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
    for k, v in entorno.items():
        l.setenv(k, v, True)
    p = l.spawnv(orden)
    salida, resto, lineas = p.get_stdout_pipe(), [b""], []

    def leido(s, r):
        trozo = s.read_bytes_finish(r).get_data()
        if trozo:
            *enteras, resto[0] = re.split(rb"[\r\n]", resto[0] + trozo)
            for x in enteras:
                x = x.decode("utf-8", "replace")
                lineas.append(x)
                if cada_linea:
                    cada_linea(x)
            s.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, leido)
        else:
            al_acabar(lineas)

    salida.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, leido)
