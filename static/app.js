const errorToast = document.getElementById("error-toast");
const toastMsg = document.getElementById("toast-msg");
const toastCloseBtn = document.getElementById("toast-close-btn");
const bootLoader = document.getElementById("boot-loader");

const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");

const authTabLogin = document.getElementById("auth-tab-login");
const authTabRegister = document.getElementById("auth-tab-register");
const authUsername = document.getElementById("auth-username");
const authUsernameHint = document.getElementById("auth-username-hint");
const authPin = document.getElementById("auth-pin");
const togglePwBtn = document.getElementById("toggle-pw-btn");
const eyeOpenIcon = document.getElementById("eye-open-icon");
const eyeClosedIcon = document.getElementById("eye-closed-icon");
const pwStrengthBox = document.getElementById("pw-strength-box");
const pwStrengthLabel = document.getElementById("pw-strength-label");
const authSubmitBtn = document.getElementById("auth-submit-btn");

const profileName = document.getElementById("profile-name");
const profileIdEl = document.getElementById("profile-id");
const copyIdBtn = document.getElementById("copy-id-btn");
const copyIdLabel = document.getElementById("copy-id-label");
const editNameBtn = document.getElementById("edit-name-btn");
const settingsToggleBtn = document.getElementById("settings-toggle-btn");
const logoutBtn = document.getElementById("logout-btn");

const editNameBar = document.getElementById("edit-name-bar");
const usernameCooldownNote = document.getElementById("username-cooldown-note");
const editNameInput = document.getElementById("edit-name-input");
const saveNameBtn = document.getElementById("save-name-btn");
const cancelNameBtn = document.getElementById("cancel-name-btn");

const settingsDrawer = document.getElementById("settings-drawer");
const mySpeakSelect = document.getElementById("my-speak-lang");
const myListenSelect = document.getElementById("my-listen-lang");
const mySwapBtn = document.getElementById("my-swap-btn");
const smartCleanupToggle = document.getElementById("smart-cleanup-toggle");
const aiLimitsText = document.getElementById("ai-limits-text");

const addContactInput = document.getElementById("add-contact-input");
const searchSpinner = document.getElementById("search-spinner");
const searchClearBtn = document.getElementById("search-clear-btn");
const searchResults = document.getElementById("search-results");
const sideTabContacts = document.getElementById("side-tab-contacts");
const sideTabCalls = document.getElementById("side-tab-calls");
const sideTabRequests = document.getElementById("side-tab-requests");
const requestsBadge = document.getElementById("requests-badge");
const contactsList = document.getElementById("contacts-list");
const callsList = document.getElementById("calls-list");
const requestsList = document.getElementById("requests-list");

const stageIdle = document.getElementById("stage-idle");
const stageOutgoing = document.getElementById("stage-outgoing");
const stageIncoming = document.getElementById("stage-incoming");
const stageCall = document.getElementById("stage-call");

const soloTargetSelect = document.getElementById("solo-target-lang");
const soloStartBtn = document.getElementById("solo-start-btn");
const idleLangSummary = document.getElementById("idle-lang-summary");
const idleOpenSettingsBtn = document.getElementById("idle-open-settings-btn");
const drawerSoloLang = document.getElementById("drawer-solo-lang");
const drawerSoloBtn = document.getElementById("drawer-solo-btn");

const outgoingAvatar = document.getElementById("outgoing-avatar");
const outgoingName = document.getElementById("outgoing-name");
const outgoingMeta = document.getElementById("outgoing-meta");
const cancelCallBtn = document.getElementById("cancel-call-btn");

const incomingAvatar = document.getElementById("incoming-avatar");
const incomingName = document.getElementById("incoming-name");
const incomingMeta = document.getElementById("incoming-meta");
const acceptCallBtn = document.getElementById("accept-call-btn");
const declineCallBtn = document.getElementById("decline-call-btn");

const callPeerAvatar = document.getElementById("call-peer-avatar");
const callPeerName = document.getElementById("call-peer-name");
const callPeerMeta = document.getElementById("call-peer-meta");
const callTimerEl = document.getElementById("call-timer");
const callLangBtn = document.getElementById("call-lang-btn");
const callLangDrawer = document.getElementById("call-lang-drawer");
const callSpeakSelect = document.getElementById("call-speak-lang");
const callListenSelect = document.getElementById("call-listen-lang");
const callSwapBtn = document.getElementById("call-swap-btn");
const callCleanupToggle = document.getElementById("call-cleanup-toggle");
const turnStatusBar = document.getElementById("turn-status-bar");
const turnStatusText = document.getElementById("turn-status-text");
const muteBtn = document.getElementById("mute-btn");
const muteIconOn = document.getElementById("mute-icon-on");
const muteIconOff = document.getElementById("mute-icon-off");
const muteLabel = document.getElementById("mute-label");
const endCallBtn = document.getElementById("end-call-btn");
const endCallLabel = document.getElementById("end-call-label");
const micMeter = document.getElementById("mic-meter");
const micWave = document.getElementById("mic-wave");
const speakerWave = document.getElementById("speaker-wave");
const volumeSlider = document.getElementById("volume-slider");
const volumeValue = document.getElementById("volume-value");
const transcriptLog = document.getElementById("transcript-log");
const clearBtn = document.getElementById("clear-btn");
const connStatus = document.getElementById("conn-status");
const connStatusText = document.getElementById("conn-status-text");
const aiLimitsCard = document.getElementById("ai-limits-card");
const aiLimitsBar = document.getElementById("ai-limits-bar");
const authBox = document.getElementById("auth-box");
const navSigninBtn = document.getElementById("nav-signin-btn");
const navGetStartedBtn = document.getElementById("nav-getstarted-btn");
const heroStartBtn = document.getElementById("hero-start-btn");
const footerStartBtn = document.getElementById("footer-start-btn");
const footerSigninBtn = document.getElementById("footer-signin-btn");
const landingLangsGrid = document.getElementById("landing-langs-grid");
const toggleLangsBtn = document.getElementById("toggle-langs-btn");
const demoAvatar = document.getElementById("demo-avatar");
const demoPeerName = document.getElementById("demo-peer-name");
const demoLangPair = document.getElementById("demo-lang-pair");
const demoSrcLabel = document.getElementById("demo-src-label");
const demoSrcText = document.getElementById("demo-src-text");
const demoSrcSub = document.getElementById("demo-src-sub");
const demoDstLabel = document.getElementById("demo-dst-label");
const demoDstText = document.getElementById("demo-dst-text");
const demoDstSub = document.getElementById("demo-dst-sub");
const myVoiceSelect = document.getElementById("my-voice-select");
const myVoicePreviewBtn = document.getElementById("my-voice-preview-btn");
const micSelect = document.getElementById("mic-select");
const micTestBtn = document.getElementById("mic-test-btn");
const micTestWrap = document.getElementById("mic-test-wrap");
const micTestMeter = document.getElementById("mic-test-meter");
const micTestStatus = document.getElementById("mic-test-status");
const callVoiceSelect = document.getElementById("call-voice-select");
const callVoicePreviewBtn = document.getElementById("call-voice-preview-btn");
const callMicSelect = document.getElementById("call-mic-select");
const sideLangQuickBtn = document.getElementById("side-lang-quick-btn");
const sideLangSummary = document.getElementById("side-lang-summary");
const idleSpeakSelect = document.getElementById("idle-speak-lang");
const idleListenSelect = document.getElementById("idle-listen-lang");
const idleSwapBtn = document.getElementById("idle-swap-btn");

function t(key, vars) {
  return window.VB_I18N ? window.VB_I18N.t(key, vars) : key;
}

const MIC_STORAGE_KEY = "vb_mic_device";
let selectedMicId = (() => {
  try { return localStorage.getItem(MIC_STORAGE_KEY) || ""; } catch (_) { return ""; }
})();
let defaultVoiceName = "Kore";
let previewAudio = null;
let previewUrl = null;
let previewActiveBtn = null;
let micTestStream = null;
let micTestCtx = null;
let micTestRaf = 0;
let micWatchdogTimer = 0;
let micFramesSeen = 0;
let micAutoRetried = false;
let captureWorkletCtx = null;
let captureWorkletPromise = null;
let wsPingTimer = 0;
let lastPongAt = 0;
let pendingPingAt = 0;
let peerReconnecting = false;
let callSocketReconnecting = false;
let resumeCheckTimer = 0;
let translatorState = "ready";
let translatorDetail = "";
let micReacquiring = false;
let callWakeLock = null;

let landingLanguages = [];
let showAllLandingLangs = false;

const DEMO_PRESETS = {
  "ur-en": {
    avatar: "AR",
    peer: "@ahmed",
    pair: "Speaking Urdu · Hearing English",
    srcLabel: "You spoke (Urdu)",
    srcText: "Assalam-o-Alaikum, kya aap call par aawaaz saaf sun rahe hain?",
    srcSub: "Heard as: Hello, can you hear my voice clearly on the call?",
    dstLabel: "@ahmed spoke (English)",
    dstText: "Yes, crystal clear! Ready to go over the project timeline whenever you are.",
    dstSub: "Original: Yes, crystal clear! Ready to review the project timeline.",
  },
  "es-ja": {
    avatar: "KT",
    peer: "@kenji",
    pair: "Speaking Spanish · Hearing Japanese",
    srcLabel: "You spoke (Spanish)",
    srcText: "Hola Kenji, puedes enviarme la direccion exacta antes de las cinco?",
    srcSub: "Heard as: こんにちは健二さん、5時前に正確な住所を送ってもらえますか？",
    dstLabel: "@kenji spoke (Japanese)",
    dstText: "Claro, acabo de enviarte la ubicacion exacta y las indicaciones para llegar.",
    dstSub: "Original: はい、今ちょうど正確な場所と行き方を送りました。",
  },
  "ar-fr": {
    avatar: "CL",
    peer: "@claire",
    pair: "Speaking Arabic · Hearing French",
    srcLabel: "You spoke (Arabic)",
    srcText: "مرحبا كلير، هل وصلت طلبية المتجر اليوم في الموعد المحدد؟",
    srcSub: "Heard as: Bonjour Claire, est-ce que la commande est bien arrivée aujourd'hui ?",
    dstLabel: "@claire spoke (French)",
    dstText: "نعم وصلت قبل الظهر بقليل، وكل القطع مطابقة تماما للقائمة.",
    dstSub: "Original: Oui, elle est arrivée juste avant midi et tout est conforme.",
  },
  "zh-de": {
    avatar: "LK",
    peer: "@lukas",
    pair: "Speaking Mandarin · Hearing German",
    srcLabel: "You spoke (Chinese)",
    srcText: "你好卢卡斯，我们把明天的设计评审改到上午十点可以吗？",
    srcSub: "Heard as: Hallo Lukas, können wir das Design-Review morgen auf 10 Uhr legen?",
    dstLabel: "@lukas spoke (German)",
    dstText: "完全可以，我已经把明天上午十点的日历邀请发给你了。",
    dstSub: "Original: Das passt perfekt, ich habe die Einladung für 10 Uhr verschickt.",
  },
};

function renderLandingLanguages() {
  if (!landingLangsGrid) return;
  landingLangsGrid.innerHTML = "";
  const autoChip = document.createElement("span");
  autoChip.className = "lang-chip is-auto";
  autoChip.textContent = t("auto_detect");
  landingLangsGrid.appendChild(autoChip);

  const visible = showAllLandingLangs ? landingLanguages : landingLanguages.slice(0, 14);
  for (const lang of visible) {
    const chip = document.createElement("span");
    chip.className = "lang-chip";
    chip.textContent = lang.name;
    landingLangsGrid.appendChild(chip);
  }
  if (toggleLangsBtn) {
    const total = landingLanguages.length;
    toggleLangsBtn.hidden = total <= 14;
    toggleLangsBtn.textContent = showAllLandingLangs
      ? t("langs_show_less")
      : t("langs_show_all", { n: total });
  }
}

