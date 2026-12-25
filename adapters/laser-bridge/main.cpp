// lux-laser-bridge: connects Lux to one laser controller through Libera.
//
// Lux starts this program, writes frames to its stdin and reads one JSON
// object per line from its stdout. Protocol details are in README.md.
//
// Rules that keep the laser dark when something goes wrong:
//  - it starts disarmed, and refuses to arm without a connected controller;
//  - losing the controller disarms it, so light never returns by itself;
//  - no frames for 100 ms blanks the output (Libera), and for 1 s disarms it;
//  - when stdin closes (Lux stopped or crashed) it disarms and exits.

#include "libera.h"

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <windows.h>
#endif

using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

namespace {

constexpr int protocolVersion = 1;
constexpr std::uint32_t maxPayloadBytes = 4u << 20;
constexpr std::size_t bytesPerPoint = 5 * sizeof(float);
constexpr auto frameStallTimeout = 1s;

struct Options {
    bool list = false;
    double waitSeconds = 4.0;
    std::string controller = "auto";
    std::uint32_t rate = 30000;
    int latencyMs = 50;
    std::optional<double> scannerSync;
    bool audio = false;
};

// State shared between the stdin thread and the main loop.
struct Shared {
    std::mutex mutex;
    std::optional<std::vector<libera::core::LaserPoint>> frame;
    std::optional<bool> arm;
    Clock::time_point lastFrameAt{};
    std::atomic<bool> stop{false};
};

Shared shared;

std::string quote(const std::string& text) {
    std::string out = "\"";
    for (const char c : text) {
        if (c == '"' || c == '\\') {
            out += '\\';
            out += c;
        } else if (static_cast<unsigned char>(c) < 0x20) {
            out += ' ';
        } else {
            out += c;
        }
    }
    return out + "\"";
}

void emit(const std::string& json) {
    std::cout << json << "\n" << std::flush;
}

void emitArmed(bool armed, const std::string& reason = {}) {
    emit(std::string("{\"event\":\"armed\",\"armed\":") + (armed ? "true" : "false") +
         ",\"reason\":" + quote(reason) + "}");
}

std::string describe(const libera::core::ControllerInfo& info) {
    std::string out = "{\"id\":" + quote(info.idValue()) + ",\"name\":" + quote(info.labelValue()) +
                      ",\"type\":" + quote(info.type()) +
                      ",\"max_rate\":" + std::to_string(info.maxPointRate());
    if (info.networkInfo()) {
        out += ",\"ip\":" + quote(info.networkInfo()->ip);
    }
    return out + "}";
}

std::string describeAll(const std::vector<std::unique_ptr<libera::core::ControllerInfo>>& infos) {
    std::string out = "[";
    for (const auto& info : infos) {
        out += (out.size() > 1 ? "," : "") + describe(*info);
    }
    return out + "]";
}

bool readExact(void* target, std::size_t size) {
    return std::fread(target, 1, size, stdin) == size;
}

// Message: 'L' 'X' type 0, uint32 length, payload. All little-endian, which
// is also the byte order of every machine Lux targets.
void readStdin() {
    std::vector<char> payload;
    while (true) {
        unsigned char header[8];
        if (!readExact(header, sizeof(header))) {
            break;
        }
        std::uint32_t length = 0;
        std::memcpy(&length, header + 4, sizeof(length));
        if (header[0] != 'L' || header[1] != 'X' || length > maxPayloadBytes) {
            std::cerr << "bad message from Lux, stopping\n";
            break;
        }
        payload.resize(length);
        if (length > 0 && !readExact(payload.data(), length)) {
            break;
        }

        if (header[2] == 'F' && length % bytesPerPoint == 0) {
            std::vector<libera::core::LaserPoint> points(length / bytesPerPoint);
            for (std::size_t i = 0; i < points.size(); ++i) {
                float v[5];
                std::memcpy(v, payload.data() + i * bytesPerPoint, bytesPerPoint);
                points[i].x = v[0];
                points[i].y = v[1];
                points[i].r = v[2];
                points[i].g = v[3];
                points[i].b = v[4];
                libera::core::sanitizeLaserPoint(points[i]);
            }
            const std::lock_guard<std::mutex> lock(shared.mutex);
            shared.frame = std::move(points); // the newest frame wins
            shared.lastFrameAt = Clock::now();
        } else if (header[2] == 'A' && length == 1) {
            const std::lock_guard<std::mutex> lock(shared.mutex);
            shared.arm = payload[0] == 1;
        } else {
            std::cerr << "unknown message from Lux, stopping\n";
            break;
        }
    }
    shared.stop = true;
}

// `auto` picks a controller only when there is exactly one to pick.
const libera::core::ControllerInfo* choose(
    const std::vector<std::unique_ptr<libera::core::ControllerInfo>>& found,
    const std::string& wanted) {
    if (wanted == "auto") {
        return found.size() == 1 ? found.front().get() : nullptr;
    }
    for (const auto& info : found) {
        if (info->idValue() == wanted || info->labelValue() == wanted) {
            return info.get();
        }
    }
    const libera::core::ControllerInfo* match = nullptr;
    for (const auto& info : found) {
        if (info->labelValue().find(wanted) != std::string::npos ||
            info->idValue().find(wanted) != std::string::npos) {
            if (match) {
                return nullptr; // ambiguous
            }
            match = info.get();
        }
    }
    return match;
}

const char* statusName(libera::core::ControllerStatus status) {
    switch (status) {
        case libera::core::ControllerStatus::Good: return "good";
        case libera::core::ControllerStatus::Issues: return "issues";
        case libera::core::ControllerStatus::Error: return "error";
    }
    return "unknown";
}

int run(libera::System& system, const Options& options) {
    std::shared_ptr<libera::core::LaserController> controller;
    std::string lastSeen;
    bool connected = false;
    bool armed = false;
    auto nextDiscovery = Clock::now();
    auto nextStatus = Clock::now();

    std::thread(readStdin).detach();

    const auto disarm = [&](const std::string& reason) {
        controller->setArmed(false);
        armed = false;
        emitArmed(false, reason);
    };

    while (!shared.stop) {
        const auto now = Clock::now();

        // Finding a controller can block for seconds. Arm requests are judged
        // before `connected` is updated, so one sent while there was no
        // controller is refused instead of firing as soon as one appears.
        std::optional<bool> arm;
        {
            const std::lock_guard<std::mutex> lock(shared.mutex);
            arm.swap(shared.arm);
        }
        if (arm) {
            if (!*arm) {
                if (controller) {
                    disarm("requested");
                } else {
                    emitArmed(false, "requested");
                }
            } else if (!connected) {
                emitArmed(false, "no controller connected");
            } else if (!armed) {
                armed = true;
                controller->setArmed(true);
                emitArmed(true);
            }
        }

        if (controller && controller->hasConnection() != connected) {
            connected = !connected;
            emit(std::string("{\"event\":\"connected\",\"connected\":") +
                 (connected ? "true" : "false") + "}");
            if (!connected && armed) {
                disarm("controller lost");
            }
        }

        if (!controller && now >= nextDiscovery) {
            nextDiscovery = now + 500ms;
            const auto found = system.discoverControllers();
            if (const auto* info = choose(found, options.controller)) {
                controller = system.connectController(*info);
                if (controller) {
                    auto rate = options.rate;
                    if (info->maxPointRate() > 0 && rate > info->maxPointRate()) {
                        rate = info->maxPointRate();
                    }
                    controller->setPointRate(rate);
                    if (options.scannerSync) {
                        controller->setScannerSync(*options.scannerSync);
                    }
                    emit("{\"event\":\"controller\",\"rate\":" + std::to_string(rate) +
                         ",\"controller\":" + describe(*info) + "}");
                }
            }
            const auto seen = describeAll(found);
            if (!controller && seen != lastSeen) {
                emit("{\"event\":\"waiting\",\"found\":" + seen + "}");
                lastSeen = seen;
            }
        }

        std::optional<std::vector<libera::core::LaserPoint>> frame;
        Clock::time_point lastFrameAt;
        {
            const std::lock_guard<std::mutex> lock(shared.mutex);
            lastFrameAt = shared.lastFrameAt;
            if (controller && shared.frame && controller->isReadyForNewFrame()) {
                frame.swap(shared.frame);
            }
        }

        if (armed && now - lastFrameAt > frameStallTimeout) {
            disarm("no frames from Lux");
        }
        if (frame && !frame->empty()) {
            libera::core::Frame out;
            out.points = std::move(*frame);
            controller->sendFrame(std::move(out));
        }

        if (controller && now >= nextStatus) {
            nextStatus = now + 1s;
            std::string errors;
            for (const auto& error : controller->getErrors()) {
                errors += (errors.empty() ? "" : ", ") + error.code + " x" +
                          std::to_string(error.count);
            }
            emit(std::string("{\"event\":\"status\",\"status\":") +
                 quote(statusName(controller->getStatus())) + ",\"errors\":" + quote(errors) + "}");
        }
        std::this_thread::sleep_for(1ms);
    }

    if (controller) {
        controller->setArmed(false);
    }
    system.shutdown();
    return 0;
}

int list(libera::System& system, double waitSeconds) {
    // Network controllers announce themselves about once a second.
    const auto end = Clock::now() + std::chrono::duration<double>(waitSeconds);
    auto found = system.discoverControllers();
    while (Clock::now() < end) {
        std::this_thread::sleep_for(500ms);
        found = system.discoverControllers();
    }
    emit("{\"event\":\"list\",\"found\":" + describeAll(found) + "}");
    system.shutdown();
    return 0;
}

int usage(const std::string& problem) {
    std::cerr << problem << "\n"
              << "usage: lux-laser-bridge [--list [--wait SECONDS]] [--controller NAME|ID|auto]\n"
              << "                        [--rate POINTS_PER_SECOND] [--latency-ms MS]\n"
              << "                        [--scanner-sync TENTHS_OF_MS] [--audio]\n";
    return 2;
}

} // namespace

