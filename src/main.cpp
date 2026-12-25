#include "jobs.hpp"
#include "shell.hpp"

#include <iostream>
#include <string>
#include <unistd.h>

int main() {
    jobs::initialize();
    const bool interactive = isatty(STDIN_FILENO);
    std::string line;
    while (true) {
        if (interactive)
            std::cout << "tsh> " << std::flush;
        if (!std::getline(std::cin, line) || !shell::evaluate(line))
            break;
    }
    jobs::shutdown();
}
