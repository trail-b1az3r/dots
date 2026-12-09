pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

/**
 * What Summit's buttons do. The launcher, window switcher, clipboard, power menu and forecast are Summit's own
 * (popups/Menus.qml, listening for menuRequested); the forecast is halcyon-forecast's window when that is built.
 * halcyon/summit/rofi-menu is only what the keys run when Summit is not running.
 */
Singleton {
    id: root

    readonly property string halcyon: Quickshell.env("HOME") + "/.config/hypr/hyprland/halcyon"

    // "apps", "docs", "windows", "clipboard", "power" or "forecast": opened, or closed when it is already open.
    signal menuRequested(string which)
    function launcher() { root.menuRequested("apps"); }
    function documents() { root.menuRequested("docs"); }
    function windows() { root.menuRequested("windows"); }
    function clipboard() { root.menuRequested("clipboard"); }
    function power() { root.menuRequested("power"); }
    // The theme picker is Summit's own (popups/ThemePicker.qml), listening for this.
    signal themesRequested
    function themes() { root.themesRequested(); }
    // The keys cheat sheet is Summit's own (popups/Cheatsheet.qml), listening for this: "all" or "hypr".
    signal keysRequested(string page)
    function keys() { root.keysRequested("all"); }
    function hyprKeys() { root.keysRequested("hypr"); }
    // The forecast: halcyon-forecast's window when it is built, else Summit's own list.
    function forecast() { forecastApp.running = true; }
    Process {
        id: forecastApp
        command: ["sh", "-c", 'for app in "${HALCYON_FORECAST:-}" "$HOME/.local/bin/halcyon-forecast" halcyon-forecast; do '
            + '[ -n "$app" ] && command -v "$app" >/dev/null 2>&1 && { setsid -f "$app" >/dev/null 2>&1; exit 0; }; done; exit 3']
        onExited: code => { if (code === 3) root.menuRequested("forecast"); }
    }
    // Settings (Super+I): Halcyon's Settings app, which shows Summit's own page while Summit is the shell.
    function settings() { Quickshell.execDetached([root.halcyon + "/halcyon-theme", "settings"]); }
    function run(command) { Quickshell.execDetached(["sh", "-c", command]); }
}