int main(int argc, char** argv) {
    Options options;
    for (int i = 1; i < argc; ++i) {
        const std::string name = argv[i];
        if (name == "--list") {
            options.list = true;
            continue;
        }
        if (name == "--audio") {
            options.audio = true;
            continue;
        }
        if (i + 1 >= argc) {
            return usage("unknown option or missing value: " + name);
        }
        const std::string value = argv[++i];
        try {
            if (name == "--controller") {
                options.controller = value;
            } else if (name == "--wait") {
                options.waitSeconds = std::stod(value);
            } else if (name == "--rate") {
                options.rate = static_cast<std::uint32_t>(std::stoul(value));
            } else if (name == "--latency-ms") {
                options.latencyMs = std::stoi(value);
            } else if (name == "--scanner-sync") {
                options.scannerSync = std::stod(value);
            } else {
                return usage("unknown option: " + name);
            }
        } catch (const std::exception&) {
            return usage("bad value for " + name + ": " + value);
        }
    }

    // Ctrl-C reaches this process too. Lux handles it and closes stdin, which
    // gives us time to disarm; dying on the spot would not.
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    SetConsoleCtrlHandler(nullptr, TRUE);
#else
    std::signal(SIGINT, SIG_IGN);
    std::signal(SIGPIPE, SIG_IGN);
    std::signal(SIGTERM, [](int) { shared.stop = true; });
#endif

    const auto toStderr = [](std::string_view message) { std::cerr << message << "\n"; };
    libera::setLogHandlers(toStderr, toStderr);
    libera::core::LaserController::setTargetLatency(std::chrono::milliseconds(options.latencyMs));
    libera::core::LaserController::setMaxFrameHoldTime(100ms);

    libera::SystemOptions systemOptions;
    if (!options.audio) {
        // Libera can drive lasers through multichannel sound cards. Leave them
        // alone by default so Lux never sends scan signals to a PA.
        systemOptions.disabledControllerTypes.insert(
            std::string(libera::avb::AvbControllerInfo::controllerType()));
    }
    libera::System system(systemOptions);
    if (!options.list) {
        emit("{\"event\":\"hello\",\"protocol\":" + std::to_string(protocolVersion) + "}");
    }
    const int code = options.list ? list(system, options.waitSeconds) : run(system, options);
    // The stdin thread may still be blocked in a read, so skip static teardown.
    std::cout.flush();
    std::_Exit(code);
}
