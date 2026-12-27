(() => {
  "use strict";

  const healthDot = document.getElementById("healthDot");
  const healthText = document.getElementById("healthText");
  const modelBadge = document.getElementById("modelBadge");
  const commandForm = document.getElementById("commandForm");
  const commandInput = document.getElementById("commandInput");
  const runButton = document.getElementById("runButton");
  const micButton = document.getElementById("micButton");
  const dryRunToggle = document.getElementById("dryRunToggle");
  const confirmAllToggle = document.getElementById("confirmAllToggle");
  const confirmBanner = document.getElementById("confirmBanner");
  const confirmMessage = document.getElementById("confirmMessage");
  const approveButton = document.getElementById("approveButton");
  const cancelButton = document.getElementById("cancelButton");
  const historyList = document.getElementById("historyList");

  let pendingConfirmationId = "";
  let mediaRecorder = null;
  let audioChunks = [];

  async function refreshHealth() {
    try {
      const response = await fetch("/health");
      const data = await response.json();
      healthDot.className = data.ollama_reachable ? "dot ok" : "dot err";
      const voiceLabel = data.voice_available ? "voice ready" : "text mode";
      const modelLabel = data.model_ready ? data.text_model : `${data.text_model} (not pulled)`;
      healthText.textContent = data.ollama_reachable
        ? `Ollama online | ${modelLabel} | ${voiceLabel}`
        : `Ollama offline | Tier 1 instant still works`;
      modelBadge.textContent = data.text_model;
    } catch {
      healthDot.className = "dot err";
      healthText.textContent = "Server unreachable";
    }
  }

  function appendEntry(entry) {
    const empty = historyList.querySelector(".empty-state");
    if (empty) empty.remove();

    const item = document.createElement("li");
    item.className = "history-item";

    const meta = document.createElement("div");
    meta.className = "history-meta";

    const tierTag = document.createElement("span");
    tierTag.className = "tier-tag";
    tierTag.textContent = entry.tier;

    const details = document.createElement("span");
    details.textContent = `${entry.latency_ms} ms | ${entry.llm_calls} LLM call(s) | ${entry.model_used || "local"}`;

    const body = document.createElement("div");
    body.textContent = `${entry.command} -> ${entry.message}`;

    meta.append(tierTag, details);
    item.append(meta, body);
    historyList.prepend(item);
  }

  async function submitCommand(commandText) {
    const trimmed = commandText.trim();
    if (!trimmed) return;
    runButton.disabled = true;
    runButton.textContent = "Working...";
    try {
      const response = await fetch("/api/v1/command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          command: trimmed,
          dry_run: dryRunToggle.checked,
          confirm_all_clicks: confirmAllToggle.checked,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        appendEntry({
          tier: "blocked",
          latency_ms: 0,
          llm_calls: 0,
          model_used: "guardrail",
          command: trimmed,
          message: data.detail || `Error ${response.status}`,
        });
        return;
      }
      appendEntry(data);
      if (data.mode === "needs_confirmation" && data.confirmation_id) {
        pendingConfirmationId = data.confirmation_id;
        confirmMessage.textContent = data.message;
        confirmBanner.hidden = false;
      }
    } catch (error) {
      appendEntry({
        tier: "error",
        latency_ms: 0,
        llm_calls: 0,
        model_used: "",
        command: trimmed,
        message: String(error),
      });
    } finally {
      runButton.disabled = false;
      runButton.textContent = "Run";
    }
  }

  async function resolveConfirmation(approve) {
    if (!pendingConfirmationId) return;
    const id = pendingConfirmationId;
    pendingConfirmationId = "";
    confirmBanner.hidden = true;
    const response = await fetch("/api/v1/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirmation_id: id, approve }),
    });
    const data = await response.json();
    appendEntry({
      tier: approve ? "confirmed" : "cancelled",
      latency_ms: 0,
      llm_calls: 0,
      model_used: "user",
      command: id,
      message: data.message || data.detail || "Done",
    });
  }

  async function toggleMicrophone() {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      micButton.classList.remove("recording");
      micButton.setAttribute("aria-pressed", "false");
      micButton.textContent = "Hold / Tap Mic";
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      appendEntry({
        tier: "voice",
        latency_ms: 0,
        llm_calls: 0,
        model_used: "local",
        command: "mic",
        message: "Microphone API unavailable in this browser.",
      });
      return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioChunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0) audioChunks.push(event.data);
    };
    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((track) => track.stop());
      const blob = new Blob(audioChunks, { type: "audio/webm" });
      const form = new FormData();
      form.append("audio", blob, "clip.webm");
      micButton.textContent = "Transcribing...";
      try {
        const res = await fetch("/api/v1/voice/transcribe", { method: "POST", body: form });
        const data = await res.json();
        if (res.ok && data.transcript) {
          commandInput.value = data.transcript;
          await submitCommand(data.transcript);
        } else {
          appendEntry({
            tier: "voice",
            latency_ms: 0,
            llm_calls: 0,
            model_used: "whisper",
            command: "voice",
            message: data.detail || "No speech detected.",
          });
        }
      } finally {
        micButton.textContent = "Hold / Tap Mic";
      }
    };
    mediaRecorder.start();
    micButton.classList.add("recording");
    micButton.setAttribute("aria-pressed", "true");
    micButton.textContent = "Stop Recording";
  }

  commandForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = commandInput.value;
    commandInput.value = "";
    await submitCommand(text);
  });

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const cmd = chip.getAttribute("data-cmd") || "";
      commandInput.value = cmd;
      submitCommand(cmd);
    });
  });

  micButton.addEventListener("click", () => {
    toggleMicrophone().catch((err) => {
      appendEntry({
        tier: "voice",
        latency_ms: 0,
        llm_calls: 0,
        model_used: "mic",
        command: "mic",
        message: String(err),
      });
    });
  });

  approveButton.addEventListener("click", () => resolveConfirmation(true));
  cancelButton.addEventListener("click", () => resolveConfirmation(false));

  refreshHealth();
})();
