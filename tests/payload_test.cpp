// Offline test for the buffer substitution used by the plugin.
//
// It does not need the game: payload.h contains the signature and the
// compressed replacement generated from the user's own data.rpf.
#include "payload.h"
#include "stream_patch.h"

#include <cstdio>
#include <cstring>
#include <vector>

static int failures = 0;

static void check(bool ok, const char* what) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++failures;
}

static std::vector<uint8_t> buffer_with(size_t size, size_t at) {
    std::vector<uint8_t> b(size, 0x5a);
    std::memcpy(b.data() + at, kOrigSig, kOrigSigLen);
    return b;
}

int main() {
    check(kOrigStreamLen > kReplacementLen, "replacement fits the original slot");
    check(kOrigSigLen >= 32, "signature is long enough to be unambiguous");

    {
        const size_t at = 37;
        auto b = buffer_with(kOrigStreamLen + 200, at);
        int r = patch_stream(b.data(), b.size(), kOrigSig, kOrigSigLen,
                             kReplacement, kReplacementLen, kOrigStreamLen);
        check(r == kPatchDone, "stream at an unaligned offset is replaced");
        check(std::memcmp(b.data() + at, kReplacement, kReplacementLen) == 0,
              "replacement bytes are in place");
        check(b[at + kReplacementLen] == 0 && b[at + kOrigStreamLen - 1] == 0,
              "the rest of the original span is zeroed");
        check(b[at - 1] == 0x5a && b[at + kOrigStreamLen] == 0x5a,
              "bytes outside the stream are untouched");
    }

    {
        const size_t at = kOrigStreamLen - 10;
        auto b = buffer_with(at + kOrigSigLen + 32, at);
        int r = patch_stream(b.data(), b.size(), kOrigSig, kOrigSigLen,
                             kReplacement, kReplacementLen, kOrigStreamLen);
        check(r == kPatchSplit, "a partial stream is reported as split, not patched");
        check(std::memcmp(b.data() + at, kOrigSig, kOrigSigLen) == 0,
              "the split buffer is left alone");
    }

    {
        std::vector<uint8_t> b(kOrigStreamLen + 64, 0x33);
        int r = patch_stream(b.data(), b.size(), kOrigSig, kOrigSigLen,
                             kReplacement, kReplacementLen, kOrigStreamLen);
        check(r == kPatchNoMatch, "an unrelated buffer is left alone");
        check(b[0] == 0x33 && b.back() == 0x33, "unrelated bytes unchanged");
    }

    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("OK (0 failures)\n");
    return 0;
}
