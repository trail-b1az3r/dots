# Lets `sudo halcyon protection` work: root's PATH has no ~/.local/bin, where the `halcyon` link lives, so a
# launcher goes in /usr/local/bin, with a root-owned copy of halcyon_protection.py beside it in /usr/local/lib/halcyon
# (so root never runs a file your user can edit). Protection itself stays off until you turn it on.
# Sourced by ./setup install after the hyprland-plus step.

PROTECTION_DIR="${REPO_ROOT}/dots/.config/hypr/hyprland/halcyon"

function install_protection_launcher(){
  if [[ ! -f "$PROTECTION_DIR/halcyon-root" || ! -f "$PROTECTION_DIR/halcyon_protection.py" ]]; then
    printf "${STY_RED}The protection launcher is missing from ${PROTECTION_DIR}; skipping it.${STY_RST}\n"
    return 1
  fi
  if ! command -v sudo >/dev/null 2>&1; then
    printf "${STY_YELLOW}sudo isn't available, so \`sudo halcyon protection\` isn't set up. \`halcyon protection install\` does it later.${STY_RST}\n"
    return 1
  fi
  v sudo install -Dm755 "$PROTECTION_DIR/halcyon-root" /usr/local/bin/halcyon
  v sudo install -Dm644 "$PROTECTION_DIR/halcyon_protection.py" /usr/local/lib/halcyon/halcyon_protection.py
  v sudo install -dm755 /etc/halcyon
  if [[ ! -e /etc/halcyon/protection ]]; then
    printf 'off\n' | v sudo tee /etc/halcyon/protection >/dev/null
  fi
  printf "${STY_BLUE}\`sudo halcyon protection\` turns the AI-image and nudity blocker on and off.${STY_RST}\n"
}

if [[ "$OS_GROUP_ID" == "nixos" ]]; then
  # /usr/local is not on NixOS's PATH; the module would have to provide the launcher.
  printf "${STY_CYAN}NixOS: \`sudo halcyon protection\` isn't set up; run \`halcyon protection install\` if /usr/local/bin is on root's PATH.${STY_RST}\n"
else
  install_protection_launcher
fi
