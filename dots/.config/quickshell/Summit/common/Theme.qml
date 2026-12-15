pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

/**
 * Summit's look: colours, type and sizes. The colours come from the active Halcyon theme (halcyon-theme writes them to
 * ~/.local/state/halcyon/summit.json when a theme runs Summit) and change with it; until then, HyperNeo v2's.
 */
Singleton {
    id: root

    readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/halcyon"
    property var data: ({})
    readonly property var c: data.colors ?? ({})

    // Colours ----------------------------------------------------------------------------------------------------
    // The theme's own colours. Summit shows them as they are with "follow": "theme" in your colours; by default
    // ("wallpaper") it takes their lightness and gives them the hue of the wallpaper and the focused app (common/Tone.qml),
    // only as strongly as those are colourful: a grey wallpaper gives grey panes, not the theme's navy.
    readonly property color themeBackground: c.background ?? "#0B1322"
    readonly property color themeSurface: c.surface ?? "#101A2C"
    readonly property color themeSurfaceHigh: c.surface_high ?? "#18243A"
    readonly property color themeText: c.text ?? "#E8EDF6"
    readonly property color themeMuted: c.muted ?? "#93A0B6"
    readonly property color themeAccent: c.accent ?? "#9CC0FF"

    readonly property string follow: prefsColors.follow === "theme" ? "theme" : "wallpaper"
    readonly property bool followsTone: follow === "wallpaper" && Tone.ready
    // The tone's hue at the given saturation (scaled by how colourful the tone is) and the colour's own lightness.
    function toned(colour, saturation) {
        return Qt.hsla(Tone.hue, Math.min(1, saturation * Tone.strength), colour.hslLightness, 1);
    }

    readonly property color background: followsTone ? toned(themeBackground, 0.35) : themeBackground
    readonly property color surface: followsTone ? toned(themeSurface, 0.35) : themeSurface
    readonly property color surfaceHigh: followsTone ? toned(themeSurfaceHigh, 0.35) : themeSurfaceHigh
    readonly property color text: followsTone ? toned(themeText, 0.12) : themeText
    readonly property color muted: followsTone ? toned(themeMuted, 0.18) : themeMuted
    // Your own colours (Settings > Summit > Colours, ~/.config/halcyon/summit.json "colors") over the theme's: an
    // accent, and the glass's strength and tone. An accent of yours gets its text colour worked out to read on it.
    readonly property bool ownAccent: /^#[0-9a-fA-F]{6}$/.test(prefsColors.accent ?? "")
    // Following the wallpaper, the accent is its hue, as strong as the wallpaper is colourful (a grey one gives a light
    // grey accent) and as light as the theme's accent, so text on it reads the same.
    readonly property color accent: ownAccent ? prefsColors.accent
        : followsTone ? Qt.hsla(Tone.hue, 0.7 * Math.sqrt(Tone.strength), Math.max(0.62, themeAccent.hslLightness), 1)
        : themeAccent
    readonly property color accentText: ownAccent || followsTone ? (luminance(accent) > 0.55 ? "#101418" : "#FFFFFF")
        : (c.accent_text ?? "#0B1A33")
    readonly property color warm: c.warm ?? "#E8C79A"
    readonly property color outline: c.outline ?? "#FFFFFF"
    // Frosted glass: how much of the surface colour tints the blurred wallpaper behind the bars, menus and popups.
    readonly property real glassTint: (prefsColors.glass_tint ?? -1) >= 0 ? prefsColors.glass_tint : (data.glass_tint ?? data.bar_opacity ?? 0.42)
    readonly property real barOpacity: glassTint

    // The frost's own colour. "neutral" (the default): the surface's lightness with no hue (glass tinted with the theme's
    // surface took on its colour: HyperNeo v2's navy turned every pane blue). Following the wallpaper, neutral frost
    // takes a faint touch of its hue, so the panes sit with what is behind them. "theme": the theme's surface as it is.
    // "accent": the surface's lightness in the accent's hue.
    readonly property string glassTone: prefsColors.glass_tone ?? "neutral"
    readonly property color glass: glassTone === "theme" ? themeSurface
        : glassTone === "accent" ? Qt.hsla(accent.hslHue, Math.min(0.45, accent.hslSaturation), surface.hslLightness, 1)
        : followsTone ? toned(themeSurface, 0.2)
        : Qt.hsla(0, 0, surface.hslLightness, 1)

    function luminance(colour) {
        return 0.2126 * colour.r + 0.7152 * colour.g + 0.0722 * colour.b;
    }

    function alpha(colour, a) {
        return Qt.rgba(colour.r, colour.g, colour.b, a);
    }

    // Type and shape ---------------------------------------------------------------------------------------------
    // Text: Summit Sans (assets/fonts: Google Sans Flex with rounded ends, under its own name; OFL), unless Settings
    // or the theme names another. Code (keys, codes, the clipboard): Iosevka Nerd Font when it is installed
    // (ttf-iosevka-nerd), else JetBrains Mono's, else any monospace.
    // `halcyon fonts right-font` puts everything in RightFont until Summit or the computer restarts (`halcyon fonts
    // right-font off` sooner): a file in $XDG_RUNTIME_DIR, which a reboot clears, and which a Summit that starts
    // finds left over and removes, so it never outlives the Summit it was switched on in.
    readonly property string font: rightFont ? rightFontName : (prefsText !== "" ? prefsText : (data.font ?? summitSansName))
    readonly property string mono: rightFont ? rightFontName : (prefsCode !== "" ? prefsCode : installedMono)
    readonly property string summitSansName: sans.status === FontLoader.Ready ? sans.name : "Summit Sans"
    readonly property string installedMono: {
        const families = Qt.fontFamilies();
        for (const f of ["Iosevka Nerd Font", "Iosevka Nerd Font Mono", "Iosevka", "JetBrainsMono Nerd Font", "JetBrains Mono"])
            if (families.includes(f))
                return f;
        return "monospace";
    }
    FontLoader {
        id: sans
        source: Qt.resolvedUrl("../assets/fonts/SummitSans.ttf")
    }

    property bool rightFont: false
    readonly property string rightFontName: rightFontLoader.status === FontLoader.Ready ? rightFontLoader.name : "RightFont Review"
    FontLoader {
        id: rightFontLoader
        source: root.rightFont ? "file://" + (Quickshell.env("XDG_DATA_HOME") || (Quickshell.env("HOME") + "/.local/share"))
                                 + "/fonts/halcyon-rightfont/RightFont-Review-v7.ttf" : ""
    }
    readonly property string rightFontFlag: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/halcyon/right-font"
    // Until the first read is done, a flag that is there was left by an earlier Summit (or before a restart).
    property bool rightFontChecked: false
    FileView {
        path: root.rightFontFlag
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            if (!root.rightFontChecked) {
                root.rightFontChecked = true;
                root.rightFont = false;
                Quickshell.execDetached(["rm", "-f", root.rightFontFlag]);
                return;
            }
            root.rightFont = true;
        }
        onLoadFailed: {
            root.rightFontChecked = true;
            root.rightFont = false;
        }
    }

    // The fonts and colours chosen in Settings (services/Prefs.qml has the rest of that file).
    property string prefsText: ""
    property string prefsCode: ""
    property var prefsColors: ({})
    FileView {
        path: (Quickshell.env("XDG_CONFIG_HOME") || (Quickshell.env("HOME") + "/.config")) + "/halcyon/summit.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                const prefs = JSON.parse(text()) ?? {};
                root.prefsText = prefs.fonts?.text ?? "";
                root.prefsCode = prefs.fonts?.code ?? "";
                root.prefsColors = typeof prefs.colors === "object" && prefs.colors !== null ? prefs.colors : {};
            } catch (e) {
                root.prefsText = "";
                root.prefsCode = "";
                root.prefsColors = {};
            }
        }
        onLoadFailed: {
            root.prefsText = "";
            root.prefsCode = "";
            root.prefsColors = {};
        }
    }
    // The icons: Summit's own cut of Material Symbols Rounded (assets/fonts, Apache-2.0), with every icon it draws and
    // the font's fill and weight axes, so it never depends on the full font being installed (it is an AUR package).
    readonly property string iconFont: symbols.status === FontLoader.Ready ? symbols.name : "Material Symbols Rounded"
    FontLoader {
        id: symbols
        source: Qt.resolvedUrl("../assets/fonts/SummitSymbols-v5.ttf")
    }
    readonly property int fontSize: 13
    readonly property int barHeight: 38
    readonly property int gap: 10
    readonly property int radius: 14
    readonly property int animMs: 180
    // Motion: a soft spring for things that move, a quick ease for colours and fades.
    readonly property real springStiffness: 3.2
    readonly property real springDamping: 0.26
    readonly property int enterMs: 420

    readonly property string wallpaper: data.wallpaper ?? ""

    FileView {
        path: root.stateDir + "/summit.json"
        printErrors: false // halcyon-theme writes it with a theme; without one the defaults stand
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                root.data = JSON.parse(text()) ?? {};
            } catch (e) {
                root.data = {};
            }
        }
        onLoadFailed: root.data = {}
    }
}
