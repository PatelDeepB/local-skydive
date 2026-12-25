# Ecosystem Research & Model Selection (December 2026)

This document summarizes the research used to pick the best **zero-cost, 100% local Windows** alternative to OpenAI **Skydive** for everyday laptops (including systems with integrated graphics only and 16 GB shared RAM).

## 1. Open-Source Alternatives Compared

| Project | License | Windows Support | 100% Offline Free Mode | Key Strength | Main Limitation on CPU / iGPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **[Opensky](https://github.com/saadkamal/opensky)** (`saadkamal/opensky`) | MIT | Best: signed x64 `.exe` & `.zip` | Yes: built-in ~1.9 GB model or Ollama + built-in local speech recognition | **Windows UI Automation** (`windows-helper.cs`) maps controls to numbered labels instead of raw pixel guessing; validates `qwen3-vl:2b-instruct` in `docs/local.md` | Cannot control elevated/Admin windows; turn-based local speed |
| **[Freefall](https://github.com/walidboulanouar/freefall)** (`walidboulanouar/freefall`) | MIT | Preview MSI (unsigned) | Yes: Ollama via `%USERPROFILE%\.config\freefall\config.toml` | Guide / Dry Run / Drive modes, `Esc+Esc` kill switch, password-manager blackout, large community | macOS-first; Windows preview reports occasional `no_frame_mapping` and focus hangs |
| **[DeskDive](https://github.com/lymvista/DeskDive)** (`lymvista/DeskDive`) | MIT / Apache-2.0 | Prebuilt unsigned zip | Yes: Ollama + local Whisper | Tiny Rust binary (~14 to 17 MB), fast capture (<6 ms), instant mouse takeover, strong **MCP** server for coding agents | Less focused on polished standalone voice UI; unsigned Windows binary |
| **[Dive Makeup](https://github.com/web-casa/divemakeup)** (`web-casa/divemakeup`) | Apache-2.0 | Native Go binary (~30 MB) | Partial/BYOM (supports Ollama / `llama.cpp`) | Lightweight click-through visual tutor overlay | Read-only by default; active control is opt-in only |
| **[OpenDive](https://github.com/elreco/opendive)** (`elreco/opendive`) | MIT | Cross-platform (Cua Driver) | Yes: Ollama + Whisper | Matches the name many users recall; local-first focus | Community reports cite stalls on multi-step local tasks |
| **Zero** (`tasirm/zero`) | MIT brain | Windows 10/11 | Hybrid (not strictly offline) | Instant zero-API local shortcuts + Hinglish voice | Relies mainly on rotating free-tier cloud API keys (Gemini, Nemotron, OpenRouter) |
| **UI-TARS-7B / Agent TARS** | Open weights | Desktop / CLI | Yes (Ollama) | Strong GUI-specialized VLM grounding | 7B Q4 + vision projector needs ~5.5 to 7+ GB RAM; very slow on CPU/iGPU |
| **[OpenSkydive-9B-preview](https://huggingface.co/approximatelabs/OpenSkydive-9B-preview)** | Open weights | Local runtime only | GGUF via `llama.cpp` | Real-time 9.4B visual-motor model (Qwen3.5-based) | ~18.8 GB VRAM unquantized; built for dedicated GPUs |
| **Open Interpreter** | Open source | Native Python | Yes (works with text models) | Great for code, shell, file, and spreadsheet automation | Not a visual voice-and-click desktop agent |

## 2. Why `qwen3-vl:2b-instruct` Beats Older & Larger Options Here

Public ScreenSpot / ScreenSpot-Pro evaluations and Opensky's upstream pointing benchmark (`docs/local.md`) show:

| Model | Approx. Download / RAM | ScreenSpot | ScreenSpot-Pro | Upstream Opensky Pointing Test | Fit for 16 GB + Intel UHD |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`qwen3-vl:2b-instruct`** | ~1.9 GB | ~82% to 85% | ~42% to 45% | **7 / 7 controls** (fastest) | **Best starter choice** |
| **`qwen3-vl:4b-instruct`** | ~3.3 GB | ~90.0% (Instruct) / 92.9% (Thinking) | ~49.2% | 7 / 7 controls (slower) | Optional upgrade test (close heavy apps) |
| `qwen2.5-vl:3b` | ~2.5 to 3.5 GB | ~82.8% to 84% | ~25% to 30% | Older generation | Skip (strictly outperformed by Qwen3-VL) |
| `qwen3-vl:8b` / `ui-tars-7b` | ~5.5 to 7.5+ GB | Higher | Higher | Heavy | Skip on 16 GB shared-RAM integrated GPUs |

## 3. Intel Core i5-13420H + Intel UHD Graphics Considerations

- **Memory bandwidth is the real bottleneck**: Local LLM/VLM generation is bound by system RAM bandwidth (DDR4 vs DDR5, single-channel vs dual-channel), not peak CPU cores.
- **CPU (AVX2) vs Vulkan iGPU offload**: On 48-EU Intel UHD Graphics, Vulkan shares the exact same system RAM as the CPU and lacks dedicated VRAM or XMX engines, so default CPU execution often matches or beats Vulkan offload without driver friction.
- **UI Automation saves small models**: Opensky reads the foreground window's native Microsoft UI Automation tree (buttons, fields, tabs, links) and skips password fields. Passing numbered elements alongside the screenshot keeps 2B models accurate on standard Windows apps.

## 4. Upstream Sources

- Opensky repository & docs: https://github.com/saadkamal/opensky
- Opensky local setup guide: https://github.com/saadkamal/opensky/blob/main/docs/local.md
- Ollama `qwen3-vl` library: https://ollama.com/library/qwen3-vl
- OpenSkydive-9B-preview weights: https://huggingface.co/approximatelabs/OpenSkydive-9B-preview
