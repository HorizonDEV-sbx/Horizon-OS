// Horizon OS — layout predefinito del desktop (eseguito da Plasma al primo login di ogni utente)
// Riferimento: docs/ui-reference.webp — barra in basso flottante e semi-trasparente,
// pulsante a pillola "Start", app fissate, widget sul desktop.

var WALLPAPER = "file:///usr/share/wallpapers/Horizon/contents/images/wallpaper.jpg";

// --- Barra in basso ---
var panel = new Panel;
panel.location = "bottom";
panel.floating = true;
panel.hiding = "none";
panel.height = Math.round(gridUnit * 3.2);

// Barra sempre semi-trasparente (0 = adattiva, 1 = opaca, 2 = traslucida), anche con finestre massimizzate
try {
  var views = ConfigFile("plasmashellrc", "PlasmaViews");
  var pv = ConfigFile(views, "Panel " + panel.id);
  pv.writeEntry("panelOpacity", 2);
  pv.writeEntry("floating", 1);
} catch (e) {
  print("Horizon: impossibile impostare panelOpacity: " + e);
}

var start = panel.addWidget("org.kde.plasma.kickoff");
start.currentConfigGroup = ["General"];
// Pulsante a pillola (cerchio + "Start") disegnato nell'icona: niente etichetta di testo separata
start.writeConfig("icon", "/usr/share/horizon/start-button.svg");
start.writeConfig("menuLabel", "");
start.writeConfig("favoritesPortedToKAstats", true);

var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
  "preferred://browser",                      // browser predefinito: Opera GX o Firefox (Workstation)
  "applications:org.kde.dolphin.desktop",
  "applications:org.kde.konsole.desktop",
  "applications:systemsettings.desktop",
  "applications:org.kde.plasma-systemmonitor.desktop"
]);

panel.addWidget("org.kde.plasma.panelspacer");
panel.addWidget("org.kde.plasma.systemtray");
var clock = panel.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);

// --- Desktop: sfondo e widget ---
var all = desktops();
for (var i = 0; i < all.length; i++) {
  var d = all[i];
  d.wallpaperPlugin = "org.kde.image";
  d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
  d.writeConfig("Image", WALLPAPER);
  d.writeConfig("FillMode", 2);   // ritaglia e riempi

  if (i === 0) {
    var g = screenGeometry(d.screen);
    var u = gridUnit;
    // Orologio grande in alto a destra
    var big = d.addWidget("org.kde.plasma.digitalclock", g.width - 22 * u, 3 * u, 19 * u, 8 * u);
    big.currentConfigGroup = ["Appearance"];
    big.writeConfig("showDate", true);
    big.writeConfig("dateFormat", "longDate");
    // Calendario sotto l'orologio (widget leggero: i monitor CPU/RAM tengono attivo ksystemstats)
    d.addWidget("org.kde.plasma.calendar", g.width - 22 * u, 12 * u, 19 * u, 17 * u);
  }
}
