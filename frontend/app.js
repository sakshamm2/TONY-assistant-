const chatHistory = document.getElementById("chat-history");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const micBtn = document.getElementById("mic-btn");
const liveSubtitle = document.getElementById("live-subtitle");
const soundBtn = document.getElementById("sound-btn");

let isSpeaking = false;
let isListening = false;
let isMuted = false;
let currentAudio = null;
let pendingGreeting = null;

// Escape text before putting it in innerHTML (email subjects/senders come from outside!)
function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

// ==========================================================
// 1. BULLETPROOF AUDIO ENGINE (Direct Speaker/Earphone Output + Native Fallback)
// ==========================================================
function speakWithBrowserFallback(text) {
  if (isMuted || !("speechSynthesis" in window) || !text) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    // Pick a natural Male English/Indian voice if available
    const preferred = voices.find(
      (v) =>
        /brian|mark|david|ravi|prabhat|male|guy/i.test(v.name) &&
        /en|hi/i.test(v.lang)
    ) || voices.find((v) => /en/i.test(v.lang));
    if (preferred) utter.voice = preferred;
    utter.rate = 1.04;
    utter.pitch = 0.95;
    utter.volume = 1.0;

    utter.onstart = () => {
      isSpeaking = true;
    };
    utter.onend = () => {
      isSpeaking = false;
    };
    utter.onerror = () => {
      isSpeaking = false;
    };
    window.speechSynthesis.speak(utter);
  } catch (e) {
    isSpeaking = false;
  }
}

function playTonyVoice(base64String, fallbackText = "") {
  if (isMuted) return;

  // Stop any previous audio
  if (currentAudio) {
    currentAudio.pause();
    currentAudio = null;
  }
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }

  // IMPORTANT: Play directly through native HTML5 Audio element without WebAudio createMediaElementSource
  // so Chromium/Edge never silences speaker or earphone output!
  if (base64String && base64String.length > 50) {
    const audio = new Audio(`data:audio/mpeg;base64,${base64String}`);
    audio.volume = 1.0;
    currentAudio = audio;

    audio.onplay = () => {
      isSpeaking = true;
    };
    audio.onended = () => {
      isSpeaking = false;
      currentAudio = null;
    };
    audio.onerror = () => {
      isSpeaking = false;
      speakWithBrowserFallback(fallbackText);
    };

    audio.play().catch(() => {
      // Autoplay was blocked: queue it and replay on the next user click.
      // (Don't also use the browser voice here, or the line would be spoken twice.)
      pendingGreeting = { base64String, fallbackText };
      isSpeaking = false;
    });
  } else if (fallbackText) {
    speakWithBrowserFallback(fallbackText);
  }
}

// Unlock any blocked startup audio on first click/key anywhere
// (no { once: true }: the first click may happen before any audio is queued)
window.addEventListener("click", () => {
  if (pendingGreeting) {
    const g = pendingGreeting;
    pendingGreeting = null;
    playTonyVoice(g.base64String, g.fallbackText);
  }
});

function testAudioOutput() {
  if (!isMuted) {
    // Mute: stop anything currently playing
    isMuted = true;
    isSpeaking = false;
    if (currentAudio) { currentAudio.pause(); currentAudio = null; }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    soundBtn.textContent = "🔇 AUDIO OFF";
    soundBtn.classList.add("muted");
  } else {
    // Unmute and play a quick voice check
    isMuted = false;
    soundBtn.textContent = "🔊 AUDIO ON";
    soundBtn.classList.remove("muted");
    speakWithBrowserFallback(
      "Audio check complete, Sir. Speaker and earphone output is active."
    );
  }
}

// ==========================================================
// 2. INTERACTIVE CALENDAR RENDERER
// ==========================================================
let calDate = new Date();

function renderCalendar() {
  const year = calDate.getFullYear();
  const month = calDate.getMonth();
  const today = new Date();

  const monthNames = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
  ];
  document.getElementById("cal-month-label").textContent = `${monthNames[month]} ${year}`;

  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const prevDays = new Date(year, month, 0).getDate();

  const grid = document.getElementById("cal-days-grid");
  let html = "";

  for (let i = firstDay - 1; i >= 0; i--) {
    html += `<div class="cal-day muted">${prevDays - i}</div>`;
  }

  for (let d = 1; d <= daysInMonth; d++) {
    const isToday =
      d === today.getDate() &&
      month === today.getMonth() &&
      year === today.getFullYear();
    html += `<div class="cal-day ${isToday ? "today" : ""}">${d}</div>`;
  }

  const totalCells = firstDay + daysInMonth;
  const nextCells = (7 - (totalCells % 7)) % 7;
  for (let n = 1; n <= nextCells; n++) {
    html += `<div class="cal-day muted">${n}</div>`;
  }

  grid.innerHTML = html;
}

