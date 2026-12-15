CXXFLAGS ?= -O2
CXXFLAGS += -shared -fPIC -std=c++2b
ifeq ($(CXX),g++)
    EXTRA_FLAGS = --no-gnu-unique
endif
PKGS = pixman-1 libdrm hyprland pangocairo libinput libudev wayland-server xkbcommon

all: aiblock.so
aiblock.so: main.cpp
	$(CXX) $(CXXFLAGS) $(LDFLAGS) $(EXTRA_FLAGS) main.cpp -o $@ `pkg-config --cflags $(PKGS)`
install: aiblock.so
	install -Dm755 aiblock.so $(HOME)/.local/share/aiblock/aiblock.so
clean:
	rm -f aiblock.so
