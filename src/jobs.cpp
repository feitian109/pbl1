#include "jobs.hpp"

#include <cerrno>
#include <charconv>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sys/wait.h>
#include <unistd.h>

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
sigset_t managed;

void check(int result, const char* operation) {
    if (result == -1) {
        std::perror(operation);
        std::exit(EXIT_FAILURE);
    }
}

struct SignalGuard {
    sigset_t previous;
    SignalGuard() {
        check(sigprocmask(SIG_BLOCK, &managed, &previous), "sigprocmask");
    }
    ~SignalGuard() {
        check(sigprocmask(SIG_SETMASK, &previous, nullptr), "sigprocmask");
    }
    SignalGuard(const SignalGuard&) = delete;
    SignalGuard& operator=(const SignalGuard&) = delete;
};

void handleSignal(int signal) {
    const int saved = errno;
    if (signal == SIGCHLD) {
        // Standard signals can coalesce, so drain every available status.
        for (;;) {
            int status;
            const pid_t pid = waitpid(-1, &status, WNOHANG | WUNTRACED | WCONTINUED);
            if (pid < 0 && errno == EINTR)
                continue;
            if (pid <= 0)
                break;
            for (auto& job : processes) {
                if (job.pid != pid)
                    continue;
                if (WIFEXITED(status) || WIFSIGNALED(status))
                    job.pid = 0;
                else if (WIFSTOPPED(status))
                    job.state = Stopped;
                else if (WIFCONTINUED(status) && job.state == Stopped)
                    job.state = Background;
                break;
            }
        }
    } else {
        for (const auto& job : processes) {
            if (job.pid && job.state == Foreground) {
                kill(-job.pid, signal);
                break;
            }
        }
    }
    errno = saved;
}

void show(int index) {
    const auto& job = processes[index];
    const bool stopped = job.state == Stopped;
    std::cout << '[' << index + 1 << "] " << job.pid << (stopped ? " Stopped  " : " Running  ")
              << commands[index] << (stopped ? "" : " &") << std::endl;
}

void waitForeground(int index, const SignalGuard& guard) {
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
    execve(argv[0], argv, environ);
    const int code = errno == ENOENT ? 127 : 126;
    std::perror(argv[0]);
    _exit(code);
}
} // namespace

void initialize() {
    sigemptyset(&managed);
    for (int sig : {SIGINT, SIGTSTP, SIGCHLD})
        sigaddset(&managed, sig);
    struct sigaction action{};
    action.sa_mask = managed;
    action.sa_handler = handleSignal;
    action.sa_flags = SA_RESTART;
    for (int sig : {SIGINT, SIGTSTP, SIGCHLD})
        check(sigaction(sig, &action, nullptr), "sigaction");
    check(sigprocmask(SIG_UNBLOCK, &managed, nullptr), "sigprocmask");
}

void launch(std::vector<char*>& argv, const std::string& command, bool background) {
    // Block before fork: even a child exiting immediately must be registered first.
    SignalGuard guard;
    int index = 0;
    while (index < capacity && processes[index].pid)
        ++index;
    if (index == capacity) {
        std::cerr << "tsh: job table full\n";
        return;
    }
    commands[index] = command;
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
    processes[index].pid = pid;
    processes[index].state = background ? Background : Foreground;
    if (background)
        std::cout << '[' << index + 1 << "] " << pid << std::endl;
    else
        waitForeground(index, guard);
}

void list() {
    SignalGuard guard;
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
    SignalGuard guard;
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
    SignalGuard guard;
    for (const auto& job : processes) {
        if (job.pid)
            kill(-job.pid, SIGKILL);
    }
    while (waitpid(-1, nullptr, 0) > 0 || errno == EINTR) {
    }
}
} // namespace jobs
