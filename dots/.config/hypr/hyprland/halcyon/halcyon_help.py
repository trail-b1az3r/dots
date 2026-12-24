"""The text of `halcyon help`, kept as data so it can be searched (`halcyon help auto`) and tested against the commands.

`halcyon` is the command you type: a link to halcyon-theme in ~/.local/bin (created when Hyprland starts), and an
alias in fish and zsh. Every line here works with either name.
"""

from __future__ import annotations

# (group, [(usage, what it does)]). A usage's first word is the command, which `halcyon help COMMAND` matches.
GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Themes", [
        ("list [--json]", "the themes, and which one is active (--json: what the theme picker shows)"),
        ("previews [--force]", "make the theme picker's pictures from each theme's wallpaper (it does this itself)"),
        ("apply NAME", "switch to a theme"),
        ("off", "back to colours from the wallpaper"),
        ("current", "the active theme's id, or 'none'"),
        ("menu [--fuzzel]", "the theme picker (Ctrl + Super + Shift + T); fuzzel when the shell isn't running"),
        ("icons", "the anime themes' icon packs, and the icon theme in use"),
        ("icons make|apply icey|ink|ink-dark", "make a pack from the icons in use, or use it; `icons restore` goes back"),
        ("custom new [NAME]", "make your own theme from the active one, to edit"),
        ("custom list|duplicate ID|delete ID|open ID|path", "manage your own themes"),
        ("show [ID|all]", "list hidden built-in themes, or bring one back"),
        ("check", "validate every theme (used by CI)"),
        ("render NAME DIR [--effects LEVEL] [--native-blur]", "write what apply would, into DIR only"),
    ]),
    ("Schedules", [
        ("auto list", "scheduled themes (Settings > Halcyon, Auto-apply), with today's sun times"),
        ("auto sun", "today's sunrise and sunset, as JSON"),
        ("auto day [--json]", "today's sun and the next theme change (what the bar's sun dial shows)"),
        ("auto location [LAT,LON|clear]", "where the sun times are for; by default the bar's weather location"),
        ("auto", "apply what is due now (a timer runs this once a minute)"),
    ]),
    ("Effects, cursor and windows", [
        ("effects [full|light|off|default]", "show or set how much visual effect themes use"),
        ("effects flip", "mirror pointer effects vertically, if the glass lens trails the pointer upside down"),
        ("refresh", "re-apply Settings > Halcyon to the active theme"),
        ("cursor [on|off]", "the Halcyon cursor, or upstream's"),
        ("cursor size N", "cursor size in pixels (16-96)"),
        ("placement [MODE|--list]", "where a new window opens: golden, golden-plus, golden-plus-dwindle, cursor, stacked, side-by-side or mondrian"),
        ("settings", "open the Settings app"),
        ("summit-colors", "Summit's menus in your colours again (Settings > Summit > Colours runs it)"),
    ]),
    ("Plus Tiles and the config", [
        ("plus", "the Plus Tiles settings as Hyprland gets them (needs hyprland-plus to take effect)"),
        ("plus apply|status", "write the settings from Settings > Halcyon and reload, or report what is in use"),
        ("plus edit rules|keys", "open your copy of app_rules.lua or plus_keys.lua"),
        ("config-check [--fix] [--json]", "check the Hyprland and Halcyon config, and say how to fix it"),
        ("crashes [--since 2d] [--json]", "why apps closed: core dumps, memory kills, and shell restarts that took apps with them"),
        ("games focus on|off", "whether a game keeps the keyboard when the pointer leaves it (on: games don't pause)"),
        ("doctor [--fix]", "why updates, the revolver, the browser themes or the Wi-Fi don't work, in one report; --fix fixes what it can"),
        ("update [status]", "what is installed and waiting: Halcyon (main) and hyprland-plus"),
        ("update apply [halcyon|hyprland-plus]", "get the newest Halcyon, then rebuild hyprland-plus if its branch moved on (asks for sudo)"),
        ("update check", "look for updates now (the hourly timer does this)"),
        ("migrate", "bring a theme applied by an older Halcyon up to date (login and `update apply` do this)"),
        ("hyprland [--json]", "which Hyprland is running: stock, hyprland-plus, or a hyprland-plus too old for Plus Tiles"),
    ]),
    ("Text from the screen", [
        ("text", "pick a region of the screen and copy the text in it (Super + Shift + X does the same)"),
        ("text --window|--screen|--clipboard", "the focused window, the whole monitor, or the image in the clipboard"),
        ("text FILE [--print] [--join] [--lang eng+deu]", "read an image or a PDF (scanned or not); print it, rejoin lines, pick languages"),
    ]),
    ("Jarvis (offline voice assistant)", [
        ("jarvis", "installed, on or off, and listening"),
        ("jarvis install", "its packages, Jarvis and the English speech model (about 40 MB)"),
        ("jarvis on | off", 'start it at every login ("wake up Jarvis", then "open Firefox"), or stop it'),
        ('jarvis wake "PHRASE"', "the wake phrase"),
        ("jarvis log", "what it heard and did lately"),
    ]),
    ("OLED care", [
        ("oled", "whether OLED burn-in care (hyproled) is on"),
        ("oled on [--pixels N] [--area x:y:w:h] [--monitor ID]", "dim 1-3 of every 4 pixels, moving every 15 minutes"),
        ("oled off", "back to normal (a theme's screen shader comes back)"),
        ("oled shift", "move the dimmed pixels now (the timer does it every 15 minutes)"),
    ]),
    ("Fonts", [
        ("fonts [--json]", "the fonts installed with halcyon fonts"),
        ("fonts install FILE...", "font files, or a zip of a family, for your user (~/.local/share/fonts/halcyon-imported)"),
        ("fonts install right-font [--latest]", "RightFont, the most confusing font possible (shipped; --latest: from its site)"),
        ("fonts remove NAME", "take one away again"),
        ("fonts manager", "open Font Manager: preview, enable and disable, collections"),
    ]),
    ("Animated wallpapers", [
        ("wallpapers [--json]", "the anime themes' video wallpapers and which are on this machine"),
        ("wallpapers get ID [--4k]", "download one (After ICEY) into ~/.local/share/halcyon/wallpapers"),
        ("wallpapers import ID FILE", "put one you downloaded yourself in its place (Anime Girl x Cat comes from its page)"),
    ]),
    ("Browsers and devices", [
        ("browsers [--json]", "the Firefox and Chromium themes that follow Halcyon's colours, and where they are"),
        ("browsers update", "write them now (applying a theme or a wallpaper does this)"),
        ("browsers off [firefox|chromium]", "take them out of the browsers again"),
        ("browsers sites off|accents|override", "how far Firefox's theme reaches into web pages: not at all, the accent on every site (default), or the theme's colours on every site"),
        ("server on|off|status", "server mode: no suspend, no automatic lock or screen blanking (Settings > Halcyon has the button)"),
        ("usb [--json]", "why a browser can't find or open a USB, HID or serial device (WebUSB, WebHID, Web Serial)"),
        ("usb allow VID:PID ... | --all", "let you open those devices from the browser (a udev rule; asks for sudo)"),
        ("usb remove", "take that rule away again"),
        ("files", "which file manager opens folders; Loaf is Halcyon's (yay -S loaf-fm)"),
        ("uwu", "halcyon.UwU-agent: Wi-Fi and web passwords; `uwu web pick` (Super + Alt + P) copies one for 45 s"),
        ("lost", "windows that ended up off every screen; `lost bring` (or Super + Shift + W) brings them back"),
        ("shell [halcyon|glass|summit|macshell|noctalia|auto]", "the desktop shell that runs, whatever the theme (auto: the theme's); Ctrl+Super+Shift+G picks from a menu"),
        ("saver on|off|toggle", "super battery saver: 12 fps, 20% brightness, power saver, Wi-Fi only reconnects on wake/lock/unlock"),
        ("terminal", "which terminal Super + Return opens; Alacritty is Halcyon's (Ctrl+C interrupts, Ctrl+Shift+C copies)"),
        ("files use loaf|dolphin|APP", "open folders in that app from now on"),
        ("audio [--json]", "why headphones, a microphone or the webcam work in KDE but not here: PipeWire, EasyEffects, KDE's leftovers"),
        ("audio fix", "put the session right and restart the sound services and portals (installs what is missing)"),
        ("audio easyeffects on|off", "start EasyEffects at login, or not (off unless you turn it on)"),
        ("audio report", "everything about sound and cameras in ~/halcyon-audio-report.txt, to send when it still fails"),
        ("wifi [--json]", "why the Wi-Fi isn't up: NetworkManager, iwd, the radio, an unmanaged card (a Surface's)"),
        ("wifi boot", "get the Wi-Fi up now: login runs this (log: ~/.local/state/halcyon/wifi.log)"),
        ("wifi fix [--dry-run]", "the lasting fixes, as root: install and enable NetworkManager, keep the card managed, "
                                 "NetworkManager on iwd when you use iwd, Surface card settings"),
        ("wifi speed", "Wi-Fi that is connected but slow: measures it with each usual cause out of the way (sudo, 3 minutes)"),
        ("wifi steady [-G 24|5] [off]", "a Surface's lasting fix: starts a stuck card again by itself, and keeps the network to 5 GHz, or 2.4 GHz with -G 24 (off undoes it)"),
        ("wifi restart", "start a stuck Wi-Fi card again: connected, but hardly anything comes through (sudo)"),
        ("wifi report", "everything about the Wi-Fi in ~/halcyon-wifi-report.txt, to send when it still fails"),
        ("weather [--json]", "the forecast Summit's bar shows, and where it is for (found from nearby Wi-Fi, else your IP)"),
        ("weather update", "find where you are and fetch the forecast now (a timer does it every 30 minutes)"),
        ("weather location wifi|ip|PLACE", "where the weather is for: nearby Wi-Fi (default), your IP only, or a town or \"LAT, LON\""),
        ("weather units metric|imperial", "°C and km/h, or °F and mph"),
        ("weather on|off|auto", "fetch it always, never, or while Summit is the desktop shell (auto, the default)"),
    ]),
    ("Protection (AI images and nudity)", [
        ("protection [on|off]", "run with sudo: cover AI-made images and nudity in every window with the colour around them, "
                                "or stop; bare, it switches. Discord and Hugging Face are left alone"),
        ("protection status [--json]", "whether it is on, and the plugin, its detectors and the Firefox extension"),
        ("protection apply", "make the session match the saved choice, building the plugin if needed (login runs this)"),
        ("protection install", "let `sudo halcyon` find this command (/usr/local/bin/halcyon; ./setup install does it)"),
    ]),
    ("On the screen", [
        ("osd [avizo|shell|test] [--json]", "which volume and brightness popup is on: Avizo's, or the shell's own"),
        ("annotate [on|off|toggle] [--json]", "draw on the screen with Wayscriber (SUPER + SHIFT + D): status, at login, show or hide"),
        ("overlays sync", "write Avizo's and Wayscriber's colours from the current theme (applying a theme does this)"),
    ]),
    ("Widgets, characters and extras", [
        ("rules [--json]", "what changes when the theme switches (made in Settings > Halcyon > When the theme switches)"),
        ("rules icons [--json]", "the icon themes a rule can switch to"),
        ("rules run to|from THEME", "run the rules for switching to, or away from, a theme now"),
        ("widgets [NAME on|off|toggle]", "the desktop widgets (clock, weather, revolver, visualizer, system, nowPlaying, lyrics): which are on, or turn one on or off"),
        ("revolver status", "whether the revolver is on and where, its games, and any error the shell logged for it"),
        ("revolver on|off", "show or hide it, on every theme"),
        ("revolver scan [--json]", "the revolver's games and their weights"),
        ("collapse arm AGE X Y R [CX CY] | disarm", "the Red Sun sequence: spin, eye, tape and rewind (the revolver runs this)"),
        ("revolver fire SOURCE ID", "start one of them"),
        ("starrail next|refresh|status", "Star Rail banner character: another one, download the index, what is showing"),
        ("banner NAME IMAGE [--title T] [--subtitle S]", "put character art on a theme's banner"),
        ("banner NAME [--clear]", "show what is set, or remove it"),
        ("fetch [--json] [--fastfetch]", "a summary of this system"),
        ("assistant ...", "the voice assistant ('halcyon assistant help')"),
    ]),
]

