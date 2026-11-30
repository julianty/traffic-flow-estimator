#!/bin/sh
# Runs nms_bench on the three report clips (full clip, 0.5 scale); output in build/nmsbench/
mkdir -p build/nmsbench
make -B build/nms_bench.exe 2>&1 | grep -i error
./build/nms_bench.exe source-videos/ucsd-i5-incoming-stabilized-boosted-dslr.mp4 0.5 100000 121 > build/nmsbench/dslr.txt 2>&1
./build/nms_bench.exe source-videos/ucsd-i5-outgoing-stabilized-boosted.mp4 0.5 100000 121 > build/nmsbench/outgoing.txt 2>&1
./build/nms_bench.exe source-videos/14350696_3840_2160_60fps.mp4 0.5 100000 121 > build/nmsbench/urban.txt 2>&1
echo done
