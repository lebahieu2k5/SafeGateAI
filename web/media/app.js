"use strict";

const el = id => document.getElementById(id);
const video = el("video");
const picture = el("picture");
const ctx = picture.getContext("2d");
const sample = document.createElement("canvas");
const sampleContext = sample.getContext("2d");
const labels = { helmet: "Mũ", vest: "Áo", gloves: "Găng tay", boots: "Ủng" };
const colors = { helmet: "#79e7bf", vest: "#f7bd75", gloves: "#93c5fd", boots: "#d8b4fe" };
const maxBytes = 150 * 1024 * 1024;
const maxFrameBytes = 2 * 1024 * 1024;
const maxVideoResultAge = .9;
const maxCameraResultAge = 1.6;
const timingNumber = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const fullView = { x: 0, y: 0, size: 1 };
const state = {
  ready: false, media: null, url: null, version: 0, generation: 0,
  active: false, result: null, request: null, timer: null, animation: null, stream: null,
  camera: null, cameraPending: false, roi: null,
  videoFile: null, videoExport: null,
  preScan: null, timeline: null,
  sampleAfter: 0, sampledAt: null, presentedAt: null, frameId: 0,
  stats: null,
  timingCount: 0, timingTotal: 0,
  view: fullView, detail: null, detailScan: false,
};

function feedback(message) {
  if (el("feedback").textContent !== message) el("feedback").textContent = message;
}

