-- Protection (sudo halcyon protection): the aiblock plugin covers AI-made images and nudity with a solid colour
-- taken from around them, everywhere but Discord and Hugging Face. The choice is in /etc/halcyon/protection, which
-- only root can change. halcyon_protection.py builds the plugin into ~/.local/share/aiblock; it is loaded here at
-- every config load while protection is on, and a reload after `sudo halcyon protection off` unloads it.

local function protectionOn()
    local f = io.open(HALCYON_PROTECTION_FILE or "/etc/halcyon/protection", "r")
    if not f then
        return false
    end
    local first = f:read("*l")
    f:close()
    return first ~= nil and first:match("^%s*on%s*$") ~= nil
end

local dataHome = os.getenv("XDG_DATA_HOME") or (HOME .. "/.local/share")
local plugin = dataHome .. "/aiblock/aiblock.so"
-- Your own settings for it go in ~/.config/hypr/custom, which loads after this, inside
-- `if HALCYON_PROTECTION_LOADED then ... end`: while the plugin isn't loaded, Hyprland doesn't know its settings.
HALCYON_PROTECTION_LOADED = false
if protectionOn() and is_file_exists(plugin) then
    hl.plugin.load(plugin)
    HALCYON_PROTECTION_LOADED = true
end

-- After a Hyprland update the plugin has to be rebuilt for it: `apply` does that (and only that, when it is current).
hl.on("hyprland.start", function()
    hl.exec_cmd("sleep 2 && $HOME/.config/hypr/hyprland/halcyon/halcyon_protection.py apply --quiet >/dev/null 2>&1")
end)