function changeMonth(delta) {
  calDate = new Date(calDate.getFullYear(), calDate.getMonth() + delta, 1);
  renderCalendar();
}
renderCalendar();

// ==========================================================
// 3. TELEMETRY, 4 NEON RINGS, TASKS & EMAILS UPDATER
// ==========================================================
const CIRCUMFERENCE = 201; // 2 * pi * 32

function setRingProgress(id, percent) {
  const circle = document.getElementById(id);
  if (!circle) return;
  const clamped = Math.max(0, Math.min(100, percent));
  const offset = CIRCUMFERENCE - (clamped / 100) * CIRCUMFERENCE;
  circle.style.strokeDashoffset = offset;
}

function renderTasks(tasks) {
  const container = document.getElementById("tasks-list");
  if (!container || !tasks) return;
  container.innerHTML = tasks
    .map(
      (t) => `
    <div class="task-row ${t.done ? "done" : ""}" onclick="toggleTask(${t.id})">
      <div class="task-left">
        <div class="task-check">${t.done ? "✓" : ""}</div>
        <span class="task-title">${escapeHtml(t.title)}</span>
      </div>
      <span class="task-due">${escapeHtml(t.due)}</span>
    </div>`
    )
    .join("");
}

function renderEmails(emails) {
  const container = document.getElementById("emails-list");
  if (!container || !emails) return;
  const unreadCount = emails.filter((e) => e.unread).length;
  document.getElementById("unread-count-label").innerHTML = `Unread (${unreadCount}) &#8250;`;

  container.innerHTML = emails
    .map(
      (e, i) => `
    <div class="email-row" data-idx="${i}">
      <div class="email-left">
        <span class="email-dot ${e.unread ? "" : "read"}"></span>
        <div>
          <div class="email-sender">${escapeHtml(e.sender)}</div>
          <div class="email-subj">${escapeHtml(e.subject)}</div>
        </div>
      </div>
      <span class="email-time">${escapeHtml(e.time)}</span>
    </div>`
    )
    .join("");
  currentEmails = emails;
}

let currentEmails = [];
document.getElementById("emails-list").addEventListener("click", (ev) => {
  const row = ev.target.closest(".email-row");
  if (!row) return;
  const e = currentEmails[Number(row.dataset.idx)];
  if (e) readSingleEmail(e.sender, e.subject, e.snippet || "");
});

function readSingleEmail(sender, subject, snippet) {
  const msg = `Email from ${sender} regarding ${subject}. ${snippet}`;
  liveSubtitle.textContent = msg;
  appendMessage("tony", msg);
  speakWithBrowserFallback(msg);
}

async function toggleTask(id) {
  try {
    const res = await fetch("/api/tasks/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id }),
    });
    const data = await res.json();
    renderTasks(data.tasks);
  } catch (e) {}
}

let telemetryBusy = false;
async function refreshTelemetry() {
  if (telemetryBusy) return;
  telemetryBusy = true;
  try {
    const res = await fetch("/api/telemetry");
    const t = await res.json();

    // Top-right taskbar performance pills
    document.getElementById("top-cpu").textContent = `${t.cpu_percent}%`;
    document.getElementById("top-ram-avail").textContent = `${t.ram_available_gb} GB`;
    document.getElementById("top-gpu").textContent = `${t.gpu_percent}%`;
    document.getElementById("top-disk").textContent = `${t.disk_percent}%`;
    document.getElementById("top-net").textContent = `${t.net_mbps} Mbps`;

    // Bottom-left 4 Circular Neon Ring Gauges
    document.getElementById("gauge-cpu").textContent = `${Math.round(t.cpu_percent)}%`;
    document.getElementById("gauge-ram").textContent = `${Math.round(t.ram_percent)}%`;
    document.getElementById("gauge-disk").textContent = `${Math.round(t.disk_percent)}%`;
    document.getElementById("gauge-core").textContent = `${t.health_score}%`;

    setRingProgress("ring-cpu", t.cpu_percent);
    setRingProgress("ring-ram", t.ram_percent);
    setRingProgress("ring-disk", t.disk_percent);
    setRingProgress("ring-core", t.health_score);

    if (t.tasks) renderTasks(t.tasks);
    if (t.emails) renderEmails(t.emails);
  } catch (e) {
  } finally {
    telemetryBusy = false;
  }
}
setInterval(refreshTelemetry, 2000);
refreshTelemetry();

