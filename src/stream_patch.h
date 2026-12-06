// Pure buffer substitution shared by the plugin and the offline test.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>

// Return values.
enum PatchResult {
    kPatchNoMatch = 0,
    kPatchDone = 1,
    kPatchSplit = -1,
    kPatchAlready = 2,
};

// Find `signature` in `buffer`; if the complete original stream is present,
// overwrite it with `replacement` and zero the rest of the original span.
// No file or game state is touched, which keeps this testable on a host.
inline int patch_stream(uint8_t* buffer, size_t bytes,
                        const uint8_t* signature, size_t signature_len,
                        const uint8_t* replacement, size_t replacement_len,
                        size_t stream_len) {
    if (!buffer || bytes < stream_len || bytes < signature_len) return kPatchNoMatch;
    for (size_t at = 0; at + signature_len <= bytes; ++at) {
        if (std::memcmp(buffer + at, signature, signature_len) != 0) continue;
        if (at + stream_len > bytes) return kPatchSplit;
        if (std::memcmp(buffer + at, replacement, replacement_len) == 0) return kPatchAlready;
        std::memcpy(buffer + at, replacement, replacement_len);
        std::memset(buffer + at + replacement_len, 0, stream_len - replacement_len);
        return kPatchDone;
    }
    return kPatchNoMatch;
}
