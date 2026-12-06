// DualSense input prompts for GTA VI under ViceHook.
//
// The game draws its button hints from one Scaleform GFx movie,
// `platform_xbsx.input_icons`, stored as a zlib stream inside data.rpf.
// This plugin hooks the game's imported ReadFile and, when the read buffer
// contains that stream, swaps the compressed movie for a DualSense one built
// from the user's own copy by tools/build_mod.py.  The archive is never
// written and the game's UI code, layout and animation are untouched.
//
// The hooked IAT slot is found from the mapped game image's PE headers, so no
// address is hard-coded.  A second run of the plugin (hot reload) restores the
// old pointer from DLL_PROCESS_DETACH.

#include "main.h"
#include "payload.h"
#include "stream_patch.h"

#include <windows.h>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>

namespace {

using ReadFileFn = BOOL(WINAPI*)(HANDLE, LPVOID, DWORD, LPDWORD, LPOVERLAPPED);
ReadFileFn g_original_read_file = nullptr;

struct HookSlot {
    void** slot;
    void* original;
};

constexpr int kMaxSlots = 8;
HookSlot g_slots[kMaxSlots];
int g_slot_count = 0;
std::atomic<bool> g_enabled{true};
std::atomic<bool> g_seen{false};
std::atomic<bool> g_split{false};
std::atomic<bool> g_log{true};
std::atomic<bool> g_hook{true};
std::atomic<bool> g_scan_all{false};
std::atomic<bool> g_overlapped_seen{false};

// Xbox Series 1.0.2.1 only.  VIctory clears the game image's import directory
// after binding the original slots, so the descriptor walk cannot find the
// import at runtime; the IAT slot itself is kept.  The INI can override this
// for another build.
constexpr uintptr_t kKnownBuildIatRva = 0x6793970;
uintptr_t g_iat_rva = kKnownBuildIatRva;
bool g_iat_override = false;

void log(const char* text) {
    if (g_log.load(std::memory_order_relaxed)) logLine(text);
}

// ---------------------------------------------------------------------------
// the buffer substitution
// ---------------------------------------------------------------------------
bool normal_private_memory(const void* address) {
    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(address, &mbi, sizeof(mbi)) != sizeof(mbi)) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if (mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) return false;
    return mbi.Type == MEM_PRIVATE;
}

bool replace_stream(uint8_t* buffer, size_t bytes) {
    if (!g_enabled.load(std::memory_order_relaxed)) return false;
    if (bytes < kOrigSigLen || !buffer) return false;
    // The game also reads into title GPU buffers that are guarded or mapped
    // for the renderer.  Reading those from a detour can upset the guard, so
    // only touch ordinary private CPU memory unless the INI explicitly asks.
    if (!g_scan_all.load(std::memory_order_relaxed) &&
        (!normal_private_memory(buffer) || !normal_private_memory(buffer + bytes - 1))) {
        return false;
    }
    int result = patch_stream(buffer, bytes, kOrigSig, kOrigSigLen,
                              kReplacement, kReplacementLen, kOrigStreamLen);
    if (result == kPatchSplit) {
        if (!g_split.exchange(true)) log("dualsense: icon stream is split across reads; not patched");
        return false;
    }
    if (result == kPatchDone && !g_seen.exchange(true)) {
        log("dualsense: replaced input_icons in a ReadFile buffer");
    }
    return result == kPatchDone;
}

BOOL WINAPI hkReadFile(HANDLE file, LPVOID buffer, DWORD bytes, LPDWORD read,
                       LPOVERLAPPED overlapped) {
    if (!g_original_read_file) return FALSE;
    BOOL ok = g_original_read_file(file, buffer, bytes, read, overlapped);
    if (ok && buffer && read && *read) {
        // An overlapped read may not have written its buffer yet.  Reading it
        // here is where a guard or a half-filled texture buffer bites.
        if (overlapped && !g_scan_all.load(std::memory_order_relaxed)) {
            if (!g_overlapped_seen.exchange(true)) log("dualsense: overlapped reads skipped");
        } else {
            replace_stream(static_cast<uint8_t*>(buffer), *read);
        }
    }
    return ok;
}