const MIC_BAR_WEIGHTS = [0.38, 0.56, 0.78, 0.96, 1.0, 0.82, 0.65, 0.92, 1.0, 0.74, 0.52, 0.36];
const SPK_BAR_WEIGHTS = [0.45, 0.78, 1.0, 0.88, 0.64, 0.42];
const PHONE_ICON_SVG = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.11 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/></svg>`;

function formatLangName(code) {
  if (!code || code === "auto") return t("auto_detect");
  return languageNames[code] || code;
}

let lastConnState = "connecting";
let lastConnKey = "conn_connecting";

function setConnStatus(state, labelKey) {
  lastConnState = state;
  lastConnKey = labelKey || "conn_connecting";
  if (connStatus) connStatus.dataset.state = state;
  if (connStatusText) connStatusText.textContent = t(lastConnKey);
}

function setMuteUi(muted) {
  muteBtn.classList.toggle("is-muted", muted);
  const label = muted ? t("muted") : t("mute");
  if (muteLabel) muteLabel.textContent = label;
  else muteBtn.textContent = label;
  muteBtn.setAttribute("aria-label", label);
  muteBtn.setAttribute("title", `${label} (M)`);
  if (muteIconOn) muteIconOn.style.display = muted ? "none" : "block";
  if (muteIconOff) muteIconOff.style.display = muted ? "block" : "none";
  if (muted) animateWave(micWave, 0);
}

function setEndCallText(text) {
  if (endCallLabel) endCallLabel.textContent = text;
  else endCallBtn.textContent = text;
}

function animateWave(waveEl, level, weights = MIC_BAR_WEIGHTS) {
  if (!waveEl) return;
  const clamped = Math.max(0, Math.min(1, level || 0));
  waveEl.classList.toggle("active", clamped > 0.03);
  const bars = waveEl.children;
  for (let i = 0; i < bars.length; i++) {
    const w = weights[i % weights.length];
    const h = clamped > 0.03 ? Math.round(4 + clamped * w * 14) : 4;
    bars[i].style.height = `${h}px`;
  }
}

let speakerAnalyser = null;
let speakerFreqBuf = null;
let speakerRafId = 0;

function stopSpeakerWave() {
  if (speakerRafId) {
    cancelAnimationFrame(speakerRafId);
    speakerRafId = 0;
  }
  animateWave(speakerWave, 0, SPK_BAR_WEIGHTS);
}

function startSpeakerWaveLoop() {
  if (speakerRafId || !speakerAnalyser || !speakerFreqBuf) return;
  const tick = () => {
    if (!playbackCtx || !speakerAnalyser || playbackCtx.state !== "running") {
      stopSpeakerWave();
      return;
    }
    speakerAnalyser.getByteFrequencyData(speakerFreqBuf);
    let sum = 0;
    const bins = Math.min(speakerFreqBuf.length, 28);
    for (let i = 0; i < bins; i++) sum += speakerFreqBuf[i];
    const avg = bins ? sum / (bins * 255) : 0;
    const level = Math.min(1, avg * 2.4);
    animateWave(speakerWave, level, SPK_BAR_WEIGHTS);
    if (playbackCtx.currentTime < (typeof nextPlayTime === "number" ? nextPlayTime + 0.12 : 0) || level > 0.02) {
      speakerRafId = requestAnimationFrame(tick);
    } else {
      stopSpeakerWave();
    }
  };
  speakerRafId = requestAnimationFrame(tick);
}

function createEmptyState(iconSvg, title, sub) {
  const wrap = document.createElement("div");
  wrap.className = "empty-state";
  const icon = document.createElement("div");
  icon.className = "empty-state-icon";
  icon.innerHTML = iconSvg;
  const titleEl = document.createElement("div");
  titleEl.className = "empty-state-title";
  titleEl.textContent = title;
  const subEl = document.createElement("div");
  subEl.className = "empty-state-sub";
  subEl.textContent = sub;
  wrap.append(icon, titleEl, subEl);
  return wrap;
}

function showChatEmpty() {
  if (!transcriptLog || transcriptLog.querySelector(".bubble")) return;
  transcriptLog.innerHTML = "";
  const box = document.createElement("div");
  box.className = "chat-empty";
  box.innerHTML = `
    <div class="chat-empty-icon">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z"/>
        <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
        <line x1="12" y1="19" x2="12" y2="22"/>
      </svg>
    </div>
    <div class="chat-empty-title"></div>
    <div class="chat-empty-sub"></div>
  `;
  box.querySelector(".chat-empty-title").textContent = inSolo ? t("chat_empty_solo") : t("chat_empty_call");
  box.querySelector(".chat-empty-sub").textContent = inSolo ? t("chat_empty_solo_sub") : t("chat_empty_call_sub");
  transcriptLog.appendChild(box);
}

const SESSION_KEY = "vb_session";
const DEBUG = new URLSearchParams(location.search).has("debug");
const RAW_MIC = new URLSearchParams(location.search).has("rawmic");

let authMode = "login";
let currentUser = null;
let authToken = null;
let ws = null;
let reconnectTimer = null;
let reconnectAttempts = 0;
let peerName = "Peer";
let floorHolder = null; // username who currently has the floor (turn-taking), or null
const utts = new Map(); // utt id -> { who, el, chip, main, sub, meta, stage, ... }
let activeCallId = null;
let pendingCallId = null;
let inSolo = false;
let languageNames = {};
let searchTimer = null;
let cachedContacts = [];
let lastRequests = { incoming: [], outgoing: [] };
let lastCallHistory = [];
let cachedVoices = [];

let captureCtx = null;
let playbackCtx = null;
let gainNode = null;
let mediaStream = null;
let workletNode = null;
let isMuted = false;
let nextPlayTime = 0;
let activeSources = [];
let ringInterval = null;
let callTimerInterval = null;
let callStartTime = 0;
let toastTimer = null;

function showToast(msg, variant = "error") {
  errorToast.dataset.variant = variant;
  if (toastMsg) toastMsg.textContent = msg;
  errorToast.hidden = false;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    errorToast.hidden = true;
  }, variant === "error" ? 4500 : 2800);
}

function showError(msg) {
  showToast(msg, "error");
}

function clearError() {
  if (toastMsg) toastMsg.textContent = "";
  errorToast.hidden = true;
  if (toastTimer) {
    clearTimeout(toastTimer);
    toastTimer = null;
  }
}

if (toastCloseBtn) {
  toastCloseBtn.addEventListener("click", clearError);
}

function saveSession() {
  if (authToken && currentUser) {
    localStorage.setItem(SESSION_KEY, JSON.stringify({ token: authToken, user: currentUser }));
  }
}

// Authenticated fetch. A 401 signs the user out.
async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
  const res = await fetch(path, {
    ...options,
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });
  if (res.status === 401 && authToken) {
    signOut(t("err_session_exp"));
  }
  return res;
}

function signOut(message) {
  localStorage.removeItem(SESSION_KEY);
  authToken = null;
  currentUser = null;
  clearTimeout(reconnectTimer);
  if (ws) {
    ws.onclose = null;
    ws.close();
    ws = null;
  }
  stopRingtone();
  stopCallTimer();
  stopMicTest();
  stopVoicePreview();
  stopMicCapture();
  resetTurns();
  activeCallId = null;
  pendingCallId = null;
  inSolo = false;
  appView.hidden = true;
  authView.hidden = false;
  document.body.classList.remove("in-call");
  window.scrollTo(0, 0);
  if (message) showError(message);
}

function getInitials(name) {
  const parts = (name || "?").trim().split(/\s+/);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return (parts[0] || "?").slice(0, 2).toUpperCase();
}

function startCallTimer() {
  stopCallTimer();
  callStartTime = Date.now();
  callTimerEl.textContent = "00:00";
  callTimerEl.hidden = false;
  callTimerInterval = setInterval(() => {
    const secs = Math.floor((Date.now() - callStartTime) / 1000);
    const m = String(Math.floor(secs / 60)).padStart(2, "0");
    const s = String(secs % 60).padStart(2, "0");
    callTimerEl.textContent = `${m}:${s}`;
  }, 1000);
}

function stopCallTimer() {
  if (callTimerInterval) {
    clearInterval(callTimerInterval);
    callTimerInterval = null;
  }
  callTimerEl.hidden = true;
}

function showStage(stage) {
  stageIdle.hidden = stage !== "idle";
  stageOutgoing.hidden = stage !== "outgoing";
  stageIncoming.hidden = stage !== "incoming";
  stageCall.hidden = stage !== "call";
  appView.classList.toggle("mobile-in-call", stage !== "idle");
  document.body.classList.toggle("in-call", stage === "call");
}

function switchAuthTab(mode) {
  authMode = mode;
  clearError();
  const isReg = mode === "register";
  authTabLogin.classList.toggle("active", !isReg);
  authTabRegister.classList.toggle("active", isReg);
  if (authUsernameHint) authUsernameHint.hidden = !isReg;
  authPin.setAttribute("autocomplete", isReg ? "new-password" : "current-password");
  authSubmitBtn.textContent = isReg ? t("auth_tab_up") : t("auth_tab_in");
  updatePasswordStrength();
}

function setButtonLoading(btn, isLoading, loadingText) {
  if (isLoading) {
    btn.dataset.origText = btn.textContent;
    if (loadingText) btn.textContent = loadingText;
    btn.classList.add("is-loading");
    btn.disabled = true;
  } else {
    if (btn.dataset.origText) btn.textContent = btn.dataset.origText;
    btn.classList.remove("is-loading");
    btn.disabled = false;
  }
}

function updatePasswordStrength() {
  if (authMode !== "register") {
    pwStrengthBox.hidden = true;
    return;
  }
  const val = authPin.value;
  if (!val) {
    pwStrengthBox.hidden = true;
    return;
  }
  pwStrengthBox.hidden = false;

  let score = 0;
  if (val.length >= 8) score += 1;
  if (val.length >= 12) score += 1;
  if (/[a-z]/.test(val) && /[A-Z]/.test(val)) score += 1;
  if (/\d/.test(val)) score += 1;
  if (/[^a-zA-Z0-9]/.test(val)) score += 1;

  let level = 1;
  let label = t("pw_weak");
  if (val.length < 8) {
    level = 1;
    label = t("pw_short");
  } else if (score <= 2) {
    level = 2;
    label = t("pw_fair");
  } else if (score === 3) {
    level = 3;
    label = t("pw_good");
  } else {
    level = 4;
    label = t("pw_strong");
  }
  pwStrengthBox.dataset.level = String(level);
  pwStrengthLabel.textContent = label;
}

function startRingtone() {
  stopRingtone();
  const playChime = () => {
    try {
      const ctx = new AudioContext();
      const notes = [
        { freq: 587.33, delay: 0.0, dur: 0.28 },   // D5
        { freq: 783.99, delay: 0.14, dur: 0.32 },  // G5
        { freq: 987.77, delay: 0.28, dur: 0.42 },  // B5
      ];
      for (const n of notes) {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = "triangle";
        osc.frequency.value = n.freq;
        const start = ctx.currentTime + n.delay;
        g.gain.setValueAtTime(0.001, start);
        g.gain.linearRampToValueAtTime(0.09, start + 0.03);
        g.gain.exponentialRampToValueAtTime(0.001, start + n.dur);
        osc.connect(g);
        g.connect(ctx.destination);
        osc.start(start);
        osc.stop(start + n.dur + 0.02);
      }
      setTimeout(() => ctx.close(), 900);
    } catch (_) {}
    try {
      if (navigator.vibrate) {
        navigator.vibrate([350, 150, 350]);
      }
    } catch (_) {}
  };
  playChime();
  ringInterval = setInterval(playChime, 2200);
}

// Short descending "call ended" blip (two soft notes), played when a call or ring ends.
function playCallEndTone() {
  try {
    const ctx = new AudioContext();
    const notes = [
      { freq: 523.25, delay: 0.0, dur: 0.16 },  // C5
      { freq: 392.0, delay: 0.17, dur: 0.26 },  // G4
    ];
    for (const n of notes) {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = n.freq;
      const start = ctx.currentTime + n.delay;
      g.gain.setValueAtTime(0.0001, start);
      g.gain.exponentialRampToValueAtTime(0.16, start + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, start + n.dur);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(start);
      osc.stop(start + n.dur + 0.02);
    }
    setTimeout(() => ctx.close(), 800);
  } catch (_) {}
}

function stopRingtone() {
  if (ringInterval) {
    clearInterval(ringInterval);
    ringInterval = null;
  }
  try {
    if (navigator.vibrate) {
      navigator.vibrate(0);
    }
  } catch (_) {}
}

// ---- Per-phrase turn tracking -------------------------------------------------------
// Every phrase has one bubble that is updated in place as it moves through:
// listening -> transcribing/translating -> playing -> done. Both sides see the same stages.

const closedUtts = new Set();

function chipLabel(u) {
  const self = u.who === "self";
  switch (u.display) {
    case "listening":
      return t("chip_speaking");
    case "transcribing":
    case "translating":
      return t("chip_translating");
    case "playing":
      if (u.passthrough) return t("chip_live");
      return t("chip_playing");
    case "finished":
      if (u.passthrough) return t("chip_live");
      return self ? t("chip_delivered") : t("chip_heard");
    default:
      return "";
  }
}

function renderTurn(u) {
  const self = u.who === "self";
  const tgt = languageNames[u.target_lang] || u.target_lang || "";
  const src = languageNames[u.source_lang] || "";
  u.el.dataset.stage = u.display;
  u.chip.textContent = chipLabel(u);

  const time = new Date(u.startedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const lat = u.latency_ms ? ` · ${(u.latency_ms / 1000).toFixed(1)}s` : "";
  const t_dbg = u.timings;
  const dbg = DEBUG && t_dbg ? ` [stt ${t_dbg.stt_ms} · tr ${t_dbg.translate_ms} · tts ${t_dbg.tts_ms}ms]` : "";
  u.who_el.textContent = `${self ? t("you") : u.name} · ${time}${lat}${dbg}`;

  let main = "";
  let sub = "";
  let pending = false;
  if (u.passthrough) {
    main = self ? "Same language, relayed live" : "Original audio (same language)";
    pending = true;
  } else if (self) {
    main = u.original || "";
    pending = !u.original;
    if (u.translated) sub = `→ ${tgt}: ${u.translated}`;
  } else {
    main = u.translated || u.original || "";
    pending = !u.translated;
    if (u.translated && u.original) sub = `${src}: ${u.original}`;
  }

  u.main.textContent = main;
  u.main.classList.toggle("pending", pending);
  u.main.classList.toggle("typing", !main && u.display === "listening");
  u.sub.textContent = sub;
  u.sub.hidden = !sub;
  transcriptLog.scrollTop = transcriptLog.scrollHeight;
}

function createTurn(m) {
  const emptyPrompt = transcriptLog.querySelector(".chat-empty");
  if (emptyPrompt) emptyPrompt.remove();

  // Finalize any older open turn from the other speaker so replies stay strictly chronological.
  const nowMs = Date.now();
  for (const prev of [...utts.values()]) {
    if (prev.who !== m.who && nowMs - (prev.lastSeen || prev.startedAt) > 500) {
      finishTurn(prev);
    }
  }

  const el = document.createElement("div");
  el.className = `bubble ${m.who === "self" ? "self" : "remote"}`;

  const meta = document.createElement("div");
  meta.className = "bubble-meta";
  const who_el = document.createElement("span");
  const chip = document.createElement("span");
  chip.className = "stage-chip";
  meta.append(who_el, chip);

  const main = document.createElement("div");
  main.className = "bubble-main";
  const sub = document.createElement("div");
  sub.className = "bubble-orig";
  sub.hidden = true;

  el.append(meta, main, sub);
  transcriptLog.appendChild(el);

  const u = {
    id: m.utt,
    who: m.who,
    name: m.name || "Speaker",
    el, chip, main, sub, who_el,
    startedAt: nowMs,
    lastSeen: nowMs,
    display: m.stage,
    timer: null,
  };
  utts.set(m.utt, u);
  return u;
}

function finishTurn(u) {
  clearTimeout(u.timer);
  u.display = "finished";
  renderTurn(u);
  utts.delete(u.id);
  closedUtts.add(u.id);
  if (closedUtts.size > 400) closedUtts.delete(closedUtts.values().next().value);
  refreshStatus();
}

function handleTurn(m) {
  if (closedUtts.has(m.utt)) return;
  let u = utts.get(m.utt);

  if (m.stage === "dropped") {
    if (u) {
      clearTimeout(u.timer);
      u.el.remove();
      utts.delete(m.utt);
    }
    closedUtts.add(m.utt);
    refreshStatus();
    return;
  }

  if (m.stage === "partial") {
    // live words while still speaking; ignore late partials once the phrase moved on
    if (!u || (u.display !== "listening" && u.display !== "partial")) return;
    u.original = m.original;
    u.lastSeen = Date.now();
    u.display = "listening";
    renderTurn(u);
    return;
  }

  if (!u) u = createTurn(m);
  u.lastSeen = Date.now();
  if (m.original !== undefined) u.original = m.original;
  if (m.translated !== undefined) u.translated = m.translated;
  if (m.source_lang) u.source_lang = m.source_lang;
  if (m.target_lang) u.target_lang = m.target_lang;
  if (m.latency_ms) u.latency_ms = m.latency_ms;
  if (m.timings) u.timings = m.timings;
  if (m.passthrough) u.passthrough = true;
  if (m.name) u.name = m.name;

  if (m.stage === "done") {
    // The listener's audio keeps playing after the server finished sending it.
    let waitMs = 0;
    if (u.who === "remote" && playbackCtx) {
      waitMs = Math.max(0, (nextPlayTime - playbackCtx.currentTime) * 1000);
    }
    if (waitMs > 80) {
      u.display = "playing";
      renderTurn(u);
      u.timer = setTimeout(() => finishTurn(u), waitMs);
      refreshStatus();
    } else {
      finishTurn(u);
    }
    return;
  }

  u.display = m.stage;
  renderTurn(u);
  refreshStatus();
}

function isHeldByPeer() {
  return false;
}

function refreshStatus() {
  const s = {
    self: { listening: false, working: false, playing: false },
    remote: { listening: false, working: false, playing: false },
  };
  for (const u of utts.values()) {
    if (u.display === "listening") s[u.who].listening = true;
    else if (u.display === "transcribing" || u.display === "translating") s[u.who].working = true;
    else if (u.display === "playing") s[u.who].playing = true;
  }

  let text = t("status_ready");
  let state = "idle";
  let who = "";
  if (callSocketReconnecting) {
    text = t("status_reconn_call");
    state = "reconnecting";
  } else if (peerReconnecting) {
    text = t("status_reconn_peer", { name: peerName });
    state = "reconnecting";
  } else if (translatorState === "reconnecting") {
    text = translatorDetail || t("status_reconn_tr");
    state = "reconnecting";
  } else if (translatorState === "connecting") {
    text = translatorDetail || t("status_conn_tr");
    state = "working";
  } else if (translatorState === "error") {
    text = translatorDetail || t("status_err_tr");
    state = "error";
  } else if (isMuted) {
    text = t("status_muted");
    state = "muted";
  } else if (s.self.listening && s.remote.listening) {
    text = t("status_both_speaking");
    state = "listening";
    who = "both";
  } else if (s.self.listening) {
    text = t("status_you_speaking");
    state = "listening";
    who = "self";
  } else if (s.remote.listening) {
    text = t("status_peer_speaking", { name: peerName });
    state = "listening";
    who = "remote";
  } else if (s.remote.playing) {
    text = t("status_hearing", { name: peerName });
    state = "playing";
    who = "remote";
  } else if (s.self.playing) {
    text = t("status_playing_to", { name: peerName });
    state = "playing";
    who = "self";
  } else if (s.remote.working || s.self.working) {
    text = t("status_translating");
    state = "working";
    who = s.remote.working ? "remote" : "self";
  }

  const meterGroup = micMeter.closest(".meter-group");
  if (meterGroup) {
    meterGroup.classList.remove("held");
    meterGroup.classList.toggle("muted-mic", isMuted);
    meterGroup.classList.toggle("speaking", !isMuted && s.self.listening);
  }
  if (isMuted) {
    micMeter.style.width = "0%";
    animateWave(micWave, 0);
  }

  if (turnStatusBar) {
    if (turnStatusText) turnStatusText.textContent = text;
    else turnStatusBar.textContent = text;
    turnStatusBar.dataset.state = state;
    turnStatusBar.dataset.who = who;
  }
  callPeerAvatar.classList.toggle("speaking", s.remote.listening || s.remote.playing);
}

function resetTurns() {
  for (const u of utts.values()) {
    clearTimeout(u.timer);
    if (!u.original && !u.translated) u.el.remove();
    else {
      u.display = "finished";
      renderTurn(u);
    }
  }
  utts.clear();
  refreshStatus();
}

function stopPlaybackQueue() {
  for (const src of activeSources) {
    try {
      src.stop();
    } catch (_) {}
  }
  activeSources = [];
  if (playbackCtx) {
    nextPlayTime = playbackCtx.currentTime;
  }
  stopSpeakerWave();
  // Anything still "playing" is cut off now.
  for (const u of [...utts.values()]) {
    if (u.who === "remote" && u.display === "playing") finishTurn(u);
  }
}

function playPcm24k(arrayBuffer) {
  if (!playbackCtx || !gainNode) return;
  if (playbackCtx.state === "suspended") {
    playbackCtx.resume();
  }

  const pcm16 = new Int16Array(arrayBuffer);
  if (pcm16.length === 0) return;

  const float32 = new Float32Array(pcm16.length);
  for (let i = 0; i < pcm16.length; i++) {
    float32[i] = pcm16[i] / 32768;
  }

  const audioBuffer = playbackCtx.createBuffer(1, float32.length, 24000);
  audioBuffer.copyToChannel(float32, 0);

  const source = playbackCtx.createBufferSource();
  source.buffer = audioBuffer;
  source.connect(gainNode);

  const now = playbackCtx.currentTime;
  if (nextPlayTime - now > 1.8) {
    stopPlaybackQueue();
    nextPlayTime = now + 0.03;
  } else if (nextPlayTime < now) {
    nextPlayTime = now + 0.03; // small jitter buffer after an underrun
  }
  source.start(nextPlayTime);
  nextPlayTime += audioBuffer.duration;
  startSpeakerWaveLoop();

  activeSources.push(source);
  source.onended = () => {
    activeSources = activeSources.filter((s) => s !== source);
  };
}

function stopVoicePreview() {
  if (previewAudio) {
    try { previewAudio.pause(); } catch (_) {}
    previewAudio = null;
  }
  if (previewUrl) {
    URL.revokeObjectURL(previewUrl);
    previewUrl = null;
  }
  if (previewActiveBtn) {
    previewActiveBtn.classList.remove("is-loading");
    previewActiveBtn.disabled = false;
    previewActiveBtn.textContent = t("listen_btn");
    previewActiveBtn = null;
  }
}

async function playVoicePreview(voiceName, btn) {
  const wasSame = previewActiveBtn === btn && previewAudio;
  stopVoicePreview();
  if (wasSame) return;

  previewActiveBtn = btn;
  setButtonLoading(btn, true, t("loading"));
  try {
    const res = await api(`/api/voice-preview?voice=${encodeURIComponent(voiceName || defaultVoiceName)}`);
    if (!res.ok) {
      let detail = "Voice preview unavailable.";
      try {
        const j = await res.json();
        if (j && j.detail) detail = j.detail;
      } catch (_) {}
      showError(detail);
      stopVoicePreview();
      return;
    }
    const blob = await res.blob();
    if (previewActiveBtn !== btn) return;
    setButtonLoading(btn, false);
    btn.textContent = t("stop_btn");
    previewUrl = URL.createObjectURL(blob);
    previewAudio = new Audio(previewUrl);
    previewAudio.volume = volumeSlider ? Number(volumeSlider.value) / 100 : 1;
    previewAudio.onended = () => stopVoicePreview();
    previewAudio.onerror = () => {
      showError("Could not play voice preview.");
      stopVoicePreview();
    };
    await previewAudio.play();
  } catch (err) {
    showError(`Preview error: ${err.message}`);
    stopVoicePreview();
  }
}

function populateMicSelects(devices) {
  const targets = [micSelect, callMicSelect].filter(Boolean);
  if (!targets.length) return;
  const inputs = (devices || []).filter((d) => d.kind === "audioinput");
  for (const sel of targets) {
    sel.innerHTML = "";
    const defOpt = document.createElement("option");
    defOpt.value = "";
    defOpt.textContent = t("mic_default");
    sel.appendChild(defOpt);
    inputs.forEach((dev, idx) => {
      if (!dev.deviceId || dev.deviceId === "default") return;
      const opt = document.createElement("option");
      opt.value = dev.deviceId;
      opt.textContent = dev.label || `Microphone ${idx + 1}`;
      sel.appendChild(opt);
    });
    const hasSaved = [...sel.options].some((o) => o.value === selectedMicId);
    sel.value = hasSaved ? selectedMicId : "";
  }
}

async function refreshMicDevices() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
  try {
    const devs = await navigator.mediaDevices.enumerateDevices();
    populateMicSelects(devs);
  } catch (_) {}
}

function formatMicError(err) {
  const name = (err && err.name) || "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Microphone permission blocked. Allow mic access in your browser site settings.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No microphone detected. Check that your built-in mic or headset is connected.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Microphone is busy in another app. Close other audio/call apps and retry.";
  }
  return `Microphone error: ${(err && err.message) || "unavailable"}`;
}

async function openMicStream(deviceId = selectedMicId) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    throw new Error("Microphone capture is not supported in this browser (HTTPS required).");
  }
  const baseAudio = {
    echoCancellation: !RAW_MIC,
    noiseSuppression: !RAW_MIC,
    autoGainControl: !RAW_MIC,
  };
  const attempts = [];
  if (deviceId) {
    attempts.push({ ...baseAudio, deviceId: { exact: deviceId } });
  }
  attempts.push(baseAudio);
  attempts.push(true);

  let lastErr = null;
  for (const audioConstraint of attempts) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraint });
      for (const track of stream.getAudioTracks()) {
        track.enabled = true;
      }
      refreshMicDevices();
      return stream;
    } catch (err) {
      lastErr = err;
      if (err && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError")) {
        throw err;
      }
      if (deviceId && audioConstraint !== true && typeof audioConstraint === "object" && audioConstraint.deviceId) {
        selectedMicId = "";
        try { localStorage.removeItem(MIC_STORAGE_KEY); } catch (_) {}
      }
    }
  }
  throw lastErr || new Error("Could not open microphone.");
}

function stopMicTest() {
  if (micTestRaf) {
    cancelAnimationFrame(micTestRaf);
    micTestRaf = 0;
  }
  if (micTestCtx) {
    try { micTestCtx.close(); } catch (_) {}
    micTestCtx = null;
  }
  if (micTestStream) {
    for (const track of micTestStream.getTracks()) track.stop();
    micTestStream = null;
  }
  if (micTestMeter) micTestMeter.style.width = "0%";
  if (micTestBtn) micTestBtn.textContent = t("test_mic");
  if (micTestWrap) micTestWrap.hidden = true;
  if (micTestStatus) {
    micTestStatus.textContent = t("mic_speak_prompt");
    micTestStatus.classList.remove("ok", "warn");
  }
}

async function toggleMicTest() {
  if (micTestStream) {
    stopMicTest();
    return;
  }
  if (activeCallId || inSolo) {
    showToast("End or mute your active call to run a standalone mic test.", "info");
    return;
  }
  setButtonLoading(micTestBtn, true, t("loading"));
  try {
    micTestStream = await openMicStream(selectedMicId);
    micTestCtx = new AudioContext({ latencyHint: "interactive" });
    if (micTestCtx.state === "suspended") await micTestCtx.resume();
    const src = micTestCtx.createMediaStreamSource(micTestStream);
    const analyser = micTestCtx.createAnalyser();
    analyser.fftSize = 256;
    src.connect(analyser);
    const buf = new Float32Array(analyser.fftSize);
    let heardSpeech = false;
    const startedAt = performance.now();

    setButtonLoading(micTestBtn, false);
    micTestBtn.textContent = t("stop_test");
    if (micTestWrap) micTestWrap.hidden = false;

    const tick = () => {
      if (!micTestCtx || !micTestStream) return;
      analyser.getFloatTimeDomainData(buf);
      let sq = 0;
      for (let i = 0; i < buf.length; i++) sq += buf[i] * buf[i];
      const rms = Math.sqrt(sq / buf.length);
      const pct = Math.min(100, Math.round(rms * 500));
      if (micTestMeter) micTestMeter.style.width = `${pct}%`;
      if (rms > 0.015) heardSpeech = true;
      if (micTestStatus) {
        if (heardSpeech) {
          micTestStatus.textContent = t("mic_ok");
          micTestStatus.classList.add("ok");
          micTestStatus.classList.remove("warn");
        } else if (performance.now() - startedAt > 2500) {
          micTestStatus.textContent = t("mic_warn");
          micTestStatus.classList.add("warn");
        }
      }
      micTestRaf = requestAnimationFrame(tick);
    };
    micTestRaf = requestAnimationFrame(tick);
  } catch (err) {
    setButtonLoading(micTestBtn, false);
    stopMicTest();
    showError(formatMicError(err));
  }
}

async function restartMicStream() {
  if (!captureCtx) return;
  if (micWatchdogTimer) {
    clearTimeout(micWatchdogTimer);
    micWatchdogTimer = 0;
  }
  if (workletNode) {
    try { workletNode.disconnect(); } catch (_) {}
    workletNode = null;
  }
  if (captureCtx) {
    captureWorkletCtx = null;
    captureWorkletPromise = null;
    try { await captureCtx.close(); } catch (_) {}
    captureCtx = null;
  }
  if (mediaStream) {
    for (const t of mediaStream.getTracks()) t.stop();
    mediaStream = null;
  }
  await startMicCaptureOnly();
}

async function reacquireMic(reason) {
  if (micReacquiring || (!activeCallId && !inSolo)) return;
  micReacquiring = true;
  if (reason) showError(reason);
  try {
    if (micWatchdogTimer) {
      clearTimeout(micWatchdogTimer);
      micWatchdogTimer = 0;
    }
    if (workletNode) {
      try { workletNode.disconnect(); } catch (_) {}
      workletNode = null;
    }
    if (captureCtx) {
      captureWorkletCtx = null;
      captureWorkletPromise = null;
      try { await captureCtx.close(); } catch (_) {}
      captureCtx = null;
    }
    if (mediaStream) {
      for (const t of mediaStream.getTracks()) t.stop();
      mediaStream = null;
    }
    await startMicCaptureOnly();
  } catch (err) {
    showError(`Microphone error: ${formatMicError(err)}`);
  } finally {
    micReacquiring = false;
  }
}

function ensureCaptureWorklet(ctx) {
  if (!ctx || ctx.state === "closed") return Promise.reject(new Error("AudioContext closed"));
  if (captureWorkletCtx === ctx && captureWorkletPromise) {
    return captureWorkletPromise;
  }
  captureWorkletCtx = ctx;
  captureWorkletPromise = ctx.audioWorklet.addModule("/static/pcm-processor.js").catch((err) => {
    if (captureWorkletCtx === ctx) {
      captureWorkletCtx = null;
      captureWorkletPromise = null;
    }
    throw err;
  });
  return captureWorkletPromise;
}

function ensureCaptureCtx() {
  if (!captureCtx || captureCtx.state === "closed") {
    captureCtx = new AudioContext({ latencyHint: "interactive" });
    captureCtx.onstatechange = () => {
      if (captureCtx && (captureCtx.state === "suspended" || captureCtx.state === "interrupted") && (activeCallId || inSolo)) {
        captureCtx.resume().catch(() => {});
      }
    };
  }
  if (captureCtx.state === "suspended" || captureCtx.state === "interrupted") {
    try {
      captureCtx.resume().catch(() => {});
      const silentBuf = captureCtx.createBuffer(1, 1, captureCtx.sampleRate || 48000);
      const src = captureCtx.createBufferSource();
      src.buffer = silentBuf;
      src.connect(captureCtx.destination);
      src.start(0);
    } catch (_) {}
  }
  ensureCaptureWorklet(captureCtx).catch(() => {});
  return captureCtx;
}

async function startMicCaptureOnly() {
  const ctx = ensureCaptureCtx();
  const [stream] = await Promise.all([
    openMicStream(selectedMicId),
    ensureCaptureWorklet(ctx),
  ]);
  mediaStream = stream;
  const track = mediaStream.getAudioTracks()[0];
  if (track) {
    track.onended = () => {
      if (activeCallId || inSolo) {
        reacquireMic("Microphone disconnected. Reconnecting…");
      }
    };
  }
  if (ctx.state === "suspended" || ctx.state === "interrupted") {
    // Bound resume wait so non-gesture callers never stall before connecting AudioWorklet.
    await Promise.race([
      ctx.resume().catch(() => {}),
      new Promise((resolve) => setTimeout(resolve, 250)),
    ]);
  }
  const micSource = ctx.createMediaStreamSource(mediaStream);

  workletNode = new AudioWorkletNode(ctx, "pcm-capture-processor", {
    processorOptions: { targetSampleRate: 16000 },
  });

  micFramesSeen = 0;
  workletNode.port.onmessage = (event) => {
    micFramesSeen += 1;
    const { buffer, level } = event.data;
    if (isMuted) {
      micMeter.style.width = "0%";
      animateWave(micWave, 0);
      return;
    }
    const activeLevel = isHeldByPeer() ? 0 : level;
    const pct = Math.min(100, Math.round(activeLevel * 450));
    micMeter.style.width = `${pct}%`;
    animateWave(micWave, Math.min(1, activeLevel * 5));
    if (ws && ws.readyState === WebSocket.OPEN && ws.bufferedAmount < 65536) {
      ws.send(buffer);
    }
  };

  micSource.connect(workletNode);
  micWatchdogTimer = setTimeout(async () => {
    if (!captureCtx || isMuted) return;
    if (captureCtx.state === "suspended" || captureCtx.state === "interrupted") {
      try { await Promise.race([captureCtx.resume(), new Promise((r) => setTimeout(r, 250))]); } catch (_) {}
    }
    if (micFramesSeen === 0) {
      if (!micAutoRetried && (activeCallId || inSolo)) {
        micAutoRetried = true;
        reacquireMic();
      } else {
        showError("No microphone signal received. Check mic permission or switch device in Languages.");
      }
    }
  }, 1800);
}

function ensurePlaybackCtx() {
  if (!playbackCtx || playbackCtx.state === "closed") {
    playbackCtx = new AudioContext({ sampleRate: 24000, latencyHint: "interactive" });
    playbackCtx.onstatechange = () => {
      if (playbackCtx && (playbackCtx.state === "suspended" || playbackCtx.state === "interrupted") && (activeCallId || inSolo)) {
        playbackCtx.resume().catch(() => {});
      }
    };
    gainNode = playbackCtx.createGain();
    gainNode.gain.value = Number(volumeSlider.value) / 100;
    speakerAnalyser = playbackCtx.createAnalyser();
    speakerAnalyser.fftSize = 64;
    speakerFreqBuf = new Uint8Array(speakerAnalyser.frequencyBinCount);
    gainNode.connect(speakerAnalyser);
    speakerAnalyser.connect(playbackCtx.destination);
    nextPlayTime = playbackCtx.currentTime;
  }
  if (playbackCtx.state === "suspended") {
    try {
      playbackCtx.resume().catch(() => {});
      const silentBuf = playbackCtx.createBuffer(1, 1, 24000);
      const src = playbackCtx.createBufferSource();
      src.buffer = silentBuf;
      src.connect(playbackCtx.destination);
      src.start(0);
    } catch (_) {}
  }
  return playbackCtx;
}

async function startMicCapture() {
  stopMicTest();
  stopVoicePreview();
  if (workletNode && mediaStream) return;

  micAutoRetried = false;
  ensurePlaybackCtx();
  ensureCaptureCtx();
  if (playbackCtx && playbackCtx.state === "suspended") {
    try { await Promise.race([playbackCtx.resume(), new Promise((r) => setTimeout(r, 150))]); } catch (_) {}
  }
  if (playbackCtx) {
    nextPlayTime = playbackCtx.currentTime;
  }

  try {
    await startMicCaptureOnly();
  } catch (err) {
    stopMicCapture();
    throw new Error(formatMicError(err));
  }
}

function stopMicCapture() {
  if (micWatchdogTimer) {
    clearTimeout(micWatchdogTimer);
    micWatchdogTimer = 0;
  }
  if (workletNode) {
    workletNode.disconnect();
    workletNode = null;
  }
  if (captureCtx) {
    captureWorkletCtx = null;
    captureWorkletPromise = null;
    captureCtx.close();
    captureCtx = null;
  }
  if (playbackCtx) {
    stopPlaybackQueue();
    playbackCtx.close();
    playbackCtx = null;
    gainNode = null;
  }
  speakerAnalyser = null;
  speakerFreqBuf = null;
  stopSpeakerWave();
  if (mediaStream) {
    for (const track of mediaStream.getTracks()) {
      track.stop();
    }
    mediaStream = null;
  }
  isMuted = false;
  setMuteUi(false);
  micMeter.style.width = "0%";
  animateWave(micWave, 0);
}

function renderSkeletons(container, count = 4) {
  container.innerHTML = "";
  for (let i = 0; i < count; i++) {
    const row = document.createElement("div");
    row.className = "skeleton-row";
    row.innerHTML = `
      <div class="skel-circle"></div>
      <div class="skel-lines">
        <div class="skel-line"></div>
        <div class="skel-line short"></div>
      </div>
    `;
    container.appendChild(row);
  }
}

function renderContacts(contacts) {
  cachedContacts = contacts || [];
  contactsList.innerHTML = "";
  const filter = addContactInput.value.trim().toLowerCase().replace(/^@/, "");
  const filtered = filter
    ? cachedContacts.filter((c) => c.username.toLowerCase().includes(filter))
    : [...cachedContacts];

  const rank = { online: 0, in_call: 1, ringing: 1, offline: 2 };
  const list = filtered.sort((a, b) => {
    const d = (rank[a.status] ?? 2) - (rank[b.status] ?? 2);
    return d !== 0 ? d : a.username.localeCompare(b.username);
  });

  if (list.length === 0) {
    contactsList.appendChild(createEmptyState(
      `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
      filter ? t("no_user_found", { q: filter }) : t("no_people_title"),
      t("no_people_sub")
    ));
    return;
  }

  for (const c of list) {
    const row = document.createElement("div");
    row.className = `contact-item${c.status === "online" ? " is-online" : ""}`;

    const left = document.createElement("div");
    left.className = "contact-left";

    const avWrap = document.createElement("div");
    avWrap.className = "avatar-wrap";

    const av = document.createElement("div");
    av.className = "avatar";
    av.textContent = getInitials(c.username);

    const dot = document.createElement("span");
    const inCallish = c.status === "in_call" || c.status === "ringing";
    dot.className = `status-dot ${inCallish ? "busy" : c.status}`;

    avWrap.appendChild(av);
    avWrap.appendChild(dot);

    const info = document.createElement("div");
    info.className = "contact-info";

    const nameEl = document.createElement("div");
    nameEl.className = "contact-name";
    nameEl.textContent = `@${c.username}`;

    const metaEl = document.createElement("div");
    metaEl.className = "contact-sub";
    const langLabel = formatLangName(c.speak_lang);
    const statusLabel = {
      online: t("st_online"),
      offline: t("st_offline"),
      in_call: t("st_in_call"),
      ringing: t("st_ringing"),
    }[c.status] || c.status;
    metaEl.textContent = `${langLabel} · ${statusLabel}`;

    info.appendChild(nameEl);
    info.appendChild(metaEl);
    left.appendChild(avWrap);
    left.appendChild(info);

    row.appendChild(left);
    if (c.status === "online") {
      const callBtn = document.createElement("button");
      callBtn.type = "button";
      callBtn.className = "btn-primary btn-sm";
      callBtn.innerHTML = `${PHONE_ICON_SVG}<span></span>`;
      callBtn.querySelector("span").textContent = t("call_btn");
      callBtn.disabled = Boolean(activeCallId || pendingCallId);
      callBtn.onclick = () => {
        clearError();
        ensurePlaybackCtx();
        ensureCaptureCtx();
        ws.send(JSON.stringify({ type: "call", target: c.username }));
      };
      row.appendChild(callBtn);
    } else {
      const pill = document.createElement("span");
      pill.className = `status-pill ${inCallish ? "busy" : "offline"}`;
      pill.textContent = statusLabel;
      row.appendChild(pill);
    }
    contactsList.appendChild(row);
  }
}

