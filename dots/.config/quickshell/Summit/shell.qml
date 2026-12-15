//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

// Summit: Halcyon's clean shell (HyperNeo v2). A top bar of three floating groups, a bottom bar of apps, the
// wallpaper, and a side menu down the right (the Halcyon shell's sidebar: sliders, quick toggles, notifications, the
// calendar, to-do list and timer). Its menus (apps, documents, windows, clipboard, power, the forecast) are its own panes, and the theme
// picker is a pane of frosted glass. Everything is frosted glass: Hyprland blurs behind each layer. Summit is the
// notification server while it runs; important notifications (a tiny local model) open under the clock.
// Started by halcyon-summit.service when the active theme's desktop_shell is "Summit" (halcyon/desktop-shell).

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.common
import qs.bar
import qs.dock
import qs.popups
import qs.services
import qs.side

ShellRoot {
    Variants {
        model: Quickshell.screens
        delegate: Background {}
    }
    Variants {
        model: Quickshell.screens
        delegate: TopBar {}
    }
    Variants {
        model: Quickshell.screens
        delegate: Dock {}
    }

    ThemePicker {
        id: themePicker
    }

    // The apps, documents, windows, clipboard, power menu and forecast: Summit's own menus (they were Rofi).
    Menus {}

    // Hypr mode's keys, while it is on (Super+Ctrl+H), and its glow round every screen.
    HyprMode {}
    Variants {
        model: Quickshell.screens
        delegate: HyprFrame {}
    }

    // The wall between monitors: the other monitor's edge bulges while a dragged window pushes against it.
    MonitorWall {}

    // The keys cheat sheet (Super+/, Super+Shift+/ the hypr keys).
    Cheatsheet {
        id: cheatsheet
    }
    Connections {
        target: Actions
        function onKeysRequested(page) { cheatsheet.toggle(page); }
    }

    // The side menu, and the right edge of the rightmost screen that opens it.
    SideMenu {}
    EdgeTrigger {}

    // Notifications: popups in the corner, important ones under the clock. Summit takes the notification bus at once.
    NotificationPopups {}
    ImportantBanner {}
    Component.onCompleted: {
        Notifs.count;
        // One Summit at a time: an older instance (a frozen one, or one started by hand) goes, or this one hands over to
        // the systemd unit's (halcyon/shell-guard).
        Quickshell.execDetached(["sh", "-c", 'g="$HOME/.config/hypr/hyprland/halcyon/shell-guard"; [ -x "$g" ] && exec "$g" takeover "$1" "$2"',
            "sh", String(Quickshell.processId), Quickshell.shellDir]);
    }

    // The power button opens the power menu instead of switching off: hold logind's power-key lock while Summit
    // runs (Hyprland binds the key to `desktop-shell power-menu`). It goes with Summit.
    Process {
        running: !Quickshell.env("SUMMIT_NO_POWER_KEY")
        command: ["systemd-inhibit", "--what=handle-power-key", "--who=Summit", "--mode=block",
            "--why=The power button opens the power menu", "sleep", "infinity"]
    }

    IpcHandler {
        target: "summit"
        function launcher(): void { Actions.launcher(); }
        function documents(): void { Actions.documents(); }
        function power(): void { Actions.power(); }
        function windows(): void { Actions.windows(); }
        function clipboard(): void { Actions.clipboard(); }
        function forecast(): void { Actions.forecast(); }
        function themes(): void { themePicker.toggle(); }
        function keys(): void { cheatsheet.toggle("all"); }
        function hyprkeys(): void { cheatsheet.toggle("hypr"); }
        // The side menu on the focused screen.
        function sideMenu(): void { SummitState.toggleSideMenu(Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0]); }
        // The side menu at one of its pages: "wifi", "bluetooth" or "sound" ("" the main one).
        function sideMenuPage(page: string): void {
            SummitState.openSideMenu(Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0]);
            SummitState.sideMenuPage = page;
        }
        // RightFont everywhere, until Summit restarts (halcyon fonts right-font).
        function rightFont(on: bool): void { Theme.rightFont = on; }
    }
}
