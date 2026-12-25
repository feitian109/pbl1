#ifndef TSH_SHELL_HPP
#define TSH_SHELL_HPP

#include <string>

namespace shell {
// Returns false for exit and quit.
bool evaluate(std::string line);
} // namespace shell

#endif // TSH_SHELL_HPP
