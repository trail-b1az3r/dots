# Builds aiblock.so against ONE Hyprland's headers. Two sets often sit side by side: Arch's hyprland in /usr and
# hyprland-plus in /usr/local (hyprctl-lite), or an old copy in hyprpm's headersRoot. GCC searches /usr/local/include
# before /usr/include whatever -I says, so without care <hyprland/...> mixes the two sets and nothing compiles.
#
#   make                                     headers of the Hyprland first in PATH (the one you run), else pkg-config's
#   make HYPRLAND_PC_DIR=/usr/share/pkgconfig  the hyprland.pc in that folder
CXXFLAGS ?= -O2
CXXFLAGS += -shared -fPIC -std=c++2b
ifeq ($(CXX),g++)
    EXTRA_FLAGS = --no-gnu-unique
endif
PKGS = pixman-1 libdrm hyprland pangocairo libinput libudev wayland-server xkbcommon

# hyprland.pc next to the Hyprland in PATH: /usr/local/bin/Hyprland -> /usr/local/share/pkgconfig
HYPRLAND_BIN    := $(shell command -v Hyprland 2>/dev/null)
HYPRLAND_PREFIX := $(patsubst %/bin/Hyprland,%,$(realpath $(HYPRLAND_BIN)))
HYPRLAND_PC_DIR ?= $(firstword $(foreach d,share/pkgconfig lib/pkgconfig lib64/pkgconfig,$(wildcard $(HYPRLAND_PREFIX)/$(d)/hyprland.pc)))
HYPRLAND_PC_DIR := $(patsubst %/hyprland.pc,%,$(HYPRLAND_PC_DIR))
PKG_ENV = $(if $(HYPRLAND_PC_DIR),PKG_CONFIG_PATH="$(HYPRLAND_PC_DIR)$(if $(PKG_CONFIG_PATH),:$(PKG_CONFIG_PATH))")
# where that hyprland.pc keeps its headers; .hyprland-include/hyprland points there and comes first, so every
# <hyprland/...> include is taken from the chosen set
HYPRLAND_INC = $(shell $(PKG_ENV) pkg-config --variable=prefix hyprland)

all: aiblock.so
aiblock.so: main.cpp Makefile
	@test -n "$(HYPRLAND_INC)" || { echo "aiblock: pkg-config finds no hyprland.pc: install Hyprland's headers"; exit 1; }
	@echo "aiblock: Hyprland $$($(PKG_ENV) pkg-config --modversion hyprland) headers from $(HYPRLAND_INC)"
	@mkdir -p .hyprland-include && ln -sfn "$(HYPRLAND_INC)/hyprland" .hyprland-include/hyprland
	$(CXX) $(CXXFLAGS) $(LDFLAGS) $(EXTRA_FLAGS) -I.hyprland-include main.cpp -o $@ `$(PKG_ENV) pkg-config --cflags $(PKGS)`
install: aiblock.so
	install -Dm755 aiblock.so $(HOME)/.local/share/aiblock/aiblock.so
clean:
	rm -rf aiblock.so .hyprland-include
.PHONY: all install clean
