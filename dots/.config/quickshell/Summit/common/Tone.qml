pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

/**
 * The colour of what is on screen, for Summit to take its colours from (common/Theme.qml): the wallpaper's hue, mixed
 * a little with the focused app's icon. ImageMagick shrinks each picture to 24x24, and the hue is the average of the
 * pixels' hues weighted by how colourful each is, so a grey photo with one red flower stays nearly grey.
 * hue: 0..1. strength: 0 (grey) .. 1 (one strong colour). Both glide when the wallpaper or the app changes.
 */
Singleton {
    id: root

    readonly property bool ready: wall.valid
    // The mix as a point on the colour wheel (x, y), so hues glide the short way round.
    readonly property real targetX: wall.x * (1 - appShare) + app.x * appShare
    readonly property real targetY: wall.y * (1 - appShare) + app.y * appShare
    // The focused app counts for a third, and only when its icon has a colour of its own.
    readonly property real appShare: app.valid && app.strength > 0.12 ? 0.33 : 0
    property real x: 0
    property real y: 0
    Behavior on x { NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
    Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
    onTargetXChanged: x = targetX
    onTargetYChanged: y = targetY
    readonly property real hue: (Math.atan2(y, x) / (2 * Math.PI) + 1) % 1
    readonly property real strength: Math.min(1, Math.hypot(x, y))

    // A 24x24 `magick … txt:-` listing -> {x, y, strength, valid}.
    function analyse(text) {
        let sx = 0, sy = 0, weight = 0, n = 0, colour = 0;
        for (const line of text.split("\n")) {
            const m = /^\d+,\d+:\s*\(([\d.]+),([\d.]+),([\d.]+)(?:,([\d.]+))?\)/.exec(line);
            if (!m)
                continue;
            if (m[4] !== undefined && Number(m[4]) < 128)
                continue;   // transparent (an icon's background)
            const r = Number(m[1]) / 255, g = Number(m[2]) / 255, b = Number(m[3]) / 255;
            const hi = Math.max(r, g, b), lo = Math.min(r, g, b), c = hi - lo;
            n++;
            colour += c;
            if (c < 0.04)
                continue;
            let h = hi === r ? ((g - b) / c + 6) % 6 : hi === g ? (b - r) / c + 2 : (r - g) / c + 4;
            h *= Math.PI / 3;
            sx += c * Math.cos(h);
            sy += c * Math.sin(h);
            weight += c;
        }
        if (n === 0 || weight === 0)
            return { x: 0, y: 0, strength: 0, valid: n > 0 };
        // How colourful the picture is overall, times how much its colours agree on one hue.
        const strength = Math.min(1, 2.2 * (colour / n) * Math.hypot(sx, sy) / weight);
        const angle = Math.atan2(sy, sx);
        return { x: Math.cos(angle) * strength, y: Math.sin(angle) * strength, strength: strength, valid: true };
    }

    // The wallpaper: the theme's (Theme.wallpaper), else the one the Halcyon shell last set.
    readonly property string wallpaper: Theme.wallpaper !== "" ? Theme.wallpaper.replace(/^file:\/\//, "") : shellWallpaper
    property string shellWallpaper: ""
    FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/quickshell/user/generated/wallpaper/path.txt"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.shellWallpaper = text().trim()
    }

    QtObject {
        id: wall
        property real x: 0
        property real y: 0
        property real strength: 0
        property bool valid: false
    }
    onWallpaperChanged: wallRead.restart()
    Timer {
        id: wallRead
        interval: 300
        onTriggered: if (root.wallpaper !== "") wallProc.running = true
    }
    Component.onCompleted: wallRead.restart()
    Process {
        id: wallProc
        command: ["magick", root.wallpaper + "[0]", "-resize", "24x24!", "-depth", "8", "txt:-"]
        stdout: StdioCollector {
            onStreamFinished: {
                const t = root.analyse(text);
                wall.x = t.x;
                wall.y = t.y;
                wall.strength = t.strength;
                wall.valid = t.valid;
            }
        }
    }

    // The focused app's icon, read again a moment after the focus settles; remembered per app.
    readonly property string appId: ToplevelManager.activeToplevel?.appId ?? ""
    readonly property string appIcon: {
        if (root.appId === "")
            return "";
        const entry = DesktopEntries.heuristicLookup(root.appId);
        return entry?.icon ?? root.appId;
    }
    property var cache: ({})
    QtObject {
        id: app
        property real x: 0
        property real y: 0
        property real strength: 0
        property bool valid: false
    }
    onAppIconChanged: appRead.restart()
    Timer {
        id: appRead
        interval: 250
        onTriggered: {
            const known = root.cache[root.appIcon];
            if (root.appIcon === "") {
                app.valid = false;
            } else if (known) {
                app.x = known.x;
                app.y = known.y;
                app.strength = known.strength;
                app.valid = known.valid;
            } else {
                appProc.icon = root.appIcon;
                appProc.running = true;
            }
        }
    }
    Process {
        id: appProc
        property string icon: ""
        // An icon name to a file: hicolor in the data dirs (and Flatpak's), then pixmaps; a path is used as it is.
        command: ["sh", "-c", 'i="$1"; f=""; case "$i" in /*) f="$i" ;; *) '
            + 'for d in "${XDG_DATA_HOME:-$HOME/.local/share}" $(printf %s "${XDG_DATA_DIRS:-/usr/local/share:/usr/share}" | tr : " ") '
            + '/var/lib/flatpak/exports/share "$HOME/.local/share/flatpak/exports/share"; do '
            + 'for s in 256x256 128x128 scalable 512x512 96x96 64x64 48x48; do for e in png svg; do '
            + '[ -f "$d/icons/hicolor/$s/apps/$i.$e" ] && { f="$d/icons/hicolor/$s/apps/$i.$e"; break 3; }; '
            + 'done; done; done; '
            + '[ -z "$f" ] && for e in png svg xpm; do [ -f "/usr/share/pixmaps/$i.$e" ] && { f="/usr/share/pixmaps/$i.$e"; break; }; done ;; esac; '
            + '[ -n "$f" ] && exec magick -background none "$f[0]" -resize 24x24! -depth 8 txt:-',
            "summit-tone", appProc.icon]
        stdout: StdioCollector {
            onStreamFinished: {
                const t = root.analyse(text);
                const cache = root.cache;
                cache[appProc.icon] = t;
                root.cache = cache;
                if (appProc.icon === root.appIcon) {
                    app.x = t.x;
                    app.y = t.y;
                    app.strength = t.strength;
                    app.valid = t.valid;
                }
            }
        }
    }
}
