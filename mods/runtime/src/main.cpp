// Derived from XCDE QoL Patch (Apache-2.0).
// See third_party/xcde-qol-patch/LICENSE.md and NOTICE.md.
#include "lib.hpp"

#include "xcde_qol/config.hpp"
#include "xcde_qol/offsets.hpp"
#include "xcde_qol/runtime.hpp"

namespace {

constexpr auto kConfig = xcde::qol::config::kRuntimeConfig;

using NvnWindowInitialize = int (*)(void* window, void* builder);
using NvnQueuePresentTexture = void (*)(void* queue, void* window, int textureIndex);
using NvnWindowAcquireTexture = int (*)(void* window, void* textureAvailableSync, void* textureIndex);
using NvnWindowSetPresentInterval = void (*)(void* window, int interval);

NvnWindowInitialize gOrigWindowInitialize = nullptr;
NvnQueuePresentTexture gOrigQueuePresentTexture = nullptr;
NvnWindowAcquireTexture gOrigWindowAcquireTexture = nullptr;
NvnWindowSetPresentInterval gOrigWindowSetPresentInterval = nullptr;
void* gLastWindow = nullptr;

#ifdef BIONIS_M2_OCCLUSION_DIAGNOSTIC
using NvnReportCounter = void (*)(void* commandBuffer, int type, std::uint64_t* out);
NvnReportCounter gOrigReportCounter = nullptr;
bool gM2OcclusionPatched = false;
bool gM2ProbeLogged = false;

extern "C" void M2ReportCounterHook(void* commandBuffer, int type, std::uint64_t* out) {
    if (gOrigReportCounter != nullptr) {
        gOrigReportCounter(commandBuffer, type, out);
    }
    if (type == 1 && out != nullptr) {
        // XCDE's samples-passed query result. Force "visible" for the
        // diagnostic build; preserve the timestamp word written by Eden.
        out[0] = 1ULL << 20;
    }
}

void installM2OcclusionHooks(std::uintptr_t mainBase) {
    if (gM2OcclusionPatched) {
        return;
    }
    // MAIN+0x13F0980 is the resolver's pointer-to-pfnc cell for
    // nvnCommandBufferReportCounter.
    auto* const cell = reinterpret_cast<void**>(mainBase + 0x013F0980);
    if (!gM2ProbeLogged) {
        Logging.Log(EXL_LOG_PREFIX "[m2] ReportCounter cell=%p value=%p",
                    reinterpret_cast<void*>(cell), *cell);
        gM2ProbeLogged = true;
    }
    if (*cell == nullptr) {
        return;
    }
    auto* const slot = static_cast<void**>(*cell);
    if (*slot == nullptr || *slot == reinterpret_cast<void*>(&M2ReportCounterHook)) {
        return;
    }
    gOrigReportCounter = reinterpret_cast<NvnReportCounter>(*slot);
    *slot = reinterpret_cast<void*>(&M2ReportCounterHook);
    gM2OcclusionPatched = true;
    Logging.Log(EXL_LOG_PREFIX
                "[m2] occlusion diagnostic installed: ReportCounter orig=%p",
                reinterpret_cast<void*>(gOrigReportCounter));
}
#endif

template <typename T>
T* ptrAt(std::uintptr_t mainBase, std::uintptr_t offset) {
    return reinterpret_cast<T*>(mainBase + offset);
}

constexpr std::uint32_t kGetMeasuredDeltaPrologue[4] = {
    0xB0006848u, 0xF941F108u, 0xF9400108u, 0xB4000068u};
constexpr std::uint32_t kSetVSyncPrologue[4] = {
    0x90006B68u, 0xF9466908u, 0x90006B69u, 0xF9468129u};
constexpr std::uint32_t kSetVariableResolutionPrologue[4] = {
    0xD10103FFu, 0xF90013F3u, 0xA9037BFDu, 0x9100C3FDu};
constexpr std::uint32_t kIsVariableResolutionPrologue[4] = {
    0xD100C3FFu, 0xA9027BFDu, 0x910083FDu, 0x910023E0u};
constexpr std::uint32_t kSetAutoReductionPrologue[4] = {
    0xF944C809u, 0x12000028u, 0x39000128u, 0xD65F03C0u};
constexpr std::uint32_t kIsAutoReductionPrologue[4] = {
    0xF944C808u, 0x39400100u, 0xD65F03C0u, 0x00000000u};
constexpr std::uint32_t kNvnResolverPrologue[4] = {
    0xA9BE4FF4u, 0xA9017BFDu, 0x910043FDu, 0xAA0103F3u};

bool MatchesPrologue(std::uintptr_t mainBase, std::uintptr_t offset,
                     const std::uint32_t (&expected)[4]) {
    const auto* const actual =
        reinterpret_cast<const volatile std::uint32_t*>(mainBase + offset);
    for (unsigned i = 0; i < 4; i++) {
        if (actual[i] != expected[i]) {
            return false;
        }
    }
    return true;
}

template <typename Hook>
void InstallGuarded(const char* name, std::uintptr_t mainBase,
                    std::uintptr_t offset, const std::uint32_t (&expected)[4]) {
    if (!MatchesPrologue(mainBase, offset, expected)) {
        Logging.Log(EXL_LOG_PREFIX
                    "Refusing %s hook: target prologue mismatch at MAIN+0x%lx",
                    name, static_cast<unsigned long>(offset));
        return;
    }
    Hook::InstallAtOffset(offset);
    Logging.Log(EXL_LOG_PREFIX "Installed %s hook at MAIN+0x%lx", name,
                static_cast<unsigned long>(offset));
}

void applyNvnPresentInterval(void* window) {
    if constexpr (xcde::qol::config::kForceNvnPresentInterval) {
        if (window != nullptr && gOrigWindowSetPresentInterval != nullptr) {
            gOrigWindowSetPresentInterval(window, xcde::qol::config::kNvnPresentInterval);
        }
    } else {
        (void)window;
    }
}

void captureNvnWindow(void* window) {
    if constexpr (xcde::qol::config::kForceNvnPresentInterval) {
        if (window != nullptr) {
            gLastWindow = window;
            applyNvnPresentInterval(window);
        }
    } else {
        (void)window;
    }
}

extern "C" int nvnWindowInitializeHook(void* window, void* builder) {
    const int result = gOrigWindowInitialize(window, builder);
    captureNvnWindow(window);
    return result;
}

extern "C" void nvnQueuePresentTextureHook(void* queue, void* window, int textureIndex) {
    captureNvnWindow(window);
    gOrigQueuePresentTexture(queue, window, textureIndex);
}

extern "C" int nvnWindowAcquireTextureHook(void* window, void* textureAvailableSync, void* textureIndex) {
    captureNvnWindow(window);
    return gOrigWindowAcquireTexture(window, textureAvailableSync, textureIndex);
}

void installNvnPresentHooks(std::uintptr_t mainBase) {
    if constexpr (xcde::qol::config::kForceNvnPresentInterval) {
        auto* const initializeSlot = ptrAt<NvnWindowInitialize>(mainBase, xcde::qol::offsets::nvn::WindowInitialize);
        auto* const queuePresentSlot = ptrAt<NvnQueuePresentTexture>(mainBase, xcde::qol::offsets::nvn::QueuePresentTexture);
        auto* const acquireTextureSlot = ptrAt<NvnWindowAcquireTexture>(mainBase, xcde::qol::offsets::nvn::WindowAcquireTexture);
        auto* const setIntervalSlot = ptrAt<NvnWindowSetPresentInterval>(mainBase, xcde::qol::offsets::nvn::WindowSetPresentInterval);

        if (*initializeSlot != nullptr && *initializeSlot != nvnWindowInitializeHook) {
            gOrigWindowInitialize = *initializeSlot;
            *initializeSlot = nvnWindowInitializeHook;
        }

        if (*queuePresentSlot != nullptr && *queuePresentSlot != nvnQueuePresentTextureHook) {
            gOrigQueuePresentTexture = *queuePresentSlot;
            *queuePresentSlot = nvnQueuePresentTextureHook;
        }

        if (*acquireTextureSlot != nullptr && *acquireTextureSlot != nvnWindowAcquireTextureHook) {
            gOrigWindowAcquireTexture = *acquireTextureSlot;
            *acquireTextureSlot = nvnWindowAcquireTextureHook;
        }

        gOrigWindowSetPresentInterval = *setIntervalSlot;
        applyNvnPresentInterval(gLastWindow);
    } else {
        (void)mainBase;
    }
}

HOOK_DEFINE_TRAMPOLINE(GetMeasuredDeltaHook) {
    static float Callback() {
        const float measuredDelta = Orig();
        const auto mainBase = exl::util::modules::GetTargetStart();
#ifdef BIONIS_M2_OCCLUSION_DIAGNOSTIC
        installM2OcclusionHooks(mainBase);
#endif
        const auto decision = xcde::qol::chooseTiming(mainBase, measuredDelta, kConfig);

        xcde::qol::setLayerFrameRate(mainBase, decision.framesPerSecond, decision.deltaSeconds);
        return decision.deltaSeconds;
    }
};

HOOK_DEFINE_TRAMPOLINE(SetVSyncHook) {
    static void Callback(int requestedInterval) {
        if constexpr (xcde::qol::config::kForceEngineVSync) {
            (void)requestedInterval;
            Orig(xcde::qol::config::kEngineVSyncInterval);
        } else {
            Orig(requestedInterval);
        }
    }
};

HOOK_DEFINE_TRAMPOLINE(SetVariableResolutionHook) {
    static void Callback(bool enabled) {
        if constexpr (xcde::qol::config::kForceAutoReduction) {
            (void)enabled;
            Orig(true);
        } else {
            Orig(enabled);
        }
    }
};

HOOK_DEFINE_TRAMPOLINE(IsVariableResolutionHook) {
    static bool Callback() {
        if constexpr (xcde::qol::config::kForceAutoReduction) {
            return true;
        } else {
            return Orig();
        }
    }
};

HOOK_DEFINE_TRAMPOLINE(SetAutoReductionHook) {
    static void Callback(void* drMan, bool enabled) {
        if constexpr (xcde::qol::config::kForceAutoReduction) {
            (void)enabled;
            Orig(drMan, true);
        } else {
            Orig(drMan, enabled);
        }
    }
};

HOOK_DEFINE_TRAMPOLINE(IsAutoReductionHook) {
    static bool Callback(void* drMan) {
        if constexpr (xcde::qol::config::kForceAutoReduction) {
            (void)drMan;
            return true;
        } else {
            return Orig(drMan);
        }
    }
};

HOOK_DEFINE_TRAMPOLINE(NvnResolverHook) {
    static void Callback(void* getProc, void* device) {
        Orig(getProc, device);
        const auto mainBase = exl::util::modules::GetTargetStart();
#ifdef BIONIS_M2_OCCLUSION_DIAGNOSTIC
        installM2OcclusionHooks(mainBase);
#endif
        installNvnPresentHooks(mainBase);
    }
};

} // namespace

