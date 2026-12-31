// Una vez por equipo: Regidor en la barra, detrás de RPG-Wall. Aparte, para los equipos que vienen de una versión anterior a la 0.6.0.
panels().forEach(function (p) {
    p.widgets().forEach(function (w) {
        if (w.type == "org.kde.plasma.icontasks") {
            w.currentConfigGroup = ["General"];
            var nuevo = "applications:io.github.jaso69.regidor.desktop";
            var lista = [].concat(w.readConfig("launchers", [])).join(",").split(",").filter(function (n) { return n; });
            if (lista.indexOf(nuevo) < 0) {
                var i = lista.indexOf("applications:videowall.desktop");
                lista.splice(i < 0 ? lista.length : i + 1, 0, nuevo);
                w.writeConfig("launchers", lista);
            }
        }
    });
});
