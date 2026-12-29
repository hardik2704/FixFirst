const startBtn = document.getElementById("start");
const talkBtn = document.getElementById("talk");
const endBtn = document.getElementById("end");
const form = document.getElementById("textForm");
const transcript = document.getElementById("transcript");
const summaryEl = document.getElementById("summary");
const voiceState = document.getElementById("voiceState");
let callId = null;
let recorder = null;
let chunks = [];

async function config() {
  const res = await fetch("/api/config");
  const data = await res.json();
  voiceState.textContent = data.voice
    ? "Voice is on. Hold the button and speak."
    : "Voice needs a Sarvam key. You can type the call for now.";
}

function addLine(role, text) {
  const li = document.createElement("li");
  li.className = role;
  li.textContent = (role === "ku" ? "Ku: " : "You: ") + text;
  transcript.appendChild(li);
}

function play(b64) {
  if (!b64) return;
  const audio = new Audio("data:audio/wav;base64," + b64);
  audio.play().catch(() => {});
}

function showHandoff(handoff) {
  if (!handoff) return;
  summaryEl.hidden = false;
  summaryEl.textContent = handoff.message + "\n\nWhatsApp handoff: " + handoff.status;
}

startBtn.onclick = async () => {
  const res = await fetch("/api/calls", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      phone: document.getElementById("phone").value,
      name: document.getElementById("name").value,
    }),
  });
  const data = await res.json();
  callId = data.call_id;
  transcript.innerHTML = "";
  summaryEl.hidden = true;
  document.getElementById("callPanel").hidden = false;
  addLine("ku", data.reply);
  play(data.audio_wav_base64);
};

form.onsubmit = async (event) => {
  event.preventDefault();
  const input = document.getElementById("text");
  const text = input.value.trim();
  if (!callId || !text) return;
  input.value = "";
  addLine("customer", text);
  const res = await fetch(`/api/calls/${callId}/text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const data = await res.json();
  addLine("ku", data.reply);
  play(data.audio_wav_base64);
  showHandoff(data.handoff);
};

async function startTalk() {
  if (!callId) return;
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (event) => chunks.push(event.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((track) => track.stop());
    const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
    const body = new FormData();
    body.append("file", blob, "turn.webm");
    const res = await fetch(`/api/calls/${callId}/audio`, { method: "POST", body });
    const data = await res.json();
    if (!res.ok) {
      addLine("ku", data.detail || "Voice is unavailable.");
      return;
    }
    addLine("customer", data.heard || "(speech)");
    addLine("ku", data.reply);
    play(data.audio_wav_base64);
    showHandoff(data.handoff);
  };
  recorder.start();
}

talkBtn.onmousedown = startTalk;
talkBtn.onmouseup = () => recorder && recorder.state === "recording" && recorder.stop();
talkBtn.ontouchstart = (event) => { event.preventDefault(); startTalk(); };
talkBtn.ontouchend = () => recorder && recorder.state === "recording" && recorder.stop();

endBtn.onclick = async () => {
  if (!callId) return;
  const body = new FormData();
  body.append("phone", document.getElementById("phone").value);
  const res = await fetch(`/api/calls/${callId}/end`, { method: "POST", body });
  const data = await res.json();
  showHandoff(data.handoff);
};

config();
