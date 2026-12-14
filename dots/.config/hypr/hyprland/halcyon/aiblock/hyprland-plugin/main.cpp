// aiblock — Hyprland plugin that paints solid-colour covers over regions reported
// by the aiblock helper daemon (AI-generated images / nudity).
// Written against Hyprland 0.57 (plugin API "0.2"). Rebuild for each Hyprland update.
#define WLR_USE_UNSTABLE

// Hyprland 0.57 moved hyprctl commands to IPC::Socket1. Older headers, or two Hyprland versions' headers mixed
// together (a stale ~/.local/share/hyprpm/headersRoot in front of the installed ones), fail below with a clear message.
#if !__has_include(<hyprland/src/ipc/s1/S1.hpp>)
#error "aiblock needs Hyprland 0.57 or newer: these Hyprland headers are older. Build against the headers of the Hyprland you run."
#endif
#include <hyprland/src/ipc/s1/S1.hpp>
#include <hyprland/src/plugins/PluginAPI.hpp>
#include <hyprland/src/Compositor.hpp>
#include <hyprland/src/desktop/view/window/Window.hpp>
#include <hyprland/src/desktop/state/WindowState.hpp>
#include <hyprland/src/state/MonitorState.hpp>
#include <hyprland/src/output/Monitor.hpp>
#include <hyprland/src/render/Renderer.hpp>
#include <hyprland/src/render/pass/RectPassElement.hpp>
#include <hyprland/src/event/EventBus.hpp>
#include <hyprland/src/managers/eventLoop/EventLoopManager.hpp>
#include <hyprland/src/config/values/types/BoolValue.hpp>
#include <hyprland/src/config/values/types/IntValue.hpp>
#include <hyprland/src/config/values/types/FloatValue.hpp>
#include <hyprland/src/config/values/types/StringValue.hpp>

#include <csignal>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

inline HANDLE PHANDLE = nullptr;

template <typename C>
concept CRegistersS1Command = requires(HANDLE h, C c) { HyprlandAPI::registerHyprCtlCommand(h, c); };
static_assert(CRegistersS1Command<IPC::Socket1::SCommand>,
              "aiblock: PluginAPI.hpp is from a Hyprland older than 0.57 while other headers are newer, so two Hyprland versions' headers are mixed "
              "(usually a stale ~/.local/share/hyprpm/headersRoot). Build against only the headers of the Hyprland you run.");

struct SCover {
    uintptr_t  window = 0; // 0 = global layout coordinates
    double     x = 0, y = 0, w = 0, h = 0;
    CHyprColor color;
};

static struct {
    std::vector<SCover> covers;
    bool                suspended = false;
    uint64_t            generation = 0;
} g_state;

static struct {
    SP<Config::Values::CBoolValue>   enabled, autostart, blockAI, blockNSFW;
    SP<Config::Values::CIntValue>    intervalMs, minRegion, padding;
    SP<Config::Values::CFloatValue>  aiThreshold, nsfwThreshold;
    SP<Config::Values::CStringValue> helper, excludeClass, excludeTitle, nsfwMode, colorMode, fixedColor, device, aiModel, nsfwClasses;
} cfg;

APICALL EXPORT std::string PLUGIN_API_VERSION() {
    return HYPRLAND_API_VERSION;
}

static void damageAll() {
    for (const auto& m : State::monitorState()->monitors())
        g_pHyprRenderer->damageMonitor(m);
}

static std::string expandHome(std::string p) {
    if (p.starts_with("~/")) {
        const char* home = getenv("HOME");
        p = std::string(home ? home : "") + p.substr(1);
    }
    return p;
}

static std::string runtimeDir() {
    const char* r = getenv("XDG_RUNTIME_DIR");
    return r ? r : "/tmp";
}

