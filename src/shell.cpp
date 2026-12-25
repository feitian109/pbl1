#include "shell.hpp"
#include "jobs.hpp"

#include <iostream>
#include <sstream>
#include <vector>

namespace shell {
bool evaluate(std::string line) {
    const auto end = line.find_last_not_of(" \t\r");
    if (end == std::string::npos)
        return true;
    const bool background = line[end] == '&';
    line.erase(end + (background ? 0 : 1));
    line.erase(line.find_last_not_of(" \t\r") + 1);

    std::istringstream input(line);
    std::vector<std::string> words;
    for (std::string word; input >> word;)
        words.push_back(word);
    if (words.empty()) {
        std::cerr << "tsh: missing command before &\n";
        return true;
    }

    const auto& name = words.front();
    if (name == "exit" || name == "quit")
        return false;
    if (name == "jobs") {
        jobs::list();
    } else if (name == "bg" || name == "fg") {
        if (words.size() != 2) {
            std::cerr << "usage: " << name << " %JID|PID\n";
        } else {
            jobs::resume(words[1], name == "bg");
        }
    } else {
        std::vector<char*> argv;
        argv.reserve(words.size() + 1);
        for (auto& word : words)
            argv.push_back(word.data());
        argv.push_back(nullptr);
        jobs::launch(argv, line, background);
    }
    return true;
}
} // namespace shell