function switchRightTab(tab) {
  ["tasks", "apps", "chat"].forEach((k) => {
    document.getElementById(`tab-${k}`).classList.toggle("active", k === tab);
    document.getElementById(`pane-${k}`).classList.toggle("active", k === tab);
  });
  const titles = { tasks: "Tasks", apps: "System Apps", chat: "Neural Chat" };
  document.getElementById("right-top-title").textContent = titles[tab];
}

// ==========================================================
// 4. CENTER HOLOGRAPHIC SPHERE & SEGMENTED SCI-FI RINGS
// ==========================================================
const coreCanvas = document.getElementById("core-canvas");
const cCtx = coreCanvas.getContext("2d");

const sphereDots = [];
const NUM_DOTS = 420;
const SPHERE_R = 132;

for (let i = 0; i < NUM_DOTS; i++) {
  const phi = Math.acos(-1 + (2 * i) / NUM_DOTS);
  const theta = Math.sqrt(NUM_DOTS * Math.PI) * phi;
  sphereDots.push({
    x: SPHERE_R * Math.cos(theta) * Math.sin(phi),
    y: SPHERE_R * Math.sin(theta) * Math.sin(phi),
    z: SPHERE_R * Math.cos(phi),
  });
}

let rotAngle = 0;

function renderCoreHud() {
  cCtx.clearRect(0, 0, coreCanvas.width, coreCanvas.height);
  const cx = coreCanvas.width / 2;
  const cy = coreCanvas.height / 2;

  rotAngle += isSpeaking ? 0.018 : isListening ? 0.014 : 0.005;
  const pulse = isSpeaking
    ? 1 + Math.sin(Date.now() * 0.015) * 0.045
    : 1 + Math.sin(Date.now() * 0.003) * 0.012;

  // 1. Outer fine circle & cardinal triangles
  cCtx.save();
  cCtx.translate(cx, cy);
  cCtx.beginPath();
  cCtx.arc(0, 0, 232, 0, Math.PI * 2);
  cCtx.strokeStyle = "rgba(0, 229, 255, 0.22)";
  cCtx.lineWidth = 1;
  cCtx.stroke();

  // Outer radial tick marks
  for (let i = 0; i < 120; i++) {
    const ang = (i * Math.PI * 2) / 120 + rotAngle * 0.2;
    const r1 = 212;
    const r2 = i % 5 === 0 ? 222 : 216;
    cCtx.beginPath();
    cCtx.moveTo(Math.cos(ang) * r1, Math.sin(ang) * r1);
    cCtx.lineTo(Math.cos(ang) * r2, Math.sin(ang) * r2);
    cCtx.strokeStyle =
      i % 5 === 0 ? "rgba(0, 229, 255, 0.65)" : "rgba(0, 229, 255, 0.25)";
    cCtx.lineWidth = i % 5 === 0 ? 1.6 : 1;
    cCtx.stroke();
  }

  // 2. Rotating Segmented Neon Cyan Tech Arcs
  const arcSegments = [
    { start: -0.7, end: 0.7, r: 192, w: 6, speed: 0.4, color: "rgba(0, 229, 255, 0.85)" },
    { start: 1.1, end: 2.0, r: 192, w: 6, speed: 0.4, color: "rgba(0, 229, 255, 0.85)" },
    { start: 2.4, end: 3.8, r: 192, w: 6, speed: 0.4, color: "rgba(0, 229, 255, 0.85)" },
    { start: 0.2, end: 1.4, r: 174, w: 3, speed: -0.6, color: "rgba(0, 160, 255, 0.7)" },
    { start: 2.1, end: 3.3, r: 174, w: 3, speed: -0.6, color: "rgba(0, 160, 255, 0.7)" },
    { start: 3.9, end: 5.2, r: 174, w: 3, speed: -0.6, color: "rgba(0, 160, 255, 0.7)" },
  ];

  arcSegments.forEach((seg) => {
    cCtx.save();
    cCtx.rotate(rotAngle * seg.speed);
    cCtx.beginPath();
    cCtx.arc(0, 0, seg.r * pulse, seg.start, seg.end);
    cCtx.strokeStyle = seg.color;
    cCtx.lineWidth = seg.w;
    cCtx.shadowColor = "#00e5ff";
    cCtx.shadowBlur = 12;
    cCtx.stroke();
    cCtx.restore();
  });

  // 3. Glowing Side Brackets around the Sphere (Matching Reference Image)
  [-1, 1].forEach((dir) => {
    cCtx.save();
    const bAngle = dir === 1 ? 0 : Math.PI;
    cCtx.beginPath();
    cCtx.arc(0, 0, 152 * pulse, bAngle - 0.35, bAngle + 0.35);
    cCtx.strokeStyle = "#ffffff";
    cCtx.lineWidth = 4.5;
    cCtx.shadowColor = "#00e5ff";
    cCtx.shadowBlur = 18;
    cCtx.stroke();
    cCtx.restore();
  });

  cCtx.restore();

  // 4. Inner Sphere Radial Glow
  const sphereGrad = cCtx.createRadialGradient(cx, cy, 20, cx, cy, SPHERE_R * 1.15);
  sphereGrad.addColorStop(0, "rgba(0, 110, 255, 0.28)");
  sphereGrad.addColorStop(0.75, "rgba(0, 200, 255, 0.18)");
  sphereGrad.addColorStop(1, "transparent");
  cCtx.fillStyle = sphereGrad;
  cCtx.beginPath();
  cCtx.arc(cx, cy, SPHERE_R * 1.15 * pulse, 0, Math.PI * 2);
  cCtx.fill();

  // 5. 3D Rotating Sapphire/Cyan Particle Sphere
  const cosA = Math.cos(rotAngle);
  const sinA = Math.sin(rotAngle);

  sphereDots.forEach((p) => {
    const rx = p.x * cosA - p.z * sinA;
    const rz = p.z * cosA + p.x * sinA;
    const ry = p.y;

    const perspective = 340 / (340 + rz);
    const sx = cx + rx * perspective * pulse;
    const sy = cy + ry * perspective * pulse;
    const alpha = Math.max(0.12, (rz + SPHERE_R) / (2 * SPHERE_R));

    cCtx.beginPath();
    cCtx.arc(sx, sy, 1.75 * perspective, 0, Math.PI * 2);
    cCtx.fillStyle = `rgba(0, 229, 255, ${alpha * 0.9})`;
    cCtx.fill();
  });

  // 6. Bottom Sphere Rim Lens Flare (Signature glow from reference image)
  const flareGrad = cCtx.createRadialGradient(
    cx,
    cy + SPHERE_R * 0.95,
    2,
    cx,
    cy + SPHERE_R * 0.95,
    65
  );
  flareGrad.addColorStop(0, "rgba(255, 255, 255, 0.95)");
  flareGrad.addColorStop(0.35, "rgba(0, 229, 255, 0.65)");
  flareGrad.addColorStop(1, "transparent");
  cCtx.fillStyle = flareGrad;
  cCtx.beginPath();
  cCtx.ellipse(cx, cy + SPHERE_R * 0.95, 65, 18, 0, 0, Math.PI * 2);
  cCtx.fill();

  requestAnimationFrame(renderCoreHud);
}
renderCoreHud();

