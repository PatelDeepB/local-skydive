# Local Skydive (Text-First, Vision-Last Windows Desktop Agent)

**Local Skydive v0.2.0** solves the core problem that makes naive open-source OpenAI Skydive clones painfully slow on normal laptops (Intel/AMD integrated graphics, 16 GB RAM, no NVIDIA GPU).

Instead of sending a full 1080p screenshot to a Vision LLM for every single action (25+ seconds per step on CPU, or burning through 50/day free cloud quotas in minutes), Local Skydive routes every request through a **3-tier hybrid architecture**:

1. **Tier 1: Instant Local Engine** (`0` LLM calls, **`~1 ms`**, 100% offline)
   Apps (Start Menu `.lnk` + fuzzy match), URLs, folders, volume/mute, media controls, window snap/minimize/maximize, scrolling, hotkeys, Downloads sorting.
2. **Tier 2: Windows UI Automation + `qwen3.5:2b`** (`~0.3 ms` direct match, **`~6.6 to 9.1 s`** text-only LLM fallback, **zero screenshot**)
   Uses Microsoft-signed PowerShell + `UIAutomationClient` (works cleanly under Windows 11 Smart App Control!) to read real buttons, inputs, links, and tabs from the foreground window only (password fields excluded). Uses **`qwen3.5:2b`** with `think: false` and strict JSON schema.
3. **Tier 3: Smart Cropped Vision Fallback** (triggered **only** for unlabeled canvas icons or pixel questions)
   Captures only the active window region, resizes to `<= 640 px` JPEG q70 (~3.7 KB!), and maps normalized `[0..1000]` coordinates back to exact Windows pixels. Uses local **`qwen3.5:2b`** by default, or an optional free-tier **Google AI Studio (`gemini-3.8-flash`)** key with an explicit paid-model guardrail blocking `gemini-4-neon`, `gemini-4-carbon`, `amazon/nova-*`, and other paid routes.

Also includes a **responsive local Web HUD** (`http://127.0.0.1:8765`) with optional **offline voice input** via `faster-whisper`!

---

## Real Benchmarks (i5-13420H, Intel UHD Integrated GPU, 16 GB RAM)

| Approach | Latency | Accuracy / Notes |
| :--- | :--- | :--- |
| Old naive Ollama vision (`qwen3-vl:2b-instruct`, forced 1024 min tokens) | `24,960 ms` (`24.96 s`) | 100% on synthetic 3-button PNG; burns ~1,300 CPU-s under load |
| Opensky built-in `llama-server.exe` (`qwen3-vl:2b-instruct`, 242 tokens) | `7,730 ms` (`7.73 s`) | 3.2x faster than Ollama without `--image-min-tokens 1024` |
| **Tier 1 Instant (`open Notepad`, dry-run)** | **`1.19 ms`** | **0 LLM calls**, exact deterministic execution |
| **Tier 2 Direct UIA Match (`click the Save button`)** | **`0.3 ms` match** (`634 ms` cold PS capture) | **0 LLM calls**, exact Windows bounding box |
| **Tier 2 `qwen3.5:2b` (`think: false`, text-only)** | **`6.6` to `9.1 s`** | 4/5 exact/safe, **0 misclicks** |
| **Tier 3 Cropped `640x360` JPEG (`3.7 KB`) `qwen3.5:2b`** | **`13.3 s`** | Clicked **`(718, 338)`** vs expected **`(720, 330)`** |

See full details in [docs/BENCHMARKS.md](docs/BENCHMARKS.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Quick Start (Free, 100% Local)

### 1. Prerequisites
- **Windows 10 or 11 (x64)**
- **Python 3.11+**
- **[Ollama](https://ollama.com/)** installed locally

### 2. Clone, Install, and Pull `qwen3.5:2b`

```powershell
git clone https://github.com/PatelDeepB/local-skydive.git
cd local-skydive
pip install -e ".[voice,dev]"
ollama pull qwen3.5:2b
```

### 3. Verify Your Setup

```powershell
local-skydive doctor
local-skydive uia
pytest
```

### 4. Launch the Local HUD (or Run Commands via CLI)

```powershell
# Opens the responsive HUD at http://127.0.0.1:8765
local-skydive hud

# Or run single commands directly
local-skydive run "open Notepad" --dry-run
local-skydive run "mute"
local-skydive run "click the Save button"
```

---

## Optional: Switching Models or Enabling Free Cloud Vision Fallback

All settings are controlled through environment variables (no secrets ever committed):

```powershell
# Use a smaller/faster or larger/smarter Qwen 3.5 model locally
$env:LOCAL_SKYDIVE_TEXT_MODEL = "qwen3.5:0.8b"   # or "qwen3.5:4b"
$env:LOCAL_SKYDIVE_VISION_MODEL = "qwen3.5:2b"

# Optional Tier 3 cloud fallback (Google AI Studio free tier, no credit card)
# Note: Only used when Tier 1 & Tier 2 cannot solve the request!
$env:GEMINI_API_KEY = "your-aistudio-key"
$env:LOCAL_SKYDIVE_GEMINI_MODEL = "gemini-3.8-flash"
```

> **Free-only guardrail:** Paid models (`gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon`, `amazon/nova-*`, `gpt-4/5/6`, `claude-*`) are blocked automatically unless you explicitly disable `free_only_guardrail`.

> **Privacy note:** In default 100% local mode, zero screenshots, UI trees, or voice clips leave `127.0.0.1`. Password fields and sensitive windows (Bitwarden, 1Password, KeePass, banking titles) are blocked automatically.

---

## Repository Structure

```text
local-skydive/
|-- pyproject.toml
|-- README.md
|-- CHANGELOG.md
|-- docs/
|   |-- ARCHITECTURE.md
|   |-- BENCHMARKS.md
|   `-- RESEARCH.md
|-- native/
|   `-- uia_helper.ps1          # Smart-App-Control-safe Windows UI Automation reader
|-- src/local_skydive/
|   |-- models.py               # Strict Pydantic domain types & typed errors
|   |-- config.py               # Qwen 3.5 defaults & paid-model blocklist
|   |-- logger.py               # Structured JSON logger with trace IDs
|   |-- safety.py               # Risk gating, sensitive-window block, Esc+Esc kill switch
|   |-- windows_actions.py      # Native Win32/ctypes actions & Start Menu indexer
|   |-- tier1_instant.py        # 0-LLM deterministic instant command router
|   |-- uia_bridge.py           # Runs native/uia_helper.ps1 and formats compact prompt
|   |-- ollama_client.py        # Loopback Ollama client (think: false, strict JSON)
|   |-- tier2_uia.py            # Direct UIA match + Qwen 3.5 action planner
|   |-- image_utils.py          # Cropped <=640px JPEG encoding & [0..1000] mapping
|   |-- tier3_vision.py         # Cropped Qwen 3.5 or free Gemini Flash fallback
|   |-- router.py               # Full Tier 1 -> Tier 2 -> Tier 3 orchestrator
|   |-- voice.py                # Optional offline faster-whisper transcription
|   |-- server.py               # Loopback FastAPI (/api/v1/ + /health + HUD)
|   |-- cli.py                  # Typer CLI (run, hud, uia, apps, doctor)
|   `-- static/                 # Responsive, semantic HTML/CSS/JS HUD
`-- tests/                      # Unit & API tests (pytest)
```

## License

MIT License.