NOTES = """\
hyprland-plus is not a command. It is Hyprland itself, built with the Halcyon additions, and it replaces the
`Hyprland` program: start it the way you start Hyprland (pick Hyprland at your login screen). To see
whether you are running it, use `halcyon hyprland` (or `hyprctl version`, which says 'hyprland-plus'). Everything under
'Plus Tiles' needs it. On stock Hyprland those settings are saved and do nothing.

Where things are:
  Settings          Settings > Halcyon (themes, effects, glass, Plus Tiles, config check)
  Logs              ~/.local/state/halcyon/apply.log (theme apply), ~/.local/state/halcyon/ (the rest)
  Your themes       ~/.config/halcyon/themes/        Your Plus keys and rules  ~/.config/hypr/custom/
  Docs              https://trail-b1az3r.github.io/dots/
"""


def command_of(usage: str) -> str:
    return usage.split()[0]


def commands() -> set[str]:
    return {command_of(usage) for _group, rows in GROUPS for usage, _what in rows}


def render(topic: str | None = None, program: str = "halcyon", width: int = 100) -> str:
    """The whole help, or only the rows for one command. Unknown topics raise KeyError."""
    selected = []
    for group, rows in GROUPS:
        keep = [row for row in rows if topic is None or command_of(row[0]) == topic]
        if keep:
            selected.append((group, keep))
    if not selected:
        raise KeyError(topic)

    column = min(52, max(len(usage) for _group, rows in selected for usage, _what in rows) + len(program) + 3)
    lines = [f"{program}: themes, effects and the Plus Tiles settings for this desktop.", ""]
    if topic is None:
        lines += [f"Usage: {program} COMMAND [ARGUMENTS]", ""]
    for group, rows in selected:
        lines.append(f"{group}")
        for usage, what in rows:
            head = f"  {program} {usage}"
            if len(head) + 2 > column:
                lines.append(head)
                lines.append(" " * column + what)
            else:
                lines.append(head.ljust(column) + what)
        lines.append("")
    if topic is None:
        lines.append(NOTES.rstrip())
        lines.append("")
        lines.append(f"{program} help COMMAND shows one command. The full manual is in docs/halcyon/themes.md.")
    return "\n".join(lines).rstrip() + "\n"
