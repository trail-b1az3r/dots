# Protection

`sudo halcyon protection` turns on a blocker for AI-made images and nudity. While it is on, every window is scanned
and those images are covered with a solid colour taken from around them, so a banner turns into a plain band in the
page's own colour. **Discord** and **Hugging Face** are never scanned. It is off until you turn it on.

```sh
sudo halcyon protection          # on if it is off, off if it is on
sudo halcyon protection on       # or off
halcyon protection status        # what is on, built and running (no sudo needed)
```

Typed without `sudo`, `halcyon protection` asks for your password itself. The choice is kept in
`/etc/halcyon/protection`, which only root can change, so it takes sudo to switch. It is a switch, not a lock:
anyone in the session can still pause the covers with `hyprctl aiblock suspend`.

## What it runs

- **The aiblock plugin** for Hyprland draws the covers. The first time you turn protection on, it is built for your
  Hyprland, which takes a minute and needs Hyprland's headers. After a Hyprland update, the next login rebuilds it.
- **A helper** finds the images and checks them. On its first start it installs NudeNet, PyTorch (CPU) and the
  [Ateeqq/ai-vs-human-image-detector](https://huggingface.co/Ateeqq/ai-vs-human-image-detector) model into
  `~/.local/share/aiblock`, which takes a few minutes and about 1 GB. A notification says when it is ready.
- **The Firefox extension** does the same inside web pages, with the page's own layout. Its helper is registered
  while protection is on; the extension is built into `~/.local/share/aiblock/firefox` (`aiblock-mv2.xpi`, and
  `aiblock-mv3.xpi` for Manifest V3). It is unsigned, so release Firefox only takes it from `about:debugging`
  (Load Temporary Add-on) or in Developer Edition, Nightly or ESR with `xpinstall.signatures.required` off.

Everything runs on your computer. Nothing is sent anywhere, after the one-time download of the detectors.

## Settings

The plugin's settings go in your own `~/.config/hypr/custom/` files, as Lua, inside a check that protection is on
(Hyprland doesn't know these names while the plugin isn't loaded):

```lua
if HALCYON_PROTECTION_LOADED then hl.config({ plugin = { aiblock = {
    block_ai = true, block_nsfw = true,
    ai_threshold = 0.80,      -- how sure the AI detector must be
    nsfw_threshold = 0.45,
    nsfw_mode = "boxes",      -- "image" covers the whole picture
    color_mode = "sample",    -- or "fixed", with fixed_color = "1e1e2e"
    device = "auto",          -- "cuda" to use the GPU
} } }) end
```

`hyprctl aiblock status` lists every setting with its value, and `hyprctl aiblock clear` lifts the current covers.
For the GPU, set `AIBLOCK_TORCH_INDEX=https://download.pytorch.org/whl/cu126` before the helper's first start.

## Files

| | |
|---|---|
| `hyprland/halcyon/aiblock/` | the plugin's source, the helper and the Firefox extension |
| `hyprland/halcyon/halcyon_protection.py` | `halcyon protection` |
| `hyprland/halcyon/protection.lua` | loads the plugin at every config load while protection is on |
| `/usr/local/bin/halcyon` | lets `sudo halcyon` find the command (root's PATH has no `~/.local/bin`) |
| `/usr/local/lib/halcyon/` | the copy sudo runs, owned by root, so root never runs a file you can edit |
| `~/.local/state/halcyon/protection.log` | the plugin's build output |
| `~/.local/share/aiblock/` | the built plugin, the detectors and their logs (`daemon.log`, `setup.log`) |

`./setup install` puts the two files in `/usr/local`. On an older install, `halcyon protection install` does it.

## What it can't do

- The detectors guess. Some AI images get through, and now and then a real photo is covered.
- The screen is checked about every 1.5 seconds, so a new image can show for a moment before it is covered.
- Videos are not checked frame by frame.