function renderRequests(incoming, outgoing) {
  lastRequests = { incoming: incoming || [], outgoing: outgoing || [] };
  requestsList.innerHTML = "";
  const inList = lastRequests.incoming;
  const outList = lastRequests.outgoing;

  requestsBadge.textContent = String(inList.length);
  requestsBadge.hidden = inList.length === 0;

  if (inList.length === 0 && outList.length === 0) {
    requestsList.appendChild(createEmptyState(
      `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>`,
      t("no_req_title"),
      t("no_req_sub")
    ));
    return;
  }

  if (inList.length > 0) {
    const hdr = document.createElement("div");
    hdr.className = "req-section-label";
    hdr.textContent = t("req_incoming");
    requestsList.appendChild(hdr);

    for (const req of inList) {
      const row = document.createElement("div");
      row.className = "contact-item";

      const left = document.createElement("div");
      left.className = "contact-left";

      const av = document.createElement("div");
      av.className = "avatar";
      av.textContent = getInitials(req.from_username);

      const info = document.createElement("div");
      info.className = "contact-info";

      const nameEl = document.createElement("div");
      nameEl.className = "contact-name";
      nameEl.textContent = `@${req.from_username}`;

      const metaEl = document.createElement("div");
      metaEl.className = "contact-sub";
      metaEl.textContent = t("wants_add", { lang: formatLangName(req.speak_lang) });

      info.appendChild(nameEl);
      info.appendChild(metaEl);
      left.appendChild(av);
      left.appendChild(info);

      const actions = document.createElement("div");
      actions.className = "list-actions";

      const acceptBtn = document.createElement("button");
      acceptBtn.type = "button";
      acceptBtn.className = "btn-primary btn-sm";
      acceptBtn.textContent = t("accept");
      acceptBtn.onclick = async () => {
        setButtonLoading(acceptBtn, true, "...");
        try {
          const r = await api(`/api/contact-requests/${req.id}/respond`, {
            method: "POST",
            body: { accept: true },
          });
          if (r.ok) {
            const cRes = await api("/api/contacts");
            if (cRes.ok) {
              const cData = await cRes.json();
              renderContacts(cData.contacts);
            }
            const rRes = await api("/api/contact-requests");
            if (rRes.ok) {
              const rData = await rRes.json();
              renderRequests(rData.incoming, rData.outgoing);
            }
            setSideTab("contacts");
          } else {
            const err = await r.json();
            showError(err.detail || "Could not accept request.");
            setButtonLoading(acceptBtn, false);
          }
        } catch (err) {
          showError(`Network error: ${err.message}`);
          setButtonLoading(acceptBtn, false);
        }
      };

      const declineBtn = document.createElement("button");
      declineBtn.type = "button";
      declineBtn.className = "btn-danger btn-sm";
      declineBtn.textContent = t("decline");
      declineBtn.onclick = async () => {
        setButtonLoading(declineBtn, true, "...");
        try {
          const r = await api(`/api/contact-requests/${req.id}/respond`, {
            method: "POST",
            body: { accept: false },
          });
          if (r.ok) {
            const rRes = await api("/api/contact-requests");
            if (rRes.ok) {
              const rData = await rRes.json();
              renderRequests(rData.incoming, rData.outgoing);
            }
          } else {
            setButtonLoading(declineBtn, false);
          }
        } catch (_) {
          setButtonLoading(declineBtn, false);
        }
      };

      actions.appendChild(acceptBtn);
      actions.appendChild(declineBtn);
      row.appendChild(left);
      row.appendChild(actions);
      requestsList.appendChild(row);
    }
  }

  if (outList.length > 0) {
    const hdr = document.createElement("div");
    hdr.className = "req-section-label";
    hdr.textContent = t("req_outgoing");
    requestsList.appendChild(hdr);

    for (const req of outList) {
      const row = document.createElement("div");
      row.className = "contact-item";

      const left = document.createElement("div");
      left.className = "contact-left";

      const av = document.createElement("div");
      av.className = "avatar";
      av.textContent = getInitials(req.to_username);

      const info = document.createElement("div");
      info.className = "contact-info";

      const nameEl = document.createElement("div");
      nameEl.className = "contact-name";
      nameEl.textContent = `@${req.to_username}`;

      const metaEl = document.createElement("div");
      metaEl.className = "contact-sub";
      metaEl.textContent = t("waiting_reply");

      info.appendChild(nameEl);
      info.appendChild(metaEl);
      left.appendChild(av);
      left.appendChild(info);

      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.className = "btn-secondary btn-sm";
      cancelBtn.textContent = t("cancel");
      cancelBtn.onclick = async () => {
        setButtonLoading(cancelBtn, true, "...");
        await api(`/api/contact-requests/${req.id}`, { method: "DELETE" });
      };

      row.appendChild(left);
      row.appendChild(cancelBtn);
      requestsList.appendChild(row);
    }
  }
}

