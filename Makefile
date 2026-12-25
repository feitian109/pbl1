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

.PHONY: experiment experiment-bins analyze
experiment-bins: build/tsh-safe build/tsh-unsafe

build/tsh-safe: PROTECTED := 1
build/tsh-unsafe: PROTECTED := 0
build/tsh-safe build/tsh-unsafe: src/jobs.cpp src/jobs.hpp build/main.o Makefile
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -DTSH_RACE_PROTECTED=$(PROTECTED) \
		src/jobs.cpp build/main.o $(LDFLAGS) $(LDLIBS) -o $@

experiment: experiment-bins
	python3 experiments/run.py $(EXPERIMENT_ARGS)

analyze:
	uv run --project experiments/plot --locked python experiments/plot/analyze.py $(if $(RESULTS),"$(RESULTS)")

test: tsh
	@mkdir -p build
	@python3 tests/acceptance.py >build/acceptance.log 2>&1; \
	result=$$?; cat build/acceptance.log; exit $$result

clean:
	rm -rf build tsh
