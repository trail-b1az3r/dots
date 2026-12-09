pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Widgets
import qs.common
import qs.services

// Summit's menus, in Summit itself (they were Rofi): one pane of frosted glass in the middle of the focused screen.
//
//   apps       the apps, searched as you type (Super+Space, the mountain, the dock's grid); Tab: Documents
//   docs       your documents, searched by what they say (`frontline docs`, local only); Enter searches, then opens
//   windows    the open windows, last used first (Alt+Tab): Enter goes to one, Alt+1…9 sends it to that
//              workspace, Shift+Enter to a new one
//   clipboard  the clipboard history (cliphist, Super+V): Enter copies one again, Shift+Delete forgets it
//   power      lock, log out, sleep, restart, shut down (Super+Escape, the power button)
//   forecast   the week's weather (the bar's weather), when halcyon-forecast's own window is not built
//
// Arrows or the wheel choose, Enter or a click picks, Esc clears the search and then closes, a click outside closes,
// and the same key again closes. `halcyon/summit/rofi-menu` is what the keys run when Summit is not running.
Scope {
    id: root

    property string mode: ""          // "" is closed
    readonly property bool open: mode !== ""
    property string query: ""
    property int sel: 0
    property var clips: []            // cliphist's lines: "id<TAB>preview"
    property var docs: []             // `frontline docs search --json` hits
    property string docsNote: ""
    property bool docsBusy: false
    readonly property string user: Quickshell.env("USER") || "you"

    function toggle(which) {
        if (root.mode === which) {
            root.close();
            return;
        }
        root.query = "";
        root.sel = which === "power" ? 4 : 0;
        root.mode = which;
        if (which === "windows")
            Hyprland.refreshToplevels();
        else if (which === "clipboard")
            clipList.running = true;
        else if (which === "docs") {
            root.docs = [];
            root.docsNote = "Type words and press Enter to search your documents (\"a phrase\", NOT word).";
        }
    }
    function close() { root.mode = ""; }

    Connections {
        target: Actions
        function onMenuRequested(which) { root.toggle(which); }
    }

    // --- what each menu lists ---------------------------------------------------------------------------------------

    // Apps: name first, then a word of it, then anywhere in it, then its generic name, keywords and comment.
    readonly property var apps: {
        const all = DesktopEntries.applications.values.filter(e => !e.noDisplay && e.name);
        const q = root.query.trim().toLowerCase();
        const byName = (a, b) => a.name.localeCompare(b.name);
        if (q === "")
            return all.slice().sort(byName);
        const score = e => {
            const name = e.name.toLowerCase();
            if (name.startsWith(q)) return 0;
            if (name.split(/[\s\-_.]+/).some(w => w.startsWith(q))) return 1;
            if (name.includes(q)) return 2;
            const more = [e.genericName ?? "", (e.keywords ?? []).join(" "), e.comment ?? "", e.id ?? ""].join(" ").toLowerCase();
            return more.includes(q) ? 3 : 9;
        };
        return all.map(e => ({ e: e, s: score(e) })).filter(x => x.s < 9)
            .sort((a, b) => a.s - b.s || byName(a.e, b.e)).map(x => x.e);
    }
    // Windows, last used first, from Hyprland's client list.
    readonly property var windows: {
        const q = root.query.trim().toLowerCase();
        return Hyprland.toplevels.values.map(t => t.lastIpcObject).filter(w => w && w.address && (w.workspace?.id ?? -1) !== -1)
            .sort((a, b) => (a.focusHistoryID ?? 999) - (b.focusHistoryID ?? 999))
            .filter(w => q === "" || `${w.title} ${w.class}`.toLowerCase().includes(q));
    }
    readonly property var clipsShown: {
        const q = root.query.trim().toLowerCase();
        return q === "" ? root.clips : root.clips.filter(c => c.toLowerCase().includes(q));
    }
    readonly property var powerItems: [
        { icon: "lock", label: "Lock" },
        { icon: "logout", label: "Log out" },
        { icon: "bedtime", label: "Sleep" },
        { icon: "restart_alt", label: "Restart" },
        { icon: "power_settings_new", label: "Shut down" }
    ]
    readonly property int count: mode === "apps" ? apps.length : mode === "windows" ? windows.length
        : mode === "clipboard" ? clipsShown.length : mode === "docs" ? docs.length : mode === "power" ? 5 : 0

    // --- what picking one does --------------------------------------------------------------------------------------

    function iconFor(name) {
        if (!name)
            return Quickshell.iconPath("application-x-executable");
        return name.startsWith("/") ? "file://" + name : Quickshell.iconPath(name, "application-x-executable");
    }
    function appIconFor(cls) {
        const entry = cls ? DesktopEntries.heuristicLookup(cls) : null;
        return root.iconFor(entry?.icon ?? (cls ?? "").toLowerCase());
    }
    function activate(index, how) {
        if (index < 0 || index >= root.count)
            return;
        switch (root.mode) {
        case "apps":
            root.apps[index].execute();
            root.close();
            break;
        case "docs":
            Quickshell.execDetached(["xdg-open", root.docs[index].path]);
            root.close();
            break;
        case "windows": {
            const address = root.windows[index].address;
            if (how === "") {
                Hyprland.dispatch(`hl.dsp.focus({ window = "address:${address}" })`);
            } else {
                // Sent there without following it: you stay where you are. "new" is the first free workspace.
                let target = how;
                if (how === "new") {
                    const used = Hyprland.workspaces.values.map(w => w.id);
                    target = String(Array.from({ length: 99 }, (_, i) => i + 1).find(i => !used.includes(i)));
                }
                Hyprland.dispatch(`hl.dsp.window.move({ workspace = "${target}", follow = false, window = "address:${address}" })`);
            }
            root.close();
            break;
        }
        case "clipboard": {
            const line = root.clipsShown[index];
            if (how === "forget") {
                Quickshell.execDetached(["sh", "-c", 'printf "%s" "$1" | cliphist delete', "sh", line]);
                root.clips = root.clips.filter(c => c !== line);
                root.sel = Math.min(root.sel, Math.max(0, root.clipsShown.length - 1));
            } else {
                Quickshell.execDetached(["sh", "-c", 'printf "%s" "$1" | cliphist decode | wl-copy', "sh", line]);
                root.close();
            }
            break;
        }
        case "power": {
            const halcyon = Actions.halcyon;
            const commands = [
                [halcyon + "/lock"],
                ["sh", "-c", "hyprctl dispatch 'hl.dsp.exit()' >/dev/null 2>&1 || hyprctl dispatch exit >/dev/null 2>&1 || loginctl terminate-session \"${XDG_SESSION_ID:-}\""],
                ["systemctl", "suspend"],
                ["systemctl", "reboot"],
                ["systemctl", "poweroff"]
            ];
            root.close();
            Quickshell.execDetached(commands[index]);
            break;
        }
        }
    }
    function searchDocs() {
        const q = root.query.trim();
        if (q === "") {
            root.docsNote = "Type words to search for.";
            return;
        }
        root.docsBusy = true;
        root.docsNote = "Searching…";
        docSearch.command = ["sh", "-c",
            'cli=""; for n in "${FRONTLINE_CLI:-}" frontline nexora; do [ -n "$n" ] && command -v "$n" >/dev/null 2>&1 && { cli=$n; break; }; done; '
            + '[ -n "$cli" ] || exit 3; exec "$cli" docs search --json -n 30 "$1"', "sh", q];
        docSearch.running = true;
    }

    Process {
        id: clipList
        command: ["sh", "-c", "command -v cliphist >/dev/null || exit 3; cliphist list"]
        stdout: StdioCollector {
            onStreamFinished: root.clips = text.split("\n").filter(l => l.includes("\t"))
        }
        onExited: code => {
            if (code === 3)
                root.clips = ["0\tClipboard history is off: install cliphist for it"];
        }
    }
    Process {
        id: docSearch
        stdout: StdioCollector {
            onStreamFinished: {
                root.docsBusy = false;
                try {
                    root.docs = JSON.parse(text || "[]");
                } catch (e) {
                    root.docs = [];
                }
                root.sel = 0;
                root.docsNote = root.docs.length ? `Results for ${root.query.trim()} · Enter opens`
                    : `Nothing found for ${root.query.trim()} (run frontline docs index once if nothing is indexed yet)`;
            }
        }
        onExited: code => {
            if (code === 3) {
                root.docsBusy = false;
                root.docsNote = "Document search comes with Frontline Linux (frontline docs).";
            }
        }
    }

    // --- the pane ---------------------------------------------------------------------------------------------------

    Loader {
        active: root.open
        sourceComponent: PanelWindow {
            id: win
            screen: Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0]
            WlrLayershell.namespace: "summit-menu"
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            exclusionMode: ExclusionMode.Ignore
            color: "transparent"
            anchors { top: true; bottom: true; left: true; right: true }

            MouseArea {
                anchors.fill: parent
                onClicked: root.close()
            }

            Glass {
                id: panel
                readonly property bool list: root.mode !== "power" && root.mode !== "forecast"
                width: root.mode === "power" ? 560 : root.mode === "forecast" ? 440 : Math.min(640, win.width - 80)
                height: root.mode === "power" ? 196 : root.mode === "forecast" ? 120 + Math.max(1, Weather.days.length) * 44
                    : Math.min(540, win.height - 160)
                anchors.horizontalCenter: parent.horizontalCenter
                y: Math.round(win.height * 0.2)
                radius: 24
                tint: Theme.glassTint + 0.16
                opacity: 0
                scale: 0.97
                Component.onCompleted: { opacity = 1; scale = 1; search.forceActiveFocus(); }
                Behavior on opacity { NumberAnimation { duration: 140 } }
                Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                Behavior on height { NumberAnimation { duration: Theme.animMs; easing.type: Easing.OutCubic } }

                MouseArea { anchors.fill: parent }   // clicks on the pane stay on it

                // The title (and the two tabs, for apps and documents), and the search.
                Row {
                    id: head
                    x: 22; y: 18
                    spacing: 6
                    Repeater {
                        model: root.mode === "apps" || root.mode === "docs"
                            ? [{ m: "apps", t: "Apps", i: "apps" }, { m: "docs", t: "Documents", i: "description" }]
                            : [{ m: root.mode, i: { windows: "select_window", clipboard: "content_paste", power: "power_settings_new", forecast: "partly_cloudy_day" }[root.mode] ?? "apps",
                                 t: { windows: "Windows", clipboard: "Clipboard", power: `Goodbye for now, ${root.user}`, forecast: Weather.place || "Weather" }[root.mode] ?? "" }]
                        delegate: Rectangle {
                            id: tab
                            required property var modelData
                            readonly property bool on: root.mode === modelData.m
                            height: 32
                            width: tabRow.implicitWidth + 24
                            radius: 16
                            color: on && (root.mode === "apps" || root.mode === "docs") ? Theme.alpha(Theme.text, 0.1) : "transparent"
                            Row {
                                id: tabRow
                                anchors.centerIn: parent
                                spacing: 7
                                Symbol { name: tab.modelData.i; size: 17; color: tab.on ? Theme.text : Theme.muted; anchors.verticalCenter: parent.verticalCenter }
                                Text {
                                    text: tab.modelData.t
                                    color: tab.on ? Theme.text : Theme.muted
                                    font.family: Theme.font
                                    font.pixelSize: 14
                                    font.weight: tab.on ? Font.DemiBold : Font.Normal
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                            MouseArea {
                                anchors.fill: parent
                                enabled: !tab.on
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.toggle(tab.modelData.m)
                            }
                        }
                    }
                }

                Rectangle {
                    id: field
                    visible: panel.list
                    x: 18
                    y: 60
                    width: parent.width - 36
                    height: 40
                    radius: 20
                    color: Theme.alpha(Theme.text, 0.07)
                    Symbol { x: 13; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 18; color: Theme.muted }
                    TextInput {
                        id: search
                        x: 40
                        width: parent.width - 54
                        anchors.verticalCenter: parent.verticalCenter
                        text: root.query
                        onTextEdited: { root.query = text; root.sel = 0; }
                        color: Theme.text
                        selectionColor: Theme.alpha(Theme.accent, 0.4)
                        font.family: Theme.font
                        font.pixelSize: 14
                        clip: true
                        Text {
                            visible: search.text === ""
                            text: root.mode === "docs" ? "Words to look for, then Enter" : root.mode === "windows" ? "Find a window"
                                : root.mode === "clipboard" ? "Find in the clipboard" : "Type to search"
                            color: Theme.muted
                            font: search.font
                        }
                        Keys.onPressed: event => {
                            const k = event.key, shift = event.modifiers & Qt.ShiftModifier, alt = event.modifiers & Qt.AltModifier;
                            const step = d => { if (root.count > 0) { root.sel = Math.max(0, Math.min(root.count - 1, root.sel + d)); } };
                            if (k === Qt.Key_Escape) {
                                if (root.query !== "") root.query = ""; else root.close();
                            } else if (k === Qt.Key_Down || (k === Qt.Key_Right && root.mode === "power")) step(1);
                            else if (k === Qt.Key_Up || (k === Qt.Key_Left && root.mode === "power")) step(-1);
                            else if (k === Qt.Key_PageDown) step(8);
                            else if (k === Qt.Key_PageUp) step(-8);
                            else if (k === Qt.Key_Tab || k === Qt.Key_Backtab) {
                                if (root.mode === "apps" || root.mode === "docs") {
                                    const q = root.query;
                                    root.toggle(root.mode === "apps" ? "docs" : "apps");
                                    root.query = q;
                                } else if (root.mode === "windows") step(shift ? -1 : 1);   // Alt+Tab, Tab, Tab…
                            } else if (k === Qt.Key_Delete && shift && root.mode === "clipboard") root.activate(root.sel, "forget");
                            else if (alt && k >= Qt.Key_1 && k <= Qt.Key_9 && root.mode === "windows") root.activate(root.sel, String(k - Qt.Key_0));
                            else if (k === Qt.Key_Return || k === Qt.Key_Enter) {
                                if (root.mode === "docs" && (root.docs.length === 0 || shift)) root.searchDocs();
                                else root.activate(root.sel, root.mode === "windows" && shift ? "new" : "");
                            } else return;
                            event.accepted = true;
                        }
                    }
                }

                // The list: an icon, a line, and a quieter line under it.
                ListView {
                    id: listView
                    visible: panel.list
                    x: 12
                    y: 112
                    width: parent.width - 24
                    height: parent.height - y - hint.height - 30
                    clip: true
                    spacing: 2
                    currentIndex: root.sel
                    highlightMoveDuration: 90
                    boundsBehavior: Flickable.StopAtBounds
                    model: root.mode === "apps" ? root.apps : root.mode === "windows" ? root.windows
                        : root.mode === "clipboard" ? root.clipsShown : root.mode === "docs" ? root.docs : []
                    highlight: Rectangle { radius: 14; color: Theme.alpha(Theme.accent, 0.16) }
                    delegate: Item {
                        id: row
                        required property var modelData
                        required property int index
                        width: listView.width
                        height: root.mode === "clipboard" ? 40 : 50
                        readonly property bool image: root.mode === "clipboard" && /\[\[ binary data/.test(String(modelData))
                        readonly property string title: root.mode === "apps" ? modelData.name
                            : root.mode === "windows" ? (modelData.title || modelData.class || "Window").replace(/\s+/g, " ")
                            : root.mode === "clipboard" ? String(modelData).split("\t").slice(1).join(" ").replace(/\s+/g, " ")
                            : (modelData.title || String(modelData.path).split("/").pop())
                        readonly property string detail: root.mode === "apps" ? (modelData.genericName || modelData.comment || "")
                            : root.mode === "windows" ? `${modelData.class} · workspace ${modelData.workspace?.name ?? modelData.workspace?.id}`
                            : root.mode === "docs" ? ((modelData.snippet ?? "").replace(/\s+/g, " ") || modelData.path) : ""
                        IconImage {
                            visible: root.mode === "apps" || root.mode === "windows"
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            implicitSize: 30
                            asynchronous: true
                            source: !visible ? "" : root.mode === "apps" ? root.iconFor(row.modelData.icon) : root.appIconFor(row.modelData.class)
                        }
                        Symbol {
                            visible: root.mode === "clipboard" || root.mode === "docs"
                            x: 16
                            anchors.verticalCenter: parent.verticalCenter
                            name: root.mode === "docs" ? "description" : row.image ? "image" : "content_paste"
                            size: 20
                            color: Theme.muted
                        }
                        Column {
                            x: 54
                            width: parent.width - 66
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 1
                            Text {
                                width: parent.width
                                text: row.title
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                color: Theme.text
                                font.family: root.mode === "clipboard" && !row.image ? Theme.mono : Theme.font
                                font.pixelSize: root.mode === "clipboard" ? 13 : 14
                                font.weight: root.mode === "clipboard" ? Font.Normal : Font.Medium
                            }
                            Text {
                                visible: row.detail !== ""
                                width: parent.width
                                text: row.detail
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                color: Theme.muted
                                font.family: Theme.font
                                font.pixelSize: 12
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onEntered: root.sel = row.index
                            onClicked: root.activate(row.index, "")
                        }
                    }
                }
                Text {
                    anchors.centerIn: listView
                    visible: panel.list && root.count === 0
                    width: listView.width - 40
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: root.mode === "docs" ? root.docsNote : root.mode === "windows" ? "No windows open"
                        : root.mode === "clipboard" ? "Nothing copied yet" : "No app matches"
                    color: Theme.muted
                    font.family: Theme.font
                    font.pixelSize: 13
                }

                // What the keys do, quietly, at the bottom.
                Text {
                    id: hint
                    visible: panel.list
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 14
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: ({ apps: "Enter opens · Tab: documents",
                             docs: root.docs.length ? root.docsNote + " · Shift+Enter searches again" : "Enter searches · Tab: apps",
                             windows: "Enter goes to it · Alt+1…9 sends it to that workspace · Shift+Enter to a new one",
                             clipboard: "Enter copies it again · Shift+Delete forgets it" })[root.mode] ?? ""
                    color: Theme.alpha(Theme.muted, 0.9)
                    font.family: Theme.font
                    font.pixelSize: 11
                }

                // Power: five plain buttons in a row, Shut down chosen.
                Row {
                    visible: root.mode === "power"
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 66
                    spacing: 10
                    Repeater {
                        model: root.mode === "power" ? root.powerItems : []
                        delegate: Rectangle {
                            id: btn
                            required property var modelData
                            required property int index
                            readonly property bool chosen: root.sel === index
                            width: 96
                            height: 100
                            radius: 20
                            color: chosen ? Theme.alpha(Theme.accent, 0.22) : hover.containsMouse ? Theme.alpha(Theme.text, 0.1) : Theme.alpha(Theme.text, 0.05)
                            Behavior on color { ColorAnimation { duration: Theme.animMs } }
                            Column {
                                anchors.centerIn: parent
                                spacing: 8
                                Symbol {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    name: btn.modelData.icon
                                    size: 28
                                    fill: btn.chosen ? 1 : 0
                                    color: btn.chosen ? Theme.accent : Theme.text
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: btn.modelData.label
                                    color: Theme.text
                                    font.family: Theme.font
                                    font.pixelSize: 13
                                }
                            }
                            MouseArea {
                                id: hover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onEntered: root.sel = btn.index
                                onClicked: root.activate(btn.index, "")
                            }
                        }
                    }
                }

                // The forecast: now, then a row a day.
                Column {
                    visible: root.mode === "forecast"
                    x: 22
                    y: 60
                    width: parent.width - 44
                    spacing: 2
                    Text {
                        text: Weather.ready ? `${Math.round(Weather.temperature)}${Weather.unit} · ${Weather.words(Weather.code)} now` : "No forecast yet: right-click the weather in the bar to fetch it"
                        color: Theme.muted
                        font.family: Theme.font
                        font.pixelSize: 13
                        bottomPadding: 8
                    }
                    Repeater {
                        model: root.mode === "forecast" ? Weather.days : []
                        delegate: Item {
                            id: day
                            required property var modelData
                            required property int index
                            width: parent.width
                            height: 42
                            Text {
                                width: 96
                                anchors.verticalCenter: parent.verticalCenter
                                text: day.index === 0 ? "Today" : new Date(day.modelData.date + "T12:00").toLocaleDateString(Qt.locale(), "dddd")
                                color: Theme.text
                                font.family: Theme.font
                                font.pixelSize: 14
                            }
                            Symbol {
                                x: 104
                                anchors.verticalCenter: parent.verticalCenter
                                name: Weather.icon(day.modelData.weather_code, true)
                                size: 22
                            }
                            Text {
                                x: 140
                                anchors.verticalCenter: parent.verticalCenter
                                text: Weather.words(day.modelData.weather_code) + ((day.modelData.rain ?? 0) >= 20 ? ` · ${day.modelData.rain}% rain` : "")
                                color: Theme.muted
                                font.family: Theme.font
                                font.pixelSize: 13
                            }
                            Text {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                text: `${Math.round(day.modelData.max)}° / ${Math.round(day.modelData.min)}°`
                                color: Theme.text
                                font.family: Theme.font
                                font.pixelSize: 14
                                font.features: { "tnum": 1 }
                            }
                        }
                    }
                }
            }
        }
    }
}