// ---------------------------------------------------------------------------
// IAT hook
// ---------------------------------------------------------------------------
bool hook_read_file() {
    auto* base = static_cast<uint8_t*>(getGameBase());
    if (!base) return false;
    auto* dos = reinterpret_cast<IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    auto* nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return false;

    const auto& dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    {
        char line[192];
        std::snprintf(line, sizeof(line),
                      "dualsense: image base %p, imports rva 0x%lX, size 0x%lX",
                      base, static_cast<unsigned long>(dir.VirtualAddress),
                      static_cast<unsigned long>(dir.Size));
        log(line);
    }
    if (!dir.VirtualAddress) return false;

    auto* desc = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(base + dir.VirtualAddress);
    for (; desc->Name; ++desc) {
        const char* dll = reinterpret_cast<const char*>(base + desc->Name);
        {
            char line[192];
            std::snprintf(line, sizeof(line), "dualsense: import table %s", dll);
            log(line);
        }
        auto* thunk = reinterpret_cast<IMAGE_THUNK_DATA64*>(
            base + (desc->OriginalFirstThunk ? desc->OriginalFirstThunk : desc->FirstThunk));
        auto* iat = reinterpret_cast<IMAGE_THUNK_DATA64*>(base + desc->FirstThunk);
        for (int i = 0; thunk[i].u1.AddressOfData; ++i) {
            if (thunk[i].u1.Ordinal & IMAGE_ORDINAL_FLAG64) continue;
            auto* name = reinterpret_cast<IMAGE_IMPORT_BY_NAME*>(
                base + thunk[i].u1.AddressOfData);
            if (std::strcmp(reinterpret_cast<const char*>(name->Name), "ReadFile") != 0) continue;
            if (g_slot_count >= kMaxSlots) continue;

            void** slot = reinterpret_cast<void**>(&iat[i].u1.Function);
            void* old = *slot;
            if (old == reinterpret_cast<void*>(&hkReadFile)) continue;
            if (!g_original_read_file) g_original_read_file = reinterpret_cast<ReadFileFn>(old);

            char line[192];
            DWORD protect = 0;
            if (!VirtualProtect(slot, sizeof(void*), PAGE_READWRITE, &protect)) {
                std::snprintf(line, sizeof(line),
                              "dualsense: ReadFile at %p but VirtualProtect failed (%lu)",
                              static_cast<void*>(slot), GetLastError());
                log(line);
                continue;
            }
            *slot = reinterpret_cast<void*>(&hkReadFile);
            VirtualProtect(slot, sizeof(void*), protect, &protect);
            g_slots[g_slot_count++] = {slot, old};

            std::snprintf(line, sizeof(line),
                          "dualsense: ReadFile IAT hooked (%s, slot %p, original %p)",
                          dll, static_cast<void*>(slot), old);
            log(line);
        }
    }

    if (g_slot_count == 0) {
        // The layer has already replaced the import directory with an empty
        // terminator.  The bound slot still holds the HLE ReadFile pointer.
        if (getGameVersion() != 1794606036 && !g_iat_override) {
            log("dualsense: unknown game build and no iat_rva= override; not hooking");
            return false;
        }
        auto** slot = reinterpret_cast<void**>(base + g_iat_rva);
        void* old = *slot;
        DWORD protect = 0;
        if (!old || !VirtualProtect(slot, sizeof(void*), PAGE_READWRITE, &protect)) {
            char line[192];
            std::snprintf(line, sizeof(line),
                          "dualsense: no ReadFile at game+0x%lX (%p); not hooking",
                          static_cast<unsigned long>(g_iat_rva), old);
            log(line);
            return false;
        }
        *slot = reinterpret_cast<void*>(&hkReadFile);
        VirtualProtect(slot, sizeof(void*), protect, &protect);
        g_slots[g_slot_count++] = {slot, old};
        char line[192];
        std::snprintf(line, sizeof(line),
                      "dualsense: ReadFile IAT at game+0x%lX hooked (original %p)",
                      static_cast<unsigned long>(g_iat_rva), old);
        log(line);
    }
    return g_slot_count > 0;
}

