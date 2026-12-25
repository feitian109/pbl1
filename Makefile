CXX := g++
CPPFLAGS := -D_POSIX_C_SOURCE=200809L
CXXFLAGS := -std=c++17 -O2 -g -Wall -Wextra -Wpedantic -Wshadow -Wconversion
SOURCES := $(wildcard src/*.cpp)
HEADERS := $(wildcard src/*.hpp)
OBJECTS := $(patsubst src/%.cpp,build/%.o,$(SOURCES))
ANALYZE := uv run --project experiments/analysis --locked python experiments/analysis/analyze.py

.PHONY: all clean test
all: tsh

tsh: $(OBJECTS)
	$(CXX) $(LDFLAGS) $^ $(LDLIBS) -o $@

build/%.o: src/%.cpp Makefile
	@mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -MMD -MP -c $< -o $@

-include $(OBJECTS:.o=.d)

.PHONY: experiment experiment-bins analyze analyze-baseline
experiment-bins: build/tsh-safe build/tsh-unsafe

build/tsh-safe: PROTECTED := 1
build/tsh-unsafe: PROTECTED := 0
build/tsh-safe build/tsh-unsafe: $(SOURCES) $(HEADERS) Makefile
	@mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -DTSH_RACE_PROTECTED=$(PROTECTED) \
		$(SOURCES) $(LDFLAGS) $(LDLIBS) -o $@

experiment: experiment-bins
	python3 experiments/run.py $(EXPERIMENT_ARGS)

analyze:
	$(ANALYZE) $(if $(RESULTS),"$(RESULTS)")

analyze-baseline:
	$(ANALYZE) experiments/baseline --output-dir build/baseline
	cmp experiments/baseline/summary.csv build/baseline/summary.csv

.PHONY: format format-check
format:
	clang-format -i $(SOURCES) $(HEADERS) tests/observe_wait.cpp

format-check:
	clang-format --dry-run --Werror $(SOURCES) $(HEADERS) tests/observe_wait.cpp

build/tsh-observe: $(OBJECTS) tests/observe_wait.cpp
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(LDFLAGS) -Wl,--wrap=waitpid $^ $(LDLIBS) -o $@

.PHONY: demo
demo:
	@python3 tests/demo.py

test: tsh
	@mkdir -p build
	@python3 tests/acceptance.py >build/acceptance.log 2>&1; \
	result=$$?; cat build/acceptance.log; exit $$result

clean:
	rm -rf build tsh
