// Times label() (BFS), brute_force_label() (label propagation) and
// cv::connectedComponentsWithStats on the same masks, and checks that BFS and
// brute force agree exactly (label image + blobs, same order).
//
// Usage (run from the repo root):
//   build/ccl_bench.exe [video=source-videos/ucsd-i5-incoming-stabilized-boosted-dslr.mp4]
//                       [scale=0.5] [frames=0] [skip=121]
// frames = 0 means every frame from skip to the end of the clip.
// Each mask is built and labeled in the same loop iteration (masks are not
// stored, so a full 4K clip fits in memory). MOG2 / threshold / morphology are
// NOT timed; only the labeling calls are inside the stopwatches.
#include <algorithm>
#include <chrono>
#include <iostream>
#include <string>
#include <vector>
#include <opencv2/opencv.hpp>
#include <opencv2/video/background_segm.hpp>
#include "../src/ccl.hpp"

namespace {
    // Same constants as src/main.cpp
    constexpr int openKernelSize = 3;
    constexpr int closeKernelSize = 7;

    using Clock = std::chrono::steady_clock;
    double msSince(Clock::time_point t0) {
        return std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
    }

    struct Timing {
        double total = 0.0;
        double worst = 0.0;
        void add(double ms) { total += ms; worst = std::max(worst, ms); }
    };

    bool sameBlobs(const std::vector<Blob>& a, const std::vector<Blob>& b) {
        if (a.size() != b.size()) return false;
        for (size_t i = 0; i < a.size(); i++) {
            if (a[i].bounding_box != b[i].bounding_box) return false;
            if (a[i].area != b[i].area) return false;
            if (a[i].centroid != b[i].centroid) return false;
        }
        return true;
    }

    void report(const char* name, const Timing& t, int n) {
        std::cout << "  " << name << ": total " << t.total << " ms, mean " << t.total / n
                  << " ms/frame, worst " << t.worst << " ms\n";
    }
}

int main(int argc, char* argv[]) {
    std::string path = argc > 1 ? argv[1] : "source-videos/ucsd-i5-incoming-stabilized-boosted-dslr.mp4";
    double scale = argc > 2 ? std::stod(argv[2]) : 0.5;
    int numFrames = argc > 3 ? std::stoi(argv[3]) : 0;  // 0 = to the end of the clip
    int skip = argc > 4 ? std::stoi(argv[4]) : 121;     // first frame to keep (1-based)

    cv::VideoCapture cap(path);
    if (!cap.isOpened()) {
        std::cerr << "Could not open " << path << "\n";
        return 1;
    }

    cv::Ptr<cv::BackgroundSubtractorMOG2> mog2 = cv::createBackgroundSubtractorMOG2(500, 16.0, true);
    cv::Mat openKernel = cv::getStructuringElement(cv::MORPH_RECT, cv::Size(openKernelSize, openKernelSize));
    cv::Mat closeKernel = cv::getStructuringElement(cv::MORPH_RECT, cv::Size(closeKernelSize, closeKernelSize));

    // Index 0 = 4-connectivity, 1 = 8-connectivity
    const int knValues[2] = {4, 8};
    Timing tBfs[2], tBf[2], tCv[2];
    int mismatches[2] = {0, 0};
    long long blobTotal[2] = {0, 0};

    cv::Mat img, scaled, mask, binMask, filtered;
    cv::Mat labelsBfs, labelsBf, cvLabels, stats, centroids;
    std::vector<Blob> blobsBfs, blobsBf;
    int frame = 0, n = 0;
    long long fgPixels = 0;
    while ((numFrames <= 0 || n < numFrames) && cap.read(img)) {
        frame++;
        // ---- Build the mask (untimed) ----
        if (scale == 1.0) scaled = img;
        else cv::resize(img, scaled, cv::Size(), scale, scale, cv::INTER_AREA);
        mog2->apply(scaled, mask, 0.003);  // same fixed rate as main
        if (frame < skip) continue;
        cv::threshold(mask, binMask, 200, 255, cv::THRESH_BINARY);
        cv::morphologyEx(binMask, filtered, cv::MORPH_OPEN, openKernel);
        cv::morphologyEx(filtered, filtered, cv::MORPH_CLOSE, closeKernel);
        fgPixels += cv::countNonZero(filtered);
        n++;

        // ---- Time and verify, per connectivity ----
        for (int k = 0; k < 2; k++) {
            Neighbors nb = knValues[k] == 4 ? Neighbors::Four : Neighbors::Eight;

            auto t0 = Clock::now();
            label(filtered, labelsBfs, blobsBfs, nb);
            tBfs[k].add(msSince(t0));

            t0 = Clock::now();
            brute_force_label(filtered, labelsBf, blobsBf, nb);
            tBf[k].add(msSince(t0));

            t0 = Clock::now();
            cv::connectedComponentsWithStats(filtered, cvLabels, stats, centroids, knValues[k], CV_32S);
            tCv[k].add(msSince(t0));

            bool ok = cv::countNonZero(labelsBfs != labelsBf) == 0 && sameBlobs(blobsBfs, blobsBf);
            if (!ok) mismatches[k]++;
            blobTotal[k] += (long long)blobsBfs.size();
        }
    }
    if (n == 0) {
        std::cerr << "No frames collected\n";
        return 1;
    }
    std::cout << "Clip: " << path << "\nScale " << scale << ", " << n << " masks (frames " << skip << ".."
              << skip + n - 1 << "), " << filtered.cols << "x" << filtered.rows
              << ", mean foreground " << fgPixels / n << " px\n";

    bool allOk = true;
    for (int k = 0; k < 2; k++) {
        std::cout << "\n" << knValues[k] << "-connectivity (" << blobTotal[k] / n << " blobs/frame avg), "
                  << "BFS vs brute-force mismatches: " << mismatches[k] << "/" << n << "\n";
        report("BFS label()         ", tBfs[k], n);
        report("brute_force_label() ", tBf[k], n);
        report("cv::connectedComp.  ", tCv[k], n);
        std::cout << "  brute force / BFS = " << tBf[k].total / tBfs[k].total << "x\n";
        if (mismatches[k]) allOk = false;
    }
    return allOk ? 0 : 2;
}