function formatProcessingTime(ms) {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${timingNumber.format(ms / 1000)} giây`;
}

function recordFileTiming(isVideo, ms) {
  if (isVideo) {
    state.timingCount++;
    state.timingTotal += ms;
    const average = state.timingTotal / state.timingCount;
    el("file-timing").textContent = `${formatProcessingTime(average)}/khung`;
    el("file-rate").textContent = `${timingNumber.format(1000 / Math.max(1, average))} khung/giây`;
  } else {
    el("file-timing").textContent = formatProcessingTime(ms);
  }
  el("file-timing-label").textContent = isVideo ? "Thời gian trung bình" : "Thời gian xử lý";
  el("file-timing-row").hidden = false;
  el("file-rate-row").hidden = !isVideo;
}

function updateButtons() {
  el("toggle").disabled = !state.ready || !state.media || Boolean(state.preScan);
  el("toggle").textContent = state.active ? "Dừng nhận diện" : "Bắt đầu nhận diện";
  el("save").disabled = !state.media || Boolean(state.camera);
  const saveVideo = el("save-video");
  saveVideo.hidden = !state.videoFile || state.media !== video;
  saveVideo.disabled = saveVideo.hidden || !state.ready || Boolean(state.videoExport || state.preScan);
  const scan = el("pre-scan");
  scan.disabled = saveVideo.hidden || !state.ready || Boolean(state.preScan || state.videoExport);
  scan.textContent = state.timeline ? "Quay lại quét trực tiếp" : "Quét trước để phát đồng bộ";
  el("realtime-stats").hidden = state.media !== video || Boolean(state.timeline);
  const camera = el("camera");
  const enabled = Boolean(state.camera || state.cameraPending);
  camera.textContent = enabled ? "Tắt camera" : "Bật camera";
  camera.setAttribute("aria-pressed", enabled);
  el("camera-source").disabled = state.cameraPending;
  const image = Boolean(state.media && state.media !== video);
  const zoomed = image && state.view.size < 1;
  el("zoom-controls").hidden = !image;
  el("zoom-level").value = Math.round(100 / state.view.size) + "%";
  el("zoom-out").disabled = el("zoom-reset").disabled = !zoomed;
  el("zoom-in").disabled = !image || state.view.size <= .25;
  el("scan-zoom").disabled = !image || !state.ready || state.active || Boolean(state.request);
  el("scan-zoom").textContent = zoomed ? "Quét vùng đang xem" : "Quét kỹ toàn ảnh";
  picture.dataset.zoomed = zoomed;
  picture.tabIndex = zoomed ? 0 : -1;
  el("results-title").textContent = state.detail ? "Kết quả vùng phóng to" : "Kết quả khung hình";
}

function setView(size, x, y) {
  const clamp = value => Math.max(0, Math.min(1 - size, value));
  if (state.detailScan) {
    state.generation++;
    state.active = false;
    clearTimeout(state.timer);
    state.request?.abort();
  }
  if (state.detail || state.detailScan) feedback("Đã đổi vùng xem.");
  if (state.detail || state.detailScan) el("file-timing-row").hidden = true;
  state.detail = null;
  state.detailScan = false;
  state.view = { size, x: clamp(x), y: clamp(y) };
  updateButtons();
  paint();
}

function zoomBy(step) {
  const { x, y, size } = state.view;
  const zoom = Math.min(4, Math.max(1, 1 / size + step));
  const next = 1 / zoom;
  setView(next, x + (size - next) / 2, y + (size - next) / 2);
}

function inView(box) {
  const { x, y, size } = state.view;
  return box.map((value, i) => (value - (i % 2 ? y : x)) / size);
}

function time(seconds) {
  const t = Math.floor(Number.isFinite(seconds) ? seconds : 0);
  return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0");
}

function refreshTransport() {
  el("elapsed").textContent = time(video.currentTime);
  el("duration").textContent = time(video.duration);
  el("seek").max = Number.isFinite(video.duration) ? video.duration : 0;
  el("seek").value = video.currentTime;
  el("play").textContent = video.paused ? "▶ Phát" : "Ⅱ Tạm dừng";
}

function visibleResult(mediaTime = video.currentTime) {
  if (state.timeline && state.media === video) return state.active ? timelineFrame(state.timeline, mediaTime) : null;
  const result = state.detail ?? state.result;
  if (!result) return null;
  if (state.media !== video) return result;
  if (video.paused) return Math.abs(video.currentTime - result.at) <= .07 ? result : null;
  return frameAt(result, mediaTime, video.playbackRate);
}

function drawLabel(box, label, color) {
  drawBoxLabel(ctx, state.detail ? box : inView(box), label, color);
}

function drawBoxLabel(ctx, box, label, color) {
  const { width, height } = ctx.canvas;
  const [x1, y1, x2, y2] = box.map((n, i) => n * (i % 2 ? height : width));
  if (x2 <= 0 || y2 <= 0 || x1 >= width || y1 >= height) return;
  const font = Math.max(12, width / 69);
  ctx.font = "600 " + font + "px Segoe UI";
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(2, width / 400);
  ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
  const labelWidth = ctx.measureText(label).width + 10;
  const textX = Math.max(0, Math.min(x1, width - labelWidth));
  const textY = y1 >= font + 7 ? y1 - font - 7 : Math.max(0, y1);
  ctx.fillStyle = color;
  ctx.fillRect(textX, textY, labelWidth, font + 7);
  ctx.fillStyle = "#101c24";
  ctx.fillText(label, textX + 5, textY + font);
}

function warningBox(item, showHelmet, showVest) {
  const limbs = ["gloves", "boots"].filter(kind => item.states[kind] === "missing");
  if (limbs.length) {
    const names = [...(showHelmet ? ["mũ"] : []), ...(showVest ? ["áo"] : []),
      ...limbs.map(kind => labels[kind].toLowerCase())];
    return [item.box, "Thiếu " + names.join(" + ")];
  }
  if (showHelmet && showVest) return [item.box, "Thiếu mũ + áo"];
  if (showHelmet && item.regions?.hardhat) return [item.regions.hardhat, "Thiếu mũ"];
  if (showVest && item.regions?.["safety-vest"]) return [item.regions["safety-vest"], "Thiếu áo"];
  return null;
}

function showWarnings(result) {
  playPpeAlert(result);
  let missingHelmet = 0;
  let missingVest = 0;
  let uncertain = 0;
  const limbCounts = { gloves: 0, boots: 0 };
  for (const item of result?.people ?? []) {
    const { hardhat, "safety-vest": vest } = item.states;
    if (hardhat === "missing") missingHelmet++;
    if (vest === "missing") missingVest++;
    for (const kind of Object.keys(limbCounts)) if (item.states[kind] === "missing") limbCounts[kind]++;
    const showHelmet = hardhat === "missing" && el("helmet").checked;
    const showVest = vest === "missing" && el("vest").checked;
    const warning = warningBox(item, showHelmet, showVest);
    if (warning) drawLabel(...warning, "#ff6c78");
    if (Object.values(item.states).includes("unknown")) {
      uncertain++;
    }
  }
  const summary = el("warnings");
  const alerts = [missingHelmet && "Thiếu mũ: " + missingHelmet,
    missingVest && "Thiếu áo: " + missingVest,
    ...Object.entries(limbCounts).map(([kind, count]) => count && "Thiếu " + labels[kind].toLowerCase() + ": " + count)].filter(Boolean);
  const message = alerts.length
    ? (state.media === video ? "Cảnh báo · " : "Dấu hiệu trong ảnh · ") + alerts.join(" · ")
    : uncertain ? "Chưa đủ quan sát để kết luận PPE." : "";
  if (summary.textContent !== message) summary.textContent = message;
  summary.classList.toggle("alert", alerts.length > 0);
  summary.hidden = !message;
}

const ppeAudio = { enabled: false, context: null, last: -Infinity, seen: new Map(), playing: false, player: null, recordingVersion: 0 };
const recordedPpeCombinations = new Set([
  "helmet", "vest", "gloves", "boots", "helmet_vest", "helmet_gloves", "helmet_boots",
  "vest_gloves", "vest_boots", "gloves_boots", "helmet_vest_gloves", "helmet_vest_gloves_boots",
]);
function recordedPpeClips(missing) {
  const parts = [["hardhat", "helmet"], ["safety-vest", "vest"], ["gloves", "gloves"], ["boots", "boots"]]
    .filter(([kind]) => missing.includes(kind)).map(([, file]) => file);
  if (!parts.length) return [];
  const combination = parts.join("_");
  return recordedPpeCombinations.has(combination) ? ["missing_" + combination + ".mp3"] :
    parts.map(part => "missing_" + part + ".mp3");
}
function stopPpeRecording() {
  ppeAudio.recordingVersion++;
  if (ppeAudio.player) {
    ppeAudio.player.onended = ppeAudio.player.onerror = null;
    ppeAudio.player.pause();
    ppeAudio.player.currentTime = 0;
  }
  ppeAudio.player = null;
  ppeAudio.playing = false;
}
function playPpeRecording(missing, fallback = () => {}) {
  const clips = recordedPpeClips(missing);
  if (!clips.length || typeof window === "undefined" || !window.Audio) return false;
  stopPpeRecording();
  const version = ppeAudio.recordingVersion;
  ppeAudio.playing = true;
  let index = 0;
  const fail = () => {
    if (version !== ppeAudio.recordingVersion) return;
    stopPpeRecording();
    feedback("Không phát được file MP3 cảnh báo; kiểm tra file hoặc quyền âm thanh trình duyệt.");
    fallback();
  };
  const next = () => {
    if (version !== ppeAudio.recordingVersion) return;
    if (index >= clips.length) {
      ppeAudio.player = null;
      ppeAudio.playing = false;
      return;
    }
    const player = new window.Audio("/assets/audio/" + clips[index++]);
    ppeAudio.player = player;
    player.preload = "auto";
    player.volume = 1;
    player.onended = next;
    player.onerror = fail;
    try { player.play()?.catch(fail); } catch { fail(); }
  };
  next();
  return true;
}
const spokenPpeNames = { hardhat: "mũ bảo hộ", "safety-vest": "áo bảo hộ", gloves: "găng tay", boots: "ủng" };
const englishPpeNames = { hardhat: "a safety helmet", "safety-vest": "a safety vest", gloves: "gloves", boots: "boots" };
function localPpeVoice() {
  if (typeof window === "undefined" || !window.speechSynthesis || !window.SpeechSynthesisUtterance) return null;
  const voices = window.speechSynthesis.getVoices().filter(voice => voice.localService);
  return voices.find(voice => /^vi(?:-|$)/i.test(voice.lang)) ??
    voices.find(voice => /^en(?:-|$)/i.test(voice.lang)) ?? null;
}
function speakPpeText(text, voice) {
  const message = new window.SpeechSynthesisUtterance(text);
  message.lang = voice.lang;
  message.voice = voice;
  message.rate = 1;
  message.volume = 1;
  message.onerror = () => feedback("Không đọc được cảnh báo. Kiểm tra giọng đọc và âm lượng hệ thống.");
  window.speechSynthesis.speak(message);
}
function testPpeVoice() {
  stopPpeRecording();
  if (typeof window !== "undefined") window.speechSynthesis?.cancel();
  if (playPpeRecording(["gloves"])) return;
  const voice = localPpeVoice();
  if (!voice) {
    feedback("Chưa có giọng Việt/Anh cục bộ. Chờ vài giây rồi thử lại hoặc cài giọng đọc trong Windows.");
    return;
  }
  window.speechSynthesis.cancel();
  speakPpeText(/^vi(?:-|$)/i.test(voice.lang) ? "Loa cảnh báo đã sẵn sàng." : "Safety alert voice is ready.", voice);
}
function playPpeAlert(result) {
  if (!ppeAudio.enabled || !state.camera || !state.active) return;
  if (ppeAudio.playing) return;
  const voice = localPpeVoice();
  const synth = voice ? window.speechSynthesis : null;
  if (synth && (synth.speaking || synth.pending)) return;
  const recorded = typeof window !== "undefined" && !!window.Audio;
  if (!recorded && !voice && (!ppeAudio.context || ppeAudio.context.state !== "running")) return;
  const now = performance.now();
  for (const [key, stamp] of ppeAudio.seen) if (now - stamp > 300000) ppeAudio.seen.delete(key);
  const person = (result?.people ?? []).find(item => {
    const missing = Object.keys(item.states).filter(k => k in spokenPpeNames && item.states[k] === "missing").sort();
    const key = state.generation + ":" + item.track_id + ":" + missing.join(",");
    if (!missing.length || item.track_id == null || now - (ppeAudio.seen.get(key) ?? -Infinity) < 30000 || now - ppeAudio.last < 5000) return false;
    ppeAudio.seen.set(key, now);
    while (ppeAudio.seen.size > 512) ppeAudio.seen.delete(ppeAudio.seen.keys().next().value);
    return true;
  });
  if (!person) return;
  ppeAudio.last = now;
  const missing = Object.keys(spokenPpeNames).filter(kind => person.states[kind] === "missing");
  if (playPpeRecording(missing, () => {
    if (!ppeAudio.enabled || !state.camera || !state.active) return;
    const fallbackVoice = localPpeVoice();
    if (fallbackVoice) {
      const vi = /^vi(?:-|$)/i.test(fallbackVoice.lang);
      const dictionary = vi ? spokenPpeNames : englishPpeNames;
      const names = missing.map(kind => dictionary[kind]);
      speakPpeText((vi ? "Cảnh báo. Đối tượng thiếu " : "Warning. Person is missing ") +
        names.join(", ") + ".", fallbackVoice);
    }
  })) return;
  if (synth) {
    const vietnamese = /^vi(?:-|$)/i.test(voice.lang);
    const dictionary = vietnamese ? spokenPpeNames : englishPpeNames;
    const names = Object.keys(dictionary).filter(k => person.states[k] === "missing").map(k => dictionary[k]);
    const list = names.length > 1 ? names.slice(0, -1).join(", ") + (vietnamese ? " và " : " and ") + names.at(-1) : names[0];
    speakPpeText((vietnamese ? "Cảnh báo. Đối tượng thiếu " : "Warning. Person is missing ") + list + ".", voice);
    return;
  }
  const oscillator = ppeAudio.context.createOscillator();
  const volume = ppeAudio.context.createGain();
  oscillator.frequency.value = 880;
  volume.gain.value = .12;
  oscillator.connect(volume);
  volume.connect(ppeAudio.context.destination);
  oscillator.start();
  oscillator.stop(ppeAudio.context.currentTime + .25);
}

function paintCameraRoi() {
  if (!state.camera || !state.roi) return;
  const [x1, y1, x2, y2] = state.roi;
  if (x1 === 0 && y1 === 0 && x2 === 1 && y2 === 1) return;
  const { width, height } = picture;
  const left = x1 * width, top = y1 * height;
  const right = x2 * width, bottom = y2 * height;
  ctx.save();
  ctx.fillStyle = "rgba(8, 18, 28, 0.36)";
  ctx.fillRect(0, 0, width, top);
  ctx.fillRect(0, bottom, width, height - bottom);
  ctx.fillRect(0, top, left, bottom - top);
  ctx.fillRect(right, top, width - right, bottom - top);
  ctx.strokeStyle = "#79e7bf";
  ctx.lineWidth = Math.max(2, width / 240);
  ctx.strokeRect(left, top, right - left, bottom - top);
  ctx.restore();
}

function paint(mediaTime) {
  if (!state.media || (state.media === video && (video.seeking || video.readyState < 2))) return;
  const [width, height] = dimensions(state.media);
  const { x, y, size } = state.view;
  ctx.drawImage(state.media, x * width, y * height, size * width, size * height,
    0, 0, picture.width, picture.height);
  paintCameraRoi();
  const result = visibleResult(typeof mediaTime === "number" ? mediaTime : video.currentTime);
  for (const kind of Object.keys(labels)) {
    const selected = el(kind).checked;
    const boxes = result?.boxes.filter(box => box.kind === kind) ?? [];
    const count = result && selected ? String(boxes.length) : "—";
    const field = el(kind + "-count");
    if (field.textContent !== count) field.textContent = count;
    if (!selected) continue;
    for (const item of boxes) {
      drawLabel(item.box, labels[kind] + " " + Math.round(item.score * 100) + "%", colors[kind]);
    }
  }
  showWarnings(result);
}

function animate() {
  if (state.animation !== null || state.media !== video || video.paused) return;
  const next = video.requestVideoFrameCallback?.bind(video) ?? requestAnimationFrame;
  state.animation = next((now, metadata) => {
    state.animation = null;
    const at = metadata?.mediaTime ?? video.currentTime;
    state.presentedAt = at;
    const presented = metadata?.presentedFrames ?? video.getVideoPlaybackQuality?.().totalVideoFrames;
    if (state.active && !state.timeline && !state.request && now >= state.sampleAfter) inspect(at, presented);
    paint(at);
    updateRealtimeStats(now, metadata);
    animate();
  });
}

function cancelAnimation() {
  if (state.animation === null) return;
  const cancel = video.cancelVideoFrameCallback?.bind(video) ?? cancelAnimationFrame;
  cancel(state.animation);
  state.animation = null;
}

function dimensions(source) {
  return source instanceof HTMLVideoElement ? [source.videoWidth, source.videoHeight] :
    [source.naturalWidth, source.naturalHeight];
}

function invalidate() {
  stopPpeRecording();
  if (typeof window !== "undefined") window.speechSynthesis?.cancel();
  state.generation++;
  state.request?.abort();
  state.result = null;
  state.detail = null;
  state.detailScan = false;
  state.timingCount = state.timingTotal = 0;
  el("file-timing-row").hidden = el("file-rate-row").hidden = true;
  state.stream = crypto.randomUUID();
  state.sampledAt = state.presentedAt = state.sampledNumber = null;
  state.stats = { since: performance.now(), updated: 0, rendered: 0, received: 0, stale: 0,
    busy: 0, skipped: 0, samples: 0, previousPresented: null, tracks: 0, latency: [] };
  clearTimeout(state.timer);
  state.timer = null;
  showWarnings(null);
}

function clearPreScan() {
  state.preScan?.abort();
  state.preScan = state.timeline = null;
  el("pre-scan-status").hidden = true;
}

function resetSource() {
  const version = ++state.version;
  state.videoExport?.abort();
  state.videoExport = null;
  state.videoFile = null;
  clearPreScan();
  el("video-export-status").hidden = true;
  state.active = false;
  state.media = null;
  state.view = fullView;
  state.cameraPending = false;
  invalidate();
  cancelAnimation();
  video.onloadeddata = null;
  video.onerror = null;
  video.pause();
  state.camera?.getTracks().forEach(track => track.stop());
  state.camera = null;
  video.srcObject = null;
  video.muted = el("sound").getAttribute("aria-pressed") === "true";
  video.removeAttribute("src");
  video.load();
  if (state.url) URL.revokeObjectURL(state.url);
  state.url = null;
  picture.hidden = true;
  stage.removeAttribute("data-camera");
  stage.style.removeProperty("--camera-aspect");
  el("drop").hidden = false;
  el("controls").hidden = true;
  el("file-info").textContent = "Chưa có tệp";
  for (const kind of Object.keys(labels)) el(kind + "-count").textContent = "—";
  updateButtons();
  return version;
}

function displaySource(source, name) {
  const [width, height] = dimensions(source);
  if (!width || !height) return false;
  const scale = Math.min(1, 1280 / Math.max(width, height));
  picture.width = Math.max(1, Math.round(width * scale));
  picture.height = Math.max(1, Math.round(height * scale));
  if (state.camera) {
    stage.toggleAttribute("data-camera", true);
    stage.style.setProperty("--camera-aspect", `${width} / ${height}`);
  }
  state.media = source;
  picture.hidden = false;
  el("drop").hidden = true;
  el("controls").hidden = source !== video || Boolean(state.camera);
  el("file-info").textContent = name;
  paint();
  updateButtons();
  return true;
}

function stopCamera(message) {
  resetSource();
  feedback(message);
}

function waitForCameraFrame() {
  if (video.readyState >= 2 && video.videoWidth && video.videoHeight) return Promise.resolve();
  return new Promise((resolve, reject) => {
    function finish(error) {
      clearTimeout(timer);
      video.removeEventListener("loadeddata", ready);
      video.removeEventListener("error", failed);
      video.removeEventListener("emptied", failed);
      if (error) reject(error);
      else resolve();
    }
    function ready() { finish(); }
    function failed() { finish(new Error("camera frame")); }
    const timer = setTimeout(failed, 8000);
    video.addEventListener("loadeddata", ready);
    video.addEventListener("error", failed);
    video.addEventListener("emptied", failed);
  });
}

function cameraError(error) {
  switch (error.name) {
    case "NotAllowedError":
    case "SecurityError":
      return "Camera bị chặn. Bấm biểu tượng bên trái thanh địa chỉ, đặt Camera thành Cho phép rồi thử lại.";
    case "NotFoundError":
    case "OverconstrainedError":
      return "Không tìm thấy camera. Kiểm tra camera trong Cài đặt Windows.";
    case "NotReadableError":
    case "AbortError":
      return "Không đọc được camera. Đóng ứng dụng khác đang dùng webcam rồi thử lại.";
    default:
      return "Camera chưa gửi được hình. Thử tắt rồi bật camera lại.";
  }
}

async function refreshCameraSources() {
  const devices = navigator.mediaDevices;
  if (!devices?.enumerateDevices) return;
  try {
    const cameras = (await devices.enumerateDevices()).filter(item => item.kind === "videoinput" && item.deviceId);
    const select = el("camera-source");
    const selected = select.value;
    select.replaceChildren(new Option("Camera mặc định", ""), ...cameras.map((item, index) =>
      new Option(item.label || `Camera ${index + 1}`, item.deviceId)));
    select.value = cameras.some(item => item.deviceId === selected) ? selected : "";
  } catch {
    // The browser can still open the default camera when enumeration is unavailable.
  }
}

function openCamera() {
  if (state.camera || state.cameraPending) {
    stopCamera("Đã tắt camera.");
    return;
  }
  startCamera();
}

async function startCamera() {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    feedback("Mở trang qua localhost để sử dụng camera.");
    return;
  }
  const deviceId = el("camera-source").value;
  const version = resetSource();
  state.cameraPending = true;
  updateButtons();
  feedback("Chờ bạn cho phép sử dụng camera.");
  try {
    const constraints = { width: { ideal: 640 }, height: { ideal: 480 } };
    if (deviceId) constraints.deviceId = { exact: deviceId };
    const camera = await navigator.mediaDevices.getUserMedia({ video: constraints, audio: false });
    if (version !== state.version) {
      camera.getTracks().forEach(track => track.stop());
      return;
    }
    state.camera = camera;
    void refreshCameraSources();
    for (const track of camera.getTracks()) {
      track.addEventListener("ended", () => {
        if (state.camera === camera) stopCamera("Camera đã ngắt kết nối.");
      });
    }
    video.muted = true;
    video.playbackRate = 1;
    video.srcObject = camera;
    feedback("Camera đã được cấp quyền. Đang chờ hình…");
    await Promise.all([waitForCameraFrame(), video.play()]);
    if (version !== state.version) return;
    if (!displaySource(video, "● Camera trực tiếp")) throw new Error("camera frame");
    state.cameraPending = false;
    state.active = state.ready;
    feedback(state.active ? "Đang quét camera trực tiếp…" : "Camera đang bật. Chưa có model nhận diện.");
    updateButtons();
    animate();
    schedule();
  } catch (error) {
    if (version !== state.version) return;
    stopCamera(cameraError(error));
  }
}

function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function downloadVideo() {
  const file = state.videoFile;
  if (!file || state.media !== video || !state.ready || state.videoExport || state.preScan) return;
  const job = new AbortController();
  state.videoExport = job;
  const status = el("video-export-status");
  status.hidden = false;
  status.textContent = "Đang xử lý toàn bộ video. Tệp WebM không kèm âm thanh.";
  updateButtons();
  const started = performance.now();
  try {
    const query = new URLSearchParams({
      extension: file.name.split(".").pop().toLowerCase(),
      confidence: Number(el("confidence").value) / 100,
    });
    const response = await fetch("/api/export?" + query, { method: "POST", body: file, signal: job.signal });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(typeof error.detail === "string" ? error.detail : "Không xuất được video.");
    }
    const blob = await response.blob();
    if (job.signal.aborted) return;
    if (!blob.size || blob.type !== "video/webm") throw new Error("Tệp video kết quả không hợp lệ.");
    downloadBlob(blob, file.name.replace(/\.[^.]+$/, "") + "-safegate.webm");
    status.textContent = `Video đã xử lý xong trong ${formatProcessingTime(performance.now() - started)}. Trình duyệt đã nhận yêu cầu tải xuống.`;
  } catch (error) {
    if (!job.signal.aborted) status.textContent = error.message || "Không xuất được video.";
  } finally {
    if (state.videoExport === job) {
      state.videoExport = null;
      updateButtons();
    }
  }
}

async function preScanVideo() {
  const file = state.videoFile;
  if (!file || state.media !== video || !state.ready || state.preScan || state.videoExport) return;
  if (state.timeline) {
    clearPreScan();
    invalidate();
    state.active = true;
    updateButtons();
    paint();
    schedule();
    return;
  }
  const status = el("pre-scan-status");
  status.hidden = false;
  if (video.duration > 60) {
    status.textContent = "Quét trước hỗ trợ video tối đa 60 giây. Bạn vẫn có thể quét trực tiếp hoặc tải video đã xử lý.";
    return;
  }
  const job = new AbortController();
  const wasActive = state.active;
  state.preScan = job;
  state.active = false;
  invalidate();
  paint();
  status.textContent = "Đang quét trước toàn bộ tệp để đồng bộ kết quả với thời điểm phát…";
  updateButtons();
  const started = performance.now();
  try {
    const query = new URLSearchParams({ output_mode: "timeline",
      extension: file.name.split(".").pop().toLowerCase(), confidence: Number(el("confidence").value) / 100 });
    const response = await fetch("/api/export?" + query, { method: "POST", body: file, signal: job.signal });
    const result = await response.json();
    if (!response.ok || !result.frames?.length) throw new Error(result.detail || "Không quét trước được video.");
    if (job.signal.aborted) return;
    state.timeline = result.frames;
    state.active = true;
    const elapsed = performance.now() - started;
    status.textContent = `Đã quét ${result.frames.length} khung trong ${formatProcessingTime(elapsed)} ` +
      `(${timingNumber.format(result.frames.length * 1000 / Math.max(1, elapsed))} khung/giây). ` +
      "Kết quả đi theo thời điểm phát và vị trí tua.";
    paint();
  } catch (error) {
    if (!job.signal.aborted) {
      status.textContent = error.message || "Không quét trước được video.";
      state.active = wasActive;
      schedule();
    }
  } finally {
    if (state.preScan === job) {
      state.preScan = null;
      updateButtons();
    }
  }
}

function openFile(file) {
  if (!file) return;
  const ext = file.name.split(".").pop().toLowerCase();
  const isVideo = ["mp4", "webm", "mov"].includes(ext);
  if (!isVideo && !["jpg", "jpeg", "png", "webp"].includes(ext)) {
    feedback("Định dạng chưa hỗ trợ. Chọn JPG, PNG, WEBP, MP4, WEBM hoặc MOV.");
    return;
  }
  if (file.size === 0 || file.size > maxBytes) {
    feedback("Chọn tệp có dung lượng từ 1 byte đến 150 MB.");
    return;
  }
  const version = resetSource();
  if (isVideo) state.videoFile = file;
  state.url = URL.createObjectURL(file);
  el("file-info").textContent = "Đang mở tệp…";
  feedback("Đang đọc tệp…");

  const source = isVideo ? video : new Image();
  function onError() {
    if (version !== state.version) return;
    state.active = false;
    state.media = null;
    invalidate();
    picture.hidden = true;
    el("drop").hidden = false;
    el("controls").hidden = true;
    el("file-info").textContent = "Chưa mở được tệp";
    feedback(isVideo ? "Trình duyệt không đọc được video. Hãy thử MP4 (H.264) hoặc WebM." :
      "Trình duyệt không đọc được ảnh này.");
    updateButtons();
  }
  function onLoaded() {
    if (version !== state.version || state.media === source) return;
    if (!displaySource(source, file.name)) { onError(); return; }
    if (isVideo) {
      video.playbackRate = Number(el("speed").value);
      refreshTransport();
    }
    feedback(state.ready ? "Sẵn sàng nhận diện." : "Có thể xem tệp. Chưa có model nhận diện.");
  }
  if (isVideo) {
    video.onloadeddata = onLoaded;
    video.onerror = onError;
  } else {
    source.onload = onLoaded;
    source.onerror = onError;
  }
  source.src = state.url;
}

function schedule(ms = 0) {
  clearTimeout(state.timer);
  state.sampleAfter = performance.now() + ms;
  if (state.media === video && !video.paused) return;
  if (state.active) state.timer = setTimeout(inspect, ms);
}

function updateRealtimeStats(now, metadata) {
  const stats = state.stats;
  if (!stats || !state.active || state.timeline) return;
  stats.rendered++;
  if (metadata?.presentedFrames !== undefined) stats.skipped += Math.max(0,
    metadata.presentedFrames - (stats.previousPresented ?? metadata.presentedFrames) - 1);
  stats.previousPresented = metadata?.presentedFrames ?? null;
  if (metadata && !stats.firstFrame) stats.firstFrame = metadata;
  if (now - stats.updated < 500 || !el("realtime-stats").open) return;
  stats.updated = now;
  const seconds = Math.max(.1, (now - stats.since) / 1000);
  const sorted = [...stats.latency].sort((a, b) => a - b);
  const percentile = p => Math.round(sorted[Math.ceil(p * sorted.length) - 1] ?? 0);
  const sourceFps = metadata && metadata.mediaTime > stats.firstFrame.mediaTime ?
    ((metadata.presentedFrames - stats.firstFrame.presentedFrames) /
     (metadata.mediaTime - stats.firstFrame.mediaTime)).toFixed(1) : "—";
  const displayed = visibleResult(state.presentedAt);
  el("realtime-stats-values").textContent =
    `Nguồn ${sourceFps} FPS · Vẽ ${(stats.rendered / seconds).toFixed(1)} FPS · AI ${(stats.received / seconds).toFixed(1)} FPS · ` +
    `P50/P95 ${percentile(.5)}/${percentile(.95)} ms · Đang xử lý ${Number(Boolean(state.request))} · ` +
    `Khung bỏ qua ${Math.max(0, stats.rendered + stats.skipped - stats.samples)} · ` +
    `Kết quả cũ ${stats.stale} · Máy chủ bận ${stats.busy} · Người theo dõi ${stats.tracks} · ` +
    `Hộp ${displayed ? displayed.predicted ? "ước lượng vị trí" : "từ model" : "—"}`;
}

function detailBoxes(detections, people) {
  const boxes = [...detections];
  for (const item of state.result?.boxes ?? []) {
    const [left, top, right, bottom] = inView(item.box);
    if (left < 0 || top < 0 || right > 1 || bottom > 1) continue;
    const area = (right - left) * (bottom - top);
    const overlap = ([x1, y1, x2, y2]) => Math.max(0, Math.min(right, x2) - Math.max(left, x1)) *
      Math.max(0, Math.min(bottom, y2) - Math.max(top, y1));
    const ppe = { helmet: "hardhat", vest: "safety-vest", gloves: "gloves", boots: "boots" }[item.kind];
    if (area <= 0 || people.some(person => {
      const region = person.regions?.[ppe];
      return person.states[ppe] === "missing" && region && overlap(region) >= .5 * area;
    })) continue;
    const duplicate = boxes.some(({ kind, box: [x1, y1, x2, y2] }) => {
      if (kind !== item.kind) return false;
      return overlap([x1, y1, x2, y2]) >= .55 * Math.min(area, (x2 - x1) * (y2 - y1));
    });
    if (!duplicate) boxes.push({ ...item, box: [left, top, right, bottom] });
  }
  return boxes;
}

function withoutClippedWarnings(people) {
  return people.map(person => {
    const [left, top, right, bottom] = person.box;
    if (left > .015 && top > .015 && right < .985 && bottom < .985) return person;
    return { ...person, states: Object.fromEntries(Object.entries(person.states)
      .map(([kind, value]) => [kind, value === "missing" ? "unknown" : value])) };
  });
}

async function encodeFrame(source, view, limit) {
  const [width, height] = dimensions(source);
  const scale = Math.min(view.size, limit / Math.max(width, height));
  sample.width = Math.max(1, Math.round(width * scale));
  sample.height = Math.max(1, Math.round(height * scale));
  sampleContext.drawImage(source, view.x * width, view.y * height,
    view.size * width, view.size * height, 0, 0, sample.width, sample.height);
  return new Promise(resolve => sample.toBlob(resolve, "image/jpeg", .92));
}

async function inspect(mediaTime = state.presentedAt ?? video.currentTime, presented) {
  if (!state.active || !state.media || state.request || state.timeline || state.videoExport) return;
  if (state.media === video && (video.seeking || video.readyState < 2)) return;
  const generation = state.generation;
  const source = state.media;
  const at = source === video ? Number(mediaTime.toFixed(6)) : 0;
  if (source === video && (at === state.sampledAt || (presented > 0 && presented === state.sampledNumber))) return;
  const started = performance.now();
  const frameIdentity = source === video ? {
    at, stream: state.stream, id: ++state.frameId, captured: Number(started.toFixed(3)),
  } : null;
  if (frameIdentity) {
    state.sampledAt = at;
    state.sampledNumber = presented;
    if (state.stats) state.stats.samples++;
  }
  const detail = state.detailScan;
  const zoomedScan = detail && state.view.size < 1;
  const view = zoomedScan ? state.view : fullView;
  const controller = new AbortController();
  state.request = controller;
  const timeout = setTimeout(() => controller.abort(), 20000);
  const confidence = Number(el("confidence").value) / 100;
  let repeat = true;
  let retryDelay = 0;
  try {
    let blob = await encodeFrame(source, view, source === video ? 640 : 1280);
    if (generation !== state.generation) return;
    if (blob?.size > maxFrameBytes) blob = await encodeFrame(source, view, 640);
    if (!blob || generation !== state.generation) return;
    feedback(detail ? (zoomedScan ? "Đang quét vùng phóng to…" : "Đang quét kỹ toàn ảnh…") :
      source === video && !video.paused ? "Đang nhận diện theo khung lấy mẫu…" : "Đang nhận diện khung hình…");
    const query = new URLSearchParams({ confidence });
    if (detail && source !== video) query.set("scan", "detail");
    if (frameIdentity) {
      query.set("stream_id", frameIdentity.stream);
      query.set("timestamp", at);
      query.set("frame_id", frameIdentity.id);
      query.set("capture_timestamp", frameIdentity.captured);
      if (state.camera) query.set("camera", "true");
    }
    const response = await fetch("/api/detect?" + query, {
      method: "POST", body: blob, signal: controller.signal,
    });
    if (generation !== state.generation) return;
    if (response.status === 429) {
      if (frameIdentity && state.stats) state.stats.busy++;
      state.sampledAt = state.sampledNumber = null;
      feedback("Đang chờ xử lý khung hình.");
      retryDelay = 500;
      return;
    }
    if (response.status === 409 && frameIdentity) return;
    if (!response.ok) throw new Error("detect");
    const result = await response.json();
    if (generation !== state.generation || controller.signal.aborted) return;
    const maxAge = state.camera ? maxCameraResultAge : Math.min(maxVideoResultAge, 1.6 * video.playbackRate);
    if (frameIdentity) {
      const stats = state.stats;
      if (!currentFrame(result.frame, frameIdentity, state.presentedAt ?? video.currentTime, maxAge)) {
        if (stats) stats.stale++;
        return;
      }
      if (stats) {
        stats.received++;
        stats.tracks = result.people.length;
        stats.latency.push(performance.now() - frameIdentity.captured);
        if (stats.latency.length > 60) stats.latency.shift();
      }
    }
    if (zoomedScan) {
      // Cropping can hide worn equipment. Avoid turning a clipped person into a warning.
      const people = withoutClippedWarnings(result.people);
      state.detail = { boxes: detailBoxes(result.boxes, people), people, at };
    } else {
      state.detail = null;
      const frame = { boxes: result.boxes, people: result.people, at, maxAge };
      state.result = source === video ? trackFrame(frame, state.result, state.presentedAt ?? video.currentTime,
                                                 video.playbackRate) : frame;
    }
    if (!state.camera) recordFileTiming(source === video, performance.now() - started);
    paint(source === video ? state.presentedAt ?? video.currentTime : undefined);
    feedback(detail ? (zoomedScan ? "Đã quét vùng phóng to." : "Đã quét kỹ toàn ảnh.") :
      state.camera ? "Đang quét camera trực tiếp." :
      source === video && !video.paused ? "Đang nhận diện theo khung lấy mẫu." :
      result.boxes.length ? "Đã nhận diện khung hình hiện tại." : "Không thấy mũ hoặc áo trong khung này.");
  } catch {
    if (generation === state.generation) {
      feedback("Không thể nhận diện khung hình. Hãy thử lại.");
      state.active = false;
      repeat = false;
    }
  } finally {
    clearTimeout(timeout);
    state.request = null;
    const changed = generation !== state.generation;
    const needsPausedFrame = state.media === video && video.paused && !state.timeline && !visibleResult() &&
      Number((state.presentedAt ?? video.currentTime).toFixed(6)) !== state.sampledAt;
    if (state.active && (changed || retryDelay || (repeat && source === video && (!video.paused || needsPausedFrame)))) {
      schedule(changed ? 0 : retryDelay);
    } else if (state.active && source !== video) {
      state.active = false;
    }
    if (!state.active) state.detailScan = false;
    updateButtons();
  }
}

el("file").addEventListener("change", event => {
  openFile(event.target.files[0]);
  event.target.value = "";
});
el("camera").addEventListener("click", openCamera);
el("camera-source").addEventListener("change", () => {
  if (state.camera && !state.cameraPending) startCamera();
});
navigator.mediaDevices?.addEventListener("devicechange", refreshCameraSources);
void refreshCameraSources();
window.addEventListener("pagehide", resetSource);
el("file-label").addEventListener("keydown", event => {
  if (["Enter", " "].includes(event.key)) {
    event.preventDefault();
    el("file").click();
  }
});
const stage = el("stage");
el("zoom-in").addEventListener("click", () => zoomBy(.5));
el("zoom-out").addEventListener("click", () => zoomBy(-.5));
el("zoom-reset").addEventListener("click", () => setView(1, 0, 0));
el("scan-zoom").addEventListener("click", () => {
  state.detailScan = true;
  state.active = true;
  updateButtons();
  schedule();
});

let pan = null;
picture.addEventListener("pointerdown", event => {
  if (state.view.size === 1 || event.button !== 0 || pan) return;
  const rect = picture.getBoundingClientRect();
  const scale = Math.min(rect.width / picture.width, rect.height / picture.height);
  pan = { id: event.pointerId, x: event.clientX, y: event.clientY,
    width: picture.width * scale, height: picture.height * scale, start: state.view };
  picture.setPointerCapture(event.pointerId);
  picture.dataset.dragging = true;
});
picture.addEventListener("pointermove", event => {
  if (pan?.id !== event.pointerId) return;
  const { size, x, y } = pan.start;
  setView(size, x - size * (event.clientX - pan.x) / pan.width,
    y - size * (event.clientY - pan.y) / pan.height);
});
picture.addEventListener("lostpointercapture", () => {
  pan = null;
  picture.dataset.dragging = false;
});
picture.addEventListener("keydown", event => {
  const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
  if (!direction || state.view.size === 1) return;
  event.preventDefault();
  const { x, y, size } = state.view;
  setView(size, x + direction[0] * size / 8, y + direction[1] * size / 8);
});
stage.addEventListener("dragover", event => {
  event.preventDefault();
  stage.classList.add("over");
});
stage.addEventListener("dragleave", event => {
  if (!stage.contains(event.relatedTarget)) stage.classList.remove("over");
});
stage.addEventListener("drop", event => {
  event.preventDefault();
  stage.classList.remove("over");
  openFile(event.dataTransfer.files[0]);
});
el("toggle").addEventListener("click", () => {
  if (!state.active && state.ready && state.media) {
    state.detail = null;
    state.detailScan = false;
    state.active = true;
    paint();
    schedule();
  } else {
    state.active = false;
    invalidate();
    paint();
    feedback("Đã dừng nhận diện.");
  }
  updateButtons();
});
el("confidence").addEventListener("input", () => {
  el("threshold").value = el("confidence").value + "%";
});
el("confidence").addEventListener("change", () => {
  const inspectAgain = state.active || (state.ready && state.media && state.media !== video && state.result);
  clearPreScan();
  invalidate();
  paint();
  if (inspectAgain) {
    state.active = true;
    schedule();
  }
  updateButtons();
});
for (const kind of Object.keys(labels)) el(kind).addEventListener("change", paint);
el("speed").addEventListener("change", () => { video.playbackRate = Number(el("speed").value); });
el("play").addEventListener("click", () => {
  if (video.paused) video.play().catch(() => feedback("Không phát được video này."));
  else video.pause();
});
function seek(seconds) {
  if (state.media === video && Number.isFinite(video.duration)) {
    video.currentTime = Math.min(video.duration, Math.max(0, seconds));
  }
}
el("seek").addEventListener("input", event => seek(Number(event.target.value)));
el("back").addEventListener("click", () => seek(video.currentTime - 5));
el("forward").addEventListener("click", () => seek(video.currentTime + 5));
el("sound").addEventListener("click", () => {
  video.muted = !video.muted;
  el("sound").textContent = video.muted ? "Bật tiếng" : "Tắt tiếng";
  el("sound").setAttribute("aria-pressed", video.muted);
});
if (document.fullscreenEnabled) {
  const fullscreen = el("fullscreen");
  fullscreen.hidden = false;
  fullscreen.addEventListener("click", async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await stage.closest(".player").requestFullscreen();
    } catch {
      feedback("Trình duyệt chưa thể mở toàn màn hình.");
    }
  });
  document.addEventListener("fullscreenchange", () => {
    fullscreen.textContent = document.fullscreenElement ? "Thoát toàn màn hình" : "Toàn màn hình";
  });
}
video.addEventListener("timeupdate", () => {
  if (!state.camera) refreshTransport();
});
video.addEventListener("play", () => {
  refreshTransport();
  animate();
  schedule();
});
for (const event of ["pause", "seeked"]) video.addEventListener(event, () => {
  if (state.media !== video) return;
  if (video.paused) cancelAnimation();
  refreshTransport();
  paint();
  schedule();
});
video.addEventListener("seeking", () => {
  if (state.media === video) invalidate();
});
el("save").addEventListener("click", () => {
  if (state.camera || !state.media) return;
  paint();
  picture.toBlob(blob => {
    if (blob) downloadBlob(blob, "safegate-frame.png");
  });
});
el("save-video").addEventListener("click", downloadVideo);
el("pre-scan").addEventListener("click", preScanVideo);

async function getStatus() {
  try {
    const response = await fetch("/api/status");
    if (!response.ok) throw new Error("status");
    const status = await response.json();
    state.ready = status.ready;
    const monitoringResponse = await fetch("/api/monitoring", { cache: "no-store" });
    if (monitoringResponse.ok) {
      const { monitoring: cfg, reload_warning: reloadWarning } = await monitoringResponse.json();
      state.roi = cfg.roi;
      el("monitoring-note").textContent = "ROI: " + cfg.roi.join(", ") +
        " · Ngưỡng có/thiếu: " + Math.round(cfg.positive_confidence * 100) + "/" + Math.round(cfg.negative_confidence * 100) +
        "% · Găng/ủng: " + Math.round(cfg.limb_confidence * 100) + "% · " + cfg.monitored.join(", ") +
        (cfg.roi.some((value, i) => value !== (i < 2 ? 0 : 1)) ? " · Khung xanh trên camera là vùng giám sát." : "") +
        (reloadWarning ? " " + reloadWarning : "");
    }
    el("model").dataset.ready = state.ready;
    el("model").textContent = state.ready ? "● Model sẵn sàng" : "○ Chưa có model";
    const notes = {
      preview: "Đang dùng model webcam để nhận diện mũ và áo. Cảnh báo thiếu PPE cần model nhận diện người và vùng đầu.",
      warnings: "Cảnh báo đỏ ở vùng đầu hoặc vùng áo thiếu bảo hộ.",
      inactive: "Chưa nạp được model. Kiểm tra tệp của app webcam hoặc chạy web với --model.",
    };
    el("model-note").textContent = notes[status.mode];
    if (status.pose_verification) {
      el("confidence-label").textContent = "Ngưỡng cho hộp chưa gắn với người";
      el("confidence").min = "35";
      el("threshold").value = el("confidence").value + "%";
      const folderConfidence = el("folder-confidence");
      folderConfidence.min = "35";
      el("folder-confidence-label").textContent = "Ngưỡng cho hộp chưa gắn với người";
      el("folder-threshold").value = folderConfidence.value + "%";
      el("model-note").textContent = "Kiểm tra lại dự đoán yếu ở vùng đầu và áo trước khi cảnh báo.";
    }
  } catch {
    el("model").textContent = "○ Mất kết nối SafeGate";
    el("model-note").textContent = "Khởi động lại máy chủ cục bộ rồi tải lại trang.";
  }
  updateButtons();
}
getStatus();
el("alert-speaker").addEventListener("click", async () => {
  try {
    if (ppeAudio.enabled) {
      ppeAudio.enabled = false;
      stopPpeRecording();
      window.speechSynthesis?.cancel();
      el("alert-speaker").setAttribute("aria-pressed", "false");
      el("alert-speaker").textContent = "Bật loa cảnh báo PPE";
      return;
    }
    if (!ppeAudio.context) ppeAudio.context = new (window.AudioContext || window.webkitAudioContext)();
    await ppeAudio.context.resume();
    ppeAudio.enabled = !ppeAudio.enabled;
    el("alert-speaker").setAttribute("aria-pressed", String(ppeAudio.enabled));
    el("alert-speaker").textContent = ppeAudio.enabled ? "Tắt loa cảnh báo PPE" : "Bật loa cảnh báo PPE";
    const voice = localPpeVoice();
    feedback("Đã bật âm thanh MP3 cảnh báo. Bấm Nghe thử để kiểm tra." +
      (voice ? " Giọng " + voice.lang + " dùng dự phòng khi file lỗi." : ""));
  } catch { feedback("Trình duyệt chưa cho phép âm thanh cảnh báo."); }
});
el("test-alert-speaker").addEventListener("click", testPpeVoice);
