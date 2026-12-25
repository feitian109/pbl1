#include "jobs.hpp"
#include "signals.hpp"

#include <cerrno>
#include <charconv>
#include <csignal>
#include <cstdio>
#include <iostream>
#include <sys/wait.h>
#include <unistd.h>

#ifdef TSH_RACE_PROTECTED
#include <cstdlib>
#include <time.h>
#endif

namespace jobs {
namespace {
constexpr int capacity = 128;
enum State : sig_atomic_t { Background, Foreground, Stopped };

// One child per job: PID == PGID. A free slot has pid == 0; JID is index + 1.
// Handlers only access these scalar fields, never the command strings.
struct Process {
    volatile sig_atomic_t pid;
    volatile sig_atomic_t state;
};
Process processes[capacity]{};
std::string commands[capacity];

#ifdef TSH_RACE_PROTECTED
long delayUs = 0;
volatile sig_atomic_t earlyPids[capacity]{};
volatile sig_atomic_t earlyCount = 0;

void delayRegistration() {
    if (!delayUs)
        return;
    timespec remaining{0, delayUs * 1000};
    // SIGCHLD can interrupt the unsafe version. Finish the same requested delay.
    while (nanosleep(&remaining, &remaining) < 0 && errno == EINTR) {
    }
}
#endif

void show(int index) {
    const auto& job = processes[index];
    const bool stopped = job.state == Stopped;
    std::cout << '[' << index + 1 << "] " << job.pid << (stopped ? " Stopped  " : " Running  ")
              << commands[index] << (stopped ? "" : " &") << std::endl;
}

void waitForeground(int index, const signals::Guard& guard) {
    const auto& job = processes[index];
    // Atomically unblock and sleep: no gap between checking state and waiting.
    while (job.pid && job.state == Foreground)
        sigsuspend(&guard.previous);
    if (job.pid)
        show(index);
}

[[noreturn]] void execute(char** argv, const sigset_t& previous) {
    struct sigaction defaults{};
    defaults.sa_handler = SIG_DFL;
    sigemptyset(&defaults.sa_mask);
    if (setpgid(0, 0) < 0 || sigaction(SIGINT, &defaults, nullptr) < 0 ||
        sigaction(SIGTSTP, &defaults, nullptr) < 0 || sigaction(SIGCHLD, &defaults, nullptr) < 0 ||
        sigprocmask(SIG_SETMASK, &previous, nullptr) < 0) {
        std::perror("tsh: child setup");
        _exit(126);
    }
    execvp(argv[0], argv);
    const int code = errno == ENOENT ? 127 : 126;
    std::perror(argv[0]);
    _exit(code);
}
} // namespace

void initialize() {
#ifdef TSH_RACE_PROTECTED
    if (const char* value = std::getenv("TSH_DELAY_US")) {
        char* end = nullptr;
        delayUs = std::strtol(value, &end, 10);
        if (end == value || *end || delayUs < 0 || delayUs >= 1000000) {
            std::cerr << "Invalid TSH_DELAY_US\n";
            std::exit(EXIT_FAILURE);
        }
    }
#endif
    signals::initialize();
}

void recordStatus(pid_t pid, WaitStatus result) noexcept {
    const int status = result.value;
    int index = 0;
    while (index < capacity && processes[index].pid != pid)
        ++index;
    if (index < capacity) {
        auto& job = processes[index];
        if (WIFEXITED(status) || WIFSIGNALED(status))
            job.pid = 0;
        else if (WIFSTOPPED(status))
            job.state = Stopped;
        else if (WIFCONTINUED(status) && job.state == Stopped)
            job.state = Background;
    }
#ifdef TSH_RACE_PROTECTED
    else if ((WIFEXITED(status) || WIFSIGNALED(status)) && earlyCount < capacity) {
        // Only scalar stores inside the handler. Print later with signals blocked.
        earlyPids[earlyCount] = pid;
        earlyCount = earlyCount + 1;
    }
#endif
}

pid_t foregroundGroup() noexcept {
    for (const auto& job : processes) {
        if (job.pid && job.state == Foreground)
            return job.pid;
    }
    return 0;
}

void launch(std::vector<char*>& argv, const std::string& command, bool background) {
    // Block before fork: even a child exiting immediately must be registered first.
    signals::Guard guard;
    int index = 0;
    while (index < capacity && processes[index].pid)
        ++index;
    if (index == capacity) {
        std::cerr << "tsh: job table full\n";
        return;
    }
    commands[index] = command;
#if defined(TSH_RACE_PROTECTED) && !TSH_RACE_PROTECTED
    // Negative control: expose only background registration to SIGCHLD.
    if (background)
        signals::setChildMask(SIG_UNBLOCK);
#endif
    const pid_t pid = fork();
    if (pid < 0) {
        std::perror("fork");
        return;
    }
    if (pid == 0)
        execute(argv.data(), guard.previous);
    // Both sides establish the group before the parent can forward a signal.
    if (setpgid(pid, pid) < 0 && errno != EACCES && errno != ESRCH)
        std::perror("setpgid");
#ifdef TSH_RACE_PROTECTED
    if (background)
        delayRegistration();
#endif
    processes[index].pid = pid;
    processes[index].state = background ? Background : Foreground;
#if defined(TSH_RACE_PROTECTED) && !TSH_RACE_PROTECTED
    if (background)
        signals::setChildMask(SIG_BLOCK);
#endif
    if (background)
        std::cout << '[' << index + 1 << "] " << pid << std::endl;
    else
        waitForeground(index, guard);
}

void list() {
    signals::Guard guard;
#ifdef TSH_RACE_PROTECTED
    for (int i = 0; i < earlyCount; ++i)
        std::cout << "early-reap " << earlyPids[i] << '\n';
#endif
    for (int i = 0; i < capacity; ++i) {
        if (processes[i].pid)
            show(i);
    }
}

void resume(const std::string& target, bool background) {
    const bool byJid = target.front() == '%';
    const char* end = target.data() + target.size();
    int id = 0;
    const auto result = std::from_chars(target.data() + byJid, end, id);
    if (result.ec != std::errc{} || result.ptr != end || id <= 0) {
        std::cerr << "tsh: invalid job id: " << target << '\n';
        return;
    }
    signals::Guard guard;
    for (int i = 0; i < capacity; ++i) {
        auto& job = processes[i];
        if (!job.pid || (byJid ? i + 1 : job.pid) != id)
            continue;
        if (kill(-job.pid, SIGCONT) < 0) {
            std::perror("SIGCONT");
            return;
        }
        job.state = background ? Background : Foreground;
        if (background)
            show(i);
        else {
            std::cout << commands[i] << std::endl;
            waitForeground(i, guard);
        }
        return;
    }
    std::cerr << "tsh: no such job: " << target << '\n';
}

void shutdown() {
    signals::Guard guard;
    for (const auto& job : processes) {
        if (!job.pid)
            continue;
#ifdef TSH_RACE_PROTECTED
        // A ghost PID may have been reused. Never signal a stale process group.
        if (waitpid(job.pid, nullptr, WNOHANG) != 0)
            continue;
#endif
        kill(-job.pid, SIGKILL);
    }
    while (waitpid(-1, nullptr, 0) > 0 || errno == EINTR) {
    }
}
} // namespace jobs
