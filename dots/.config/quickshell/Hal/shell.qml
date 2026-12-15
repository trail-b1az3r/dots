//@ pragma UseQApplication
//@ pragma Env QS_NO_RELOAD_POPUP=1
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
//@ pragma Env QT_QUICK_FLICKABLE_WHEEL_DECELERATION=10000

// Remove two slashes below and adjust the value to change the UI scale
////@ pragma Env QT_SCALE_FACTOR=1

import "modules/common"
import "services"
import "panelFamilies"

import QtQuick
import QtQuick.Window
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

ShellRoot {
    id: root

    // Stuff for every panel family
    ReloadPopup {}
    // A ringing calendar alarm, on every screen. It lives beside this file: a live reload doesn't see a folder that
    // is new since the shell started, so a new folder imported here would break the shell until a restart.
    AlarmOverlay {}

    Component.onCompleted: {
        // One Halcyon shell at a time: an older instance (a frozen one, or one started by hand) goes, or this one hands over to
        // the systemd unit's (halcyon/shell-guard).
        Quickshell.execDetached(["sh", "-c", 'g="$HOME/.config/hypr/hyprland/halcyon/shell-guard"; [ -x "$g" ] && exec "$g" takeover "$1" "$2"',
            "sh", String(Quickshell.processId), Quickshell.shellDir])
        MaterialThemeLoader.reapplyTheme()
        Hyprsunset.load()
        FirstRunExperience.load()
        ConflictKiller.load()
        Cliphist.refresh()
        Wallpapers.load()
        Updates.load()
        HalcyonUpdates.load() // the bar's and sidebar's Halcyon update buttons, and a check soon after start
        CalendarEvents.load() // reminders whichever panels are shown
        Alarm.load() // the calendar alarm's sounds, made the first time
        HalcyonLocation.load() // the device's location, for the sun dial and sunset themes
        MiniWindows.load() // its IPC (Super+Ctrl+N on stock Hyprland)
    }


    // Panel families
    property list<string> families: ["ii", "waffle"]
    function cyclePanelFamily() {
        const currentIndex = families.indexOf(Config.options.panelFamily)
        const nextIndex = (currentIndex + 1) % families.length
        Config.options.panelFamily = families[nextIndex]
    }

    component PanelFamilyLoader: LazyLoader {
        required property string identifier
        property bool extraCondition: true
        active: Config.ready && Config.options.panelFamily === identifier && extraCondition
    }
    
    PanelFamilyLoader {
        identifier: "ii"
        component: IllogicalImpulseFamily {}
    }

    PanelFamilyLoader {
        identifier: "waffle"
        component: WaffleFamily {}
    }


    // Shortcuts
    IpcHandler {
        target: "panelFamily"

        function cycle(): void {
            root.cyclePanelFamily()
        }
    }

    GlobalShortcut {
        name: "panelFamilyCycle"
        description: "Cycles panel family"

        onPressed: root.cyclePanelFamily()
    }
}

