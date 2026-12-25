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
