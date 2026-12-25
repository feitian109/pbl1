#ifndef TSH_SIGNALS_HPP
#define TSH_SIGNALS_HPP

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

#endif // TSH_SIGNALS_HPP
