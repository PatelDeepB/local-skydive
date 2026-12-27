# Architecture: Text-First, Vision-Last 3-Tier Router

Local Skydive avoids calling a vision model for every desktop step by routing each command to the fastest, cheapest tier that can safely solve it.

```mermaid
flowchart TD
    User["User (HUD, Voice, or CLI)"] --> Voice["Optional Local faster-whisper STT"]
    Voice --> Router["DesktopRouter + Esc+Esc Kill Switch"]
    User --> Router

    Router --> T1{"Tier 1: Deterministic Engine"}
    T1 -->|"Match (< 2 ms, 0 LLM)"| Safety["Safety & Confirmation Gate"]
    T1 -->|"No Match"| UIA["Windows UI Automation (uia_helper.ps1)"]

    UIA --> Sensitive{"Sensitive Window?"}
    Sensitive -->|"Yes"| Block["Blocked (SafetyBlockedError)"]
    Sensitive -->|"No"| Direct{"Direct UIA Control Match?"}
    Direct -->|"Yes (0 LLM, < 1 ms)"| Safety
    Direct -->|"No"| T2["Tier 2: Ollama qwen3.5:2b (think: false, strict JSON)"]

    T2 -->|"click_control / type_in_control / answer"| Safety
    T2 -->|"escalate_vision"| Crop["Cropped Window JPEG (<=640 px, q70)"]
    Crop --> T3["Tier 3: Local qwen3.5:2b OR Free Gemini Flash"]
    T3 --> Safety

    Safety -->|"Approved"| Win32["Win32 / ctypes Execution"]
    Safety -->|"Confirm Required"| Prompt["User Approve / Cancel"]
    Safety -->|"Dry Run"| Preview["Return Planned Action Only"]
```

## Why This Design Survives Windows 11 & Modest Laptops

1. **Smart App Control compatible**: `native/uia_helper.ps1` runs inside Microsoft-signed `powershell.exe` instead of compiling an unsigned `.exe` to disk (which triggers `WinError 4551` under Windows 11 Smart App Control).
2. **Zero screenshot tax for standard apps**: Tier 1 and Tier 2 handle app launches, system controls, window management, and labeled UI clicks without encoding images.
3. **Aggressive vision cropping**: When Tier 3 actually fires, it captures only the active window region and downscales to `<= 640 px` JPEG q70 (~3.7 KB instead of multi-MB PNGs).
4. **Modern compact model family**: Defaults to `qwen3.5:2b` with `think: false` and JSON-schema grammar enforcement to prevent runaway reasoning tokens.
5. **Strict safety boundaries**: Password fields are never read, sensitive window titles (Bitwarden, 1Password, KeePass, banking) raise `SafetyBlockedError`, risky actions require explicit confirmation, and paid cloud models are blocked under `free_only_guardrail`.
