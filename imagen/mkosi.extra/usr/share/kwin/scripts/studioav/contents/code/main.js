// Las ventanas nuevas se abren en el monitor principal, y no donde esté el ratón, que puede ser una
// pantalla del público. Las de pantalla completa (salidas de PixelSwitch, videowall) no se tocan, y
// después cualquiera se puede arrastrar a otro monitor.
workspace.windowAdded.connect(w => {
    const principal = workspace.screenOrder[0];
    if (!w.normalWindow || w.fullScreen || w.transient || !w.moveable || w.output == principal)
        return;
    // Maximizada, al cambiar de monitor se queda con la barra de título fuera.
    const maximizada = w.maximizeMode == 3;
    if (maximizada)
        w.setMaximize(false, false);
    workspace.sendClientToScreen(w, principal);
    if (maximizada)
        w.setMaximize(true, true);
});
