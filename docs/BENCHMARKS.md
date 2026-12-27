# Real Measured Benchmarks (Windows 11, CPU / Integrated GPU)

Measured on December 25 to 27, 2026 on a laptop with **no discrete GPU**:
- **OS**: Windows 11 Build `26300` (64-bit)
- **CPU**: 13th Gen Intel Core `i5-13420H` (12 logical threads)
- **GPU**: `Intel(R) UHD Graphics` (integrated, shared RAM)
- **RAM**: `15.70 GB` total
- **Ollama**: `0.40.26` (`llamacpp` runner, `num_ctx = 4096`, `100% CPU`)

## End-to-End Comparison: Naive Vision vs Local Skydive v0.2.0

| Scenario | Backend / Tier | Latency | LLM Calls | Result / Accuracy |
| :--- | :--- | :--- | :--- | :--- |
| Naive full-image loop (`640x360` PNG) | Ollama `qwen3-vl:2b-instruct` (`--image-min-tokens 1024`) | `24,960 ms` (uncached warm) / `32,580 ms` (cold) | 1 vision | Accurate labels, ~1,297 CPU-s burned under live desktop load |
| Built-in local engine (`640x360` PNG) | Opensky `llama-server.exe` `qwen3-vl:2b-instruct` (242 tokens) | `7,730 ms` | 1 vision | 3.2x faster than Ollama by removing `--image-min-tokens 1024` |
| `open Notepad` (dry-run) | **Tier 1 Instant** | **`1.19 ms`** | **0** | Exact deterministic launch (~21,000x faster than naive vision) |
| Capture 15 live Media Player controls | **UIA Bridge (`uia_helper.ps1`)** | `633.75 ms` (cold PS) | **0** | 15 exact buttons + bounding boxes, zero Smart App Control block |
| `click the Save button` | **Tier 2 Direct UIA Match** | **`0.3 ms`** match | **0** | Exact center coordinate of control `[2]` |
| `type quarterly report into the search field` | **Tier 2 `qwen3.5:2b`** (`think: false`) | `7,032.9 ms` | 1 text | `type_in_control ref=4 text='quarterly report'` (exact) |
| `turn my document into a pdf` | **Tier 2 `qwen3.5:2b`** (`think: false`) | `6,558.2 ms` | 1 text | `click_control ref=3` (`Export PDF`, exact) |
| `open app preferences` | **Tier 2 `qwen3.5:2b`** (`think: false`) | `9,110.4 ms` | 1 text | Safe `ESCALATE` (0 misclicks) |
| `click the red circle icon drawn on the canvas` | **Tier 2 `qwen3.5:2b`** (`think: false`) | `8,577.8 ms` | 1 text | Safe `ESCALATE` (exact) |
| `Click the red Cancel box` (`640x360` JPEG, `3.7 KB`) | **Tier 3 `qwen3.5:2b` Cropped** | **`13,319.8 ms`** | 1 vision | Clicked `(718, 338)` vs expected `(720, 330)` |

## Key Engineering Lessons Learned

1. **Ollama pads images to `1024` min tokens** (`--image-min-tokens 1024`), making even small screenshots 3x slower on CPU than running `llama-server.exe` without that flag.
2. **Windows 11 Smart App Control blocks unsigned compiled `.exe` helpers** (`WinError 4551`). Running UI Automation via Microsoft-signed `powershell.exe` + `UIAutomationClient` avoids the block completely.
3. **Hard type validation beats prompt optimism**: Rejecting `type_in_control` on non-editable controls (`Button`, `TabItem`, etc.) plus adding generic few-shot examples raised Tier 2 from `2/5` to `4/5` exact/safe with **zero misclicks**.
4. **Cropped JPEG + `qwen3.5:2b` cuts Tier 3 latency nearly in half** (`24.96 s` -> `13.3 s`, only `3,773 bytes` payload) while landing within 2 to 8 pixels of exact box center.