// ==========================================================
// 5. SYMMETRICAL PILL WAVEFORM VISUALIZER (Left & Right of Mic)
// ==========================================================
const waveLeft = document.getElementById("wave-left");
const waveRight = document.getElementById("wave-right");
const wlCtx = waveLeft.getContext("2d");
const wrCtx = waveRight.getContext("2d");

function drawHalfWave(ctx, w, h, mirror) {
  ctx.clearRect(0, 0, w, h);
  const numBars = 28;
  const barW = 3;
  const gap = 3.5;
  const cy = h / 2;

  // Horizontal center line
  ctx.beginPath();
  ctx.moveTo(0, cy);
  ctx.lineTo(w, cy);
  ctx.strokeStyle = "rgba(0, 229, 255, 0.28)";
  ctx.lineWidth = 1;
  ctx.stroke();

  for (let i = 0; i < numBars; i++) {
    const norm = 1 - Math.abs(i - numBars / 2) / (numBars / 2);
    let amp = 4;
    if (isSpeaking) {
      amp =
        (Math.abs(Math.sin(Date.now() * 0.014 + i * 0.55)) * 28 + 6) * norm;
    } else if (isListening) {
      amp =
        (Math.abs(Math.sin(Date.now() * 0.01 + i * 0.4)) * 20 + 5) * norm;
    } else {
      amp = (Math.abs(Math.sin(Date.now() * 0.003 + i * 0.35)) * 8 + 3) * norm;
    }

    const x = mirror
      ? w - (i * (barW + gap) + 8)
      : i * (barW + gap) + 8;

    ctx.fillStyle = isListening ? "#ff3355" : "#00e5ff";
    ctx.shadowColor = isListening ? "#ff3355" : "#00e5ff";
    ctx.shadowBlur = 6;
    ctx.fillRect(x, cy - amp / 2, barW, Math.max(3, amp));
  }
  ctx.shadowBlur = 0;
}

