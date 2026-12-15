-- hyprland-plus: the Halcyon fork's window types, Plus Tiles and drag options, set up for this desktop.
--
-- The per-app preferences (which apps are Plus Tiles, float, keep their size, and so on) are in app_rules.lua,
-- applied by rules.lua. They work on stock Hyprland too; the Plus-only ones are then skipped.
--
-- The drag options (binds:drag_keep_grab_point and binds:drag_guide) are on by default in the fork, so they
-- are not set here. Set them to false in ~/.config/hypr/custom if you want upstream's drag behaviour.

local caps = require("hyprland.halcyon.compositor")

if caps.strips then
    -- Superposition strip at the right edge, 12% of the screen wide. It overlays the tiles (reserve = false).
    hl.config({ superposition = { edge = 1, size = 0.12, reserve = false } })
end

-- A fullscreen window has the whole screen: the superposition strip (the music player) is hidden until it is not
-- fullscreen. Without this it covers its share of the window's edge. Settings > Halcyon > Plus Tiles turns it back on.
if caps.stripFullscreen then
    hl.config({
        superposition = {
            over_fullscreen = false,
        },
    })
end

-- Drop a window dragged with SUPER + left button within this many pixels of the top of the screen and it becomes
-- fullscreen. 0 turns it off.
if caps.dragEdge then
    hl.config({
        binds = {
            drag_fullscreen_edge = 8,
        },
    })
end

-- The wall between monitors: a dragged window stops at an edge another monitor shares until pushed this many pixels
-- past it, and the shell draws that monitor's edge bulging where it would come in. 0 turns it off.
if caps.monitorWall then
    hl.config({
        plus = {
            monitor_wall = 120,
        },
    })
end

-- Tiled windows (Halcyon's default) are held at the wall too, and at the screen's edges by resistance (hyprland-plus
-- 0.57.2.p3). Without it a tiled drag only showed the bulge and was never held, so the wall could not be felt.
if caps.holdTiled then
    hl.config({ plus = { hold_tiled = true } })
end

-- When the wall gives or resistance lets go, the window glides to the cursor (its move animation) instead of jumping.
if caps.snapGlide then
    hl.config({ plus = { snap_glide = 180 } })
end

-- Floating windows resize from their edges and corners: drag within 12 px of one (hyprland-plus 0.57.2.p8). Tiled
-- windows don't, so the gaps between tiles still only focus (general:resize_on_border stays off for that). The shell's
-- floating title bars are a layer over the window, so they keep their own clicks.
if caps.floatingEdges then
    hl.config({ plus = { resize_floating_edges = true }, general = { extend_border_grab_area = 12 } })
end

-- Window resistance: a dragged floating window stops at the screen's edges and at other windows' edges until pushed
-- this many pixels past them. Plain Hyprland has no resistance, so it gets the nearest thing it does have: snapping
-- to those edges when the window comes within a few pixels of them.
if caps.windowResistance then
    hl.config({
        plus = {
            window_resistance = 24,
        },
    })
else
    hl.config({ general = { snap = { enabled = true, window_gap = 12, monitor_gap = 16 } } })
end

if caps.tiles then
    -- Plus Tiles. These are the defaults, written out so they are easy to find and change in
    -- ~/.config/hypr/custom (anything set there wins).
    hl.config({
        plus = {
            enabled = true,
            all_tiled = false,          -- true: every tiled window is a Plus Tile, not only the plus apps
            edit_submap = "plus-edit",  -- defined in tiles.lua
            edit_preview = true,        -- preview edge moves, apply on Enter
            step = 40,
            step_fine = 10,
            step_coarse = 160,
            min_width = 120,
            min_height = 90,
            auto_restore = true,        -- keep custom sizes when windows open, close or move
            focus_preview = false,
            feedback = {
                border_size = 3,
                fill_opacity = 0.22,
                duration = 450,
                rounding = 8,
            },
        },
    })
end

-- Per-app rules
local function loadAppRules()
    local userFile = HOME .. "/.config/hypr/custom/app_rules.lua"
    if is_file_exists(userFile) then
        return dofile(userFile)
    end
    return require("hyprland.halcyon.app_rules")
end

require("hyprland.halcyon.rules").apply(loadAppRules(), caps)