void restore_hooks() {
    for (int i = 0; i < g_slot_count; ++i) {
        DWORD protect = 0;
        if (VirtualProtect(g_slots[i].slot, sizeof(void*), PAGE_READWRITE, &protect)) {
            *g_slots[i].slot = g_slots[i].original;
            VirtualProtect(g_slots[i].slot, sizeof(void*), protect, &protect);
        }
    }
    if (g_slot_count) log("dualsense: ReadFile hook restored");
    g_slot_count = 0;
}

// ---------------------------------------------------------------------------
// config and key
// ---------------------------------------------------------------------------
void read_config(HMODULE module) {
    wchar_t path[MAX_PATH]{};
    if (!GetModuleFileNameW(module, path, MAX_PATH)) return;
    wchar_t* slash = wcsrchr(path, L'\\');
    if (!slash) return;
    slash[1] = 0;
    wcscat_s(path, MAX_PATH, L"dualsense_input.ini");
    g_enabled.store(GetPrivateProfileIntW(L"dualsense", L"enabled", 1, path) != 0,
                    std::memory_order_relaxed);
    g_log.store(GetPrivateProfileIntW(L"dualsense", L"log", 1, path) != 0,
                std::memory_order_relaxed);
    g_hook.store(GetPrivateProfileIntW(L"dualsense", L"hook", 1, path) != 0,
                 std::memory_order_relaxed);
    g_scan_all.store(GetPrivateProfileIntW(L"dualsense", L"scan_all", 0, path) != 0,
                     std::memory_order_relaxed);
    wchar_t buffer[32]{};
    GetPrivateProfileStringW(L"dualsense", L"iat_rva", L"", buffer, 32, path);
    if (buffer[0]) {
        wchar_t* end = nullptr;
        unsigned long value = std::wcstoul(buffer, &end, 0);
        if (end && end != buffer && value) {
            g_iat_rva = static_cast<uintptr_t>(value);
            g_iat_override = true;
        }
    }
    char narrow[MAX_PATH * 2]{};
    WideCharToMultiByte(CP_UTF8, 0, path, -1, narrow, sizeof(narrow), nullptr, nullptr);
    char line[MAX_PATH * 2 + 64];
    std::snprintf(line, sizeof(line),
                  "dualsense: config %s (enabled=%d hook=%d scan_all=%d log=%d)",
                  narrow, g_enabled.load() ? 1 : 0, g_hook.load() ? 1 : 0,
                  g_scan_all.load() ? 1 : 0, g_log.load() ? 1 : 0);
    if (g_log.load()) logLine(line);
}

void key_handler(DWORD key, WORD repeats, BYTE scan, BOOL extended, BOOL alt,
                 BOOL was_down, BOOL is_up) {
    (void)repeats; (void)scan; (void)extended; (void)alt; (void)was_down;
    if (key != VK_F8 || is_up) return;
    bool now = !g_enabled.load(std::memory_order_relaxed);
    g_enabled.store(now, std::memory_order_relaxed);
    showNotification(now ? "DualSense icons: on" : "DualSense icons: off");
    log(now ? "dualsense: enabled with F8" : "dualsense: disabled with F8");
}

}  // namespace

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID reserved) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(module);
        read_config(module);
        bool hooked = false;
        if (g_hook.load()) {
            hooked = hook_read_file();
            if (!hooked) {
                log("dualsense: could not hook ReadFile; the icon movie will not be replaced");
            }
        } else {
            log("dualsense: hook=0, loaded without touching ReadFile");
        }
        if (hooked) {
            log(g_enabled.load() ? "dualsense: ready (F8 toggles)"
                                 : "dualsense: loaded disabled (F8 enables)");
        }
        keyboardHandlerRegister(key_handler);
    } else if (reason == DLL_PROCESS_DETACH) {
        keyboardHandlerUnregister(key_handler);
        restore_hooks();
        if (reserved == nullptr) log("dualsense: unloaded");
    }
    return TRUE;
}
