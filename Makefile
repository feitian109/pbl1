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
	@mkdir -p build
	@python3 tests/acceptance.py >build/acceptance.log 2>&1; \
	result=$$?; cat build/acceptance.log; exit $$result

clean:
	rm -rf build tsh
