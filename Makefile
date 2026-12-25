CXX := g++
CPPFLAGS := -D_POSIX_C_SOURCE=200809L
CXXFLAGS := -std=c++17 -O2 -g -Wall -Wextra -Wpedantic -Wshadow -Wconversion
OBJECTS := build/main.o build/jobs.o

.PHONY: all clean test
all: tsh

tsh: $(OBJECTS)
	$(CXX) $(LDFLAGS) $^ $(LDLIBS) -o $@

build/%.o: src/%.cpp
	@mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -MMD -MP -c $< -o $@

-include $(OBJECTS:.o=.d)

test: tsh
	python3 tests/smoke.py

clean:
	rm -rf build tsh
