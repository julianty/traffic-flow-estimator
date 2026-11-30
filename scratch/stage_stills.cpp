// Saves one cropped still per pipeline stage for a single frame, for the report's pipeline figure.
//
// Usage (run from the repo root):
//   stage_stills <video> scan [scale=0.5] [morph=1] [area=1]
//       Prints every post-warm-up frame where NMS or grouping changes the blob list, or a
//       crossing happens, to help pick a frame, then a summary of how often NMS fired and how
//       close blob pairs came to its IoU threshold. morph=0 skips the open/close pass, area=0
//       skips the area filter (both only to test why NMS rarely fires). A clip with no count
//       line in meta.json gets an off-screen dummy line (no crossings).
//   stage_stills <video> <frame> <x> <y> <w> <h> [scale=0.5] [out_prefix=build/stages/stage]
//       Runs the pipeline from frame 1 to <frame> and writes <out_prefix>-NN-<stage>.png, each the
//       crop (x, y, w, h in processing-scale px) upscaled 2x.
//
// Pipeline constants are a manual copy of main.cpp's (same as make_demo).
#include <opencv2/opencv.hpp>
#include <opencv2/video/background_segm.hpp>
#include <algorithm>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>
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
    constexpr int blobAreaThreshold = 200;
    constexpr double iouThreshold = 0.5;
    constexpr double minXOverlap = 0.5;
    constexpr int maxGapY = 10;
    constexpr int openKernelSize = 3;
    constexpr int closeKernelSize = 7;
    constexpr int upscale = 2;
    const std::string metadataPath = "source-videos/meta.json";

    const cv::Scalar keptColor(80, 220, 80);    // BGR green
    const cv::Scalar droppedColor(60, 60, 230); // BGR red
    const cv::Scalar lineColor(0, 0, 255);

    struct Stages {
        cv::Mat color, rawMask, binMask, filterMask, labels;
        std::vector<Blob> all, areaKept, nmsKept, grouped;
    };

    bool contains(const std::vector<Blob>& v, const Blob& b) {
        return std::any_of(v.begin(), v.end(), [&](const Blob& o) {
            return o.bounding_box == b.bounding_box && o.area == b.area;
        });
    }

    cv::Mat maskToBgr(const cv::Mat& m) {
        cv::Mat out;
        cv::cvtColor(m, out, cv::COLOR_GRAY2BGR);
        return out;
    }

    // Dimmed copy so boxes stand out.
    cv::Mat dim(const cv::Mat& bgr, double f = 0.55) {
        cv::Mat out;
        bgr.convertTo(out, -1, f, 0);
        return out;
    }

    cv::Mat colorLabels(const cv::Mat& labels) {
        cv::Mat out(labels.size(), CV_8UC3, cv::Scalar(0, 0, 0));
        for (int i = 0; i < labels.rows; i++) {
            for (int j = 0; j < labels.cols; j++) {
                int l = labels.at<int>(i, j);
                if (l == 0) continue;
                // Deterministic bright colour per label.
                cv::Mat hsv(1, 1, CV_8UC3, cv::Scalar((l * 47) % 180, 200, 255)), bgr;
                cv::cvtColor(hsv, bgr, cv::COLOR_HSV2BGR);
                out.at<cv::Vec3b>(i, j) = bgr.at<cv::Vec3b>(0, 0);
            }
        }
        return out;
    }

    void boxes(cv::Mat& img, const std::vector<Blob>& v, const cv::Scalar& c, int t = 2) {
        for (const Blob& b : v) cv::rectangle(img, b.bounding_box, c, t);
    }

    void save(const cv::Mat& full, const cv::Rect& crop, bool nearest, const std::string& path) {
        cv::Mat out;
        cv::resize(full(crop), out, cv::Size(), upscale, upscale, nearest ? cv::INTER_NEAREST : cv::INTER_CUBIC);
        cv::imwrite(path, out);
        std::cout << "wrote " << path << "\n";
    }
} // namespace

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <video> scan [scale]\n"
                  << "       " << argv[0] << " <video> <frame> <x> <y> <w> <h> [scale] [out_prefix]\n";
        return 1;
    }
    std::string videoPath = argv[1];
    bool scan = std::string(argv[2]) == "scan";
    int target = scan ? 0 : std::stoi(argv[2]);
    if (!scan && argc < 7) { std::cerr << "Need x y w h\n"; return 1; }
    cv::Rect crop = scan ? cv::Rect() : cv::Rect(std::stoi(argv[3]), std::stoi(argv[4]), std::stoi(argv[5]), std::stoi(argv[6]));
    int scaleArg = scan ? 3 : 7;
    double scale = argc > scaleArg ? std::stod(argv[scaleArg]) : 0.5;
    std::string prefix = (!scan && argc > 8) ? argv[8] : "build/stages/stage";
    bool useMorph = !(scan && argc > 4 && std::stoi(argv[4]) == 0);
    bool useArea = !(scan && argc > 5 && std::stoi(argv[5]) == 0);

    cv::VideoCapture cap(videoPath);
    if (!cap.isOpened()) { std::cerr << "Can't open " << videoPath << "\n"; return 1; }
    cv::Point lineA(0, -100000), lineB(1, -100000);
    try {
        ClipMeta meta = loadClipMeta(metadataPath, videoPath);
        lineA = meta.countLine.countLineA * scale;
        lineB = meta.countLine.countLineB * scale;
    } catch (const std::exception& e) {
        std::cerr << e.what() << "\n";
        if (!scan) return 1;
        std::cerr << "(scan: using an off-screen dummy count line)\n";
    }

    // Scan summary
    long framesScanned = 0, nmsFrames = 0, suppressed = 0, blobsIn = 0;
    long pairs = 0, pairsTouching = 0, pairsOver25 = 0;
    double maxIou = 0.0;

    auto mog2 = cv::createBackgroundSubtractorMOG2(mog2History, mog2VarThreshold, true);
    cv::Mat openKernel = cv::getStructuringElement(cv::MORPH_RECT, {openKernelSize, openKernelSize});
    cv::Mat closeKernel = cv::getStructuringElement(cv::MORPH_RECT, {closeKernelSize, closeKernelSize});
    Tracker tracker{CountLine{lineA, lineB}};

    cv::Mat img;
    Stages s;
    std::vector<CrossingEvent> events;
    int frameCount = 0;

    while (cap.read(img)) {
        cv::resize(img, s.color, cv::Size(), scale, scale, cv::INTER_AREA);
        mog2->apply(s.color, s.rawMask, mog2LearningRate);
        cv::threshold(s.rawMask, s.binMask, 200, 255, cv::THRESH_BINARY);
        if (useMorph) {
            cv::morphologyEx(s.binMask, s.filterMask, cv::MORPH_OPEN, openKernel);
            cv::morphologyEx(s.filterMask, s.filterMask, cv::MORPH_CLOSE, closeKernel);
        } else {
            s.filterMask = s.binMask.clone();
        }
        label(s.filterMask, s.labels, s.all, Neighbors::Four);
        frameCount++;

        s.areaKept = s.all;
        if (useArea) {
            s.areaKept.erase(std::remove_if(s.areaKept.begin(), s.areaKept.end(),
                                            [](const Blob& b) { return b.area < blobAreaThreshold; }),
                             s.areaKept.end());
        }
        s.nmsKept = nms(s.areaKept, iouThreshold);
        s.grouped = groupFragments(s.nmsKept, minXOverlap, maxGapY);
        events = tracker.update(s.grouped, frameCount > warmupFrames);

        if (scan) {
            if (frameCount <= warmupFrames) continue;
            framesScanned++;
            blobsIn += static_cast<long>(s.areaKept.size());
            // IoU of every blob pair going into NMS (computed independently of nms.cpp).
            for (size_t i = 0; i < s.areaKept.size(); i++) {
                for (size_t j = i + 1; j < s.areaKept.size(); j++) {
                    const cv::Rect& a = s.areaKept[i].bounding_box;
                    const cv::Rect& b = s.areaKept[j].bounding_box;
                    double inter = (a & b).area();
                    double uni = a.area() + b.area() - inter;
                    double iou = uni > 0 ? inter / uni : 0.0;
                    pairs++;
                    if (inter > 0) pairsTouching++;
                    if (iou > 0.25) pairsOver25++;
                    maxIou = std::max(maxIou, iou);
                }
            }
            bool nmsChanged = s.nmsKept.size() != s.areaKept.size();
            if (nmsChanged) { nmsFrames++; suppressed += static_cast<long>(s.areaKept.size() - s.nmsKept.size()); }
            bool grouped = s.grouped.size() != s.nmsKept.size();
            if (nmsChanged || grouped || !events.empty()) {
                std::cout << "frame " << frameCount << ": all " << s.all.size() << ", area " << s.areaKept.size()
                          << ", nms " << s.nmsKept.size() << ", group " << s.grouped.size();
                for (const CrossingEvent& e : events) std::cout << ", crossing x=" << e.centroid.x;
                if (nmsChanged) std::cout << "  [NMS]";
                if (grouped) std::cout << "  [GROUP]";
                std::cout << "\n";
            }
            continue;
        }
        if (frameCount == target) break;
    }
    if (scan) {
        std::cout << "SUMMARY morph=" << useMorph << " area=" << useArea << ": frames " << framesScanned
                  << ", blobs into NMS " << blobsIn << " (" << (framesScanned ? double(blobsIn) / framesScanned : 0)
                  << "/frame), NMS frames " << nmsFrames << ", blobs suppressed " << suppressed
                  << ", pairs " << pairs << ", overlapping pairs " << pairsTouching
                  << ", pairs IoU>0.25 " << pairsOver25 << ", max IoU " << maxIou << "\n";
        return 0;
    }
    if (frameCount != target) { std::cerr << "Clip ended at frame " << frameCount << "\n"; return 1; }
    crop &= cv::Rect(0, 0, s.color.cols, s.color.rows);

    std::filesystem::create_directories(std::filesystem::path(prefix).parent_path());
    auto path = [&](const std::string& n) { return prefix + "-" + n + ".png"; };

    // 1. Source video
    save(s.color, crop, false, path("01-video"));
    // 2. MOG2: raw (shadows grey) and after the shadow threshold
    save(maskToBgr(s.rawMask), crop, true, path("02a-mog2-raw"));
    save(maskToBgr(s.binMask), crop, true, path("02b-mog2-threshold"));
    // 3. Morphology
    save(maskToBgr(s.filterMask), crop, true, path("03-morphology"));
    // 4. BFS labeling: one colour per component
    save(colorLabels(s.labels), crop, true, path("04-labeling"));
    // 5. Area filter: kept green, dropped red, on the mask
    {
        cv::Mat m = dim(maskToBgr(s.filterMask));
        for (const Blob& b : s.all) cv::rectangle(m, b.bounding_box, contains(s.areaKept, b) ? keptColor : droppedColor, 2);
        save(m, crop, true, path("05-area-filter"));
    }
    // 6. NMS: survivors green, suppressed red
    {
        cv::Mat m = dim(maskToBgr(s.filterMask));
        for (const Blob& b : s.areaKept) cv::rectangle(m, b.bounding_box, contains(s.nmsKept, b) ? keptColor : droppedColor, 2);
        save(m, crop, true, path("06-nms"));
    }
    // 7. Grouping: the boxes going in yellow, the grouped boxes green on top, so only the
    //    inner edges of merged fragments stay yellow
    {
        cv::Mat m = dim(maskToBgr(s.filterMask));
        boxes(m, s.nmsKept, cv::Scalar(0, 200, 255), 2);
        boxes(m, s.grouped, keptColor, 3);
        save(m, crop, true, path("07-grouping"));
    }
    // 8. Tracker: track centroids and IDs on the colour frame
    {
        cv::Mat m = s.color.clone();
        boxes(m, s.grouped, keptColor, 2);
        for (const Track& t : tracker.tracks()) {
            cv::circle(m, cv::Point(t.centroid), 3, cv::Scalar(0, 200, 255), -1);
            cv::putText(m, std::to_string(t.id), cv::Point(t.centroid) + cv::Point(4, -4),
                        cv::FONT_HERSHEY_SIMPLEX, 0.4, cv::Scalar(0, 200, 255), 1, cv::LINE_AA);
        }
        save(m, crop, false, path("08-tracker"));
    }
    // 9. Crossings: count line, counted tracks green, others yellow
    {
        cv::Mat m = s.color.clone();
        cv::line(m, lineA, lineB, lineColor, 2);
        for (const Track& t : tracker.tracks()) {
            cv::Scalar c = t.counted ? keptColor : cv::Scalar(0, 200, 255);
            cv::circle(m, cv::Point(t.centroid), 4, c, -1);
        }
        save(m, crop, false, path("09-crossings"));
    }
    std::cout << "frame " << target << ": all " << s.all.size() << ", area " << s.areaKept.size()
              << ", nms " << s.nmsKept.size() << ", group " << s.grouped.size()
              << ", crossings so far " << tracker.count() << "\n";
    return 0;
}
