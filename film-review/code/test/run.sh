#!/bin/sh
# Host test of the code shown in the film. Needs only gcc. Compares the output with what the simulated chips should give.
cd "$(dirname "$0")" && t=$(mktemp -d) &&
gcc -std=c11 -Wall -Wextra -Wno-unused-parameter -Imock -Dmain=demo_main -c ../pico_demo.c -o $t/demo.o &&
gcc -std=c11 -w -Imock -c sim.c -o $t/sim.o && gcc $t/demo.o $t/sim.o -lm -o $t/sim &&
{ $t/sim && SHORT=1 $t/sim; } > $t/out; cat $t/out; diff $t/out expected.txt > /dev/null && echo "ALL PASS" || { echo "FAIL: output differs from expected.txt"; exit 1; }
