#pragma once
#include <string>

namespace shell {
// Returns false for exit and quit.
bool evaluate(std::string line);
} // namespace shell