extern "C" void exl_main(void* x0, void* x1) {
    (void)x0;
    (void)x1;

    exl::hook::Initialize();

    Logging.Log(EXL_LOG_PREFIX
                "Runtime config: mode=%d minFps=%.1f maxFps=%.1f "
                "force30Movies=%d forceVSync=%d vsyncInterval=%d drs=%d nvnPresent=%d",
                static_cast<int>(xcde::qol::config::kRuntimeConfig.mode),
                xcde::qol::config::kRuntimeConfig.minFps,
                xcde::qol::config::kRuntimeConfig.maxFps,
                static_cast<int>(xcde::qol::config::kRuntimeConfig.force30DuringMovies),
                static_cast<int>(xcde::qol::config::kForceEngineVSync),
                xcde::qol::config::kEngineVSyncInterval,
                static_cast<int>(xcde::qol::config::kForceAutoReduction),
                static_cast<int>(xcde::qol::config::kForceNvnPresentInterval));

    const auto mainBase = exl::util::modules::GetTargetStart();
    Logging.Log(EXL_LOG_PREFIX "MAIN base=%p", reinterpret_cast<void*>(mainBase));

    const bool timingReady =
        MatchesPrologue(mainBase, xcde::qol::offsets::applet::GetMeasuredDelta,
                        kGetMeasuredDeltaPrologue) &&
        MatchesPrologue(mainBase, xcde::qol::offsets::dev_graph::SetVSync,
                        kSetVSyncPrologue);

    if (!timingReady) {
        Logging.Log(EXL_LOG_PREFIX
                    "Timing hooks not installed: loaded Program does not match the "
                    "supported v1.1.2 build/prologue. Game behavior is unchanged.");
        return;
    }

    InstallGuarded<GetMeasuredDeltaHook>(
        "GetMeasuredDelta", mainBase, xcde::qol::offsets::applet::GetMeasuredDelta,
        kGetMeasuredDeltaPrologue);
    InstallGuarded<SetVSyncHook>(
        "SetVSync", mainBase, xcde::qol::offsets::dev_graph::SetVSync,
        kSetVSyncPrologue);

#ifdef BIONIS_M2_OCCLUSION_DIAGNOSTIC
    installM2OcclusionHooks(mainBase);
#endif

    if constexpr (xcde::qol::config::kForceAutoReduction) {
        InstallGuarded<SetVariableResolutionHook>(
            "SetVariableResolution", mainBase,
            xcde::qol::offsets::drs::SetVariableResolution,
            kSetVariableResolutionPrologue);
        InstallGuarded<IsVariableResolutionHook>(
            "IsVariableResolution", mainBase,
            xcde::qol::offsets::drs::IsVariableResolution,
            kIsVariableResolutionPrologue);
        InstallGuarded<SetAutoReductionHook>(
            "SetAutoReduction", mainBase, xcde::qol::offsets::drs::SetAutoReduction,
            kSetAutoReductionPrologue);
        InstallGuarded<IsAutoReductionHook>(
            "IsAutoReduction", mainBase, xcde::qol::offsets::drs::IsAutoReduction,
            kIsAutoReductionPrologue);
    }
#ifdef BIONIS_M2_OCCLUSION_DIAGNOSTIC
    InstallGuarded<NvnResolverHook>(
        "NvnResolver (M2 occlusion diagnostic)", mainBase,
        xcde::qol::offsets::nvn::Resolver, kNvnResolverPrologue);
#else
    if constexpr (xcde::qol::config::kForceNvnPresentInterval) {
        InstallGuarded<NvnResolverHook>(
            "NvnResolver", mainBase, xcde::qol::offsets::nvn::Resolver,
            kNvnResolverPrologue);
    }
#endif
}

extern "C" NORETURN void exl_exception_entry() {
    EXL_ABORT("XCDE QoL exception handler called");
}