static void spawnHelper() {
    const auto CMD = expandHome(cfg.helper->value());
    if (CMD.empty() || access(CMD.c_str(), X_OK) != 0) {
        HyprlandAPI::addNotification(PHANDLE, "[aiblock] helper not found/executable: " + CMD + " (run the installer)", CHyprColor{1.0, 0.6, 0.2, 1.0}, 8000);
        return;
    }
    // double fork so Hyprland never has to reap us
    const pid_t child = fork();
    if (child < 0)
        return;
    if (child == 0) {
        setsid();
        if (fork() == 0) {
            signal(SIGCHLD, SIG_DFL);
            execl("/bin/sh", "/bin/sh", "-c", CMD.c_str(), (char*)nullptr);
            _exit(127);
        }
        _exit(0);
    }
    waitpid(child, nullptr, 0);
}

static void stopHelper() {
    std::ifstream f(runtimeDir() + "/aiblock.pid");
    pid_t         pid = 0;
    if (f >> pid; pid > 1)
        kill(pid, SIGTERM);
}

static bool parseColor(std::string s, CHyprColor& out) {
    if (s.starts_with("#"))
        s = s.substr(1);
    if (s.size() == 6)
        s += "ff";
    if (s.size() != 8)
        return false;
    try {
        const uint32_t v = static_cast<uint32_t>(std::stoul(s, nullptr, 16));
        out = CHyprColor(((v >> 24) & 0xFF) / 255.F, ((v >> 16) & 0xFF) / 255.F, ((v >> 8) & 0xFF) / 255.F, (v & 0xFF) / 255.F);
        return true;
    } catch (...) { return false; }
}

// "set" payload: entries separated by ';', each "ADDR X Y W H RRGGBB[AA]"
// ADDR is the window address as printed by `hyprctl clients` (0x...), or 0 for global coords.
// X/Y are relative to the window's top-left in logical px (or global logical px when ADDR is 0).
static std::string cmdSet(const std::string& payload) {
    std::vector<SCover> next;
    std::stringstream   all(payload);
    std::string         entry;
    while (std::getline(all, entry, ';')) {
        std::istringstream in(entry);
        std::string        addr, col;
        SCover             c;
        if (!(in >> addr >> c.x >> c.y >> c.w >> c.h >> col))
            continue;
        try {
            c.window = std::stoull(addr, nullptr, 16);
        } catch (...) { continue; }
        if (c.w <= 0 || c.h <= 0 || !parseColor(col, c.color))
            continue;
        next.push_back(c);
    }
    g_state.covers = std::move(next);
    g_state.generation++;
    damageAll();
    return std::format("ok {}", g_state.covers.size());
}

static std::string configJSON() {
    auto esc = [](const std::string& s) {
        std::string o;
        for (char ch : s) {
            if (ch == '"' || ch == '\\')
                o += '\\';
            o += ch;
        }
        return o;
    };
    return std::format(R"({{"enabled":{},"block_ai":{},"block_nsfw":{},"interval_ms":{},"min_region":{},"padding":{},"ai_threshold":{},"nsfw_threshold":{},)"
                       R"("exclude_class":"{}","exclude_title":"{}","nsfw_mode":"{}","color_mode":"{}","fixed_color":"{}","device":"{}","ai_model":"{}","nsfw_classes":"{}",)"
                       R"("suspended":{},"covers":{},"generation":{}}})",
                       cfg.enabled->value(), cfg.blockAI->value(), cfg.blockNSFW->value(), cfg.intervalMs->value(), cfg.minRegion->value(), cfg.padding->value(),
                       cfg.aiThreshold->value(), cfg.nsfwThreshold->value(), esc(cfg.excludeClass->value()), esc(cfg.excludeTitle->value()), esc(cfg.nsfwMode->value()),
                       esc(cfg.colorMode->value()), esc(cfg.fixedColor->value()), esc(cfg.device->value()), esc(cfg.aiModel->value()), esc(cfg.nsfwClasses->value()),
                       g_state.suspended, g_state.covers.size(), g_state.generation);
}

