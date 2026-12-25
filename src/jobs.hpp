#ifndef TSH_JOBS_HPP
#define TSH_JOBS_HPP

#include <string>
#include <sys/types.h>
#include <vector>

namespace jobs {
void initialize();
void launch(std::vector<char*>& argv, const std::string& command, bool background);
void list();
void resume(const std::string& target, bool background);
void shutdown();

// Signal-handler entry points: scalar table access only, no allocation or I/O.
struct WaitStatus {
    int value;
};
void recordStatus(pid_t pid, WaitStatus status) noexcept;
pid_t foregroundGroup() noexcept;
} // namespace jobs

#endif // TSH_JOBS_HPP
