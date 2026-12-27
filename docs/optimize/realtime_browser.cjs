const { execFileSync } = require("node:child_process");
const { writeFileSync } = require("node:fs");
const { resolve } = require("node:path");

const phase = process.argv[2];
const port = Number(process.argv[3]);
const clip = resolve(process.argv[4] ?? "data/raw_videos/videooo/videoplayback.mp4");
if (!["before", "after", "parallel"].includes(phase) || !port) {
  throw new Error("Usage: realtime_browser.cjs before|after|parallel port [clip]");
}
const base = "http://127.0.0.1:" + port;
const files = { "/": ["index.html", "text/html"], "/assets/app.js": ["app.js", "application/javascript"],
  "/assets/motion.js": ["motion.js", "application/javascript"] };

async function main() {
  const tabs = await (await fetch("http://127.0.0.1:9234/json/list")).json();
  const socket = new WebSocket(tabs.find(tab => tab.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });
  let sequence = 0;
  const pending = new Map();
  function send(method, params = {}) {
    const id = ++sequence;
    socket.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
  }
  const stock = Object.fromEntries(Object.entries(files).map(([url, [name, mime]]) =>
    [url, { mime, body: execFileSync("git", ["show", "a53b1ae:web/media/" + name]).toString("base64") }]));
  socket.addEventListener("message", ({ data }) => {
    const message = JSON.parse(data);
    const waiter = pending.get(message.id);
    if (waiter) {
      pending.delete(message.id);
      if (message.error) waiter.reject(new Error(message.error.message));
      else waiter.resolve(message.result);
    }
    if (message.method === "Fetch.requestPaused") {
      const { requestId, request } = message.params;
      const fixture = stock[new URL(request.url).pathname];
      if (!fixture) void send("Fetch.continueRequest", { requestId });
      else void send("Fetch.fulfillRequest", { requestId, responseCode: 200, body: fixture.body,
        responseHeaders: [{ name: "Content-Type", value: fixture.mime + "; charset=utf-8" }] });
    }
  });
  try {
    const evalPage = async expression => {
      const answer = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
      if (answer.exceptionDetails) throw new Error(answer.exceptionDetails.exception?.description ?? "Page script failed");
      return answer.result.value;
    };
    await send("Page.enable");
    await send("DOM.enable");
    if (phase === "before") await send("Fetch.enable", { patterns: [{ urlPattern: base + "/*" }] });
    await send("Page.navigate", { url: base });
    await evalPage(`(async () => {
      const end = performance.now() + 5000;
      while (!document.querySelector("#model[data-ready=true]")) {
        if (performance.now() > end) throw new Error("Model not ready");
        await new Promise(r => setTimeout(r, 25));
      }
    })()`);
    const dom = await send("DOM.getDocument");
    const { nodeId } = await send("DOM.querySelector", { nodeId: dom.root.nodeId, selector: "#file" });
    await send("DOM.setFileInputFiles", { nodeId, files: [clip] });
    await evalPage(`(async () => {
      const end = performance.now() + 5000;
      while (state.media !== video) {
        if (performance.now() > end) throw new Error("Clip failed to load");
        await new Promise(r => setTimeout(r, 25));
      }
      window.originalFetch = fetch.bind(window);
      window.fetch = async (url, options) => {
        if (!String(url).startsWith("/api/detect?") || !window.sampledRequests) return originalFetch(url, options);
        const trace = window.sampledRequests;
        const start = performance.now();
        const at = +new URL(url, location.origin).searchParams.get("timestamp");
        const response = await originalFetch(url, options);
        trace.push({ at, ms: performance.now() - start, code: response.status });
        return response;
      };
    })()`);
    const results = {};
    for (const rate of phase === "parallel" ? [1] : [.25, .5, .75, 1, 1.5, 2]) {
      results[rate] = [];
      for (let repeat = 0; repeat < 5; repeat++) {
        const run = await evalPage(`(async () => {
          if (state.active) document.getElementById("toggle").click();
          video.pause();
          video.currentTime = 0;
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          while (video.seeking || state.request) await sleep(20);
          video.muted = true;
          video.playbackRate = ${rate};
          const trace = window.sampledRequests = [];
          let shown = 0, firstWarning = null, callback;
          const begin = performance.now();
          const observe = () => {
            shown++;
            const result = visibleResult();
            if (firstWarning === null && result?.people.some(p => Object.values(p.states).includes("missing"))) {
              firstWarning = (performance.now() - begin) / 1000;
            }
            callback = video.requestVideoFrameCallback(observe);
          };
          await video.play();
          callback = video.requestVideoFrameCallback(observe);
          document.getElementById("toggle").click();
          await sleep(2200);
          const media = video.currentTime;
          const elapsed = (performance.now() - begin) / 1000;
          const stale = state.stats?.stale ?? null;
          video.cancelVideoFrameCallback(callback);
          document.getElementById("toggle").click();
          video.pause();
          window.sampledRequests = null;
          const ok = trace.filter(item => item.code === 200);
          const sorted = ok.map(item => item.ms).sort((a, b) => a - b);
          return { requests: ok.length, render_fps: shown / elapsed, inference_fps: ok.length / elapsed,
            p95_ms: sorted[Math.ceil(sorted.length*.95)-1] ?? null, media, firstWarning,
            stale, trace };
        })()`);
        results[rate].push(run);
      }
      console.log("browser", phase, rate, results[rate].map(run => run.requests).join("/"));
    }
    if (phase === "after") {
      results.timeline = await evalPage(`(async () => {
        document.getElementById("pre-scan").click();
        const until = performance.now() + 60000;
        while (state.preScan && performance.now() < until) await new Promise(r => setTimeout(r, 40));
        if (!state.timeline?.length) throw new Error(document.getElementById("pre-scan-status").textContent);
        const sample = state.timeline[Math.floor(state.timeline.length / 2)];
        video.currentTime = sample.at + .02;
        while (video.seeking) await new Promise(r => setTimeout(r, 20));
        if (visibleResult()?.at !== sample.at) throw new Error("Seek did not select the expected sample");
        return { samples: state.timeline.length, seek_sample_at: visibleResult().at,
          first_warning_at: state.timeline.find(item => item.people.some(p => Object.values(p.states).includes("missing")))?.at };
      })()`);
    }
    writeFileSync("dist/realtime-review/browser-" + phase + ".json", JSON.stringify(results, null, 2));
  } finally {
    if (phase === "before") await send("Fetch.disable");
    socket.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