function renderCallHistory(calls) {
  lastCallHistory = calls || [];
  callsList.innerHTML = "";

  if (lastCallHistory.length === 0) {
    callsList.appendChild(createEmptyState(
      PHONE_ICON_SVG.replace('width="13" height="13"', 'width="20" height="20"'),
      t("no_calls_title"),
      t("no_calls_sub")
    ));
    return;
  }

  for (const item of lastCallHistory) {
    const isOutgoing = item.caller === currentUser.username;
    const other = isOutgoing ? item.callee : item.caller;

    const row = document.createElement("div");
    row.className = "contact-item";

    const left = document.createElement("div");
    left.className = "contact-left";

    const av = document.createElement("div");
    av.className = "avatar";
    av.textContent = getInitials(other);

    const info = document.createElement("div");
    info.className = "contact-info";

    const nameEl = document.createElement("div");
    nameEl.className = "contact-name";
    nameEl.textContent = `@${other}`;

    const metaEl = document.createElement("div");
    metaEl.className = "contact-sub";
    const when = new Date(item.started_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const stText = {
      missed: t("call_missed"),
      declined: t("call_declined"),
      ringing: t("call_ringing"),
      completed: t("call_completed"),
    }[item.status] || item.status;
    metaEl.textContent = `${isOutgoing ? t("dir_out") : t("dir_in")} · ${stText} · ${when}`;

    info.appendChild(nameEl);
    info.appendChild(metaEl);
    left.appendChild(av);
    left.appendChild(info);

    const callBtn = document.createElement("button");
    callBtn.type = "button";
    callBtn.className = "btn-secondary btn-sm";
    callBtn.innerHTML = `${PHONE_ICON_SVG}<span></span>`;
    callBtn.querySelector("span").textContent = t("call_btn");
    callBtn.disabled = Boolean(activeCallId || pendingCallId);
    callBtn.onclick = () => {
      clearError();
      ensurePlaybackCtx();
      ensureCaptureCtx();
      ws.send(JSON.stringify({ type: "call", target: other }));
    };

    row.appendChild(left);
    row.appendChild(callBtn);
    callsList.appendChild(row);
  }
}

async function refreshCallHistory() {
  if (!currentUser) return;
  renderSkeletons(callsList, 4);
  const res = await api("/api/calls");
  if (!res.ok) {
    callsList.innerHTML = "";
    return;
  }
  const data = await res.json();
  renderCallHistory(data.calls);
}

// Auto-detect often mixes up similar languages (Urdu/Hindi/Arabic...). Nudge the user to pick one.
function nudgeSpeakLanguage() {
  const auto = callSpeakSelect.value === "auto";
  callSpeakSelect.classList.toggle("needs-attention", auto);
  if (auto) {
    showError(t("nudge_auto"));
  }
}

async function requestWakeLock() {
  if (callWakeLock || !navigator.wakeLock || (!activeCallId && !inSolo)) return;
  try {
    callWakeLock = await navigator.wakeLock.request("screen");
    callWakeLock.addEventListener("release", () => {
      callWakeLock = null;
    });
  } catch (_) {}
}

function releaseWakeLock() {
  if (!callWakeLock) return;
  try { callWakeLock.release(); } catch (_) {}
  callWakeLock = null;
}

function stopWsHeartbeat() {
  clearInterval(wsPingTimer);
  wsPingTimer = 0;
  pendingPingAt = 0;
}

function startWsHeartbeat(socket) {
  stopWsHeartbeat();
  lastPongAt = Date.now();
  pendingPingAt = 0;
  wsPingTimer = setInterval(() => {
    if (ws !== socket || socket.readyState !== WebSocket.OPEN) {
      stopWsHeartbeat();
      return;
    }
    const now = Date.now();
    // Only close after a ping actually went unacknowledged (avoid closing on throttled mobile wakeups).
    if (pendingPingAt > 0 && now - pendingPingAt > 25000 && now - lastPongAt > 25000) {
      try { socket.close(); } catch (_) {}
      return;
    }
    try {
      if (!pendingPingAt) pendingPingAt = now;
      socket.send(JSON.stringify({ type: "ping", ts: now }));
    } catch (_) {}
  }, 15000);
}

function unlockCallAudioOnInteraction() {
  if (!activeCallId && !inSolo) return;
  if (captureCtx && (captureCtx.state === "suspended" || captureCtx.state === "interrupted")) {
    captureCtx.resume().catch(() => {});
  }
  if (playbackCtx && (playbackCtx.state === "suspended" || playbackCtx.state === "interrupted")) {
    playbackCtx.resume().catch(() => {});
  }
}

document.addEventListener("pointerdown", unlockCallAudioOnInteraction, { passive: true });
document.addEventListener("touchstart", unlockCallAudioOnInteraction, { passive: true });
document.addEventListener("keydown", unlockCallAudioOnInteraction, { passive: true });

window.addEventListener("online", () => {
  if (currentUser && authToken && (!ws || ws.readyState === WebSocket.CLOSED)) {
    reconnectAttempts = 0;
    scheduleReconnect();
  }
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden || (!activeCallId && !inSolo)) return;
  requestWakeLock();
  if (captureCtx && captureCtx.state === "suspended") {
    captureCtx.resume().catch(() => {});
  }
  if (playbackCtx && playbackCtx.state === "suspended") {
    playbackCtx.resume().catch(() => {});
  }
  const track = mediaStream && mediaStream.getAudioTracks()[0];
  if (!track || track.readyState === "ended") {
    reacquireMic();
  }
});

