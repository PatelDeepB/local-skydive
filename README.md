# Local Skydive (Windows, 100% Offline, Zero Cost)

A beginner-friendly, reproducible Windows setup for running a **free, 100% local open-source alternative to OpenAI Skydive** using **[Opensky](https://github.com/saadkamal/opensky)** + **[Ollama](https://ollama.com/)** + **`qwen3-vl:2b-instruct`** + Opensky's built-in local speech recognition.

No subscription. No cloud API key. No screenshots or microphone audio leaving your PC. No C++ compiler required.

---

## Why This Stack?

| Decision | Choice | Reason |
| :--- | :--- | :--- |
| Desktop agent | **Opensky** (MIT, signed Windows x64 installer) | First-class Windows support, built-in local speech recognition, and **Windows UI Automation** (passes a numbered list of real buttons/fields/tabs to the model so small 2B models click accurately instead of guessing raw pixels) |
| Local model runner | **Ollama** (`127.0.0.1:11434/v1`) | Easy one-command model management, loopback-only local OpenAI-compatible API |
| Default vision model | **`qwen3-vl:2b-instruct`** (~1.9 GB) | Explicitly validated by Opensky's author (7/7 UI pointing test), beats older `qwen2.5-vl:3b`, and runs comfortably on laptops with **16 GB RAM and integrated graphics only** |
| Safety default | Confirm every click & keystroke | Prevents unintended actions while testing; password fields are also excluded by UI Automation |

See [docs/RESEARCH.md](docs/RESEARCH.md) for the full comparison against Freefall, DeskDive, Dive Makeup, OpenDive, Zero, UI-TARS, and OpenSkydive-9B-preview.
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the offline loop works.
See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for real measured latency numbers on reference hardware.

---

## Hardware Compatibility Guide

| Your Hardware | Recommended Model | Expected Local Experience |
| :--- | :--- | :--- |
| **8 GB RAM, CPU / iGPU** | `qwen3-vl:2b-instruct` (~1.9 GB) | Works with other heavy apps closed; slower steps (~6 to 15 s/step) |
| **16 GB RAM, CPU / Intel UHD iGPU** *(reference setup)* | **`qwen3-vl:2b-instruct`** | ~30 tok/s text generation, ~24 s per fresh vision frame on CPU, ~2.3 GB RAM used; optional upgrade test: `qwen3-vl:4b-instruct` (~3.3 GB) with heavy apps closed |
| **8 to 12 GB+ dedicated GPU VRAM** | `qwen3-vl:4b-instruct` or `qwen3-vl:8b` | Much faster step loops and higher accuracy on dense screens |
| **24 GB+ dedicated GPU VRAM** | `OpenSkydive-9B-preview` or `qwen3-vl:30b` | Near real-time local agent performance |

> **Reality check:** OpenAI Skydive streams live video to data-center GPUs. A local zero-cost agent on CPU/integrated graphics runs a turn-based loop (screenshot + UI tree + local vision model), so expect several seconds per step rather than instant real-time video speed.

---

## Prerequisites

- **Windows 10 or 11 (x64)**
- **PowerShell 5.1+** (built into Windows)
- **At least 6 GB free disk space** (for Opensky installer + `qwen3-vl:2b-instruct` model)
- **Ollama** (if not installed yet, the setup script prints the install command or runs `winget install Ollama.Ollama`)

---

## Quick Start (One Command)

1. Clone this repository and open PowerShell in its folder:

   ```powershell
   git clone https://github.com/PatelDeepB/local-skydive.git
   cd local-skydive
   ```

2. Run the full automated setup (system check, Ollama vision model pull, SHA-256 verified Opensky install, vision smoke test, and launch):

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\Setup-All.ps1
   ```

3. Complete the **2-minute first-run setup inside Opensky** (see [Post-Install Opensky Settings](#post-install-opensky-settings) below).

---

## Step-by-Step Phase Commands

If you prefer running each phase individually:

```powershell
# Phase 1: Inspect OS, CPU, GPU, RAM, disk, Ollama, and recommended model tier
powershell -ExecutionPolicy Bypass -File .\scripts\Check-System.ps1

# Phase 2: Ensure Ollama is running and pull qwen3-vl:2b-instruct
powershell -ExecutionPolicy Bypass -File .\scripts\Setup-OllamaModel.ps1

# Phase 2b: Benchmark vision latency & basic UI grounding on localhost:11434
powershell -ExecutionPolicy Bypass -File .\scripts\Test-VisionModel.ps1

# Phase 3: Download latest signed Opensky Windows installer, verify SHA-256, and install
powershell -ExecutionPolicy Bypass -File .\scripts\Install-Opensky.ps1

# Phase 4: Launch Opensky (auto-checks Ollama is running)
powershell -ExecutionPolicy Bypass -File .\scripts\Launch-Opensky.ps1
```

To try the larger model later (close heavy browser/IDE tabs first on 16 GB RAM):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\Setup-OllamaModel.ps1 -Model "qwen3-vl:4b-instruct"
powershell -ExecutionPolicy Bypass -File .\scripts\Test-VisionModel.ps1 -Model "qwen3-vl:4b-instruct"
```

---

## Post-Install Opensky Settings

When Opensky opens for the first time, pick **one** of these two 100% offline options:

### Option A: Use Your Ollama Server *(Recommended if you already run Ollama)*
1. Choose **Connect your own server** (or go to **Settings -> Your AI -> Switch**).
2. Enter base URL: `http://localhost:11434/v1`
3. Press **Connect**, select **`qwen3-vl:2b-instruct`**, and press **Continue**.
4. Leave API key blank.
5. Keep speech recognition local (Windows installers include local speech recognition out of the box).
6. Go to **Settings** and set **Ask before** to **Every click and keystroke** while testing.

### Option B: Zero-External-Tools Mode *(Opensky Built-In Local Model)*
1. Choose **Keep it on this PC** during setup.
2. Opensky downloads its own pinned ~1.9 GB local vision model once and runs offline with built-in speech recognition. *(Note: this downloads a separate copy in addition to Ollama's model.)*

### Safe First Tests Inside Opensky
1. **Highlight / read-only test** (does not click): `point to the Start button` or `highlight the Save button`
2. **UI action test** (with click confirmation ON): `Open Notepad and type local skydive test`
3. **Voice test**: Say `stop` or press `Escape` anytime to halt execution immediately.

---

## Automated Tests

Verify script syntax, strict-mode compliance, docstrings, safety rules (no hardcoded user paths), and `Check-System.ps1` JSON output:

```powershell
powershell -ExecutionPolicy Bypass -File .\tests\Scripts.Tests.ps1
```

---

## Troubleshooting

- **"None of its models can see pictures"**: Your installed Ollama models are text-only. Run `.\scripts\Setup-OllamaModel.ps1` to pull `qwen3-vl:2b-instruct`.
- **Cannot click inside an Administrator window**: Like other user-mode Windows agents, Opensky cannot control elevated ("Run as Administrator") apps. Test against normal apps like Notepad or File Explorer.
- **Ollama not running**: Start Ollama from the Start Menu or run `.\scripts\Launch-Opensky.ps1`, which starts `ollama serve` automatically if port `11434` is closed.
- **Custom Ollama port**: If Ollama runs on another port (for example `11435`), set `$env:OPENSKY_OLLAMA_PORT = '11435'` before launching Opensky and enter `http://localhost:11435/v1` in Settings.
- **Slow step latency on integrated graphics**: Close extra browser tabs, keep context modest (`4096`), and prefer `qwen3-vl:2b-instruct` over larger models. On 48-EU Intel UHD Graphics, pure CPU AVX2 inference is often as fast as or faster than Vulkan offload.
- **Voice stuck on "Starting voice..."**: Check Windows Microphone privacy settings and verify another app is not holding exclusive control of the microphone.

---

## Repository Structure

```text
local-skydive/
|-- README.md                 # Beginner setup guide and post-install checklist
|-- CHANGELOG.md              # Phase-by-phase change log
|-- LICENSE                   # MIT License
|-- docs/
|   |-- RESEARCH.md           # Ecosystem comparison and model benchmark research
|   |-- ARCHITECTURE.md       # Offline loopback architecture diagram
|   `-- BENCHMARKS.md         # Recorded latency and accuracy test results
|-- scripts/
|   |-- Check-System.ps1      # Hardware, tools, and Ollama vision model audit
|   |-- Setup-OllamaModel.ps1 # Starts Ollama and pulls the chosen Qwen3-VL model
|   |-- Test-VisionModel.ps1  # Synthetic UI image benchmark against localhost:11434
|   |-- Install-Opensky.ps1   # Downloads signed Opensky installer + SHA-256 check
|   |-- Launch-Opensky.ps1    # Ensures Ollama is up and launches Opensky
|   `-- Setup-All.ps1         # One-command orchestrator for new users
`-- tests/
    `-- Scripts.Tests.ps1     # Zero-dependency syntax and contract test suite
```

## Verified Release

- `scripts/Install-Opensky.ps1`: verified against `Opensky 0.9.15` (valid Authenticode signature from `Monstar Lab Pte Ltd`, dual SHA-256 verification against `SHA256SUMS` and GitHub release digest).

## License

MIT License. Upstream **[Opensky](https://github.com/saadkamal/opensky)** is MIT licensed by Saad Kamal; **Ollama** and **Qwen3-VL** weights retain their own upstream licenses.