static IPC::Socket1::SResponse onHyprctl(const IPC::Socket1::SRequest& req) {
    // req.command is e.g. "aiblock set 0xabc 1 2 3 4 #112233"
    std::string rest = req.command.size() > 7 ? req.command.substr(7) : "";
    while (!rest.empty() && rest.front() == ' ')
        rest.erase(0, 1);
    const auto  SPACE = rest.find(' ');
    std::string verb = rest.substr(0, SPACE);
    std::string arg  = SPACE == std::string::npos ? "" : rest.substr(SPACE + 1);

    if (verb == "set")
        return cmdSet(arg);
    if (verb == "clear") {
        g_state.covers.clear();
        damageAll();
        return "ok";
    }
    if (verb == "suspend" || verb == "resume") {
        g_state.suspended = verb == "suspend";
        damageAll();
        return "ok";
    }
    if (verb == "config" || verb == "status" || verb.empty())
        return configJSON();
    if (verb == "restart") {
        stopHelper();
        g_pEventLoopManager->doLater([] { spawnHelper(); });
        return "ok";
    }
    return "aiblock: unknown verb. use: set|clear|suspend|resume|config|status|restart";
}

static void onRender(const Event::SRenderStageEvent& ev) {
    if (ev.stage != RENDER_POST_WINDOWS || !ev.context || !ev.monitor)
        return;
    if (!cfg.enabled->value() || g_state.suspended || g_state.covers.empty())
        return;

    auto&      ctx = ev.context->get();
    const auto MON = ev.monitor;
    const auto PAD = (double)cfg.padding->value();

    for (const auto& c : g_state.covers) {
        CBox box{c.x - PAD, c.y - PAD, c.w + 2 * PAD, c.h + 2 * PAD};

        if (c.window) {
            PHLWINDOW win;
            for (const auto& w : Desktop::windowState()->windows()) {
                if (reinterpret_cast<uintptr_t>(w.get()) == c.window) {
                    win = w;
                    break;
                }
            }
            if (!win || !Desktop::View::validMapped(win) || !g_pHyprRenderer->shouldRenderWindow(win, MON))
                continue;
            const auto WB = win->getWindowMainSurfaceBox();
            box.x += WB.x;
            box.y += WB.y;
            // clip to the window so a cover never spills onto neighbours
            const double X1 = std::max(box.x, WB.x), Y1 = std::max(box.y, WB.y);
            const double X2 = std::min(box.x + box.w, WB.x + WB.w), Y2 = std::min(box.y + box.h, WB.y + WB.h);
            if (X2 <= X1 || Y2 <= Y1)
                continue;
            box = CBox{X1, Y1, X2 - X1, Y2 - Y1};
        }

        // global logical -> monitor-local physical px
        box.x = (box.x - MON->m_position.x) * MON->m_scale;
        box.y = (box.y - MON->m_position.y) * MON->m_scale;
        box.w *= MON->m_scale;
        box.h *= MON->m_scale;
        if (box.x + box.w <= 0 || box.y + box.h <= 0 || box.x >= MON->m_transformedSize.x || box.y >= MON->m_transformedSize.y)
            continue;

        CRectPassElement::SRectData data;
        data.box   = box.round();
        data.color = c.color;
        Render::IHyprRenderer::addPassElement(ctx, makeUnique<CRectPassElement>(data));
    }
}