function resetCallUi() {
  releaseWakeLock();
  floorHolder = null;
  peerReconnecting = false;
  callSocketReconnecting = false;
  translatorState = "ready";
  translatorDetail = "";
  clearTimeout(resumeCheckTimer);
  resumeCheckTimer = 0;
  stopRingtone();
  stopCallTimer();
  stopMicTest();
  stopVoicePreview();
  stopMicCapture();
  resetTurns();
  activeCallId = null;
  pendingCallId = null;
  inSolo = false;
  callLangDrawer.hidden = true;
  if (callLangBtn) callLangBtn.classList.remove("is-open");
}

function scheduleReconnect() {
  if (!authToken) return;
  clearTimeout(reconnectTimer);
  const delay = Math.min(8000, 700 * 2 ** reconnectAttempts);
  reconnectAttempts += 1;
  reconnectTimer = setTimeout(connectUserSocket, delay);
}

function connectUserSocket() {
  if (!currentUser || !authToken) return;
  if (ws) {
    ws.onclose = null;
    ws.close();
  }
  setConnStatus("connecting", "conn_connecting");
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(`${proto}//${window.location.host}/ws`);
  ws = socket;
  socket.binaryType = "arraybuffer";

  socket.onopen = () => {
    socket.send(JSON.stringify({ type: "auth", token: authToken }));
  };

  socket.onmessage = async (event) => {
    lastPongAt = Date.now();
    pendingPingAt = 0;
    if (event.data instanceof ArrayBuffer) {
      playPcm24k(event.data);
      return;
    }

    const msg = JSON.parse(event.data);
    switch (msg.type) {
      case "auth_ok":
        reconnectAttempts = 0;
        startWsHeartbeat(socket);
        setConnStatus("online", "conn_online");
        if (callSocketReconnecting && activeCallId) {
          clearTimeout(resumeCheckTimer);
          resumeCheckTimer = setTimeout(() => {
            if (callSocketReconnecting && activeCallId) {
              resetCallUi();
              showStage("idle");
              showError(t("err_call_lost"));
            }
          }, 5000);
        }
        break;
      case "ping":
        if (socket.readyState === WebSocket.OPEN) {
          try { socket.send(JSON.stringify({ type: "pong", ts: msg.ts })); } catch (_) {}
        }
        break;
      case "pong":
        break;
      case "auth_failed":
        setConnStatus("offline", "conn_offline");
        signOut(t("err_session_exp"));
        break;
      case "replaced":
        socket.onclose = null;
        setConnStatus("offline", "conn_offline");
        resetCallUi();
        showStage("idle");
        showError(t("err_replaced"));
        break;
      case "contacts_update":
        renderContacts(msg.contacts);
        break;
      case "requests_update":
        renderRequests(msg.incoming, msg.outgoing);
        break;
      case "outgoing_ringing":
        pendingCallId = msg.call_id;
        outgoingAvatar.textContent = getInitials(msg.peer.username);
        outgoingName.textContent = t("calling_who", { name: `@${msg.peer.username}` });
        outgoingMeta.textContent = t("ringing");
        showStage("outgoing");
        break;
      case "incoming_call":
        pendingCallId = msg.call_id;
        incomingAvatar.textContent = getInitials(msg.peer.username);
        incomingName.textContent = t("is_calling", { name: `@${msg.peer.username}` });
        incomingMeta.textContent = t("speaks_lang", { lang: formatLangName(msg.peer.speak_lang) });
        showStage("incoming");
        startRingtone();
        break;
      case "call_started":
        stopRingtone();
        floorHolder = null;
        resetTurns();
        pendingCallId = null;
        inSolo = false;
        activeCallId = msg.call_id;
        peerName = `@${msg.peer.username}`;
        callLangDrawer.hidden = true;
        if (callLangBtn) callLangBtn.classList.remove("is-open");
        callSpeakSelect.value = mySpeakSelect.value;
        callListenSelect.value = myListenSelect.value;
        if (callVoiceSelect && myVoiceSelect) callVoiceSelect.value = myVoiceSelect.value;
        callCleanupToggle.checked = smartCleanupToggle.checked;
        refreshMicDevices();
        callPeerAvatar.textContent = getInitials(msg.peer.username);
        callPeerName.textContent = peerName;
        callPeerMeta.textContent = `${formatLangName(mySpeakSelect.value)} → ${formatLangName(myListenSelect.value)}`;
        setEndCallText(t("end_call"));
        startCallTimer();
        showStage("call");
        requestWakeLock();
        showChatEmpty();
        refreshStatus();
        nudgeSpeakLanguage();
        try {
          await startMicCapture();
        } catch (err) {
          showError(`Microphone error: ${err.message}`);
        }
        break;
      case "call_ended": {
        const wasInCall = Boolean(activeCallId || pendingCallId);
        resetCallUi();
        if (wasInCall) playCallEndTone();
        showStage("idle");
        refreshCallHistory();
        if (msg.reason) {
          const low = msg.reason.toLowerCase();
          const isNotice = low.includes("ended") || low.includes("cancelled");
          showToast(msg.reason, isNotice ? "info" : "error");
          if (low.includes("declined")) {
            try {
              if (navigator.vibrate) navigator.vibrate([120, 80, 120]);
            } catch (_) {}
          }
        }
        break;
      }
      case "solo_started":
        resetTurns();
        inSolo = true;
        peerName = t("practice_title");
        callLangDrawer.hidden = true;
        if (callLangBtn) callLangBtn.classList.remove("is-open");
        callSpeakSelect.value = mySpeakSelect.value;
        callListenSelect.value = myListenSelect.value;
        if (callVoiceSelect && myVoiceSelect) callVoiceSelect.value = myVoiceSelect.value;
        callCleanupToggle.checked = smartCleanupToggle.checked;
        refreshMicDevices();
        callPeerAvatar.textContent = "VP";
        callPeerName.textContent = t("practice_title");
        callPeerMeta.textContent = `${formatLangName(mySpeakSelect.value)} → ${languageNames[msg.target_lang] || msg.target_lang}`;
        setEndCallText(t("stop_practice"));
        stopCallTimer();
        showStage("call");
        requestWakeLock();
        showChatEmpty();
        refreshStatus();
        nudgeSpeakLanguage();
        try {
          await startMicCapture();
        } catch (err) {
          showError(`Microphone error: ${err.message}`);
        }
        break;
      case "solo_stopped":
        inSolo = false;
        stopMicCapture();
        resetTurns();
        if (!activeCallId && !pendingCallId) showStage("idle");
        break;
      case "turn":
        handleTurn(msg);
        break;
      case "floor":
        break;
      case "interrupted":
        stopPlaybackQueue();
        break;
      case "peer_reconnecting":
        peerReconnecting = true;
        refreshStatus();
        break;
      case "call_resumed":
        clearTimeout(resumeCheckTimer);
        resumeCheckTimer = 0;
        peerReconnecting = Boolean(msg.peer_reconnecting);
        callSocketReconnecting = false;
        translatorState = "ready";
        translatorDetail = "";
        activeCallId = msg.call_id;
        if (msg.peer && msg.peer.username) {
          peerName = `@${msg.peer.username}`;
          callPeerName.textContent = peerName;
          callPeerAvatar.textContent = getInitials(msg.peer.username);
        }
        showStage("call");
        requestWakeLock();
        refreshStatus();
        if (!workletNode) {
          try {
            await startMicCapture();
          } catch (err) {
            showError(`Microphone error: ${err.message}`);
          }
        }
        break;
      case "translator_status":
        if (!msg.who || msg.who === "self") {
          translatorState = msg.state || "ready";
          translatorDetail = msg.detail || "";
          refreshStatus();
        }
        break;
      case "error":
        showError(msg.message);
        break;
    }
  };

  socket.onclose = () => {
    if (ws !== socket) return;
    stopWsHeartbeat();
    if (!appView.hidden && activeCallId) {
      callSocketReconnecting = true;
      setConnStatus("connecting", "conn_connecting");
      refreshStatus();
      scheduleReconnect();
      return;
    }
    resetCallUi();
    if (!appView.hidden) {
      setConnStatus("connecting", "conn_connecting");
      showStage("idle");
      showError(t("err_conn_lost"));
      scheduleReconnect();
    } else {
      setConnStatus("offline", "conn_offline");
    }
  };
}