function animateWaves() {
  drawHalfWave(wlCtx, waveLeft.width, waveLeft.height, false);
  drawHalfWave(wrCtx, waveRight.width, waveRight.height, true);
  requestAnimationFrame(animateWaves);
}
animateWaves();

// ==========================================================
// 6. BOTTOM PLANETARY WIREFRAME HORIZON GRID
// ==========================================================
const horizonCanvas = document.getElementById("horizon-canvas");
const hCtx = horizonCanvas.getContext("2d");

function drawHorizonGrid() {
  hCtx.clearRect(0, 0, horizonCanvas.width, horizonCanvas.height);
  const cx = horizonCanvas.width / 2;
  const cy = 620;

  hCtx.strokeStyle = "rgba(0, 210, 255, 0.22)";
  hCtx.lineWidth = 1;

  // Curved latitude arcs
  for (let r = 440; r <= 590; r += 22) {
    hCtx.beginPath();
    hCtx.arc(cx, cy, r, Math.PI * 1.15, Math.PI * 1.85);
    hCtx.stroke();
  }

  // Radial longitude lines
  for (let a = -0.35; a <= 0.35; a += 0.05) {
    const ang = -Math.PI / 2 + a;
    hCtx.beginPath();
    hCtx.moveTo(cx + Math.cos(ang) * 430, cy + Math.sin(ang) * 430);
    hCtx.lineTo(cx + Math.cos(ang) * 595, cy + Math.sin(ang) * 595);
    hCtx.stroke();
  }
}
drawHorizonGrid();

// ==========================================================
// 7. CHAT, COMMANDS & BILINGUAL VOICE RECOGNITION
// ==========================================================
function appendMessage(role, text) {
  if (!chatHistory) return;
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  chatHistory.appendChild(div);
  chatHistory.scrollTop = chatHistory.scrollHeight;
}

async function sendQuery(text) {
  if (!text.trim()) return;
  appendMessage("user", text);
  liveSubtitle.textContent = `"${text}"`;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    appendMessage("tony", data.reply);
    liveSubtitle.textContent = data.reply;
    playTonyVoice(data.audio, data.reply);
    refreshTelemetry();
  } catch (err) {
    const errMsg = "Connection lost to local backend, Sir.";
    liveSubtitle.textContent = errMsg;
    speakWithBrowserFallback(errMsg);
  }
}

function triggerQuickCommand(cmd) {
  sendQuery(cmd);
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const val = chatInput.value;
  chatInput.value = "";
  sendQuery(val);
});

const SpeechRecognition =
  window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;

if (SpeechRecognition) {
  recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  recognition.continuous = false;

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add("listening");
    liveSubtitle.textContent = "Listening, Sir...";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    sendQuery(transcript);
  };

  recognition.onerror = (event) => {
    isListening = false;
    micBtn.classList.remove("listening");
    if (event.error === "not-allowed" || event.error === "service-not-allowed") {
      liveSubtitle.textContent = "Microphone access is blocked, Sir.";
    } else if (event.error !== "no-speech" && event.error !== "aborted") {
      liveSubtitle.textContent = `Voice recognition error: ${event.error}`;
    }
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove("listening");
  };
}

function toggleMic() {
  if (!recognition) {
    alert("Voice recognition requires Microsoft Edge or Google Chrome.");
    return;
  }
  if (isListening) {
    recognition.stop();
  } else {
    // Don't let the mic hear T.O.N.Y.'s own voice
    if (currentAudio) { currentAudio.pause(); currentAudio = null; }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    isSpeaking = false;
    try { recognition.start(); } catch (e) {}
  }
}

// Startup Greeting
window.addEventListener("DOMContentLoaded", async () => {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.getVoices();
  }
  try {
    const res = await fetch("/api/greet");
    const data = await res.json();
    appendMessage("tony", data.reply);
    liveSubtitle.textContent = data.reply;
    playTonyVoice(data.audio, data.reply);
  } catch (e) {
    liveSubtitle.textContent = "Speak. Plan. Create. Achieve.";
  }
});