APICALL EXPORT PLUGIN_DESCRIPTION_INFO PLUGIN_INIT(HANDLE handle) {
    PHANDLE = handle;

    if (std::string{__hyprland_api_get_hash()} != std::string{__hyprland_api_get_client_hash()}) {
        HyprlandAPI::addNotification(PHANDLE, "[aiblock] Version mismatch: rebuild the plugin against your running Hyprland", CHyprColor{1.0, 0.2, 0.2, 1.0}, 8000);
        throw std::runtime_error("[aiblock] Version mismatch");
    }

    using namespace Config::Values;
    cfg.enabled      = makeShared<CBoolValue>("plugin:aiblock:enabled", "draw covers", true);
    cfg.autostart    = makeShared<CBoolValue>("plugin:aiblock:autostart", "start (and on first run install) the helper daemon", true);
    cfg.blockAI      = makeShared<CBoolValue>("plugin:aiblock:block_ai", "cover AI-generated images", true);
    cfg.blockNSFW    = makeShared<CBoolValue>("plugin:aiblock:block_nsfw", "cover nudity found by NudeNet", true);
    cfg.intervalMs   = makeShared<CIntValue>("plugin:aiblock:interval_ms", "scan interval", 1500, SIntValueOptions{.min = 200, .max = 60000});
    cfg.minRegion    = makeShared<CIntValue>("plugin:aiblock:min_region", "smallest image region (logical px) to classify", 96, SIntValueOptions{.min = 32, .max = 2000});
    cfg.padding      = makeShared<CIntValue>("plugin:aiblock:padding", "grow every cover by N logical px", 2, SIntValueOptions{.min = 0, .max = 64});
    cfg.aiThreshold  = makeShared<CFloatValue>("plugin:aiblock:ai_threshold", "AI probability needed to cover", 0.80F, SFloatValueOptions{.min = 0.F, .max = 1.F});
    cfg.nsfwThreshold = makeShared<CFloatValue>("plugin:aiblock:nsfw_threshold", "NudeNet score needed to cover", 0.45F, SFloatValueOptions{.min = 0.F, .max = 1.F});
    cfg.helper       = makeShared<CStringValue>("plugin:aiblock:helper", "helper launcher", "~/.local/share/aiblock/run.sh");
    cfg.excludeClass = makeShared<CStringValue>("plugin:aiblock:exclude_class", "regex: window classes never scanned", "(?i)(discord|vesktop|webcord|legcord|armcord|equibop|dissent)");
    cfg.excludeTitle = makeShared<CStringValue>("plugin:aiblock:exclude_title", "regex: window titles never scanned", "(?i)(hugging ?face|huggingface\\.co|discord)");
    cfg.nsfwMode     = makeShared<CStringValue>("plugin:aiblock:nsfw_mode", "boxes | image", "boxes");
    cfg.colorMode    = makeShared<CStringValue>("plugin:aiblock:color_mode", "sample | fixed", "sample");
    cfg.fixedColor   = makeShared<CStringValue>("plugin:aiblock:fixed_color", "colour used when color_mode = fixed", "1e1e2e");
    cfg.device       = makeShared<CStringValue>("plugin:aiblock:device", "auto | cpu | cuda", "auto");
    cfg.aiModel      = makeShared<CStringValue>("plugin:aiblock:ai_model", "Hugging Face model id of the AI-image classifier", "Ateeqq/ai-vs-human-image-detector");
    cfg.nsfwClasses  = makeShared<CStringValue>("plugin:aiblock:nsfw_classes", "comma list of NudeNet labels to cover",
                                               "FEMALE_BREAST_EXPOSED,FEMALE_GENITALIA_EXPOSED,MALE_GENITALIA_EXPOSED,BUTTOCKS_EXPOSED,ANUS_EXPOSED");

    for (const SP<IValue>& v : std::initializer_list<SP<IValue>>{cfg.enabled, cfg.autostart, cfg.blockAI, cfg.blockNSFW, cfg.intervalMs, cfg.minRegion, cfg.padding, cfg.aiThreshold,
                                                                cfg.nsfwThreshold, cfg.helper, cfg.excludeClass, cfg.excludeTitle, cfg.nsfwMode, cfg.colorMode, cfg.fixedColor,
                                                                cfg.device, cfg.aiModel, cfg.nsfwClasses})
        HyprlandAPI::addConfigValueV2(PHANDLE, v);

    static auto renderListener = Event::bus()->m_events.render.stage.listen([](const Event::SRenderStageEvent& ev) { onRender(ev); });
    static auto cmd = HyprlandAPI::registerHyprCtlCommand(PHANDLE, IPC::Socket1::SCommand{.name = "aiblock", .match = IPC::Socket1::COMMAND_MATCH_PREFIX, .handler = onHyprctl});

    // config values are only final after the config finishes parsing
    g_pEventLoopManager->doLater([] {
        if (cfg.autostart->value())
            spawnHelper();
    });

    return {"aiblock", "Covers AI-generated images and nudity with matched solid colour", "Blaze Industries", "0.1.0"};
}

APICALL EXPORT void PLUGIN_EXIT() {
    stopHelper();
    g_state.covers.clear();
    damageAll();
}
