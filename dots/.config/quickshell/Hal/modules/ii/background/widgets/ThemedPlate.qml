pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes
import "revolver/RevolverStyles.js" as Styles
import "../../../common/neu"

/**
 * The plate behind a wallpaper widget, in the active Halcyon theme's shapes: the same look as the revolver's drum.
 *
 *   kind "disc"   a clock face: a glowing ring (Red Sun), a cut glass octagon (glass themes), a flat squircle with no edge (HyperNeo),
 *                 a gold rail (Star Rail), a keycap (the anime themes; Manga Ink Dark's in negative), a hush (Silence),
 *                 a soft dome pressed out of the page (Neumorph)
 *   kind "card"   a card: a dusk capsule with an ember edge, a cut stone, a squircle card, a gold-framed card, a keycap,
 *                 or Silence's near-black card with a red hairline. Sword Art Online has none: its widgets stand on
 *                 the wallpaper.
 *
 * Drawn with QtQuick.Shapes only, in one multisampled layer, so it is smooth on any Qt 6.
 */
Item {
    id: plate

    property string themeId: ""
    property string kind: "disc"
    property color colBase: "#3a2c3c"
    property color colOn: "#f3e6e4"
    property color colAccent: "#ff8a7a"
    property color colGlow: "#ff4940"
    property color colHot: "#ffe2d6"
    /** 0..1, how strongly a Red Sun plate glows. */
    property real glow: 0.85

    readonly property var style: Styles.styleFor(themeId)
    readonly property bool redSun: style.id === "red-sun"
    readonly property bool keycap: style.plate === "keycap"
    readonly property bool hush: style.plate === "hush"
    readonly property bool sao: style.plate === "sao"
    // HyperNeo: one flat smoked colour, no outline and no lit edge (the windows carry the only outline on screen).
    readonly property bool calm: style.id === "hyperneo"
    // Manga Ink: the dock's own manga panel (dock/DockFrame.qml), so the cards and the dock are drawn alike.
    readonly property bool manga: style.plate === "manga"
    // Neumorph: no outline or fill of its own, the page's material pressed up (common/neu/Neu.qml).
    readonly property bool neu: style.plate === "neu"
    // A keycap is solid ink, whatever the shell's transparency: the panel colour it is given is see-through when
    // transparency is on, which washed the cards out on the anime themes' white wallpapers.
    readonly property color solidBase: style.base ? style.base : Qt.rgba(colBase.r, colBase.g, colBase.b, 1)
    // The key's outline and side: darker than the key, or (Manga Ink Dark) paper.
    readonly property color keyEdge: style.edge ? style.edge : Qt.darker(solidBase, 2.6)
    readonly property real pad: 26

    // Typed, so a "#RRGGBB" string is made a colour first: an untyped string has no .r, and came out black.
    function withAlpha(colour: color, alpha: real): color {
        return Qt.rgba(colour.r, colour.g, colour.b, alpha);
    }

    Loader {
        anchors.fill: parent
        active: plate.manga
        source: "../../dock/DockFrame.qml"
        onLoaded: item.kind = "ink"
    }

    Neu {
        anchors.fill: parent
        visible: plate.neu
        base: plate.solidBase
        radius: plate.kind === "disc" ? Math.min(width, height) / 2 : Math.min(28, height / 4)
        corner: plate.kind === "disc" ? 2.0 : 4.0
        distance: Math.max(8, Math.min(width, height) * 0.06)
        convex: plate.kind === "disc" ? 0.6 : 0.25
    }

    Item {
        id: surface
        visible: !plate.manga && !plate.sao && !plate.neu
        x: -plate.pad
        y: -plate.pad
        width: plate.width + 2 * plate.pad
        height: plate.height + 2 * plate.pad
        layer.enabled: true
        layer.samples: 4
        layer.smooth: true

        Item {
            x: plate.pad
            y: plate.pad
            width: plate.width
            height: plate.height

            // Keycap: a hard shadow straight down, the key's side showing under it.
            Shape {
                x: 0
                y: 6
                width: plate.width
                height: plate.height
                visible: plate.keycap
                ShapePath {
                    strokeWidth: 2.5
                    strokeColor: plate.keyEdge
                    fillColor: plate.keyEdge
                    PathSvg { path: Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, 2) }
                }
            }

            // Shadow under solid plates.
            Shape {
                anchors.fill: parent
                y: 5
                visible: !plate.keycap
                opacity: plate.redSun ? 0 : plate.hush ? 0.6 : plate.sao ? 0.22 : 0.3
                ShapePath {
                    strokeWidth: -1
                    fillColor: "#000000"
                    PathSvg { path: Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, 2) }
                }
            }

            // Red Sun: the ring's light round the plate.
            Shape {
                anchors.fill: parent
                visible: plate.redSun
                Instantiator {
                    model: [{ w: 34, a: 0.12 }, { w: 19, a: 0.28 }, { w: 9, a: 0.62 }]
                    delegate: ShapePath {
                        required property var modelData
                        strokeWidth: modelData.w
                        strokeColor: plate.withAlpha(plate.colGlow, modelData.a * plate.glow)
                        fillColor: "transparent"
                        PathSvg { path: Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, 3) }
                    }
                    onObjectAdded: (index, object) => sunGlow.data.push(object)
                }
                id: sunGlow
            }

            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeWidth: plate.calm ? -1 : plate.keycap ? 2.5 : plate.redSun ? 2.4 : plate.hush ? 1 : (plate.style.drum === "rail" ? 2 : 1.2)
                    strokeColor: plate.calm ? "transparent"
                               : plate.keycap ? plate.keyEdge
                               : plate.sao ? plate.keyEdge
                               : plate.hush ? plate.withAlpha(plate.colOn, 0.09)
                               : plate.redSun ? plate.colGlow
                               : plate.style.drum === "rail" ? plate.colAccent
                               : plate.style.drum === "facets" ? plate.withAlpha("#ffffff", 0.55)
                               : plate.withAlpha(plate.colOn, 0.14)
                    fillGradient: LinearGradient {
                        x1: 0; y1: 0; x2: plate.width * 0.35; y2: plate.height
                        GradientStop {
                            position: 0.0
                            color: plate.calm ? plate.withAlpha("#171112", 0.9)
                                 : plate.keycap ? Qt.lighter(plate.solidBase, 1.08)
                                 : plate.sao ? "#FFFFFF"
                                 : plate.hush ? plate.withAlpha("#0a0809", 0.9)
                                 : plate.redSun ? plate.withAlpha("#1c1018", 0.78)
                                 : plate.style.drum === "facets" ? plate.withAlpha("#ffffff", 0.16)
                                 : Qt.lighter(plate.colBase, 1.16)
                        }
                        GradientStop {
                            position: 1.0
                            color: plate.calm ? plate.withAlpha("#171112", 0.9)
                                 : plate.keycap ? Qt.lighter(plate.solidBase, 1.08)
                                 : plate.sao ? "#E2E7EC"
                                 : plate.hush ? plate.withAlpha("#020102", 0.92)
                                 : plate.redSun ? plate.withAlpha("#09060c", 0.86)
                                 : plate.style.drum === "facets" ? plate.withAlpha(plate.colAccent, 0.07)
                                 : Qt.darker(plate.colBase, 1.22)
                        }
                    }
                    PathSvg { path: Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, 2) }
                }
                // A thin hot line on Red Sun's edge, and a lit top edge on the others.
                ShapePath {
                    strokeWidth: plate.redSun ? 1 : 1.6
                    strokeColor: plate.keycap ? plate.withAlpha(plate.style.edge ? plate.style.edge : plate.colOn, 0.78)
                               : plate.hush || plate.calm ? "transparent"
                               : plate.redSun ? plate.withAlpha(plate.colHot, 0.85) : plate.withAlpha("#ffffff", plate.style.drum === "facets" ? 0.3 : 0.12)
                    fillColor: "transparent"
                    PathSvg { path: Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, plate.redSun ? 2 : 5) }
                }
            }

            // Sword Art Online: the orange rule along the top, brightest in the middle, and the white notch at its left.
            Rectangle {
                visible: plate.sao
                anchors.top: parent.top
                anchors.topMargin: 3
                anchors.horizontalCenter: parent.horizontalCenter
                width: parent.width * 0.56
                height: 2
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: plate.withAlpha("#F5A43B", 0) }
                    GradientStop { position: 0.5; color: "#F5A43B" }
                    GradientStop { position: 1.0; color: plate.withAlpha("#F5A43B", 0) }
                }
            }
            Rectangle {
                visible: plate.sao && plate.kind === "card"
                x: 10
                y: 10
                width: 7
                height: 7
                rotation: 45
                color: "#FFFFFF"
                border.width: 1
                border.color: plate.keyEdge
            }

            // Silence: the red hairline along the bottom, brightest in the middle.
            Rectangle {
                visible: plate.hush
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 2
                anchors.horizontalCenter: parent.horizontalCenter
                width: parent.width * 0.7
                height: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: plate.withAlpha(plate.colAccent, 0) }
                    GradientStop { position: 0.5; color: plate.withAlpha(plate.colAccent, 0.9) }
                    GradientStop { position: 1.0; color: plate.withAlpha(plate.colAccent, 0) }
                }
            }

            // Star Rail: an inner frame line; glass: two facet cuts.
            Shape {
                anchors.fill: parent
                visible: plate.style.drum === "rail" || plate.style.drum === "facets"
                ShapePath {
                    strokeWidth: 1
                    strokeColor: plate.style.drum === "rail" ? plate.withAlpha(plate.colAccent, 0.5) : plate.withAlpha("#ffffff", 0.22)
                    fillColor: "transparent"
                    PathSvg {
                        path: plate.style.drum === "rail" ? Styles.plateOutline(plate.style, plate.kind, plate.width, plate.height, 8)
                            : "M " + plate.width * 0.12 + " " + plate.height * 0.12 + " L " + plate.width * 0.62 + " " + plate.height * 0.98
                              + " M " + plate.width * 0.98 + " " + plate.height * 0.3 + " L " + plate.width * 0.4 + " " + plate.height * 0.02
                    }
                }
            }
        }
    }
}
