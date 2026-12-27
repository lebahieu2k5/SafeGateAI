"use strict";

(() => {
  const input = el("folder");
  const supported = /\.(jpe?g|png|webp|mp4|webm|mov)$/i;
  const imageType = /\.(jpe?g|png|webp)$/i;
  const run = el("folder-run");
  const stop = el("folder-stop");
  const downloadAll = el("folder-download-all");
  const downloadStatus = el("folder-download-status");
  const settings = el("folder-settings");
  const scan = el("folder-scan");
  const confidenceInput = el("folder-confidence");
  const status = el("folder-status");
  const comparison = el("folder-comparison");
  const original = el("folder-original");
  const processed = el("folder-processed");
  const region = el("folder-region");
  const regionContext = region.getContext("2d");
  const regionOutput = el("folder-region-result");
  const outputContext = regionOutput.getContext("2d");
  const regionStatus = el("folder-region-status");
  const scanRegion = el("folder-scan-region");
  const videoControls = el("folder-video-controls");
  const videoPlay = el("folder-video-play");
  const videoSeek = el("folder-video-seek");
  const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
  let entries = [];
  let unit = "tệp";
  let controller = null;
  let ignored = 0;
  let elapsed = 0;
  let started = null;
  let timer = null;
  let selected = null;
  let originalUrl = null;
  let appliedSettings = null;
  let zipping = false;
  let regionSource = null;
  let regionView = fullView;
  let regionResult = null;
  let regionRequest = null;
  let regionPan = null;

  function currentSettings() {
    return new URLSearchParams({ scan: scan.value, confidence: Number(confidenceInput.value) / 100 });
  }

  function updateRun() {
    const changed = appliedSettings !== null && appliedSettings !== currentSettings().toString();
    const complete = entries.every(entry => entry.url);
    run.disabled = Boolean(controller) || zipping || !entries.length || (complete && !changed);
    run.textContent = changed ? "Xử lý lại thư mục" : complete && appliedSettings !== null ?
      "Đã xử lý thư mục" : appliedSettings === null ? "Xử lý thư mục" : "Tiếp tục xử lý";
    downloadAll.disabled = Boolean(controller) || zipping || !entries.some(entry => entry.blob);
    updateRegion();
  }

  function updateSettings() {
    el("folder-threshold").value = confidenceInput.value + "%";
    el("folder-scan-note").textContent = scan.value === "detail" ?
      "Ảnh kiểm tra thêm vùng người ở xa. Video quét khoảng 8 lần mỗi giây." :
      "Dùng quy trình quét hiện tại. Video quét khoảng 4 lần mỗi giây.";
    invalidateRegion();
    paintRegion();
    updateRun();
  }

  function formatDuration(ms) {
    return ms < 1000 ? `${Math.round(ms)} ms` : `${number.format(ms / 1000)} giây`;
  }

  function regionReady() {
    return regionSource && (selected.video ? regionSource.readyState >= 2 && !regionSource.seeking :
      regionSource.complete && regionSource.naturalWidth > 0);
  }

  function updateRegion() {
    const ready = Boolean(regionReady());
    const zoomed = regionView.size < 1;
    el("folder-zoom-level").value = Math.round(100 / regionView.size) + "%";
    el("folder-zoom-in").disabled = !ready || regionView.size <= .25;
    el("folder-zoom-out").disabled = el("folder-zoom-reset").disabled = !ready || !zoomed;
    scanRegion.disabled = !ready || !state.ready || Boolean(regionRequest || controller);
    scanRegion.textContent = zoomed ? "Quét vùng đang xem" :
      selected?.video ? "Quét khung video hiện tại" : "Quét kỹ toàn ảnh";
    const showCrop = zoomed && Boolean(regionSource);
    original.hidden = showCrop;
    region.hidden = !showCrop;
    processed.hidden = Boolean(regionResult);
    regionOutput.hidden = !regionResult;
    region.dataset.zoomed = zoomed;
    region.tabIndex = zoomed ? 0 : -1;
    videoControls.hidden = !showCrop || !selected?.video;
    if (!videoControls.hidden) {
      videoPlay.textContent = regionSource.paused ? "Phát" : "Tạm dừng";
      videoPlay.disabled = !ready;
      const duration = regionSource.duration;
      videoSeek.disabled = !Number.isFinite(duration) || duration <= 0;
      videoSeek.max = videoSeek.disabled ? 0 : duration;
      videoSeek.value = regionSource.currentTime;
      el("folder-video-time").value = time(regionSource.currentTime);
    }
  }

  function regionFeedback(message = "") {
    regionStatus.textContent = message;
    regionStatus.hidden = !message;
  }

  function invalidateRegion() {
    regionRequest?.abort();
    regionRequest = null;
    regionResult = null;
    regionFeedback();
  }

  function drawRegion(context) {
    const canvas = context.canvas;
    const [width, height] = dimensions(regionSource);
    const { x, y, size } = regionView;
    const scale = Math.min(1, 960 / Math.max(width, height));
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    context.drawImage(regionSource, x * width, y * height, size * width, size * height,
      0, 0, canvas.width, canvas.height);
  }

  function paintRegion() {
    updateRegion();
    if (!regionReady()) return;
    if (!region.hidden) drawRegion(regionContext);
    if (!regionResult) return;
    drawRegion(outputContext);
    for (const { kind, box, score } of regionResult.boxes) {
      drawBoxLabel(outputContext, box, labels[kind] + " " + Math.round(score * 100) + "%", colors[kind]);
    }
    for (const person of regionResult.people) {
      const warning = warningBox(person, person.states.hardhat === "missing", person.states["safety-vest"] === "missing");
      if (warning) drawBoxLabel(outputContext, ...warning, "#ff6c78");
    }
  }

  function setRegionView(size, x, y) {
    const clamp = value => Math.max(0, Math.min(1 - size, value));
    regionView = { size, x: clamp(x), y: clamp(y) };
    invalidateRegion();
    paintRegion();
  }

  function zoomRegion(step) {
    if (!regionReady()) return;
    const { size, x, y } = regionView;
    const next = 1 / Math.min(4, Math.max(1, 1 / size + step));
    setRegionView(next, x + (size - next) / 2, y + (size - next) / 2);
  }

  scanRegion.addEventListener("click", async () => {
    if (scanRegion.disabled || !regionReady()) return;
    const source = regionSource;
    const isVideo = selected.video;
    if (isVideo) source.pause();
    const at = isVideo ? source.currentTime : 0;
    const view = regionView;
    const job = new AbortController();
    regionRequest = job;
    regionResult = null;
    paintRegion();
    regionFeedback("Đang quét vùng từ tệp gốc…");
    const timeout = setTimeout(() => job.abort(), 30000);
    try {
      let frame = await encodeFrame(source, view, 1280);
      if (regionRequest !== job) return;
      if (frame?.size > maxFrameBytes) frame = await encodeFrame(source, view, 640);
      if (regionRequest !== job) return;
      if (!frame) throw new Error("Không đọc được khung hình gốc.");
      const query = currentSettings();
      query.set("scan", "detail");
      const response = await fetch("/api/detect?" + query, { method: "POST", body: frame, signal: job.signal });
      if (response.status === 429) throw new Error("Model đang bận. Hãy quét lại sau khi lượt hiện tại hoàn tất.");
      if (!response.ok) throw new Error("Không quét được vùng đang xem.");
      const result = await response.json();
      if (regionRequest !== job) return;
      job.signal.throwIfAborted();
      regionResult = { boxes: result.boxes, people: view.size < 1 ? withoutClippedWarnings(result.people) : result.people };
      processed.querySelector("video")?.pause();
      const helmet = result.boxes.filter(item => item.kind === "helmet").length;
      const vest = result.boxes.filter(item => item.kind === "vest").length;
      const missingHelmet = regionResult.people.filter(item => item.states.hardhat === "missing").length;
      const missingVest = regionResult.people.filter(item => item.states["safety-vest"] === "missing").length;
      const alerts = [missingHelmet && "Thiếu mũ: " + missingHelmet, missingVest && "Thiếu áo: " + missingVest].filter(Boolean);
      const unclear = regionResult.people.filter(item => Object.values(item.states).includes("unknown")).length;
      regionFeedback([isVideo ? "Khung " + time(at) : "Đã quét ảnh", "Mũ: " + helmet, "Áo: " + vest,
        ...alerts, ...(unclear ? ["Chưa rõ PPE: " + unclear] : [])].join(" · "));
      paintRegion();
    } catch (error) {
      if (regionRequest === job) {
        regionFeedback(job.signal.aborted ? "Quét quá thời gian. Hãy thử lại." : error.message);
      }
    } finally {
      clearTimeout(timeout);
      if (regionRequest === job) {
        regionRequest = null;
        updateRegion();
      }
    }
  });

  el("folder-zoom-in").addEventListener("click", () => zoomRegion(.5));
  el("folder-zoom-out").addEventListener("click", () => zoomRegion(-.5));
  el("folder-zoom-reset").addEventListener("click", () => setRegionView(1, 0, 0));
  videoPlay.addEventListener("click", () => {
    const source = regionSource;
    if (!selected?.video || !source) return;
    if (source.paused) {
      source.play().catch(() => {
        if (source === regionSource) regionFeedback("Không phát được video gốc.");
      });
    } else {
      source.pause();
    }
  });
  videoSeek.addEventListener("input", () => {
    if (selected?.video && regionSource) regionSource.currentTime = videoSeek.valueAsNumber;
  });
  region.addEventListener("pointerdown", event => {
    if (regionView.size === 1 || event.button !== 0 || regionPan) return;
    const rect = region.getBoundingClientRect();
    const scale = Math.min(region.clientWidth / region.width, region.clientHeight / region.height);
    const width = region.width * scale, height = region.height * scale;
    if (Math.abs(event.clientX - rect.left - rect.width / 2) > width / 2 ||
        Math.abs(event.clientY - rect.top - rect.height / 2) > height / 2) return;
    regionPan = { id: event.pointerId, x: event.clientX, y: event.clientY, width, height, view: regionView };
    region.setPointerCapture(event.pointerId);
    region.dataset.dragging = true;
  });
  region.addEventListener("pointermove", event => {
    if (regionPan?.id !== event.pointerId) return;
    const { width, height, view, x, y } = regionPan;
    setRegionView(view.size, view.x - (event.clientX - x) * view.size / width,
      view.y - (event.clientY - y) * view.size / height);
  });
  region.addEventListener("lostpointercapture", () => {
    regionPan = null;
    delete region.dataset.dragging;
  });
  region.addEventListener("keydown", event => {
    const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!direction || regionView.size === 1) return;
    event.preventDefault();
    const { size, x, y } = regionView;
    setRegionView(size, x + direction[0] * size / 8, y + direction[1] * size / 8);
  });

  function clearPreview() {
    invalidateRegion();
    regionSource?.pause?.();
    regionSource = null;
    regionView = fullView;
    regionPan = null;
    delete region.dataset.dragging;
    selected?.preview.removeAttribute("aria-current");
    selected = null;
    original.replaceChildren();
    processed.querySelector("video")?.pause();
    processed.replaceChildren();
    if (originalUrl) URL.revokeObjectURL(originalUrl);
    originalUrl = null;
    comparison.hidden = true;
    updateRegion();
  }

  function showPreview(entry) {
    clearPreview();
    selected = entry;
    entry.preview.setAttribute("aria-current", "true");
    originalUrl = URL.createObjectURL(entry.file);
    el("folder-preview-title").textContent = entry.file.name;
    original.previousElementSibling.textContent = entry.video ? "Video gốc" : "Ảnh gốc";
    for (const [target, url, description] of [
      [original, originalUrl, "Trước nhận diện"],
      [processed, entry.url, "Sau nhận diện"],
    ]) {
      const media = document.createElement(entry.video ? "video" : "img");
      if (entry.video) {
        media.controls = true;
        media.preload = target === original ? "auto" : "metadata";
        media.setAttribute("aria-label", description);
      } else {
        media.alt = description + " · " + entry.file.name;
      }
      media.addEventListener("error", () => {
        if (media === regionSource) {
          invalidateRegion();
          regionSource = null;
          updateRegion();
        }
        const message = document.createElement("p");
        message.className = "hint";
        message.textContent = "Trình duyệt không đọc được định dạng này để xem trước.";
        media.replaceWith(message);
      }, { once: true });
      if (target === original) {
        regionSource = media;
        for (const event of entry.video ? ["loadeddata", "timeupdate", "pause", "seeked"] : ["load"]) {
          media.addEventListener(event, () => {
            if (media === regionSource) paintRegion();
          });
        }
        for (const event of entry.video ? ["seeking", "play"] : []) {
          media.addEventListener(event, () => {
            if (media !== regionSource) return;
            invalidateRegion();
            paintRegion();
          });
        }
      }
      media.src = url;
      target.append(media);
    }
    comparison.hidden = false;
    updateRegion();
  }

  function releaseResults() {
    clearPreview();
    for (const entry of entries) {
      if (entry.url) URL.revokeObjectURL(entry.url);
    }
  }

  function updateTiming() {
    const total = elapsed + (started === null ? 0 : performance.now() - started);
    const visible = started !== null || elapsed > 0;
    el("folder-metrics").hidden = el("folder-timing-note").hidden = !visible;
    el("folder-elapsed").textContent = formatDuration(total);
    const completed = entries.filter(entry => entry.url).length;
    const rate = completed * 1000 / total;
    el("folder-rate").textContent = completed && total > 0 ?
      `${rate < .01 ? "< 0,01" : number.format(rate)} ${unit}/giây` : "—";
  }

  function summarize() {
    const complete = entries.filter(entry => entry.url).length;
    const failures = entries.filter(entry => entry.state === "error").length;
    status.textContent = `${complete}/${entries.length} tệp hoàn tất` +
      (failures ? ` · ${failures} lỗi` : "") +
      (ignored ? ` · Bỏ qua ${ignored} tệp không hỗ trợ` : "");
  }

  el("choose-folder").addEventListener("click", () => input.click());
  scan.addEventListener("change", updateSettings);
  confidenceInput.addEventListener("input", updateSettings);
  confidenceInput.addEventListener("change", updateSettings);
  input.addEventListener("change", () => {
    const files = [...input.files];
    input.value = "";
    if (!files.length || controller || zipping) return;
    releaseResults();
    elapsed = 0;
    appliedSettings = null;
    downloadStatus.hidden = true;
    const list = el("folder-files");
    list.replaceChildren();
    entries = files.filter(file => supported.test(file.name)).map(file => {
      const row = document.createElement("li");
      const name = document.createElement("span");
      const result = document.createElement("span");
      result.className = "folder-actions";
      name.textContent = file.webkitRelativePath || file.name;
      result.textContent = "Chờ xử lý";
      row.append(name, result);
      return { file, row, result, state: "pending", url: null };
    });
    ignored = files.length - entries.length;
    unit = entries.every(entry => imageType.test(entry.file.name)) ? "ảnh" : "tệp";
    for (const entry of entries) list.append(entry.row);
    el("folder-panel").hidden = false;
    updateRun();
    summarize();
    updateTiming();
  });

  run.addEventListener("click", async () => {
    if (controller || zipping) return;
    if (!state.ready) {
      status.textContent = "Cần model PPE sẵn sàng để xử lý thư mục.";
      return;
    }
    const options = currentSettings();
    if (appliedSettings !== null && appliedSettings !== options.toString()) {
      releaseResults();
      elapsed = 0;
      for (const entry of entries) {
        entry.url = null;
        entry.blob = null;
        entry.state = "pending";
        entry.result.textContent = "Chờ xử lý";
      }
      summarize();
    }
    appliedSettings = options.toString();
    invalidateRegion();
    paintRegion();
    resetSource();
    const job = new AbortController();
    controller = job;
    el("choose-folder").disabled = run.disabled = true;
    downloadStatus.hidden = true;
    updateRun();
    settings.disabled = true;
    stop.hidden = false;
    started = performance.now();
    timer = setInterval(updateTiming, 250);
    updateTiming();
    try {
      for (const entry of entries) {
        if (job.signal.aborted) break;
        if (entry.url) continue;
        entry.state = "pending";
        entry.result.textContent = "Đang xử lý…";
        try {
          const extension = entry.file.name.split(".").pop().toLowerCase();
          const query = new URLSearchParams(options);
          query.set("extension", extension);
          if (!entry.file.size || entry.file.size > maxBytes) {
            throw new Error("Tệp rỗng hoặc vượt 150 MB.");
          }
          const fileStarted = performance.now();
          const response = await fetch("/api/export?" + query, {
            method: "POST", body: entry.file, signal: job.signal,
          });
          if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(typeof error.detail === "string" ? error.detail : "Không xuất được tệp.");
          }
          const blob = await response.blob();
          const duration = performance.now() - fileStarted;
          const video = blob.type.startsWith("video/");
          if (!blob.size || (!video && blob.type !== "image/png")) throw new Error("Kết quả không hợp lệ.");
          entry.url = URL.createObjectURL(blob);
          entry.blob = blob;
          entry.video = video;
          entry.state = "complete";
          const time = document.createElement("span");
          time.className = "folder-duration";
          time.textContent = formatDuration(duration);
          const preview = document.createElement("button");
          preview.type = "button";
          preview.className = "button compact";
          preview.textContent = "So sánh";
          preview.setAttribute("aria-controls", "folder-comparison");
          preview.addEventListener("click", () => showPreview(entry));
          entry.preview = preview;
          const link = document.createElement("a");
          link.href = entry.url;
          link.download = entry.file.name.replace(/\.[^.]+$/, "") + "-safegate." + (video ? "webm" : "png");
          entry.exportName = link.download;
          link.textContent = "Tải kết quả";
          link.setAttribute("aria-label", "Tải kết quả " + entry.file.name);
          entry.result.replaceChildren(time, preview, link);
          if (!selected) showPreview(entry);
        } catch (error) {
          entry.state = job.signal.aborted ? "pending" : "error";
          entry.result.textContent = job.signal.aborted ? "Đã dừng" : error.message;
        }
        summarize();
        updateTiming();
      }
    } finally {
      elapsed += performance.now() - started;
      started = null;
      clearInterval(timer);
      updateTiming();
      controller = null;
      stop.hidden = true;
      stop.disabled = false;
      el("choose-folder").disabled = false;
      settings.disabled = false;
      updateRun();
    }
  });
  downloadAll.addEventListener("click", async () => {
    if (downloadAll.disabled) return;
    const files = entries.filter(entry => entry.blob).map(entry => ({
      path: entry.file.webkitRelativePath,
      name: entry.exportName,
      blob: entry.blob,
    }));
    zipping = true;
    el("choose-folder").disabled = true;
    updateRun();
    downloadStatus.hidden = false;
    downloadStatus.textContent = "Đang tạo ZIP…";
    try {
      const zip = await folderZip(files, count => {
        downloadStatus.textContent = `Đang tạo ZIP · ${count}/${files.length} tệp`;
      });
      const url = URL.createObjectURL(zip);
      const link = document.createElement("a");
      link.href = url;
      link.download = "SafeGate-ket-qua.zip";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      downloadStatus.textContent = `Đã gửi lệnh tải ZIP gồm ${files.length} tệp.`;
    } catch (error) {
      downloadStatus.textContent = error.message || "Không tạo được ZIP. Bạn vẫn có thể tải từng tệp.";
    } finally {
      zipping = false;
      el("choose-folder").disabled = false;
      updateRun();
    }
  });
  stop.addEventListener("click", () => {
    stop.disabled = true;
    controller?.abort();
  });
  window.addEventListener("pagehide", event => {
    if (event.persisted) return;
    controller?.abort();
    releaseResults();
  });
})();
