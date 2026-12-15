# This script is meant to be sourced.
# It's not for directly running.

# shellcheck shell=bash

#####################################################################################
# MISC (For dots/.config/* but not quickshell, not fish, not Hyprland, not fontconfig, not niri)
case "${SKIP_MISCCONF}" in
  true) true;;
  *)
    for i in $(find dots/.config/ -mindepth 1 -maxdepth 1 ! -name 'quickshell' ! -name 'fish' ! -name 'hypr' ! -name 'fontconfig' ! -name 'niri' -exec basename {} \;); do
#      i="dots/.config/$i"
      if [[ "$i" == "fastfetch" && "${HALCYON_FASTFETCH_LOGO_OVERRIDE:-1}" == "0" ]]; then
        echo "[$0]: Keeping the distribution's Fastfetch config (HALCYON_FASTFETCH_LOGO_OVERRIDE=0)"
        continue
      fi
      echo "[$0]: Found target: dots/.config/$i"
      if [ -d "dots/.config/$i" ];then install_dir__sync "dots/.config/$i" "$XDG_CONFIG_HOME/$i"
      elif [ -f "dots/.config/$i" ];then install_file "dots/.config/$i" "$XDG_CONFIG_HOME/$i"
      fi
    done
    install_dir "dots/.local/share/konsole" "${XDG_DATA_HOME}"/konsole
    ;;
esac

# niri: config.kdl only. halcyon-theme.kdl (the theme's look) and custom.kdl (yours) live in the same folder, so it
# is not synced (a sync would delete them).
if [ -f dots/.config/niri/config.kdl ]; then
  install_file__auto_backup "dots/.config/niri/config.kdl" "$XDG_CONFIG_HOME/niri/config.kdl"
fi

case "${SKIP_QUICKSHELL}" in
  true) true;;
  *)
     # Should overwriting the whole directory not only ~/.config/quickshell/Hal/ cuz https://github.com/end-4/dots-hyprland/issues/2294#issuecomment-3448671064
    install_dir__sync dots/.config/quickshell "$XDG_CONFIG_HOME"/quickshell
    ;;
esac

case "${SKIP_FISH}" in
  true) true;;
  *)
    install_dir__sync_exclude dots/.config/fish "$XDG_CONFIG_HOME"/fish "conf.d"
    ;;
esac

case "${SKIP_FONTCONFIG}" in
  true) true;;
  *)
    case "$FONTSET_DIR_NAME" in
      "") install_dir__sync dots/.config/fontconfig "$XDG_CONFIG_HOME"/fontconfig ;;
      *) install_dir__sync dots-extra/fontsets/$FONTSET_DIR_NAME "$XDG_CONFIG_HOME"/fontconfig ;;
    esac;;
esac

# For Hyprland
case "${SKIP_HYPRLAND}" in
  true) true;;
  *)
    install_dir__sync dots/.config/hypr/hyprland "$XDG_CONFIG_HOME"/hypr/hyprland
    if [ -f "${XDG_CONFIG_HOME}/hypr/hyprland.conf" ]; then
      mv "${XDG_CONFIG_HOME}/hypr/hyprland.conf" "${XDG_CONFIG_HOME}/hypr/hyprland.conf.old" # disable old config
      echo 'hyprland.conf has been renamed to hyprland.conf.old. This is to allow the new lua config to load.'
    fi
    for i in hyprlock.conf ; do
      install_file__auto_backup "dots/.config/hypr/$i" "${XDG_CONFIG_HOME}/hypr/$i"
    done
    for i in hyprland.lua ; do
      case "${SKIP_HYPRLAND_ENTRY}" in
        true) true;;
        *) install_file "dots/.config/hypr/$i" "${XDG_CONFIG_HOME}/hypr/$i" ;;
      esac
    done
    for i in hypridle.conf ; do
      if [[ "${INSTALL_VIA_NIX}" == true ]]; then
        install_file__auto_backup "dots-extra/via-nix/$i" "${XDG_CONFIG_HOME}/hypr/$i"
      else
        install_file__auto_backup "dots/.config/hypr/$i" "${XDG_CONFIG_HOME}/hypr/$i"
      fi
    done
    if [ "$OS_GROUP_ID" = "fedora" ];then
      v bash -c "printf \"# For fedora to setup polkit\nexec-once = /usr/libexec/kf6/polkit-kde-authentication-agent-1\n\" >> ${XDG_CONFIG_HOME}/hypr/hyprland/execs.conf"
    fi

    install_dir__ignore_existing "dots/.config/hypr/custom" "${XDG_CONFIG_HOME}/hypr/custom"
    ;;
esac

install_file "dots/.local/share/icons/halcyon.svg" "${XDG_DATA_HOME}"/icons/halcyon.svg
# Halcyon Glass cursors (XCursor and hyprcursor, one folder; aliases are symlinks)
install_dir__sync "dots/.local/share/icons/Halcyon-Cursors" "${XDG_DATA_HOME}"/icons/Halcyon-Cursors

# RightFont, "the most confusing font possible" (Right of the Bell; SIL OFL, licence beside it). `halcyon fonts`.
install_dir__sync "dots/.local/share/fonts/halcyon-rightfont" "${XDG_DATA_HOME}"/fonts/halcyon-rightfont
command -v fc-cache >/dev/null && fc-cache -f "${XDG_DATA_HOME}"/fonts/halcyon-rightfont >/dev/null 2>&1

# Halcyon wallpapers, into the folder the wallpaper selector opens.
# Files already there are never overwritten, so your edits to them stick.
case "${SKIP_WALLPAPERS}" in
  true) true;;
  *)
    wallpaper_dir="$(xdg-user-dir PICTURES 2>/dev/null || echo "$HOME/Pictures")/Wallpapers"
    v rsync_dir__ignore_existing wallpapers "$wallpaper_dir"
    ;;
esac
