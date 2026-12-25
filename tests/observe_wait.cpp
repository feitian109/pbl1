// Test-only GNU ld wrapper. The probe runs non-interactively with silent commands,
// leaving stdout available for one unsigned byte per reaped normal exit.
#include <cerrno>
#include <sys/wait.h>
#include <unistd.h>

extern "C" pid_t __real_waitpid(pid_t, int*, int);

extern "C" pid_t __wrap_waitpid(pid_t pid, int* status, int options) {
    const pid_t child = __real_waitpid(pid, status, options);
    if (child > 0 && status && WIFEXITED(*status)) {
        const int saved = errno;
        const auto code = static_cast<unsigned char>(WEXITSTATUS(*status));
        while (write(STDOUT_FILENO, &code, sizeof(code)) < 0 && errno == EINTR) {
        }
        errno = saved;
    }
    return child;
}