function updateIdleLangSummary() {
  if (!currentUser) return;
  const sp = formatLangName(mySpeakSelect.value);
  const ls = formatLangName(myListenSelect.value);
  const summary = t("side_lang_prefix", { speak: sp, hear: ls });
  if (idleLangSummary) idleLangSummary.textContent = summary;
  if (sideLangSummary) sideLangSummary.textContent = summary;
}

function renderHeaderIdentity(user) {
  if (!user) return;
  profileName.textContent = `@${user.username}`;
  if (profileIdEl) profileIdEl.textContent = user.user_code || "";
}

function enterApp(user, token) {
  currentUser = user;
  if (token) authToken = token;
  saveSession();

  renderHeaderIdentity(user);
  mySpeakSelect.value = user.speak_lang;
  myListenSelect.value = user.listen_lang;
  if (idleSpeakSelect) idleSpeakSelect.value = user.speak_lang;
  if (idleListenSelect) idleListenSelect.value = user.listen_lang;
  const userVoice = user.voice_name || defaultVoiceName;
  if (myVoiceSelect) myVoiceSelect.value = userVoice;
  if (callVoiceSelect) callVoiceSelect.value = userVoice;
  soloTargetSelect.value = "zh";
  updateIdleLangSummary();
  refreshMicDevices();

  if (bootLoader) bootLoader.hidden = true;
  authView.hidden = true;
  appView.hidden = false;
  renderSkeletons(contactsList, 4);
  showStage("idle");
  refreshStatus();
  connectUserSocket();
  refreshCallHistory();
}

function renderVoiceOptions() {
  for (const sel of [myVoiceSelect, callVoiceSelect].filter(Boolean)) {
    const prev = sel.value || (currentUser && currentUser.voice_name) || defaultVoiceName;
    sel.innerHTML = "";
    for (const v of cachedVoices) {
      const opt = document.createElement("option");
      opt.value = v.id;
      const gLabel = v.gender === "male" ? t("voice_male") : v.gender === "female" ? t("voice_female") : t("voice_auto");
      opt.textContent = `${v.name} · ${gLabel}`;
      sel.appendChild(opt);
    }
    if ([...sel.options].some((o) => o.value === prev)) sel.value = prev;
  }
}

