# Hand Landmarker · 模型下载

AirFrame loads the **Google MediaPipe Hand Landmarker float16 v1** bundle from this directory. The model is downloaded separately and stays local. Use PowerShell from the repository root after creating the virtual environment.

在仓库根目录执行下面的命令。模型独立下载，程序启动时会再次校验文件。请勿把模型提交到仓库。

```powershell
$url = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'
$sha = 'fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1'
$file = 'models/hand_landmarker.task'
curl.exe --ssl-revoke-best-effort -fL --retry 2 --max-time 80 -sS $url -o $file
if ($LASTEXITCODE -ne 0) { throw "Download failed" }
if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $sha) { throw "SHA-256 mismatch" }
```

**Manual download / 手动下载** · [Google model bundle](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) · 7,819,105 bytes. Save as `models/hand_landmarker.task` and verify the SHA-256 above. If your version of curl lacks the Windows revocation option, use the manual link.

Google's [model card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Hand%20Tracking%20(Lite_Full)%20with%20Fairness%20Oct%202021.pdf) identifies [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). The repository MIT license does not cover this model. Keep applicable license texts, notices and change statements if redistributing the model separately. See [third-party notices](../THIRD_PARTY.md).
