// Una vez por equipo: los programas de StudioAV-OS, fijos en la barra de tareas.
panels().forEach(function (p) {
    p.floating = false;
    p.height = Math.max(p.height, 52);
    p.widgets().forEach(function (w) {
        if (w.type == "org.kde.plasma.icontasks") {
            w.currentConfigGroup = ["General"];
            w.writeConfig("launchers", ["pixelswitch", "candela", "patchred", "videowall", "org.kde.dolphin", "chromium-browser"]
                .map(function (n) { return "applications:" + n + ".desktop"; }));
        }
    });
});
