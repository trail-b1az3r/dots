pragma Singleton
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common.functions

Singleton {
    id: root
    property string filePath: Directories.shellConfigPath
    property alias options: configOptionsJsonAdapter
    property bool ready: false
    property int readWriteDelay: 50 // milliseconds
    property bool blockWrites: false

    function setNestedValue(nestedKey, value) {
        let keys = nestedKey.split(".");
        let obj = root.options;
        let parents = [obj];

        // Traverse and collect parent objects
        for (let i = 0; i < keys.length - 1; ++i) {
            if (!obj[keys[i]] || typeof obj[keys[i]] !== "object") {
                obj[keys[i]] = {};
            }
            obj = obj[keys[i]];
            parents.push(obj);
        }

        // Convert value to correct type using JSON.parse when safe
        let convertedValue = value;
        if (typeof value === "string") {
            let trimmed = value.trim();
            if (trimmed === "true" || trimmed === "false" || !isNaN(Number(trimmed))) {
                try {
                    convertedValue = JSON.parse(trimmed);
                } catch (e) {
                    convertedValue = value;
                }
            }
        }

        obj[keys[keys.length - 1]] = convertedValue;
    }

    Timer {
        id: fileReloadTimer
        interval: root.readWriteDelay
        repeat: false
        onTriggered: {
            configFileView.reload()
        }
    }

    Timer {
        id: fileWriteTimer
        interval: root.readWriteDelay
        repeat: false
        onTriggered: {
            configFileView.writeAdapter()
        }
    }

    FileView {
        id: configFileView
        printErrors: false // no file yet on a first run: onLoadFailed handles it
        path: root.filePath
        watchChanges: true
        blockWrites: root.blockWrites
        onFileChanged: fileReloadTimer.restart()
        onAdapterUpdated: fileWriteTimer.restart()
        onLoaded: root.ready = true
        onLoadFailed: error => {
            if (error == FileViewError.FileNotFound) {
                writeAdapter();
            }
        }

        JsonAdapter {
            id: configOptionsJsonAdapter

            property string panelFamily: "ii" // "ii", "waffle"

            // Halcyon themes. Settings > Halcyon edits these; halcyon-theme reads
            // them. "theme" is written by halcyon-theme to show what is active.
            property JsonObject halcyon: JsonObject {
                property string theme: "" // Active theme id, "" for none
                property string look: "" // Written by halcyon-theme: the theme whose look the active one wears ("" its own)
                property bool glassTheme: false // Written by halcyon-theme: the active theme has glass windows or a glass shader
                property bool liquidGlass: false // Written by halcyon-theme: the Halcyon Glass shell (`halcyon shell glass`): panels see-through over liquid glass
                property list<string> themeOrder: [] // Built-in theme ids in the order Settings lists them; the rest follow in the default order
                property bool powerButtonMenu: true // The power button opens the power menu (shut down, restart, sleep, log out) instead of powering off
                property bool themedLauncher: true // Manga Ink (and Dark) open apps from a book, After ICEY from a phone, instead of the overview
                property bool themeIcons: true // After ICEY and Manga Ink (and Dark) use their icon pack (halcyon icons), made from the icons in use
                property bool easyEffects: false // Start EasyEffects at login (halcyon audio easyeffects on|off); off because it takes over the default output and microphone
                property JsonObject idleTheme: JsonObject {
                    // When the computer is left alone (no keyboard or mouse) for `minutes`, switch theme: the next one,
                    // a random one, or `theme`. With `every` above 0, keep switching that often while you are away.
                    // `restore` puts the theme from before back when you return. Videos and server mode hold it off.
                    property bool enable: false
                    property int minutes: 10
                    property string mode: "next" // "next", "random", "one"
                    property string theme: ""
                    property int every: 0
                    property bool restore: true
                }
                property list<string> hiddenThemes: [] // Built-in theme ids hidden from Settings; "Show hidden themes" brings them back
                property list<string> collapsedSections: [] // Settings sections folded shut, by title; a click on the title opens them again
                property list<var> switchRules: [] // When the theme switches (Settings > Halcyon): { theme ("*" any, "off"), when "to"/"from", action "widget"/"icons"/"effects"/"placement"/"setting"/"command", target, value, restore }
                property list<var> autoApply: [] // Schedules from Settings: { theme, time "HH:MM" or "sunset"/"sunrise" with an optional offset in minutes ("sunset-30"), days (ISO weekdays, empty for every day), weather }
                property string location: "" // "lat,lon" for sunset and sunrise schedules; "" uses the bar's weather location
                property bool customThemeHelpDismissed: false // "Do not show again" on the question asked after making a custom theme
                property string effects: "default" // "default" (theme's own), "full", "light", "off"
                // Star Rail characters: the random pick and the list refresh only work when on.
                property JsonObject starRail: JsonObject {
                    property bool enable: false
                }
                property JsonObject glass: JsonObject {
                    property bool pointerLens: true // Glass lens that follows the pointer (full effects)
                    property bool clickRipples: true // Clicks crack the glass (full effects)
                    property bool edgeRefraction: false // Colour split at the screen edges (full effects)
                    property real strength: 0.5 // 0-1, how strong the screen effects are
                    property int lensSize: 90 // Radius of the pointer lens, in pixels
                    property real lensBounce: 0.8 // 0-1, how much the lens sloshes, squashes and springs back as the pointer moves and stops
                    property string lensShape: "round" // "round": a squircle around the pointer; "cursor": the arrow cursor's own shape, which never bounces
                    property real windowOpacity: 0.96 // Focused windows, for themes with glass windows
                    property real inactiveWindowOpacity: 0.9 // Other windows
                    property int blurSize: 8 // Frost behind glass windows and panels
                }
                property JsonObject assistant: JsonObject {
                    property bool enable: true // Start the voice assistant with Hyprland (Super+Shift+Space)
                    property string provider: "auto" // "auto", "claude-code" (Claude Pro/Max plan), "claude" (API key), "gemini", "ollama", "lmstudio", "hypernix", "t1", "openai"
                    property string model: "" // "" = the provider's default
                    property string endpoint: "" // For "openai" (any OpenAI-compatible server), "ollama", "lmstudio" and "hypernix"
                    property string t1Server: "" // A HyperNix T1 server, e.g. http://127.0.0.1:8000; its key is stored as "t1"
                    property string keyId: "" // Which stored key "openai" uses, e.g. "mistral"
                    property bool wakeWord: false // Listen for the wake phrase (offline, on this computer)
                    property string wakePhrase: "hey halcyon"
                    property string speechModel: "base" // Whisper: "tiny", "base", "small"
                    property string language: "" // "" = detect
                    property bool speak: true // Read replies aloud
                    property string voice: "auto" // "auto" (Piper, else an AI voice if a Gemini/OpenAI key is stored, else espeak-ng), "piper", "ai", "espeak", "system"
                    property string aiVoiceProvider: "auto" // "auto", "gemini", "openai"
                    property string aiVoice: "" // "" = Kore (Gemini) or alloy (OpenAI)
                    property string aiVoiceModel: "" // "" = gemini-2.5-flash-preview-tts or gpt-4o-mini-tts
                    property string aiVoiceEndpoint: "" // An OpenAI-compatible voice server, e.g. http://127.0.0.1:8880/v1
                    property bool sidebarSpeak: true // Read the AI sidebar's replies aloud too
                    property string piperVoice: "" // A Piper voice's key (en_GB-alba-medium) or path; "" = the built-in one (halcyon assistant voices)
                    property string piperSpeaker: "" // For a voice with several speakers: a name or number
                    property string kokoroVoice: "" // A Kokoro voice (af_heart, bf_emma, am_adam...); "" = af_heart
                    property string ttsCommand: "" // A voice program of your own: text on stdin, plays it or writes a WAV to stdout
                    property string fishEndpoint: "" // Fish Audio S2 Pro's server; "" = the one setup runs (127.0.0.1:8090)
                    property string fishReference: "" // A voice saved on that server (reference id); "" = its own
                    property string drama3Endpoint: "" // drama3-small's audio.cpp server; "" = the one setup runs (127.0.0.1:8091)
                    property string drama3Reference: "" // A 10-30 s WAV recording of the voice drama3-small clones
                    property string drama3ReferenceText: "" // What that recording says
                    property bool allowActions: true // Let it control the desktop
                }
                property bool serverMode: false // No suspend, no automatic lock, no screen blanking (halcyon server)
                property bool gameFocus: true // A game keeps the keyboard when the pointer leaves it (halcyon games focus)
                property JsonObject annotate: JsonObject {
                    property bool enable: true // Wayscriber's drawing overlay starts at login (halcyon annotate on|off)
                }
                // Firefox and Chromium themes from the shell's colours (halcyon browsers)
                property JsonObject browsers: JsonObject {
                    property bool firefox: true // userChrome/userContent in every Firefox, LibreWolf and Zen profile
                    property bool chromium: true // a theme extension Chromium and Brave load (Chrome: load it once)
                    property string sites: "accents" // how far Firefox's theme reaches into web pages: "off", "accents" or "override" (halcyon browsers sites)
                }
                property JsonObject cursor: JsonObject {
                    property bool enable: true // Halcyon cursor; off restores upstream's Bibata
                    property int size: 24
                }
                // Plus Tiles (hyprland-plus). Written to Hyprland by `halcyon plus apply`; defaults match plus.lua.
                property JsonObject plus: JsonObject {
                    property bool allTiled: false // Every tiled window is a Plus Tile, not only the apps in app_rules.lua
                    property bool editPreview: true // Move Edge previews, and applies on Enter
                    property bool autoRestore: true // Edge-modified tiles keep their size when windows open, close or move
                    property bool focusPreview: false // Flash the tile that Plus focus moves to
                    property int step: 40 // Move Edge step, in pixels
                    property int stepFine: 10 // With Ctrl
                    property int stepCoarse: 160 // With Shift
                    property int minWidth: 120 // Smallest a tile is made by an edge move
                    property int minHeight: 90
                    property bool feedback: true // Outlines and flashes for edits, the drag guide and the inspector
                    property int feedbackDuration: 450 // How long a flash lasts, in ms
                    property int dragFullscreenEdge: 8 // Drop a dragged window within this many px of the top: fullscreen. 0 = off
                    property int monitorWall: 120 // How hard a dragged window pushes before it goes onto another monitor, in px. 0 = no wall
                    property int windowResistance: 24 // How far a dragged window is pushed past a screen or window edge before it goes on, in px. 0 = off
                    property bool monitorWallBulge: true // The shell draws the wall bulging on the other monitor while a window pushes
                    property bool stripOverFullscreen: false // The music player's strip stays over a fullscreen window (covering its edge)
                }
            }

            property JsonObject policies: JsonObject {
                property int ai: 1 // 0: No | 1: Yes | 2: Local
                property int weeb: 1 // 0: No | 1: Open | 2: Closet
            }

            property JsonObject ai: JsonObject {
                property string systemPrompt: "## Style\n- Use casual tone, don't be formal!\n- Always be brief and to the point, unless asked otherwise\n- Don't repeat the user's question\n- Be approachable: Avoid using overly complicated, domain-specific terms and provide analogies when asked to explain a concept\n\n## Context (ignore when irrelevant)\n- You are a helpful and inspiring sidebar assistant on a {DISTRO} Linux system\n- Desktop environment: {DE}\n- Current date & time: {DATETIME}\n- Focused app: {WINDOWCLASS}\n\n## Presentation\n- Use Markdown features in your response: \n  - **Bold** text to **highlight keywords** in your response\n  - **Split long information into small sections** with h2 headers and a relevant emoji at the start of it (for example `## 🐧 Linux`). Bullet points are preferred over long paragraphs, unless you're offering writing support or instructed otherwise by the user.\n- Asked to compare different options? You should firstly use a table to compare the main aspects, then elaborate or include relevant comments from online forums *after* the table. Make sure to provide a final recommendation for the user's use case!\n- Use LaTeX formatting for mathematical and scientific notations whenever appropriate. Enclose all LaTeX '$$' delimiters. NEVER generate LaTeX code in a latex block unless the user explicitly asks for it. DO NOT use LaTeX for regular documents (resumes, letters, essays, CVs, etc.).\n\nThanks!\n"
                property string tool: "functions" // search, functions, or none
                property list<var> extraModels: [
                    {
                        "api_format": "openai", // Most of the time you want "openai". Use "gemini" for Google's models
                        "description": "This is a custom model. Edit the config to add more! | Anyway, this is DeepSeek R1 Distill LLaMA 70B",
                        "endpoint": "https://openrouter.ai/api/v1/chat/completions",
                        "homepage": "https://openrouter.ai/deepseek/deepseek-r1-distill-llama-70b:free", // Not mandatory
                        "icon": "spark-symbolic", // Not mandatory
                        "key_get_link": "https://openrouter.ai/settings/keys", // Not mandatory
                        "key_id": "openrouter",
                        "model": "deepseek/deepseek-r1-distill-llama-70b:free",
                        "name": "Custom: DS R1 Dstl. LLaMA 70B",
                        "requires_key": true
                    }
                ]
            }

            property JsonObject appearance: JsonObject {
                property bool extraBackgroundTint: true
                property int fakeScreenRounding: 2 // 0: None | 1: Always | 2: When not fullscreen
                property JsonObject fonts: JsonObject {
                    property string main: "Google Sans Flex"
                    property string numbers: "Google Sans Flex"
                    property string title: "Google Sans Flex"
                    property string iconNerd: "JetBrains Mono NF"
                    property string monospace: "JetBrains Mono NF"
                    property string reading: "Readex Pro"
                    property string expressive: "Space Grotesk"
                }
                property JsonObject transparency: JsonObject {
                    property bool enable: true // Halcyon: glass panels by default
                    property bool automatic: true
                    property real backgroundTransparency: 0.11
                    property real contentTransparency: 0.57
                }
                property JsonObject wallpaperTheming: JsonObject {
                    property bool enableAppsAndShell: true
                    property bool enableQtApps: true
                    property bool enableTerminal: true
                    property JsonObject terminalGenerationProps: JsonObject {
                        property real harmony: 0.6
                        property real harmonizeThreshold: 100
                        property real termFgBoost: 0.35
                        property bool forceDarkMode: false
                    }
                }
                property JsonObject palette: JsonObject {
                    property string type: "auto" // Allowed: auto, scheme-content, scheme-expressive, scheme-fidelity, scheme-fruit-salad, scheme-monochrome, scheme-neutral, scheme-rainbow, scheme-tonal-spot
                    property string accentColor: ""
                }
            }

            property JsonObject audio: JsonObject {
                // Values in %
                property JsonObject protection: JsonObject {
                    // Prevent sudden bangs
                    property bool enable: false
                    property real maxAllowedIncrease: 10
                    property real maxAllowed: 99
                }
            }

            property JsonObject apps: JsonObject {
                property string bluetooth: "kcmshell6 kcm_bluetooth"
                property string changePassword: "alacritty --hold -e fish -i -c 'passwd'"
                property string network: "nm-connection-editor 2>/dev/null || alacritty -e nmtui"
                property string manageUser: "kcmshell6 kcm_users"
                property string networkEthernet: "nm-connection-editor 2>/dev/null || alacritty -e nmtui"
                property string taskManager: "plasma-systemmonitor --page-name Processes"
                property string terminal: "alacritty" // This is only for shell actions
                property string update: "alacritty --hold -e fish -i -c 'pkexec pacman -Syu'"
                property string volumeMixer: `~/.config/hypr/hyprland/scripts/launch_first_available.sh "pavucontrol-qt" "pavucontrol"`
            }

            property JsonObject background: JsonObject {
                property JsonObject widgets: JsonObject {
                    property JsonObject clock: JsonObject {
                        property bool enable: true
                        property bool showOnlyWhenLocked: false
                        property string placementStrategy: "leastBusy" // "free", "leastBusy", "mostBusy"
                        property real x: 100
                        property real y: 100
                        property string style: "cookie"        // Options: "cookie", "digital"
                        property string styleLocked: "cookie"  // Options: "cookie", "digital"
                        property JsonObject cookie: JsonObject {
                            property bool aiStyling: false
                            property int sides: 14
                            property string dialNumberStyle: "full"   // Options: "dots" , "numbers", "full" , "none"
                            property string hourHandStyle: "fill"     // Options: "classic", "fill", "hollow", "hide"
                            property string minuteHandStyle: "medium" // Options "classic", "thin", "medium", "bold", "hide"
                            property string secondHandStyle: "dot"    // Options: "dot", "line", "classic", "hide"
                            property string dateStyle: "bubble"       // Options: "border", "rect", "bubble" , "hide"
                            property bool timeIndicators: true
                            property bool hourMarks: false
                            property bool dateInClock: true
                            property bool constantlyRotate: false
                            property bool useSineCookie: false
                        }
                        property JsonObject digital: JsonObject {
                            property bool adaptiveAlignment: true
                            property bool showDate: true
                            property bool animateChange: true
                            property bool vertical: false
                            property JsonObject font: JsonObject {
                                property string family: "Google Sans Flex"
                                property real weight: 350
                                property real width: 100
                                property real size: 90
                                property real roundness: 0
                            }
                        }
                        property JsonObject quote: JsonObject {
                            property bool enable: false
                            property string text: ""
                        }
                    }
                    property JsonObject weather: JsonObject {
                        property bool enable: false
                        property string placementStrategy: "free" // "free", "leastBusy", "mostBusy"
                        property real x: 400
                        property real y: 100
                    }
                    // The audio visualizer: the spectrum of what plays, from cava, as a desktop widget or as a window that
                    // hyprland-plus keeps on the screen-edge strip (superposition), above fullscreen windows too.
                    property JsonObject visualizer: JsonObject {
                        property bool enable: false
                        property string placementStrategy: "free" // "free", "leastBusy", "mostBusy"
                        property real x: 120
                        property real y: 760
                        property string style: "bars" // "bars", "mirror", "wave", "ring"
                        property int bars: 48
                        property int fps: 30 // 10-60; every frame is a cava read and a redraw
                        property int width: 520
                        property int height: 150
                        property bool panel: false // a card behind it, in the theme's shape
                        property bool hideWhenSilent: false // fades out while nothing plays
                        property bool asWindow: false // a window (kept on the superposition strip by hyprland-plus) instead of a desktop widget
                    }
                    // Processor, memory and swap as three rings.
                    property JsonObject system: JsonObject {
                        property bool enable: false
                        property string placementStrategy: "free"
                        property real x: 120
                        property real y: 120
                    }
                    // The cover, title, artist and transport buttons of whatever is playing.
                    property JsonObject nowPlaying: JsonObject {
                        property bool enable: false
                        property string placementStrategy: "free"
                        property real x: 120
                        property real y: 300
                    }
                    // The words of the song that is playing, from LRCLIB, with the line being sung in the accent colour.
                    property JsonObject lyrics: JsonObject {
                        property bool enable: false
                        property string placementStrategy: "free"
                        property real x: 120
                        property real y: 460
                        property int width: 480
                        property bool panel: false // a card behind it, in the theme's shape
                        property string align: "center" // "left", "center" or "right"
                    }
                    // The revolver: a drum of installed games, on every theme (Red Sun's ring is one).
                    // Games are read from local files only, by halcyon-theme.
                    property JsonObject revolver: JsonObject {
                        property bool enable: true
                        property string placementStrategy: "free"
                        property real x: 1400
                        property real y: 520
                        property string source: "steam" // "steam" or "prismlauncher"
                        property string mode: "recent" // "recent", "random" or "recommended"
                        property int size: 300
                        property bool followRing: true // In the Red Sun theme, sit on the wallpaper's red ring (it is the drum)
                        // The Red Sun sequence a real spin starts: the screen breaks, an eye opens in the sun, the tape rewinds.
                        property bool sequence: true
                        property bool eye: true // the eye that opens in the sun and finds the car
                        property bool tape: true // the VHS tape and rewind at the end; off: the screen fades back
                        property string quality: "full" // "full", or "light" for slower GPUs
                        property bool launchAnimation: true // the shot and the game's card when a spin starts a game
                    }
                }
                property string wallpaperPath: ""
                property string thumbnailPath: ""
                property bool hideWhenFullscreen: true
                property bool pauseVideoWhenHidden: true // Rest the animated wallpaper (mpvpaper) while locked or fully covered
                property JsonObject parallax: JsonObject {
                    property bool vertical: false
                    property bool autoVertical: false
                    property bool enableWorkspace: false
                    property real workspaceZoom: 1.07 // Relative to wallpaper size
                    property bool enableSidebar: false
                    property real widgetsFactor: 1.2
                }
            }

            property JsonObject bar: JsonObject {
                property JsonObject autoHide: JsonObject {
                    property bool enable: false
                    property bool hideInFullscreen: true // Hide while a window is fullscreen, so it can use the whole screen
                    property int hoverRegionWidth: 2
                    property bool pushWindows: false
                    property JsonObject showWhenPressingSuper: JsonObject {
                        property bool enable: true
                        property int delay: 140
                    }
                }
                property bool bottom: false // Instead of top
                property bool sunDial: true // Halcyon: the sun's place in today's sky, and the next scheduled theme
                property bool windowButtons: true // Halcyon: mini, float/tile and close for the focused window, by its name
                property bool nextEvent: true // Halcyon: the next calendar event this week; a click opens the calendar
                property int cornerStyle: 0 // 0: Hug | 1: Float | 2: Plain rectangle | 3: Islands (floating pills, no strip)
                property bool floatStyleShadow: true // Show shadow behind bar when cornerStyle == 1 (Float) or under each island (3)
                property bool borderless: false // true for no grouping of items
                property string topLeftIcon: "spark" // Options: "distro" or any icon name in ~/.config/quickshell/Hal/assets/icons
                property bool showBackground: true
                property bool verbose: true
                property bool vertical: false
                property JsonObject resources: JsonObject {
                    property bool alwaysShowSwap: true
                    property bool alwaysShowCpu: true
                    property bool alwaysShowGpu: true
                    property int memoryWarningThreshold: 95
                    property int swapWarningThreshold: 85
                    property int cpuWarningThreshold: 90
                    property int gpuWarningThreshold: 90
                }
                property list<string> screenList: [] // List of names, like "eDP-1", find out with 'hyprctl monitors' command
                property JsonObject utilButtons: JsonObject {
                    property bool showScreenSnip: true
                    property bool showColorPicker: false
                    property bool showMicToggle: false
                    property bool showKeyboardToggle: true
                    property bool showDarkModeToggle: true
                    property bool showPerformanceProfileToggle: false
                    property bool showScreenRecord: false
                }
                property JsonObject workspaces: JsonObject {
                    property bool monochromeIcons: true
                    property int shown: 10
                    property bool showAppIcons: true
                    property bool alwaysShowNumbers: false
                    property int showNumberDelay: 300 // milliseconds
                    property list<string> numberMap: ["1", "2"] // Characters to show instead of numbers on workspace indicator
                    property bool useNerdFont: false
                }
                property JsonObject weather: JsonObject {
                    property bool enable: false
                    property bool enableGPS: true // gps based location
                    property string city: "" // When 'enableGPS' is false
                    property bool useUSCS: false // Instead of metric (SI) units
                    property int fetchInterval: 10 // minutes
                }
                property JsonObject indicators: JsonObject {
                    property JsonObject notifications: JsonObject {
                        property bool showUnreadCount: false
                    }
                }
                property JsonObject tooltips: JsonObject {
                    property bool clickToShow: false
                }
            }

            property JsonObject battery: JsonObject {
                property int low: 20
                property int critical: 5
                property int full: 101
                property bool automaticSuspend: true
                property int suspend: 3
            }

            property JsonObject calendar: JsonObject {
                property string locale: "en-GB"
                // Halcyon: an event with the alarm on rings at its time until it is stopped or snoozed.
                property JsonObject alarm: JsonObject {
                    // "smoke", "tornado", "beep", "chime", "silent", or the path of a sound file
                    property string firstSound: "smoke"
                    property string secondSound: "tornado" // after escalateAfter seconds; "" or "none": no change
                    property int escalateAfter: 60 // seconds of the first sound before the second
                    property int stopAfter: 15 // minutes: an alarm nobody stops goes quiet after this
                    property int snoozeMinutes: 5
                    property bool alarmByDefault: false // new timed events start with the alarm on
                }
            }

            property JsonObject cheatsheet: JsonObject {
                // Use a nerdfont to see the icons
                // 0: 󰖳  | 1: 󰌽 | 2: 󰘳 | 3:  | 4: 󰨡
                // 5:  | 6:  | 7: 󰣇 | 8:  | 9: 
                // 10:  | 11:  | 12:  | 13:  | 14: 󱄛
                property string superKey: ""
                property bool useMacSymbol: false
                property bool splitButtons: false
                property bool useMouseSymbol: false
                // Halcyon: function keys are shown as icons in the cheat sheet.
                property bool useFnSymbol: true
                property JsonObject fontSize: JsonObject {
                    property int key: Appearance.font.pixelSize.smaller
                    property int comment: Appearance.font.pixelSize.smaller
                }
            }

            property JsonObject conflictKiller: JsonObject {
                property bool autoKillNotificationDaemons: false
                property bool autoKillTrays: false
            }

            property JsonObject crosshair: JsonObject {
                // Valorant crosshair format. Use https://www.vcrdb.net/builder
                property string code: "0;P;d;1;0l;10;0o;2;1b;0"
            }

            property JsonObject dock: JsonObject {
                property bool enable: false
                property bool monochromeIcons: true
                property real height: 60
                property real hoverRegionHeight: 6
                property bool pinnedOnStartup: false
                property bool autoHide: true // Hides while a window is focused. Off: always shown
                property bool hoverToReveal: true // When false, only reveals on empty workspace
                property list<string> pinnedApps: [ // IDs of pinned entries
                    "loaf", "Alacritty",]
                property list<string> ignoredAppRegexes: []
            }

            property JsonObject interactions: JsonObject {
                property JsonObject scrolling: JsonObject {
                    property bool fasterTouchpadScroll: false // Enable faster scrolling with touchpad
                    property int mouseScrollDeltaThreshold: 120 // delta >= this then it gets detected as mouse scroll rather than touchpad
                    property int mouseScrollFactor: 120
                    property int touchpadScrollFactor: 450
                }
                property JsonObject deadPixelWorkaround: JsonObject { // Hyprland leaves out 1 pixel on the right for interactions
                    property bool enable: false
                }
            }

            property JsonObject language: JsonObject {
                property string ui: "auto" // UI language. "auto" for system locale, or specific language code like "zh_CN", "en_US"
                property JsonObject translator: JsonObject {
                    property string engine: "auto" // Run `trans -list-engines` for available engines. auto should use google
                    property string targetLanguage: "auto" // Run `trans -list-all` for available languages
                    property string sourceLanguage: "auto"
                }
            }

            property JsonObject launcher: JsonObject {
                property list<string> pinnedApps: [ "loaf", "Alacritty", "cmake-gui"]
            }

            property JsonObject light: JsonObject {
                property JsonObject night: JsonObject {
                    property bool automatic: true
                    property string from: "19:00" // Format: "HH:mm", 24-hour time
                    property string to: "06:30"   // Format: "HH:mm", 24-hour time
                    property int colorTemperature: 5000
                }
                property JsonObject antiFlashbang: JsonObject {
                    property bool enable: false
                }
            }

            property JsonObject lock: JsonObject {
                property bool useHyprlock: false
                property bool launchOnStartup: false
                property JsonObject blur: JsonObject {
                    property bool enable: true
                    property real radius: 100
                    property real extraZoom: 1.1
                }
                property bool centerClock: true
                property bool showLockedText: true
                property JsonObject security: JsonObject {
                    property bool unlockKeyring: true
                    property bool requirePasswordToPower: false
                }
                property bool materialShapeChars: true
            }

            property JsonObject media: JsonObject {
                // Attempt to remove dupes (the aggregator playerctl one and browsers' native ones when there's plasma browser integration)
                property bool filterDuplicatePlayers: true
            }

            property JsonObject networking: JsonObject {
                property string userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }

            property JsonObject notifications: JsonObject {
                // Pin the popups to one monitor, by name, instead of the focused one.
                property JsonObject forceMonitor: JsonObject {
                    property bool enable: false
                    property string name: ""
                }
                property int timeout: 7000
                property JsonObject monitor: JsonObject {
                    property bool enable: false
                    property string name: "" // Name of the monitor to show notifications on, like "eDP-1". Find out with 'hyprctl monitors' command
                }
            }

            property JsonObject osd: JsonObject {
                property int timeout: 1000
                property string provider: "shell" // "shell": the shell's own volume and brightness popup; "avizo": Avizo's (halcyon osd)
            }

            property JsonObject osk: JsonObject {
                property string layout: "qwerty_full"
                property bool pinnedOnStartup: false
            }

            property JsonObject overlay: JsonObject {
                property bool openingZoomAnimation: true
                property bool darkenScreen: true
                property real clickthroughOpacity: 0.8
                property JsonObject floatingImage: JsonObject {
                    property string imageSource: "https://media.tenor.com/H5U5bJzj3oAAAAAi/kukuru.gif"
                    property real scale: 0.5
                }
            }

            property JsonObject overview: JsonObject {
                property bool enable: true
                property real scale: 0.18 // Relative to screen size
                property real rows: 2
                property real columns: 5
                property bool orderRightLeft: false
                property bool orderBottomUp: false
                property bool centerIcons: true
            }

            property JsonObject regionSelector: JsonObject {
                property JsonObject targetRegions: JsonObject {
                    property bool windows: true
                    property bool layers: false
                    property bool content: true
                    property bool showLabel: false
                    property real opacity: 0.3
                    property real contentRegionOpacity: 0.8
                    property int selectionPadding: 5
                }
                property JsonObject rect: JsonObject {
                    property bool showAimLines: true
                }
                property JsonObject circle: JsonObject {
                    property int strokeWidth: 6
                    property int padding: 10
                }
                property JsonObject annotation: JsonObject {
                    property bool useSatty: false
                }
            }

            property JsonObject resources: JsonObject {
                property int updateInterval: 3000
                property int historyLength: 60
            }

            property JsonObject tray: JsonObject {
                property bool monochromeIcons: true
                property bool showItemId: false
                property bool invertPinnedItems: true // Makes the below a whitelist for the tray and blacklist for the pinned area
                property list<var> pinnedItems: [ "Fcitx" ]
                property bool filterPassive: true
            }

            property JsonObject musicRecognition: JsonObject {
                property int timeout: 16
                property int interval: 4
            }

            property JsonObject search: JsonObject {
                property int nonAppResultDelay: 30 // This prevents lagging when typing
                property string engineBaseUrl: "https://www.google.com/search?q="
                property list<string> excludedSites: ["quora.com", "facebook.com"]
                property bool sloppy: false // Uses levenshtein distance based scoring instead of fuzzy sort. Very weird.
                property JsonObject prefix: JsonObject {
                    property bool showDefaultActionsWithoutPrefix: true
                    property string action: "/"
                    property string app: ">"
                    property string clipboard: ";"
                    property string emojis: ":"
                    property string math: "="
                    property string shellCommand: "$"
                    property string webSearch: "?"
                }
                property JsonObject imageSearch: JsonObject {
                    property string imageSearchEngineBaseUrl: "https://lens.google.com/uploadbyurl?url="
                    property bool useCircleSelection: false
                }
            }

            property JsonObject sidebar: JsonObject {
                property bool keepRightSidebarLoaded: true
                property JsonObject translator: JsonObject {
                    property bool enable: false
                    property int delay: 300 // Delay before sending request. Reduces (potential) rate limits and lag.
                }
                property JsonObject ai: JsonObject {
                    property bool textFadeIn: false
                }
                property JsonObject booru: JsonObject {
                    property bool allowNsfw: false
                    property string defaultProvider: "yandere"
                    property int limit: 20
                    property JsonObject zerochan: JsonObject {
                        property string username: "[unset]"
                    }
                }
                property JsonObject cornerOpen: JsonObject {
                    property bool enable: true
                    property bool bottom: false
                    property bool valueScroll: true
                    property bool clickless: false
                    property int cornerRegionWidth: 250
                    property int cornerRegionHeight: 5
                    property bool visualize: false
                    property bool clicklessCornerEnd: true
                    property int clicklessCornerVerticalOffset: 1
                }

                property JsonObject quickToggles: JsonObject {
                    property string style: "android" // Options: classic, android
                    property JsonObject android: JsonObject {
                        property int columns: 5
                        property bool updateToggleAdded: false // Set once Halcyon's update button has been added to the saved layout
                        property bool saverToggleAdded: false // Set once the super battery saver has been added to the saved layout
                        property list<var> toggles: [
                            { "size": 2, "type": "network" },
                            { "size": 2, "type": "bluetooth"  },
                            { "size": 1, "type": "idleInhibitor" },
                            { "size": 1, "type": "mic" },
                            { "size": 2, "type": "audio" },
                            { "size": 2, "type": "nightLight" }
                        ]
                    }
                }

                property JsonObject quickSliders: JsonObject {
                    property bool enable: false
                    property bool showMic: false
                    property bool showVolume: true
                    property bool showBrightness: true
                }
            }

            property JsonObject screenRecord: JsonObject {
                property string savePath: Directories.videos.replace("file://","") // strip "file://"
            }

            property JsonObject screenSnip: JsonObject {
                property string savePath: "" // only copy to clipboard when empty
            }

            property JsonObject sounds: JsonObject {
                property bool battery: false
                property bool pomodoro: false
                property string theme: "freedesktop"
            }

            property JsonObject time: JsonObject {
                // https://doc.qt.io/qt-6/qtime.html#toString
                property string format: "hh:mm"
                property string shortDateFormat: "dd/MM"
                property string dateWithYearFormat: "dd/MM/yyyy"
                property string dateFormat: "ddd, dd/MM"
                property JsonObject pomodoro: JsonObject {
                    property int breakTime: 300
                    property int cyclesBeforeLongBreak: 4
                    property int focus: 1500
                    property int longBreak: 900
                }
                property bool secondPrecision: false
            }

            property JsonObject updates: JsonObject {
                property bool enableCheck: true
                property int checkInterval: 120 // minutes
                property int adviseUpdateThreshold: 75 // packages
                property int stronglyAdviseUpdateThreshold: 200 // packages
            }
            
            property JsonObject wallpaperSelector: JsonObject {
                property bool useSystemFileDialog: false
            }
            
            property JsonObject windows: JsonObject {
                property bool showTitlebar: true // Client-side decoration for shell apps
                property bool centerTitle: true
            }

            // Title bars drawn over floating windows, for apps that don't draw their own.
            property JsonObject floatingTitleBars: JsonObject {
                property bool enable: false
                // A tiled window that a press in its top band turns floating keeps the cursor's grab point
                // (Hyprland would centre it on the cursor). Off: Hyprland's own behaviour.
                property bool keepTileGrab: true
                // Comma-separated window classes that draw their own title bar, e.g. "steam, firefox"
                property string skipClasses: ""
            }

            // How a new window is split from the others: "golden" or "cursor". Applied by halcyon-theme placement.
            property string windowPlacement: "golden" // "golden", "golden-dwindle", "cursor", "stacked", "side-by-side", "mondrian", "golden-plus", "golden-plus-dwindle"

            // Other windows kept as live previews down the left edge; click one to bring it forward.
            property JsonObject stageManager: JsonObject {
                property bool enable: false
                property bool crossWorkspace: false // Also show windows on other workspaces
                property bool crossMonitor: false // Also show windows on other monitors, in one strip on the focused monitor
                property int previewFps: 18 // How often the previews refresh, 1-50
            }

            property JsonObject hacks: JsonObject {
                property int arbitraryRaceConditionDelay: 20 // milliseconds
            }

            property JsonObject workSafety: JsonObject {
                property JsonObject enable: JsonObject {
                    property bool wallpaper: false
                    property bool clipboard: false
                }
                property JsonObject triggerCondition: JsonObject {
                    property list<string> networkNameKeywords: ["airport", "cafe", "college", "company", "eduroam", "free", "guest", "public", "school", "university"]
                    property list<string> fileKeywords: ["anime", "booru", "ecchi", "hentai", "yande.re", "konachan", "breast", "nipples", "pussy", "nsfw", "spoiler", "girl"]
                    property list<string> linkKeywords: ["hentai", "porn", "sukebei", "hitomi.la", "rule34", "gelbooru", "fanbox", "dlsite"]
                }
            }

            property JsonObject waffles: JsonObject {
                // Some spots are kinda janky/awkward. Setting the following to
                // false will make (some) stuff also be like that for accuracy. 
                // Example: the right-click menu of the Start button
                property JsonObject tweaks: JsonObject {
                    property bool switchHandlePositionFix: true
                    property bool smootherMenuAnimations: true
                    property bool smootherSearchBar: true
                }
                property JsonObject bar: JsonObject {
                    property bool bottom: true
                    property bool leftAlignApps: false
                }
                property JsonObject actionCenter: JsonObject {
                    property list<string> toggles: [ "network", "bluetooth", "easyEffects", "powerProfile", "idleInhibitor", "nightLight", "darkMode", "antiFlashbang", "cloudflareWarp", "mic", "musicRecognition", "notifications", "onScreenKeyboard", "gameMode", "screenSnip", "colorPicker" ]
                }
                property JsonObject calendar: JsonObject {
                    property bool force2CharDayOfWeek: true
                }
            }
        }
    }
}
