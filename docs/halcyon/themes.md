# Themes

By default, colours come from your wallpaper, as in upstream. A theme
replaces that with a palette designed by hand, plus its own window
style, animations, wallpaper and, for some, shell layout and effects:

| Theme | Id | Look |
|---|---|---|
| **Default** | `default` | illogical-impulse as it comes: Material You colours from your own wallpaper (which stays), upstream's window style and animations, the shell without Halcyon's theme dressing or transparency. Unlike `halcyon theme off`, it is a theme you can pick, schedule and switch back to. |
| **HyperNeo** | `hyperneo` | macOS-style, in ember on near-black. A menu bar and a dock, squircle windows with soft shadows, springy animations, rounded screen corners. Flat smoked panels and one accent: no neon edges or glows, and the windows' 1 px border is the only outline on screen. |
| **Star Rail** | `hsr` | Astral gold and lavender on deep-space navy, over a golden rail curving through a nebula. Can show the current banner character. |
| **Liquid Glass** | `liquid-glass` | A different desktop shell: [MacShell](https://github.com/0-ss/MacShell) (by 0-ss, MIT, bundled) runs in place of the Halcyon shell, with a macOS Tahoe style menu bar, Dock, Control Center, Spotlight, notifications and desktop widgets in real-time Liquid Glass that refracts the wallpaper, and MacLock as the lock screen. Super+Space Spotlight, Super+V clipboard, Alt+Tab switcher, Super+Alt+I its Settings, Ctrl+Alt+W wallpapers, Super+Shift+T its theme picker, to go back. Over an original wallpaper of light ribbons. |
| **HyperNeo v2** | `hyperneo-v2` | Clean and quiet: Summit, a shell of its own, runs in place of the Halcyon shell. One slim top bar in three floating pills (the menu and workspaces, the clock and the weather, the tray and status), a dock at the bottom, and its own menus for apps, documents, windows, the clipboard and power. The weather is where you are, found from nearby Wi-Fi. Over the Tetons at noon (Carol M. Highsmith, public domain). |
| **Neumorph** | `neumorph` | Soft clay, light: the bar floats as islands, and the dock, the bar's pills, the clock and the cards are pressed out of one pale page in its own colour, lit from the top left (a light shadow towards the light, a dark one away from it). Slate text in Open Runde, one blue for what is on, its own icon pack, over an original wallpaper of soft shapes raised from and sunk into the same surface. |
| **Red Sun** | `red-sun` | A road at sunset under a red ring. Rose and ember accents over deep dusk violet, rounded windows with warm shadows. The ring is the revolver: spin it and the screen breaks, an eye opens in the sun and finds the car, and the tape rewinds. Wallpaper: *Eclipse* by Alena Aenami (2017), from [wallhaven](https://wallhaven.vip/w/yjl8mk); [buy it here](https://www.artstation.com/marketplace/p/oAol/wallpaper-pack-02). |
| **After ICEY** | `after-icey` | Silver hair, cyan light and ink-dark navy, over the animated *After ICEY* wallpaper (fan art, by way of [MotionBGs](https://motionbgs.com/after-icey)). `halcyon wallpapers get after-icey` fetches it. |
| **Sword Art Online** | `sword-art-online` | Aincrad at dusk: slate fog and crimson clouds, the game's orange and white, and its main menu in place of the overview (Super). Over the animated *Twilight Aincrad* wallpaper (fan art, by way of [MotionBGs](https://motionbgs.com/twilight-aincrad)), fetched when the theme is first applied. |
| **Manga Ink** | `manga-ink` | Black ink on paper with a blush accent, over the animated *Anime Girl x Cat* wallpaper by fw_storm ([DesktopHut](https://www.desktophut.com/anime-girl-x-cat-pl2s)). The site gives the file out from its page: download it there, then `halcyon wallpapers import anime-girl-cat FILE`. |

![HyperNeo, Star Rail, Shattered Glass and Fractured Glass, each with its wallpaper, its revolver, and Firefox in its colours](../assets/preview-themes.jpg)

<sub>Top: HyperNeo, Star Rail. Bottom: the Shattered Glass and Fractured Glass templates. Rendered from the repository: each theme's
wallpaper, its revolver drawn by the shell's own QML, and a real Firefox wearing the theme.</sub>

Pick one in **Settings > Halcyon**, with **`Ctrl + Super + Shift + T`**,
or from a terminal:

```sh
halcyon list
halcyon apply hyperneo
halcyon off        # back to wallpaper colours
halcyon help       # everything else
```

`halcyon` is an alias in fish and zsh, and a link in `~/.local/bin`
(created when Hyprland starts) for other shells. Open a new terminal
after installing. Until then, the full path is
`~/.config/hypr/hyprland/halcyon/halcyon-theme`.

Applying prints one line. Output from upstream's colour scripts goes to
`~/.local/state/halcyon/apply.log` instead. On Hyprland that log
includes a traceback from end-4's KDE colour syncer
(kde-material-you-colors) about KWin not running. It's harmless: KWin is
KDE's compositor, and Hyprland is doing that job instead.

A theme recolours everything, not just the bar:

- **Application icons:** every built-in Halcyon theme has its own generated icon pack. Alacritty gets a custom terminal mark, and apps without a usable icon get Halcyon's generic application symbol. The original icon theme is restored when you leave a theme.
- **Shell:** its palette goes straight into the Quickshell colours.
- **Terminals:** its own 16-colour palette.
- **GTK, Qt/KDE, fuzzel and the lock screen:** generated from the theme's
  seed colour through upstream's own pipeline.
- **Windows:** gaps, corners, borders, blur, shadows and animations.
- **Shell layout:** some themes change shell settings too. HyperNeo turns
  on the dock and restyles the bar, and Neumorph floats the bar as
  islands. These are put back when you leave the theme, except any
  you changed yourself in the meantime.

Picking another wallpaper leaves the theme, and colours follow the new
wallpaper. The themes are dark themes, so switching to light mode, or
picking an accent colour, also leaves the theme. The colours are then
generated from the theme's accent, not hand-made. `halcyon off`
makes colours follow the wallpaper again.

### Applying a theme on a schedule

In Settings > Halcyon, open a theme's menu and choose **Auto-apply**. A theme can
come on at a clock time, at **sunset** or **sunrise** (with an offset, such as
30 minutes before sunset), on some days only, or with some weather. Wallpaper
Heaven suits sunset.

The sun times are worked out on this computer each day, for your location: the
one you type in the Auto-apply card, or else the bar's weather location. Where
the sun doesn't set that day, a sunset schedule doesn't fire.

```sh
halcyon auto list                   # what is scheduled, and today's sun times
halcyon auto sun                    # today's sunrise and sunset
halcyon auto location 51.51,-0.13   # set the location (clear: back to the weather's)
```

The **sun dial** in the bar, beside the clock, shows where the sun is in today's sky. Hover it for sunrise,
sunset, the length of the day and the next theme change your schedules will make ("Red Sun, today at 19:12 (30 min
before sunset), in 2 h 10 min"); click it to open Settings. `bar.sunDial: false` in the shell config hides it, and
`halcyon auto day` prints the same in a terminal. In the Halcyon themes the bar's groups are also edged in the
theme's own light: ember in Red Sun, gold in Star Rail, frost in the glass themes.

### Effects

| Level | What you get |
|---|---|
| `full` | Everything, including screen shaders. The glass themes' default. |
| `light` | No screen shader. Glass materials, translucent windows and animations stay. The other themes' default. |
| `off` | Plain blur, opaque windows, no native glass, stock animations. |

Set the level in **Settings > Halcyon > Effects**, from the
`Ctrl + Super + Shift + T` menu, or with:

```sh
halcyon effects light      # or full / off; sticks across themes
halcyon effects default    # back to each theme's own default
```

**Settings > Halcyon > Glass** tunes the glass. Changes apply to the
active theme straight away:

| Setting | Default | What it does |
|---|---|---|
| Pointer lens | on | The glass lens that follows the pointer (Full only) |
| Click ripples | on | A soft ripple and faint cracks where you click (Full only) |
| Colour fringe at screen edges | off | Slight colour split at the edges (Full only) |
| Strength | 0.5 | Scales all the screen effects; 0 turns them to nothing |
| Lens size | 90 px | Radius of the pointer lens |
| Lens bounce | 0.6 | How much the lens squashes and springs back; 0 turns it off |
| Focused / other windows | 0.96 / 0.9 | Opacity of glass windows (Light and Full) |
| Frost | 8 | Blur size behind glass windows |

They're stored under `halcyon` in `~/.config/illogical-impulse/config.json`,
which `halcyon refresh` re-reads.

**Red Sun at `full`**: the red ring in the wallpaper is the revolver. It sits on the painted ring, lights up while it
turns, and a real spin plays about ten seconds (`themes/shaders/red-sun.frag`):

1. **The sun spins.** The ring turns, gaps and all, smeared by its speed, with embers flying off it. Cracks run out
   from it and the screen splits into bevelled shards that sink towards it, the gaps glowing red, light raying out.
2. **An eye opens** in the hole inside the ring. It looks round, blinks, then fixes on the car on the road: its
   pupil narrows to a slit and a red ring closes on the car.
3. **It turns to videotape**: scanlines, colour bleeding sideways, tracking noise, and a VCR's `PLAY ▶` with a counter.
4. **It rewinds**: `◀◀ REW`, and everything runs backwards at speed through the tape's noise. The eye closes, the
   shards fly back together and the ring turns back, then `PLAY ▶` and the desktop is as it was.

A slow nudge does nothing. The shader is only switched in for those seconds (`halcyon collapse arm`, run by the
revolver, which also tells it where the car is on your screen), so Red Sun costs no GPU the rest of the time, unlike
the glass themes. At `light` or `off` the ring still turns, without the sequence. The revolver is on in every theme
(`halcyon revolver on|off`, or Settings > Revolver) and glows on the ring even at rest; `halcyon revolver status` says
why if it doesn't show. Turn off "In Red Sun, sit on the wallpaper's red ring"
there to keep the revolver where you placed it; it then draws the whole lit ring itself.

![The Red Sun sequence: the sun spins and the screen breaks, an eye opens and finds the car, then the tape rewinds](../assets/red-sun-sequence.webp)

![The Red Sun collapse: cracks run out from the ring, the shards sink towards it, then it heals](../assets/red-sun-collapse.jpg)

![The Red Sun ring at rest and while it spins](../assets/red-sun-ring.jpg)

### The revolver, the clock and the weather card

The wallpaper widgets take the active theme's shapes. The revolver's drum is a Material cookie dial with no theme,
the red ring in Red Sun, a cut-glass disc with gem chambers in the glass themes, a squircle with icon-like chambers in
HyperNeo, and a gold rail with star chambers in Star Rail. The analogue clock's face and the weather card follow the
same shapes. Drag the drum to spin it: a flick fires the game under the hammer, a nudge only settles it.

![The revolver in each theme](../assets/revolver-styles.jpg)

![The clock face and weather card in each theme](../assets/widget-plates.jpg)

**Glass, from the templates.** Shattered Glass and Fractured Glass are no longer themes of their own, but
everything they did is still here: make a theme of your own from one (`halcyon custom new --from shattered-glass`
or `--from fractured-glass`; `halcyon custom templates` lists them), and it keeps their palette, wallpaper,
windows of frosted glass, icon pack, revolver and screen shader, which you can then change. Someone who had one
applied keeps it working until they pick another.

**Shattered Glass's shader, at `full`,** runs a screen shader
(`themes/shaders/shattered-glass.frag`) that treats the screen as a
pane of glass:

- **Pointer lens:** a liquid-glass lens follows the pointer. Its middle
  stays clear; light bends in its rounded rim, which catches a soft
  highlight on top and a faint shadow below. It fades when the pointer
  rests.
- **Click ripples:** each click sends a gentle ripple through the glass,
  with faint cracks around the click that heal as it passes.
- **Edges (off by default):** the screen's edges split colour slightly,
  as thick glass does.

Mouse effects need Hyprland's damage tracking off, so the screen is
redrawn every frame. That uses much more GPU than normal, so use `light`
on battery. The shader needs Hyprland 0.56 or newer. It has been
compile-checked and rendered offline, but not yet tried on a real
display. If the lens looks mirrored vertically,
`halcyon effects flip` fixes it.

**Fractured Glass's shader, at `full`,** runs `themes/shaders/liquid-glass.frag`: a
lens shaped and lit like Apple's Liquid Glass controls. It is a squircle,
with an almost untouched middle and a rounded bezel that bends light more
and more towards the edge, so content wraps around the rim. The rim
catches light facing the top-left, with a dimmer reflection opposite and
a little colour in the inner bezel. The glass lifts saturation slightly
and sits on a soft shadow. Nothing reacts to clicks. Strength and lens
size come from Settings > Halcyon > Glass, like Shattered Glass; the
ripple and edge-fringe switches don't apply to it.

**Native glass.** Hyprland's development version, which comes after
0.56, adds built-in glass blur materials. When yours has them, HyperNeo and the glass themes switch to
the `acrylic` material automatically, which gives a curved, refracting
glass edge like macOS's Liquid Glass. On 0.56 they use tuned regular
blur instead.

**HyperNeo** has no traffic-light window buttons. Hyprland only draws
those through the hyprbars plugin, which isn't set up here.

**Lens bounce.** Both glass lenses are a little springy:
- **While moving:** the lens is pressed slightly flatter and quivers.
- **When the pointer stops:** it springs back past its rest shape, trading
  width for height a couple of times, then settles in about half a second.

Hyprland gives screen shaders the time since the pointer last moved, but
not its speed or direction, so the bounce follows that timing. It doesn't
lean into the direction of travel.

### Cursor

Halcyon has its own cursor, **Halcyon Cursors** (in Halcyon and in
Summit). It is plain on purpose: a dark ink body, a crisp white outline
and a soft shadow, with one accent colour, the blue arc of the busy
spinner. The hands are drawn as hands, with creases where the fingers
meet. There are 24 shapes (arrow, hand,
text, resize arrows, grab, zoom, and more), with an animated spinner for
busy and progress, covering 117 cursor names in all. It ships in both
formats: XCursor for X11/XWayland and GTK apps, and hyprcursor for
Hyprland itself.

It's on by default and follows any theme, including wallpaper colours.
Turn it off, or change its size, in **Settings > Halcyon > Cursor**, or:

```sh
halcyon cursor off        # back to illogical-impulse's Bibata cursor
halcyon cursor size 32
```

Every shape is drawn from scratch in `scripts/make-cursors.py`, which
rebuilds the theme into `dots/.local/share/icons/Halcyon-Cursors`
(it needs cairosvg and Pillow).

### Banners (Star Rail)

The Star Rail theme can show a character on its wallpaper, in a
gacha-banner layout: the character on the right inside a gold frame, and
their name lower left. Point it at art you've saved:

```sh
halcyon banner hsr ~/Pictures/aventurine.png --title "Aventurine"
halcyon banner hsr ~/Pictures/pearl.jpg --title "Pearl" --subtitle "Version 4.6"
halcyon banner hsr --clear
```

- **Cut-out art:** a character with a transparent background stands full
  height on the right.
- **Full splash image:** it fills the right half and fades into the
  nebula.

If Star Rail is active, the banner updates right away.

No character art ships with this repository. It belongs to HoYoverse,
so it can't be released under this repo's GPL licence, and the banner
changes every few weeks anyway. Use art you've saved yourself, for
example the official wallpapers from the game's website.

### Making your own

Copy one of `dots/.config/hypr/hyprland/halcyon/themes/*.json`, rename it
and edit it. The file name is the theme's id. It needs:

- **Shell colours:** the full set, which `halcyon check` lists if
  any are missing.
- **Terminal colours:** 16 of them.
- **Seed colour and scheme:** for the generated app colours.
- **Window settings:** as in the existing themes.
- **Wallpaper:** a path relative to `themes/`, or starting with `~`.

Optional sections, all shown in the shipped themes:

- **More window settings:** squircle power, shadow shape, window opacity,
  `curves` and `animations`.
- **`effects`:** a default level, a screen shader, native glass settings.
- **`shell_config`:** any setting from the shell's `Config.qml`, written
  as dotted keys like `"dock.enable": true`.
- **`banner`:** frame and glow colours.

`halcyon check` rejects a theme with a missing key or a malformed
value, and one where any text colour falls below WCAG AA contrast (4.5:1)
on its background. CI also checks that every `shell_config` key exists
in the shell, and that shaders compile.

The theme wallpapers are procedural and original. No game assets are
used. `scripts/make-theme-wallpapers.py` redraws them.

## Liquid Glass and MacShell

Liquid Glass is the one theme that swaps the whole shell. Applying it records `MacShell` in
`~/.local/state/halcyon/desktop-shell` and starts `halcyon-macshell.service`, which stops `halcyon-quickshell.service`
(the two units conflict, so only one shell ever runs). Any other theme, `halcyon-theme off`, or a wallpaper change
from the Halcyon shell, starts the Halcyon shell again. At login, `halcyon/desktop-shell restart` starts whichever
is recorded.

While MacShell runs:

- The wallpaper is drawn by `awww` (MacShell draws none; the Halcyon shell did). The theme sets it, and MacShell's
  wallpaper picker (Ctrl+Alt+W) changes it.
- Locking (Super+L, idle, sleep) goes through `halcyon/lock`, which uses MacLock.
- Halcyon's own window, workspace and app keys stay. MacShell's keys replace the Halcyon shell's on Super+Space,
  Super+V, Super+period, Alt+Tab and Super+Shift+S, and Super+Alt+I opens MacShell's Settings.
- Super+Shift+T opens the theme picker, in MacShell's own glass: every Halcyon theme as a card with its wallpaper
  and colours, six to a page. Arrows choose (and cross pages), PgUp/PgDn, `[` `]` or the mouse wheel turn the page,
  typing searches, Enter applies. Choosing a theme with another shell switches back to it.
- Its settings are its own, in `~/.config/macbar` and `~/.config/macdock`. The theme only fills in the wallpaper
  each time, and the look and terminal the first time.

MacShell's extra packages are in `illogical-impulse-macshell` (`awww`, `qt6-shadertools`, `inotify-tools`, `zenity`,
`jq`, `hyprsunset`, `brightnessctl`, `inter-font`).

## Choosing the desktop shell

Each theme brings its shell (Liquid Glass runs MacShell, HyperNeo v2 Summit, the rest the Halcyon shell) unless you
pick one yourself: **Settings > Halcyon > Desktop shell**, `halcyon shell NAME`, or Ctrl+Super+Shift+G from any of
them. `halcyon shell auto` lets the themes choose again.

| Name | Shell |
| --- | --- |
| `halcyon` | The Halcyon shell (illogical-impulse) |
| `glass` | **Halcyon Glass**: the Halcyon shell with see-through panels over liquid glass. hyprland-plus 0.57.2.p4's `liquid` blur, after [MyGlass](https://github.com/Sidharth7082/myglass) (BSD-3-Clause), bends the wallpaper at each panel's rim, dims what is bright behind it and lights the top edge. With an older Hyprland the panels keep plain frosted glass. |
| `summit` | Summit: a clean top bar and dock with its own menus |
| `macshell` | MacShell: a macOS Tahoe style menu bar and Dock |
| `noctalia` | [Noctalia Shell](https://github.com/noctalia-dev/noctalia) v5 (MIT), once `sudo pacman -S noctalia` has installed it: its bar, launcher (Super), control center (Super+N), clipboard (Super+V), power menu (Super+Escape), settings (Super+Comma) and lock screen. It runs as `halcyon-noctalia.service`. |

Your pick is kept in `~/.local/state/halcyon/shell-choice`; the shell's keys and glass are written to
`~/.local/state/halcyon/shell.lua`, which Hyprland loads after the theme's.

## HyperNeo v2 and Summit

HyperNeo v2 runs Summit (`~/.config/quickshell/Summit`), the way Liquid Glass runs MacShell: applying it records
`Summit` in `~/.local/state/halcyon/desktop-shell` and starts `halcyon-summit.service`, which conflicts with the
other two shells' units.

- **Top bar**, three pills floating over the wallpaper. Left: the mountain (the app launcher; right-click for the
  theme picker) and the workspaces as dots, the current one long. Middle: the date and time (a click opens the
  calendar) and the weather (a click opens the forecast; right-click fetches it again). Right: the tray, the
  network, the volume (scroll changes it, a click mutes), the battery, the power button and the bell, which opens
  the side menu (so does a click anywhere on that pill) and counts the notifications waiting in it.
- **Brightness** on the left: scroll the sun beside the mountain (or the mountain itself) to change it, click the
  sun for the Halcyon shell's brightness slider. Above the little sunset mark on the slider is the backlight
  (brightnessctl for a laptop's panel, ddcutil for a monitor that speaks DDC/CI); below it the picture itself is
  dimmed further with hyprsunset's gamma.
- **Side menu**, down the right: what the Halcyon shell's sidebar has. Uptime with reload, Settings and the power
  menu; the brightness, volume and microphone sliders; quick toggles (Wi-Fi, Bluetooth, sound, the microphone,
  Silent for do not disturb, night light, keep awake, game mode, the power profile, the super battery saver, the
  colour picker and a screenshot); the notifications; and the calendar, your to-do list (the same one as the Halcyon
  shell's) and a focus timer. Wi-Fi (join a network, with its password), Bluetooth (pair and connect) and sound (the
  output, the input and each app's volume) open pages of their own from their tiles' arrows or a right click. It
  opens from the bar, or by pushing the pointer against the right edge of the rightmost screen beside the top bar
  (between the top of the screen and the bottom of the bar) for a moment (never over a fullscreen window); a click
  outside or Esc closes it. The calendar, battery and brightness popups close with a click outside too, and
  the bar's brightness and volume buttons and every slider change with the scroll wheel or a two-finger swipe, one
  step a notch. Summit's colours follow the wallpaper and the app you are in (Settings > Summit > Colours follow):
  the theme's light and dark in their hue, only as strongly as they are colourful, so a grey wallpaper gives grey
  panes instead of the theme's blue. Choose "The theme" for the theme's colours as they are. Game mode turns off animations, blur, shadows, gaps
  and rounding and allows tearing (`halcyon/gamemode.lua`, while `~/.local/state/halcyon/gamemode.json` exists).
- **Notifications**: Summit is the notification server while it runs. New ones show in the top right corner, and
  all of them wait in the side menu until dismissed. An **important** one opens under the clock instead: a small
  pill that spreads sideways into one line with its app and a summary, stays three seconds and fades (never over a
  fullscreen window). Whether one is important is decided on the computer by a tiny model (below).
- **Dock** at the bottom: your pinned apps, then the open windows, a dot under each running one. A click focuses or
  starts it; pinned apps are `pinned` in `~/.local/state/halcyon/summit.json` (the theme keeps them).
- **Menus** are Summit's own (`popups/Menus.qml`): one pane of frosted glass in the middle of the screen, searched as
  you type, arrows or the wheel to choose, Enter or a click to pick, Esc to clear and close. Super+Space (or Super on
  its own, or the mountain) the apps, with Documents as a second tab (Tab); Alt+Tab windows; Super+V the clipboard
  (cliphist: Enter copies one again, Shift+Delete forgets it); Super+Escape and the power button the power menu
  (Lock, Log out, Sleep, Restart, Shut down); the bar's weather the week's forecast. `qs -c Summit ipc call summit
  launcher|documents|windows|clipboard|power|forecast` opens them. While Summit is not running the same keys open
  them in Rofi instead (`halcyon/summit/rofi-menu`, with Summit's look and the theme's colours, in its own config so
  your `~/.config/rofi` is not touched). Super+/ the keys and Super+Shift+/ the hypr keys (Hyper chords and hypr mode's keys; Alt+H switches
  between the two). The keys are Summit's own cheat sheet: a large pane with every key in cards by what it is for,
  each chord as keycaps with Summit's icons for Super (its mountain), Ctrl, Shift, Alt, Fn (the media and
  brightness keys) and Hyper; type to find one, Enter or a click runs it. Without Summit running they open in Rofi. `halcyon/summit/rofi-menu apps|windows|clipboard|power|forecast|keys|hyprkeys|docs` opens them
  from anywhere.
- **Windows** (Alt+Tab): Enter goes to one; Alt+1 to Alt+9 sends it to that workspace and Shift+Enter to any other
  (or a new one, or one you name), and you stay where you are.
- **Hypr mode** (Super+Ctrl+H): a glow traces round every screen as it starts (out from the top, down the sides,
  closing at the bottom) and breathes while it is on; HYPR grows out of the bar's left pill; and its keys spring up
  on a card of glass above the dock, one after another. They all draw back when it ends.
- **Fonts**: text is Summit Sans, Google Sans Flex modified for Summit (its rounded ends, upright and normal width
  fixed in, renamed as the font's trademark terms ask; SIL Open Font License; `tools/summit-fonts/make_sans.py`), and
  code (keys, codes, the timer, the clipboard) is Iosevka Nerd Font when it is installed. `halcyon fonts
  right-font` puts all of Summit and its menus in RightFont, "the most confusing font possible", until Summit or
  the computer restarts (`halcyon fonts right-font off`, or Settings > Summit > Fonts > Readable again, sooner); so
  does installing it with `halcyon fonts install right-font`.
- **Settings** (Super+I) opens on a Summit page while Summit is the shell: popups, do not disturb, the important
  notifications and how sure the model must be, the side menu's edge, the brightness button, hypr mode's glow and
  the fonts (`~/.config/halcyon/summit.json`). The Halcyon shell's own pages (its bar, background, interface,
  services) are left out, and so is what only it can do on the Halcyon page. If Settings does not open, a
  notification says why, and the whole log is `~/.cache/halcyon/settings.log`.
- **Colours** (Settings > Summit > Colours) go over the theme's: an accent (the theme's, a preset, or any `#RRGGBB`;
  text on it turns black or white to read), and the glass's tone (neutral, the theme's surface, or the accent's)
  and strength. Summit changes at once; its Rofi menus follow (`halcyon summit-colors`, which Settings runs). "The
  theme's colours again" clears them.
- **Workspaces** show the icons of the apps open in each: an app once however many windows it has there (a small
  count says how many), several apps combined into one overlapping stack (three, then "+N"). An empty one is a dot.
- **The wall between monitors** (hyprland-plus's monitor wall): while you drag a window against an edge another
  monitor shares, that monitor's edge bulges in Summit's accent where it would come through, and ripples when it
  gives. Settings > Summit > Windows turns it off.
- **Tray**: a click opens the app, a right click its menu, which Summit draws itself (a menu-only icon opens it on a
  click). Wayscriber's pencil shows and hides the drawing overlay, as Super+Shift+D does.
- **Icons** in the bar and the menus come from Summit Symbols, which Summit's package installs for every user. If
  fontconfig cannot find it, the menus say what they are in words rather than showing an icon's name.
- **Documents** is a tab in the app launcher (Super, then Tab): type words and press
  Enter to find your documents by what they say, through Frontline's local document index (`frontline docs`);
  Enter on one opens it.
- **Locking** is Summit's own lock screen (`halcyon/summit/hyprlock.conf`, which `halcyon/lock` runs while Summit is
  the shell): your wallpaper, lightly blurred; the time large and light at the bottom left, the date above it and the
  weather and battery under it; your name and a frosted pill for the password at the bottom right, on the clock's
  line. No card, avatar or outlines: the pill brightens while it checks, turns red on a wrong password and amber with
  Caps Lock, and the keyboard layout shows at the top right only when it is not your first one. In the theme's
  colours and yours (`~/.local/state/halcyon/summit-lock-colors.conf`). It is hyprlock, a process of its own, so
  nothing that happens to the shell can unlock the screen; if it cannot start, the plain hyprlock locks instead.

### The importance model

Each notification's app, title and text go through a logistic regression over hashed words and word pairs, plus a
few signals (its urgency, whether it has buttons, a code like 482913, a time like "in 5 minutes"): about 22 KB of
weights in `Summit/assets/model/importance.json`, run inside Summit (`services/importance.js`), so nothing is sent
anywhere. Critical urgency is always important and low urgency never is. The same weights pick the body's most
telling sentence for the banner's one-line summary.

It is trained by `tools/summit-importance/train.py` on 2,000 example notifications that `make_data.py` writes from
templates (codes, sign-ins, calls, people who need you, meetings, failures; and likes, sales, now playing,
connected, saved, group chat), and checked on 32 written by hand that it never trains on: 31 right at Summit's
setting. It is small and will be wrong now and then; what it passes over still shows as an ordinary popup. Settings
> Summit turns it off or makes it stricter.

### The weather, from nearby Wi-Fi

While Summit runs, `halcyon-weather.timer` fetches the forecast every 30 minutes (`halcyon weather update` does it
now). Where you are comes from the Wi-Fi around you, with no GPS and no account:

1. NetworkManager lists the access points in range (`nmcli device wifi list`; you need not be connected to any).
   Networks named `..._nomap` (their owners' opt-out) and phone hotspots are left out.
2. Their addresses and signal strengths go to [BeaconDB](https://beacondb.net), a community location service in
   Mozilla Location Service's place, which answers with a position, usually to a few hundred metres.
3. With fewer than two networks, or none BeaconDB knows, your IP address gives the town instead.
4. [OpenStreetMap's Nominatim](https://nominatim.org) names the place (only when you have moved), and
   [Open-Meteo](https://open-meteo.com) gives the forecast.

`halcyon weather location ip` stops sending anything about the networks around you; `halcyon weather location
"Oslo"` (or `"LAT, LON"`) fixes the place; `halcyon weather off` stops the weather altogether, and `auto` (the
default) fetches it only while Summit is the shell. The forecast is in `~/.cache/halcyon/weather.json`.

The forecast window is `halcyon-forecast`, a small [Iced](https://iced.rs) app (`tools/halcyon-forecast`), built by
the `illogical-impulse-summit` package. Without it the bar's weather opens the same forecast in Summit's own menu.

Summit's packages are in `illogical-impulse-summit` (`rofi`, `cliphist`, `wl-clipboard`, `hyprlock`, `inter-font`,
`ttf-material-symbols-variable-git`, `ttf-iosevka-nerd`, `brightnessctl`, `hyprsunset`, `hyprpicker`, `hyprshot`,
`libnotify`, `ddcutil` if you want it for monitors, and `cargo` to build the forecast window). It installs Summit
Symbols and Summit Sans for every user.

## Neumorph

![Neumorph: the bar as islands, a clock and a card pressed out of the page, and the dock](../assets/neumorph-preview.jpg)

Neumorph's surfaces are one shader (`quickshell/Hal/modules/common/neu`, `Neu.qml`): a shape pressed out of the page
(raised) or into it (`inset`, which a press animates), in the page's colour, with a lit edge on the light side and
`convex` for a domed face. The dock and the top bar use it through `DockFrame.qml` (kind `neu`), the wallpaper
widgets through `ThemedPlate.qml` (plate `neu`), and the bar's islands through `BarGroup.qml`. The theme turns on the
Islands bar and installs Open Runde (shipped with MacShell, SIL Open Font License) into
`~/.local/share/fonts/halcyon` the first time it is applied.
