# Architecture (100% Local Loopback)

Everything runs locally on your Windows PC. No screenshots, UI element lists, text prompts, or microphone recordings leave `127.0.0.1`.

```mermaid
flowchart TD
    User["User (Voice or Text)"] --> Opensky["Opensky Desktop App (Windows x64)"]
    User -->|Mic Audio| Speech["Built-in Local Speech Recognition (whisper.cpp)"]
    Speech -->|Transcript Text| Opensky

    Opensky -->|Foreground Window Only| UIA["Windows UI Automation Helper (.NET csc.exe)"]
    UIA -->|"Numbered Controls (Passwords Excluded)"| Opensky
    Opensky -->|Screenshot Capture| Screen["Primary Display Frame"]
    Screen --> Opensky

    Opensky -->|"POST http://localhost:11434/v1/chat/completions"| Ollama["Ollama Local Server (127.0.0.1:11434)"]
    Ollama --> Model["qwen3-vl:2b-instruct (~1.9 GB)"]
    Model -->|"Action or Label"| Ollama
    Ollama --> Opensky

    Opensky --> Gate{"User Confirmation Gate"}
    Gate -->|"Approved / Label-Only"| OS["Mouse / Keyboard / Screen Overlay"]
    Gate -->|"Denied / Escape / Stop"| Halt["Immediate Stop"]
```

## Key Privacy & Safety Boundaries

1. **Loopback-only traffic**: Ollama listens on `127.0.0.1:11434` and Opensky rejects HTTP redirects on local server routes.
2. **Foreground-only UI reading**: Opensky's Windows UI Automation helper inspects only the active foreground window and excludes password input fields.
3. **Human-in-the-loop gate**: During setup we enable **Ask before: Every click and keystroke** so you can verify behavior before granting broader control.
4. **No Admin-window access**: User-mode execution prevents the agent from clicking inside elevated Administrator windows.
5. **No cloud fallback**: Local server routes in Opensky do not silently fall back to any cloud provider if Ollama is stopped.

## Scripts & Separation of Concerns

- `scripts/Check-System.ps1`: Read-only hardware, tool, and Ollama model inspection (zero mutations).
- `scripts/Setup-OllamaModel.ps1`: Starts Ollama if needed and pulls the selected vision model.
- `scripts/Test-VisionModel.ps1`: Synthesizes a clean labeled UI image in `%TEMP%`, sends it to Ollama's OpenAI-compatible `/v1` API, and measures load time, prompt eval latency, generation speed, and grounding accuracy.
- `scripts/Install-Opensky.ps1`: Queries GitHub Releases for `saadkamal/opensky`, downloads the signed Windows x64 setup executable into gitignored `downloads/`, validates its SHA-256 hash against `SHA256SUMS` and the GitHub release digest, and runs the installer.
- `scripts/Launch-Opensky.ps1`: Ensures Ollama is running and launches the installed Opensky desktop app.
- `scripts/Setup-All.ps1`: Orchestrates the full end-to-end flow for a new user.
