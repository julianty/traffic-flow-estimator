// Per-stage timing of the main pipeline (headless, no display).
//
// Build (no Makefile rule):
//   g++ -std=c++17 -O2 scratch/stage_timing.cpp src/ccl.cpp src/heap.cpp src/nms.cpp src/unionfind.cpp \
//       src/group.cpp src/meta.cpp src/tracker.cpp -o build/stage_timing.exe \
//       $(pkg-config --cflags --libs opencv5)
// Run from the repo root:
//   build/stage_timing.exe <video> [scale=0.5] [out.csv]
//
// Runs the same stages as src/main.cpp (constants copied by hand: keep them in sync) and times each one
// with std::chrono::steady_clock around the call. Every frame counts, including warm-up. Prints and
// writes `stage,ms_per_frame` rows. The timer calls themselves cost tens of nanoseconds per stage,
// negligible next to the stages that matter.
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <opencv2/opencv.hpp>
#include <opencv2/video/background_segm.hpp>
#include "../src/ccl.hpp"
#include "../src/group.hpp"
#include "../src/meta.hpp"
#include "../src/nms.hpp"
#include "../src/tracker.hpp"

namespace {
    constexpr int warmupFrames = 120;
    constexpr int mog2History = 500;
    constexpr double mog2VarThreshold = 16;
    constexpr double mog2LearningRate = 0.003;
    const int blobAreaThreshold = 200;
    constexpr double iouThreshold = 0.5;
    constexpr double minXOverlap = 0.5;
    constexpr double maxGapY = 10;
    constexpr int openKernelSize = 3;
    constexpr int closeKernelSize = 7;
    const std::string metadataPath = "source-videos/meta.json";

    using Clock = std::chrono::steady_clock;
    double msSince(Clock::time_point t0) {
        return std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
    }
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: stage_timing <video> [scale=0.5] [out.csv]\n";
        return 1;
    }
    const std::string videoPath = argv[1];
    const double scale = argc > 2 ? std::stod(argv[2]) : 0.5;
    const std::string outPath = argc > 3 ? argv[3] : "";

    cv::VideoCapture cap(videoPath);
    if (!cap.isOpened()) { std::cerr << "cannot open " << videoPath << "\n"; return 1; }
    ClipMeta meta = loadClipMeta(metadataPath, videoPath);
    cv::Point lineA = meta.countLine.countLineA * scale;
    cv::Point lineB = meta.countLine.countLineB * scale;
    Tracker tracker{CountLine{lineA, lineB}};

    cv::Ptr<cv::BackgroundSubtractorMOG2> mog2 =
        cv::createBackgroundSubtractorMOG2(mog2History, mog2VarThreshold, true);
    cv::Mat openKernel = cv::getStructuringElement(cv::MORPH_RECT, cv::Size(openKernelSize, openKernelSize));
    cv::Mat closeKernel = cv::getStructuringElement(cv::MORPH_RECT, cv::Size(closeKernelSize, closeKernelSize));

    const char* names[] = {"decode", "resize", "mog2", "threshold", "open", "close", "label",
                           "area filter", "nms", "grouping", "tracker"};
    constexpr int N = 11;
    double total[N] = {0};
    int frames = 0;

    cv::Mat img, scaled, mask, bin, filt, labels;
    std::vector<Blob> blobs;
    while (true) {
        auto t = Clock::now();
        bool ok = cap.read(img);
        total[0] += msSince(t);
        if (!ok) break;

        t = Clock::now();
        cv::resize(img, scaled, cv::Size(), scale, scale, cv::INTER_AREA);
        total[1] += msSince(t);

        t = Clock::now();
        mog2->apply(scaled, mask, mog2LearningRate);
        total[2] += msSince(t);

        t = Clock::now();
        cv::threshold(mask, bin, 200, 255, cv::THRESH_BINARY);
        total[3] += msSince(t);

        t = Clock::now();
        cv::morphologyEx(bin, filt, cv::MORPH_OPEN, openKernel);
        total[4] += msSince(t);

        t = Clock::now();
        cv::morphologyEx(filt, filt, cv::MORPH_CLOSE, closeKernel);
        total[5] += msSince(t);

        t = Clock::now();
        label(filt, labels, blobs, Neighbors::Four);
        total[6] += msSince(t);
        frames++;

        t = Clock::now();
        blobs.erase(std::remove_if(blobs.begin(), blobs.end(),
                                   [](const Blob& b) { return b.area < blobAreaThreshold; }),
                    blobs.end());
        total[7] += msSince(t);

        t = Clock::now();
        std::vector<Blob> nmsBlobs = nms(blobs, iouThreshold);
        total[8] += msSince(t);

        t = Clock::now();
        std::vector<Blob> kept = groupFragments(nmsBlobs, minXOverlap, maxGapY);
        total[9] += msSince(t);

        t = Clock::now();
        tracker.update(kept, frames > warmupFrames);
        total[10] += msSince(t);
    }

    double sum = 0;
    for (int i = 0; i < N; i++) sum += total[i];
    std::cout << "frames " << frames << "  crossings " << tracker.count() << "  total ms/frame " << sum / frames << "\n";
    std::ofstream out;
    if (!outPath.empty()) { out.open(outPath); out << "stage,ms_per_frame\n"; }
    for (int i = 0; i < N; i++) {
        std::cout << names[i] << "," << total[i] / frames << "\n";
        if (out.is_open()) out << names[i] << "," << total[i] / frames << "\n";
    }
    return 0;
}
