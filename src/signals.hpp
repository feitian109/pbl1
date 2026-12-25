#pragma once
#include <csignal>

namespace signals {
void initialize();

struct Guard {
    sigset_t previous;
    Guard();
    ~Guard();
    Guard(const Guard&) = delete;
    Guard& operator=(const Guard&) = delete;
};

#if defined(TSH_RACE_PROTECTED) && !TSH_RACE_PROTECTED
void setChildMask(int how);
#endif
} // namespace signals