async function loadLanguages() {
  const res = await fetch("/api/languages");
  const data = await res.json();

  const speakSelects = [mySpeakSelect, callSpeakSelect, idleSpeakSelect].filter(Boolean);
  const targetSelects = [myListenSelect, callListenSelect, soloTargetSelect, drawerSoloLang, idleListenSelect].filter(Boolean);

  for (const sel of speakSelects) {
    const autoOpt = document.createElement("option");
    autoOpt.value = "auto";
    autoOpt.textContent = t("auto_detect");
    sel.appendChild(autoOpt);
  }

  landingLanguages = data.languages || [];
  for (const lang of landingLanguages) {
    languageNames[lang.code] = lang.name;
    for (const sel of [...speakSelects, ...targetSelects]) {
      const opt = document.createElement("option");
      opt.value = lang.code;
      opt.textContent = lang.name;
      sel.appendChild(opt);
    }
  }
  if (window.VB_I18N) {
    window.VB_I18N.populateSelects(landingLanguages);
    window.VB_I18N.bindSelects();
    window.VB_I18N.applyDom();
  }
  renderLandingLanguages();

  soloTargetSelect.value = "zh";
  drawerSoloLang.value = "zh";

  defaultVoiceName = data.default_voice || "Kore";
  cachedVoices = data.voices || [];
  renderVoiceOptions();
  refreshMicDevices();
}

function jumpToAuth(mode) {
  switchAuthTab(mode);
  if (authBox) authBox.scrollIntoView({ behavior: "smooth", block: "center" });
  setTimeout(() => authUsername.focus({ preventScroll: true }), 220);
}

[navSigninBtn, footerSigninBtn].forEach((btn) => {
  if (btn) btn.addEventListener("click", () => jumpToAuth("login"));
});

[navGetStartedBtn, heroStartBtn, footerStartBtn].forEach((btn) => {
  if (btn) btn.addEventListener("click", () => jumpToAuth("register"));
});

if (toggleLangsBtn) {
  toggleLangsBtn.addEventListener("click", () => {
    showAllLandingLangs = !showAllLandingLangs;
    renderLandingLanguages();
  });
}

document.querySelectorAll(".demo-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    const key = tab.dataset.demo;
    const preset = DEMO_PRESETS[key];
    if (!preset) return;
    document.querySelectorAll(".demo-tab").forEach((el) => {
      const on = el === tab;
      el.classList.toggle("active", on);
      el.setAttribute("aria-selected", on ? "true" : "false");
    });
    if (demoAvatar) demoAvatar.textContent = preset.avatar;
    if (demoPeerName) demoPeerName.textContent = preset.peer;
    if (demoLangPair) demoLangPair.textContent = preset.pair;
    if (demoSrcLabel) demoSrcLabel.textContent = preset.srcLabel;
    if (demoSrcText) demoSrcText.textContent = preset.srcText;
    if (demoSrcSub) demoSrcSub.textContent = preset.srcSub;
    if (demoDstLabel) demoDstLabel.textContent = preset.dstLabel;
    if (demoDstText) demoDstText.textContent = preset.dstText;
    if (demoDstSub) demoDstSub.textContent = preset.dstSub;
  });
});

authTabLogin.addEventListener("click", () => switchAuthTab("login"));
authTabRegister.addEventListener("click", () => switchAuthTab("register"));

togglePwBtn.addEventListener("click", () => {
  const isHidden = authPin.type === "password";
  authPin.type = isHidden ? "text" : "password";
  eyeOpenIcon.style.display = isHidden ? "none" : "block";
  eyeClosedIcon.style.display = isHidden ? "block" : "none";
  const lbl = isHidden ? t("auth_hide_pw") : t("auth_show_pw");
  togglePwBtn.setAttribute("aria-label", lbl);
  togglePwBtn.setAttribute("title", lbl);
});

authPin.addEventListener("input", updatePasswordStrength);

authSubmitBtn.addEventListener("click", async () => {
  clearError();
  const username = authUsername.value.trim().toLowerCase().replace(/^@+/, "");
  const pin = authPin.value.trim();

  if (!username || !pin) {
    showError(t("err_enter_creds"));
    return;
  }

  const endpoint = authMode === "register" ? "/api/register" : "/api/login";
  const body = { username, pin };

  setButtonLoading(authSubmitBtn, true, t("loading"));
  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.detail || "Authentication failed.");
      return;
    }
    authPin.value = "";
    enterApp(data.user, data.token);
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    setButtonLoading(authSubmitBtn, false);
  }
});

async function copySecureId() {
  if (!currentUser || !currentUser.user_code) return;
  try {
    await navigator.clipboard.writeText(currentUser.user_code);
  } catch (_) {
    showError("Clipboard access denied.");
    return;
  }
  if (copyIdLabel) copyIdLabel.textContent = t("copied");
  showToast(t("code_copied"), "success");
  setTimeout(() => {
    if (copyIdLabel) copyIdLabel.textContent = t("copy");
  }, 1600);
}

copyIdBtn.addEventListener("click", copySecureId);
if (profileIdEl) profileIdEl.addEventListener("click", copySecureId);

logoutBtn.addEventListener("click", () => signOut());

function formatWaitDuration(seconds) {
  const secs = Math.max(1, Math.ceil(seconds));
  const days = Math.floor(secs / 86400);
  const hours = Math.floor((secs % 86400) / 3600);
  const mins = Math.floor((secs % 3600) / 60);
  const rem = secs % 60;
  if (days > 0) return hours > 0 ? `${days}d ${hours}h` : `${days}d`;
  if (hours > 0) return mins > 0 ? `${hours}h ${mins}m` : `${hours}h`;
  if (mins > 0) return rem > 0 ? `${mins}m ${rem}s` : `${mins}m`;
  return `${rem}s`;
}

function updateUsernameDrawerState() {
  if (!currentUser || !usernameCooldownNote) return;
  const nowSec = Date.now() / 1000;
  const nextAt = Number(currentUser.next_username_change_at || 0);
  const remaining = nextAt > nowSec ? Math.ceil(nextAt - nowSec) : 0;
  const cooldownSecs = Number(currentUser.username_cooldown_seconds || 604800);
  const waitLabel = cooldownSecs > 0 ? formatWaitDuration(cooldownSecs) : "cooldown";

  if (remaining > 0) {
    usernameCooldownNote.textContent = `Waiting period active: you can change your username again in ${formatWaitDuration(remaining)}.`;
    usernameCooldownNote.classList.add("is-locked");
    editNameInput.disabled = true;
    saveNameBtn.disabled = true;
  } else {
    usernameCooldownNote.textContent = cooldownSecs > 0
      ? `Unique handle across VoiceBridge. After changing, you must wait ${waitLabel} before another change.`
      : "Choose a unique username (2-24 chars: letters, numbers, _, ., -).";
    usernameCooldownNote.classList.remove("is-locked");
    editNameInput.disabled = false;
    saveNameBtn.disabled = false;
  }
}

async function refreshAiLimits() {
  if (!currentUser || !aiLimitsText) return;
  try {
    const res = await api("/api/ai-limits");
    if (!res.ok) return;
    const data = await res.json();
    const u = data.user || {};
    const rpm = u.rpm_limit > 0 ? `${u.rpm_used}/${u.rpm_limit}` : `${u.rpm_used}`;
    const rpd = u.rpd_limit > 0 ? `${u.rpd_used}/${u.rpd_limit}` : `${u.rpd_used}`;
    const cd = Object.keys(data.provider_cooldowns || {});
    const cdTag = cd.length ? ` · cooling: ${cd.join(", ")}` : "";
    aiLimitsText.textContent = t("usage_summary", { rpd, rpm }) + cdTag;
    if (aiLimitsCard) aiLimitsCard.classList.remove("is-empty");
    if (aiLimitsBar) {
      const ratio = u.rpd_limit > 0 ? Math.min(1, Number(u.rpd_used || 0) / u.rpd_limit) : 0;
      aiLimitsBar.style.width = `${Math.max(ratio > 0 ? 4 : 0, Math.round(ratio * 100))}%`;
      aiLimitsBar.classList.toggle("warn", ratio >= 0.7 && ratio < 0.95);
      aiLimitsBar.classList.toggle("full", ratio >= 0.95);
    }
  } catch (_) {}
}

settingsToggleBtn.addEventListener("click", () => {
  settingsDrawer.hidden = !settingsDrawer.hidden;
  if (!settingsDrawer.hidden) {
    editNameBar.hidden = true;
    refreshAiLimits();
    refreshMicDevices();
  } else {
    stopMicTest();
    stopVoicePreview();
  }
});

editNameBtn.addEventListener("click", async () => {
  if (!currentUser) return;
  editNameInput.value = currentUser.username;
  editNameBar.hidden = false;
  settingsDrawer.hidden = true;
  updateUsernameDrawerState();
  try {
    const res = await api("/api/profile");
    if (res.ok) {
      const data = await res.json();
      if (data.user) {
        currentUser = data.user;
        saveSession();
        renderHeaderIdentity(currentUser);
        updateUsernameDrawerState();
      }
    }
  } catch (_) {}
  if (!editNameInput.disabled) editNameInput.focus();
});

cancelNameBtn.addEventListener("click", () => {
  editNameBar.hidden = true;
});

saveNameBtn.addEventListener("click", async () => {
  if (!currentUser) return;
  const newUsername = editNameInput.value.trim().toLowerCase().replace(/^@+/, "");
  if (!newUsername) {
    showError(t("err_enter_name"));
    return;
  }
  if (newUsername === currentUser.username) {
    showError(t("err_same_name"));
    return;
  }
  setButtonLoading(saveNameBtn, true, t("saving"));
  try {
    const res = await api("/api/profile", {
      method: "PATCH",
      body: { username: newUsername },
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.detail || "Could not update username.");
      if (res.status === 429) {
        try {
          const pRes = await api("/api/profile");
          if (pRes.ok) {
            const pData = await pRes.json();
            if (pData.user) {
              currentUser = pData.user;
              saveSession();
              updateUsernameDrawerState();
            }
          }
        } catch (_) {}
      }
      return;
    }
    if (data.user) {
      currentUser = data.user;
      if (data.token) authToken = data.token;
      saveSession();
      renderHeaderIdentity(currentUser);
      editNameBar.hidden = true;
      showToast(t("toast_name_saved", { name: currentUser.username }), "success");
    }
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    setButtonLoading(saveNameBtn, false);
    updateUsernameDrawerState();
  }
});

async function runUserSearch(query) {
  if (!currentUser || !query) {
    if (searchSpinner) searchSpinner.hidden = true;
    searchResults.hidden = true;
    searchResults.innerHTML = "";
    return;
  }
  if (searchSpinner) searchSpinner.hidden = false;
  searchResults.hidden = false;
  renderSkeletons(searchResults, 2);

  try {
    const res = await api(`/api/users/search?q=${encodeURIComponent(query)}`);
    if (!res.ok) {
      searchResults.hidden = true;
      return;
    }
    const data = await res.json();
    searchResults.innerHTML = "";

    if (!data.users || data.users.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-list";
      empty.textContent = `No user found for "${query}".`;
      searchResults.appendChild(empty);
      return;
    }

    for (const u of data.users) {
      const row = document.createElement("div");
      row.className = "contact-item";

      const left = document.createElement("div");
      left.className = "contact-left";

      const av = document.createElement("div");
      av.className = "avatar";
      av.textContent = getInitials(u.username);

      const info = document.createElement("div");
      info.className = "contact-info";

      const nameEl = document.createElement("div");
      nameEl.className = "contact-name";
      nameEl.textContent = `@${u.username}`;

      const metaEl = document.createElement("div");
      metaEl.className = "contact-sub";
      metaEl.textContent = formatLangName(u.speak_lang);

      info.appendChild(nameEl);
      info.appendChild(metaEl);
      left.appendChild(av);
      left.appendChild(info);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-sm";

      if (u.relation === "contact") {
        btn.className += " btn-secondary";
        btn.textContent = t("in_contacts");
        btn.disabled = true;
      } else if (u.relation === "outgoing_pending") {
        btn.className += " btn-secondary";
        btn.textContent = t("requested");
        btn.disabled = true;
      } else if (u.relation === "incoming_pending") {
        btn.className += " btn-primary";
        btn.textContent = t("accept");
        btn.onclick = () => {
          sideTabRequests.click();
          searchResults.hidden = true;
        };
      } else {
        btn.className += " btn-primary";
        btn.textContent = t("add_btn");
        btn.onclick = async () => {
          setButtonLoading(btn, true, "...");
          const r = await api("/api/contact-requests", {
            method: "POST",
            body: { identifier: u.username },
          });
          if (r.ok) {
            btn.classList.remove("is-loading", "btn-primary");
            btn.classList.add("btn-secondary");
            btn.textContent = t("requested");
            btn.disabled = true;
            showToast(t("toast_req_sent", { name: u.username }), "success");
          } else {
            const err = await r.json();
            showError(err.detail || "Could not send request.");
            setButtonLoading(btn, false);
          }
        };
      }

      row.appendChild(left);
      row.appendChild(btn);
      searchResults.appendChild(row);
    }
  } finally {
    if (searchSpinner) searchSpinner.hidden = true;
  }
}

