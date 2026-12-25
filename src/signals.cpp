#include "signals.hpp"
#include "jobs.hpp"

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <sys/wait.h>
#include <unistd.h>

namespace signals {
namespace {
sigset_t managed;
void check(int result, const char* operation) {
    if (result == -1) {
        std::perror(operation);
        std::exit(EXIT_FAILURE);
    }
}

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
            jobs::recordStatus(pid, status);
        }
    } else {
        const pid_t group = jobs::foregroundGroup();
        if (group > 0)
            kill(-group, signal);
    }
    errno = saved;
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

Guard::Guard() {
    check(sigprocmask(SIG_BLOCK, &managed, &previous), "sigprocmask");
}

Guard::~Guard() {
    check(sigprocmask(SIG_SETMASK, &previous, nullptr), "sigprocmask");
}

#if defined(TSH_RACE_PROTECTED) && !TSH_RACE_PROTECTED
void setChildMask(int how) {
    sigset_t child;
    sigemptyset(&child);
    sigaddset(&child, SIGCHLD);
    check(sigprocmask(how, &child, nullptr), "sigprocmask");
}
#endif
} // namespace signals
