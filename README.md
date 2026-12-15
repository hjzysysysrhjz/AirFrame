<div align="center">

# AirFrame

**Frame a photo with two pinches. Move your hands away to take it.**

双手捏合取景，移开双手自动拍摄

[简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Field results](#field-results) · [MIT](LICENSE)

</div>

![Camera or video → hand landmarks → pinch and stability checks → timed shutter → clean crop](assets/pipeline.png)

AirFrame is a Windows desktop viewfinder built with Python, MediaPipe Tasks and OpenCV. Stand in front of the camera, place two points around your subject and let the camera hold the composition while you step out of the way. Inference runs locally on the CPU.

| Frame | Lock | Capture |
| :--- | :--- | :--- |
| Pinch thumb and index finger on each hand at opposite corners. The amber rectangle follows your fingers. | Hold steady for **0.60 s**. The corners turn teal and the crop stops following your hands. | Move both hands completely out of view. After **0.75 s** without a detected hand, check the saved photo in the side panel. |

The preview shows a rule-of-thirds grid, hand landmarks, pinch ratios and FPS. PNGs come from the unmarked frame at shutter time. Webcam photos match the mirrored preview.

## Quick start

Tested on **Windows 11 x64 · Python 3.11.9 · MediaPipe 0.10.32 · OpenCV 4.13.0**. The interface uses Chinese labels and the Microsoft YaHei regular and bold system fonts. Open PowerShell in the repository root.

**1. Install the pinned environment and run the 19 tests.** The tests use synthetic inputs and mocks. They need neither a camera nor downloaded weights.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest -v
```

**2. [Download and verify the model](models/README.md).** Place Google's 7.8 MB float16 v1 bundle at `models/hand_landmarker.task`. The app checks its SHA-256 before loading. Once installed, the app runs offline.

**3. Start the camera.**

```powershell
.\.venv\Scripts\python.exe main.py
```

Press **C** to cancel the current selection, then release the pinch. Press **Q** or **Esc** to quit. Check `photos/` for saved PNGs. If the camera is busy, close other camera apps, check Windows permissions or try `--camera 1`.

| Alternative input | What happens |
| --- | --- |
| `--video "path\to\clip.mp4"` | Use a local constant-frame-rate video. Each run saves a frame log and any photos in its own `results/video_*/` folder. |
| `--lab` or `--light` | **Space starts recording** a 60 s guided session or a 15 s side-light session. Both raw and annotated videos, logs and snapshots stay in `results/lab_*/`. Lighting changes are manual. |

> **Privacy** · Use footage you have permission to process. Lab recordings can include bystanders. The repository excludes camera footage, photos, logs, personal reports and local model files. Inspect staged files before sharing.

## How it works

[MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) returns 21 landmarks per detected hand. AirFrame combines those observations into a two-handed selection, a stability check and a one-shot shutter. The model is pretrained.

### A scale-aware pinch

![Landmarks 4 and 8 mark the fingertips. The dashed wrist-to-middle-knuckle segment provides scale.](assets/hand.png)

For normalized points in a frame of width $W$ and height $H$, AirFrame measures distances in pixels. This keeps the aspect ratio from distorting the test.

$$
d(i,j)=\sqrt{W^2(x_i-x_j)^2+H^2(y_i-y_j)^2},\qquad
r=\frac{d(4,8)}{d(0,9)},\qquad m=\frac{p_4+p_8}{2}
$$

Both hands must satisfy $r < 0.30$. The two fingertip midpoints define the rectangle, regardless of hand ordering. Width and height must each span at least 12% of the frame. A degenerate reference length rejects the pinch.

### A fixed anchor prevents slow drift

![Idle → selecting → locked → clearing → captured. A returning hand restarts the clear timer.](assets/states.png)

[The controller](airframe_core.py) compares all four edges against the **first box of the current hold**. A change greater than 2.5% of the corresponding frame dimension resets the anchor and timer. Within tolerance, the displayed box follows $S_t = 0.65 S_{t-1} + 0.35 B_t$. Locking freezes the crop.

A returning hand restarts the no-hand timer. A 5 s lock timeout, a frame gap over 0.25 s or cancellation resets the selection. A read or inference failure aborts the selection. **A successful empty result can still be a missed hand.** Cancel if a hand remains visible during the countdown.

## Field results

One operator, integrated 640 × 480 webcam, AMD Ryzen 9 7945HX CPU. These figures come from the original local evaluation. The public tests exercise logic and error paths. Recomputing the historical measurements requires private recordings and frame logs.

| Observation | Result | Interpretation |
| --- | --- | --- |
| Live session | **1,801 frames in 60.007 s · 30.01 FPS** | Two photos saved. The display and recording workload is included. |
| Brief pinches | 5 candidate runs → **0 timed captures** | A first-valid-frame rule would fire five times in this 8 s window. Runs may split one gesture. |
| Greater distance | 32 valid frames in 15 runs | Of 300 frames, 103 lacked two detections and 165 failed the pinch threshold. The longest valid run lasted 0.192 s. |
| Five separately started trials | **5 files saved · 4 clear of hands** | A blurred hand remained in one crop despite zero detected hands at shutter time. A trial allowed pose adjustments. |
| Re-inference at 15 FPS | 900 frames · 1 photo | The second selection lasted 0.400 s before interruption. Sampling, compression and tracking history can all influence the outcome. |

### Motion smoothing

![RMS edge motion fell from 3.038 to 2.614 pixels overall and from 2.240 to 0.925 pixels on regular EMA updates.](assets/ema_comparison.png)

Across **181 adjacent selecting-frame pairs**, RMS edge motion fell **13.95%**. Eighteen pairs reset the anchor and used the new box directly. On the remaining 163 pairs, motion fell **58.71%**. That subset excludes some larger movements. The metric includes intentional movement and cannot establish localization accuracy.

### Processing time

![Per-frame CPU processing time in milliseconds across the 60-second webcam session](assets/latency.png)

Mean **14.22 ms** · Median **13.79 ms** · P95 **22.34 ms**. This interval includes color conversion, inference and coordinate extraction. The 15 FPS recording rate is separate from live throughput. A single operator and uncalibrated distances and lighting limit generalization.

## Code and credits

[Application](main.py) · [Controller](airframe_core.py) · [Viewfinder](viewfinder.py) · [Core tests](test_core.py) · [Integration tests](test_app.py) · [VS Code workspace](AirFrame.code-workspace)

The project contribution is the gesture-to-shutter interaction and its integration with clean cropping and failure handling. The [MIT license](LICENSE) covers the contributors’ original work. See [third-party terms and acknowledgements](THIRD_PARTY.md) for the model, libraries, fonts and development credits.