addContactInput.addEventListener("input", () => {
  const val = addContactInput.value.trim();
  searchClearBtn.hidden = !val;
  renderContacts(cachedContacts);
  if (searchTimer) clearTimeout(searchTimer);
  if (!val) {
    searchResults.hidden = true;
    searchResults.innerHTML = "";
    return;
  }
  searchTimer = setTimeout(() => runUserSearch(val), 220);
});

searchClearBtn.addEventListener("click", () => {
  addContactInput.value = "";
  searchClearBtn.hidden = true;
  searchResults.hidden = true;
  searchResults.innerHTML = "";
  renderContacts(cachedContacts);
  addContactInput.focus();
});

function setSideTab(tab) {
  sideTabContacts.classList.toggle("active", tab === "contacts");
  sideTabCalls.classList.toggle("active", tab === "calls");
  sideTabRequests.classList.toggle("active", tab === "requests");
  contactsList.hidden = tab !== "contacts";
  callsList.hidden = tab !== "calls";
  requestsList.hidden = tab !== "requests";
}

sideTabContacts.addEventListener("click", () => setSideTab("contacts"));

sideTabCalls.addEventListener("click", () => {
  setSideTab("calls");
  refreshCallHistory();
});

sideTabRequests.addEventListener("click", () => setSideTab("requests"));

soloStartBtn.addEventListener("click", () => {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ensurePlaybackCtx();
  ensureCaptureCtx();
  ws.send(JSON.stringify({ type: "start_solo", target_lang: soloTargetSelect.value }));
});

drawerSoloBtn.addEventListener("click", () => {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ensurePlaybackCtx();
  ensureCaptureCtx();
  settingsDrawer.hidden = true;
  ws.send(JSON.stringify({ type: "start_solo", target_lang: drawerSoloLang.value }));
});

cancelCallBtn.addEventListener("click", () => {
  if (ws && pendingCallId) {
    ws.send(JSON.stringify({ type: "cancel_call", call_id: pendingCallId }));
  }
});

acceptCallBtn.addEventListener("click", () => {
  stopRingtone();
  ensurePlaybackCtx();
  ensureCaptureCtx();
  if (ws && pendingCallId) {
    ws.send(JSON.stringify({ type: "accept_call", call_id: pendingCallId }));
  }
});

declineCallBtn.addEventListener("click", () => {
  stopRingtone();
  if (ws && pendingCallId) {
    ws.send(JSON.stringify({ type: "decline_call", call_id: pendingCallId }));
  }
});

endCallBtn.addEventListener("click", () => {
  if (activeCallId && ws) {
    ws.send(JSON.stringify({ type: "end_call" }));
  } else if (inSolo && ws) {
    ws.send(JSON.stringify({ type: "stop_solo" }));
  }
});

muteBtn.addEventListener("click", () => {
  isMuted = !isMuted;
  setMuteUi(isMuted);
  if (isMuted) {
    micMeter.style.width = "0%";
  }
  refreshStatus();
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: "mute_self", muted: isMuted }));
  }
});

volumeSlider.addEventListener("input", () => {
  volumeValue.textContent = `${volumeSlider.value}%`;
  if (gainNode) {
    gainNode.gain.value = Number(volumeSlider.value) / 100;
  }
});

function sendLangConfig(source = "sidebar") {
  if (!currentUser) return;
  let speakVal = mySpeakSelect.value;
  let listenVal = myListenSelect.value;
  if (source === "call") {
    speakVal = callSpeakSelect.value;
    listenVal = callListenSelect.value;
    smartCleanupToggle.checked = callCleanupToggle.checked;
    if (myVoiceSelect && callVoiceSelect) myVoiceSelect.value = callVoiceSelect.value;
  } else if (source === "idle" && idleSpeakSelect && idleListenSelect) {
    speakVal = idleSpeakSelect.value;
    listenVal = idleListenSelect.value;
  } else {
    callCleanupToggle.checked = smartCleanupToggle.checked;
    if (callVoiceSelect && myVoiceSelect) callVoiceSelect.value = myVoiceSelect.value;
  }

  mySpeakSelect.value = speakVal;
  myListenSelect.value = listenVal;
  callSpeakSelect.value = speakVal;
  callListenSelect.value = listenVal;
  if (idleSpeakSelect) idleSpeakSelect.value = speakVal;
  if (idleListenSelect) idleListenSelect.value = listenVal;

  currentUser.speak_lang = mySpeakSelect.value;
  currentUser.listen_lang = myListenSelect.value;
  if (myVoiceSelect && myVoiceSelect.value) {
    currentUser.voice_name = myVoiceSelect.value;
  }
  saveSession();
  updateIdleLangSummary();
  if (activeCallId && callPeerMeta) {
    callPeerMeta.textContent = `${formatLangName(mySpeakSelect.value)} → ${formatLangName(myListenSelect.value)}`;
  }

  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(
      JSON.stringify({
        type: "config",
        speak_lang: mySpeakSelect.value,
        listen_lang: myListenSelect.value,
        smart_cleanup: smartCleanupToggle.checked,
        voice_name: (myVoiceSelect && myVoiceSelect.value) || defaultVoiceName,
      })
    );
  }
}

mySpeakSelect.addEventListener("change", () => sendLangConfig("sidebar"));
myListenSelect.addEventListener("change", () => sendLangConfig("sidebar"));
if (idleSpeakSelect) idleSpeakSelect.addEventListener("change", () => sendLangConfig("idle"));
if (idleListenSelect) idleListenSelect.addEventListener("change", () => sendLangConfig("idle"));
smartCleanupToggle.addEventListener("change", () => sendLangConfig("sidebar"));
if (myVoiceSelect) myVoiceSelect.addEventListener("change", () => sendLangConfig("sidebar"));
if (myVoicePreviewBtn && myVoiceSelect) {
  myVoicePreviewBtn.addEventListener("click", () => playVoicePreview(myVoiceSelect.value, myVoicePreviewBtn));
}
if (callVoiceSelect) callVoiceSelect.addEventListener("change", () => sendLangConfig("call"));
if (callVoicePreviewBtn && callVoiceSelect) {
  callVoicePreviewBtn.addEventListener("click", () => playVoicePreview(callVoiceSelect.value, callVoicePreviewBtn));
}
if (micTestBtn) {
  micTestBtn.addEventListener("click", () => toggleMicTest());
}
[micSelect, callMicSelect].filter(Boolean).forEach((sel) => {
  sel.addEventListener("change", async () => {
    selectedMicId = sel.value || "";
    try { localStorage.setItem(MIC_STORAGE_KEY, selectedMicId); } catch (_) {}
    if (micSelect && micSelect !== sel) micSelect.value = selectedMicId;
    if (callMicSelect && callMicSelect !== sel) callMicSelect.value = selectedMicId;
    if (micTestStream) {
      stopMicTest();
      await toggleMicTest();
    } else if (captureCtx) {
      try {
        await restartMicStream();
        showToast(t("toast_mic_switched"), "success");
      } catch (err) {
        showError(formatMicError(err));
      }
    }
  });
});
if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
  navigator.mediaDevices.addEventListener("devicechange", () => refreshMicDevices());
}

callLangBtn.addEventListener("click", () => {
  callLangDrawer.hidden = !callLangDrawer.hidden;
  callLangBtn.classList.toggle("is-open", !callLangDrawer.hidden);
});

callSpeakSelect.addEventListener("change", () => {
  callSpeakSelect.classList.toggle("needs-attention", callSpeakSelect.value === "auto");
  sendLangConfig("call");
});
callListenSelect.addEventListener("change", () => sendLangConfig("call"));
callCleanupToggle.addEventListener("change", () => sendLangConfig("call"));

function runSwapAnimation(btn, speakSel, listenSel, source) {
  if (!speakSel || !listenSel || speakSel.value === "auto") return;
  const prev = speakSel.value;
  speakSel.value = listenSel.value;
  listenSel.value = prev;
  btn.classList.toggle("flipped");
  speakSel.classList.remove("swapped");
  listenSel.classList.remove("swapped");
  void speakSel.offsetWidth;
  speakSel.classList.add("swapped");
  listenSel.classList.add("swapped");
  sendLangConfig(source);
}

mySwapBtn.addEventListener("click", () => runSwapAnimation(mySwapBtn, mySpeakSelect, myListenSelect, "sidebar"));
callSwapBtn.addEventListener("click", () => runSwapAnimation(callSwapBtn, callSpeakSelect, callListenSelect, "call"));
if (idleSwapBtn) {
  idleSwapBtn.addEventListener("click", () => runSwapAnimation(idleSwapBtn, idleSpeakSelect, idleListenSelect, "idle"));
}
if (sideLangQuickBtn) {
  sideLangQuickBtn.addEventListener("click", () => {
    settingsDrawer.hidden = false;
    editNameBar.hidden = true;
    refreshAiLimits();
    refreshMicDevices();
  });
}

clearBtn.addEventListener("click", () => {
  transcriptLog.innerHTML = "";
  showChatEmpty();
});

if (idleOpenSettingsBtn) {
  idleOpenSettingsBtn.addEventListener("click", () => {
    settingsDrawer.hidden = false;
    editNameBar.hidden = true;
    refreshAiLimits();
  });
}

// Enter-key submissions & keyboard shortcuts
[authUsername, authPin].forEach((el) => {
  el.addEventListener("keydown", (e) => {
    if (e.key === "Enter") authSubmitBtn.click();
  });
});

editNameInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") saveNameBtn.click();
  if (e.key === "Escape") cancelNameBtn.click();
});

document.addEventListener("keydown", (e) => {
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  if (e.key === "Escape") {
    searchResults.hidden = true;
    settingsDrawer.hidden = true;
    editNameBar.hidden = true;
    return;
  }
  if (!typing && !appView.hidden) {
    if (e.key === "/") {
      e.preventDefault();
      addContactInput.focus();
    } else if ((e.key === "m" || e.key === "M") && (activeCallId || inSolo)) {
      e.preventDefault();
      muteBtn.click();
    }
  }
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js").catch(() => {});
}

if (window.VB_I18N) {
  window.VB_I18N.onChange(() => {
    for (const sel of [mySpeakSelect, callSpeakSelect, idleSpeakSelect].filter(Boolean)) {
      const autoOpt = sel.querySelector('option[value="auto"]');
      if (autoOpt) autoOpt.textContent = t("auto_detect");
    }
    renderLandingLanguages();
    renderVoiceOptions();
    authSubmitBtn.textContent = authMode === "register" ? t("auth_tab_up") : t("auth_tab_in");
    if (micTestBtn) micTestBtn.textContent = micTestStream ? t("stop_test") : t("test_mic");
    updatePasswordStrength();
    setConnStatus(lastConnState, lastConnKey);
    setMuteUi(isMuted);
    if (inSolo) setEndCallText(t("stop_practice"));
    else if (activeCallId) setEndCallText(t("end_call"));
    if (currentUser) {
      updateIdleLangSummary();
      updateUsernameDrawerState();
      renderContacts(cachedContacts);
      renderRequests(lastRequests.incoming, lastRequests.outgoing);
      renderCallHistory(lastCallHistory);
      refreshStatus();
      showChatEmpty();
      refreshMicDevices();
    }
  });
}

(async () => {
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
  } catch (_) {}
  localStorage.removeItem("vb_user"); // legacy, unauthenticated session format

  try {
    await loadLanguages();

    if (!saved || !saved.token || !saved.user) {
      authView.hidden = false;
      return;
    }

    authToken = saved.token;
    try {
      const res = await api("/api/profile");
      if (res.ok) {
        const data = await res.json();
        enterApp(data.user, saved.token);
      } else if (res.status !== 401) {
        authView.hidden = false;
      }
    } catch (_) {
      enterApp(saved.user, saved.token);
    }
  } finally {
    if (bootLoader) bootLoader.hidden = true;
  }
})();
