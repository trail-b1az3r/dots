# Halcyon docs

A Hyprland desktop built on [end-4's dots-hyprland](https://github.com/end-4/dots-hyprland)
(illogical-impulse), with a small layer of our own on top.

The earlier Halcyon was a desktop written from scratch: a Python theme
generator, its own Quickshell shell and its own installer. It broke, so
this repository now starts from end-4's desktop, which is maintained and
known to work, and keeps Halcyon's own changes in one place on top of it.


## What you get

Everything illogical-impulse provides: the Quickshell bar and sidebars,
overview, search, notifications, lock screen, on-screen keyboard, AI
sidebar, Material You colours taken from your wallpaper, and the
installer for Arch, Fedora, Gentoo and Nix. See the
[illogical-impulse docs](../illogical-impulse/README.md) for all of it. Those docs
apply here unchanged.

On top of that, Halcyon adds:

| | |
|---|---|
| **Glass panels** | Shell transparency is on by default. It can still be turned off in Settings. |
| **Softer layout** | Wider gaps, rounder corners, deeper blur (popups too), a softer shadow. |
| **Wallpapers** | The hyperNeo fire wallpaper is the default. It and the three Halcyon wallpapers are copied into `~/Pictures/Wallpapers`, where the wallpaper picker looks. |
| **niri** | The `niri` branch runs Halcyon on niri too: the shell, themes and lock, with niri's own overview. [More.](niri.md) |
| **Fonts** | Font Manager, `halcyon fonts` to install fonts and zips of them, and RightFont, the most confusing font possible. [More.](fonts.md) |
| **Themes** | Hand-made themes: Default, HyperNeo, Star Rail, Liquid Glass (which runs MacShell), Neumorph, Red Sun and more. [More below.](themes.md) |
| **Voice assistant** | Press `Super + Shift + Space` and speak. It answers aloud and can run the desktop. Or Jarvis, fully offline: `halcyon jarvis on`, then "wake up Jarvis, open Firefox". [More below.](voice-assistant.md) |
| **OLED care** | `halcyon oled on` dims one of every four pixels with [hyproled](https://github.com/mklan/hyproled) and moves it every 15 minutes, so a bar or a dock never burns in. [More.](oled.md) |
| **Server mode** | One button in **Settings > Halcyon > Server mode** (or `halcyon server on`): no suspend (idle, lid or suspend key), and the screen never locks or blanks by itself, until you stop it. It survives a restart. It is a systemd-inhibit lock, so `systemd-inhibit --list` shows it. |
| **Protection** | `sudo halcyon protection` covers AI-made images and nudity in every window with the colour around them. Discord and Hugging Face are left alone. Off until you turn it on. [More.](protection.md) |
| **Keybinds** | Extra shortcuts, listed below. They only use key combinations upstream leaves free. |
| **hyprland-plus** | The compositor is [hyprland-plus](https://github.com/trail-b1az3r/hyprland-plus): Hyprland 0.57.0 with mini windows, superposition windows, plustile windows and a drag fix. [More below.](hyprland-plus.md) |

## Pages

| Page | What's in it |
|---|---|
| [Install](install.md) | Installing Halcyon, the walkthrough, options and uninstall |
| [hyprland-plus](hyprland-plus.md) | The compositor fork, dot sets, saves, and hyprctl-lite |
| [Themes](themes.md) | The five themes, effects, cursor, banners, and making your own |
| [Voice assistant](voice-assistant.md) | Setup, the Claude plan, LM Studio, HyperNix and T1, what it can do |
| [OLED care](oled.md) | hyproled: burn-in care for OLED screens |
| [Browsers and USB](browsers.md) | Firefox and Chromium themes that follow Halcyon, and USB devices in the browser |
| [Protection](protection.md) | `sudo halcyon protection`: covers AI-made images and nudity |
| [Keybinds](keybinds.md) | The shortcuts Halcyon adds, and Hypr mode |
| [Architecture](architecture.md) | How the config is laid out, and taking updates from upstream |
| [Development](development.md) | Validation, releases |
| [illogical-impulse](../illogical-impulse/README.md) | The desktop Halcyon is built on, ported from end-4's docs |

## Credits and licence

Most of this desktop is the work of **[end-4](https://github.com/end-4)**, who
made illogical-impulse ([dots-hyprland](https://github.com/end-4/dots-hyprland)):
the Quickshell bar, sidebars, overview, search, the installer, the Material You
colour system and the docs at [ii.clsty.link](https://ii.clsty.link). Thank you,
end-4, and to everyone who contributes to that project. Halcyon is a small layer
on top of it.

The full list, with the other projects and licences, is in [CREDITS.md](../../CREDITS.md).

Licensed under the GPL-3.0, like upstream. See [LICENSE](../../LICENSE). Some parts
carry their own licences, listed in [licenses/](../../licenses/).
