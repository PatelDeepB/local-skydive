# Changelog

All notable changes for every phase of `local-skydive` are documented here.

## Phase 1: Foundation, Documentation & System Audit
- Added `.gitignore` (ignores downloaded installers, images, logs, and local env files).
- Added `LICENSE` (MIT).
- Added `README.md` with beginner-friendly quick start, hardware tier guide, post-install Opensky settings, and troubleshooting.
- Added `docs/RESEARCH.md` summarizing December 2026 open-source Skydive alternatives and Qwen3-VL benchmark comparisons.
- Added `docs/ARCHITECTURE.md` with a 100% local loopback Mermaid diagram and privacy/safety boundaries.
- Added `scripts/Check-System.ps1` for read-only hardware, tool, and Ollama model auditing (supports `-AsJson`).
- Added `tests/Scripts.Tests.ps1` for zero-dependency AST syntax, docstring, strict-mode, path-hygiene, and JSON contract checks.

## Phase 2: Ollama Vision Model Setup & Benchmark
- Added `scripts/Setup-OllamaModel.ps1` to verify/start loopback Ollama and pull `qwen3-vl:2b-instruct` (or a custom tag).
- Added `scripts/Test-VisionModel.ps1` to generate a temporary synthetic UI image, test Ollama vision accuracy and timing, and clean up temp files.

## Phase 3: Verified Opensky Windows Installer
- Added `scripts/Install-Opensky.ps1` to fetch the latest `saadkamal/opensky` Windows x64 installer, validate SHA-256 against both `SHA256SUMS` and the GitHub release digest, report Authenticode signature status, and install Opensky cleanly.

## Phase 4: Launcher, One-Command Setup & Real Benchmarks
- Added `scripts/Launch-Opensky.ps1` to verify/start loopback Ollama, locate `Opensky.exe` cleanly (including Start Menu shortcut fallback), launch the app, and print the offline setup checklist.
- Added `scripts/Setup-All.ps1` as the one-command end-to-end orchestrator for new Windows users.
- Added `docs/BENCHMARKS.md` with real measured cold, cached-warm, and uncached-warm vision latency and RAM readings on reference hardware (i5-13420H, Intel UHD Graphics, 15.7 GB RAM).
- Updated `README.md` with verified `Opensky 0.9.15` Authenticode signer details and benchmark summary.

## Phase A (v0.2.0): Text-First Rewrite & Tier 1 Instant Engine
- Removed v1 Opensky-only PowerShell wrappers in favor of a standalone, modular, strictly typed Python 3.12+ package (`src/local_skydive/`).
- Set modern default model to `qwen3.5:2b` (with `qwen3.5:0.8b` ultra-fast and `qwen3.5:4b` accurate options; zero Qwen 2.5 references).
- Added `models.py`, `config.py`, `logger.py`, `safety.py`, `windows_actions.py`, `tier1_instant.py`, and `cli.py`.
- Added unit tests `tests/test_tier1_instant.py` and `tests/test_safety.py`.

## Phase B (v0.2.0): Windows UI Automation Bridge & Qwen 3.5 Tier 2 Planner
- Added `native/uia_helper.ps1` (uses Microsoft-signed PowerShell + `UIAutomationClient`, avoiding Windows 11 Smart App Control `WinError 4551` blocks on unsigned compiled helper `.exe` files; foreground-window only, skips password fields).
- Added `src/local_skydive/uia_bridge.py`, `src/local_skydive/ollama_client.py` (`think: false`, strict JSON schema, Qwen 3.5), and `src/local_skydive/tier2_uia.py` (0-LLM direct control match + Qwen 3.5 fallback).
- Added `tests/test_uia_bridge.py` and `tests/test_tier2_uia.py`.
- Updated `.gitignore` for Python cache artifacts and untracked accidental `__pycache__/*.pyc` files.

## Phase C (v0.2.0): Cropped Vision Fallback & Full 3-Tier Router
- Added `src/local_skydive/image_utils.py` (window-region capture, aspect-preserving `<=640 px` JPEG resize, `[0..1000]` to pixel coordinate mapping).
- Added `src/local_skydive/tier3_vision.py` (local `qwen3.5:2b` cropped vision fallback + optional free-tier Google AI Studio Flash fallback guarded against known paid models).
- Added `src/local_skydive/router.py` (`DesktopRouter` orchestrating Tier 1 -> Tier 2 -> Tier 3 with kill switch, sensitive-window block, confirmation gate, dry-run, and structured JSON telemetry).
- Updated `src/local_skydive/cli.py` to run the full 3-tier router and added `uia` inspector command.
- Added `tests/test_tier3_vision.py` and `tests/test_router.py`.

## Phase D (v0.2.0): Local Web HUD, Offline Voice & Final Docs
- Added `src/local_skydive/voice.py` (optional offline `faster-whisper` transcription with temp file cleanup).
- Added `src/local_skydive/server.py` (loopback FastAPI server with `/api/v1/command`, `/api/v1/confirm`, `/api/v1/voice/transcribe`, `/api/v1/status`, and `/health`).
- Added responsive, semantic, accessible HUD under `src/local_skydive/static/` (`index.html`, `styles.css`, `app.js`).
- Added `hud` command to `src/local_skydive/cli.py` and API tests in `tests/test_server.py`.
- Rewrote `README.md`, `docs/ARCHITECTURE.md`, and `docs/BENCHMARKS.md` with real measured Tier 1/2/3 results on `qwen3.5:2b`.







