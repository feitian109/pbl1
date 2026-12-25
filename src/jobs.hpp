#pragma once

#include <string>
#include <vector>

namespace jobs {
void initialize();
void launch(std::vector<char*>& argv, const std::string& command, bool background);
void list();
void resume(const std::string& target, bool background);
void shutdown();
} // namespace jobs
