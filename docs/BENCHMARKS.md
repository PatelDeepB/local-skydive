# Reference Benchmarks (Windows 11, CPU / Integrated Graphics)

Measured on December 25, 2026 using `scripts/Test-VisionModel.ps1` and a unique-image uncached follow-up run. No discrete GPU was used.

## Reference System

- **OS**: Windows 11 Build `26300` (64-bit)
- **CPU**: 13th Gen Intel Core `i5-13420H` (12 logical threads)
- **GPU**: `Intel(R) UHD Graphics` (integrated, driver `32.0.101.7088`, shared RAM)
- **RAM**: `15.70 GB` total (`6.05 GB` free before loading model; `3.75 GB` free after loading)
- **Storage**: `109.81 GB` free on system drive
- **Ollama**: `0.40.26` (`llamacpp` runner, `num_ctx = 4096`, `100% CPU`, `2.0 GB` footprint)
- **Model**: `qwen3-vl:2b-instruct` (approx. 1.1 GB language weights + 822 MB vision projector)
- **Opensky**: `v0.9.15` (`Opensky-0.9.15-win-x64-Setup.exe`, Authenticode `Valid`, signer `Monstar Lab Pte Ltd`, SHA-256 `222fd052c5104391dbaecb297ee79c0b1be14d802f265bb7101bda5d3932c447`)

## Measured Latency & Accuracy (`qwen3-vl:2b-instruct`, 640x360 PNG)

| Run Type | Total Time | Load Time | Vision / Prompt Eval | Generation Speed | Output | Accuracy |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Cold run** (3 buttons) | `32.58 s` | `7.88 s` | `24.21 s` | `29.62 tok/s` (12 tok) | `Save - blue, Cancel - red, Settings - green` | 3/3 buttons, 3/3 colors |
| **Warm cached run** (identical image) | `0.51 s` | `0.02 s` | `0.04 s` | `30.07 tok/s` (12 tok) | `Save - blue, Cancel - red, Settings - green` | 3/3 buttons, 3/3 colors |
| **Warm uncached run** (new image, 2 buttons) | `24.96 s` | `0.03 s` | `24.62 s` | `31.58 tok/s` (6 tok) | `Open File, Export PDF` | 2/2 buttons (colors omitted) |

## Key Takeaways

1. **Text generation is fast (~30 tok/s)** on `i5-13420H` CPU.
2. **Vision encoding dominates latency (~24 s per fresh frame)** on CPU without a discrete GPU. Repeated identical frames are near-instant (`0.51 s`) due to Ollama's KV/prompt cache.
3. **Memory headroom is healthy**: loading `qwen3-vl:2b-instruct` consumed roughly `2.3 GB` net system RAM (`6.05 GB` -> `3.75 GB` free).
4. **Why Opensky is ideal here**: Opensky's Windows UI Automation helper resolves real labeled controls without relying strictly on blind pixel guessing.
5. **If ~24 s per new screenshot feels too slow**:
   - Test Opensky's built-in **Keep it on this PC** ~1.9 GB engine side by side to compare its vision encoder speed.
   - Or, if you are okay with cloud inference on a $0 free tier, switch Opensky to a free-tier vision API key for sub-second responses (trades away offline privacy).
