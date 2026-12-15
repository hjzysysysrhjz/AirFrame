# Attribution and scope · 来源与许可范围

The [MIT license](LICENSE) applies to AirFrame contributors’ original code and documentation to the extent they can license it. Each external work retains its own terms. The repository contains no model weights, dependency wheels, fonts or videos.

MIT 授权仅覆盖贡献者有权许可的原创代码和文档。模型、第三方软件与字体各自适用原许可。安装时由使用者另行获取依赖，分发打包程序时应重新核对随附组件的许可与通知要求。

| Component | Role and applicable terms |
| --- | --- |
| [MediaPipe](https://github.com/google-ai-edge/mediapipe) | [Apache-2.0](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE). Tasks Hand Landmarker supplies landmark detection. See the [Python setup guide](https://developers.google.com/edge/mediapipe/solutions/setup_python) and [Hand Landmarker API](https://developers.google.com/edge/api/mediapipe/python/mp/tasks/vision/HandLandmarker). |
| [Google Hand Landmarker float16 v1](models/README.md) | Downloaded separately. [Google model card, p. 2](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Hand%20Tracking%20(Lite_Full)%20with%20Fairness%20Oct%202021.pdf) specifies Apache-2.0. No training or modification of the weights. |
| [OpenCV](https://github.com/opencv/opencv) | [Apache-2.0 for OpenCV 4.5.0 and newer](https://opencv.org/license/). [Wheel build scripts](https://github.com/opencv/opencv-python) use MIT. Bundled components including FFmpeg have [separate notices](https://github.com/opencv/opencv-python/blob/master/LICENSE-3RD-PARTY.txt). |
| [NumPy](https://numpy.org/doc/stable/license.html) | BSD-3-Clause and bundled component licenses as listed by the installed distribution. |
| [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) | MIT-CMU. Rasterizes the interface text. |
| [Matplotlib](https://matplotlib.org/stable/project/license.html) | Matplotlib license. Used for the original experimental figures. |
| [Microsoft YaHei](https://learn.microsoft.com/en-us/typography/font-list/microsoft-yahei) | System font used locally for Chinese labels. No font files are included. |

The remaining pinned dependencies are installed by pip. Check each installed distribution’s metadata and license files, including those for native libraries, before bundling them.

The five PNGs are project diagrams and measurement plots. The hand diagram uses re-detected point coordinates without the underlying camera pixels. The diagrams do not reproduce upstream illustrations. The initial controller and its nine tests were drafted with ChatGPT. Integration, testing and documentation used Codex assistance.

**Background reading** · Zhang et al., [MediaPipe Hands: On-device Real-time Hand Tracking](https://arxiv.org/abs/2006.10214), 2020. See also the [Hand Landmarker guide](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python).
