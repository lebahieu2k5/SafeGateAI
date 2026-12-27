const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const source = readFileSync("web/media/app.js", "utf8").split("function openFile")[0];

test("uploads the whole video once and downloads only a finished WebM", async () => {
  const controls = { getContext: () => ({}) };
  const status = {};
  const requests = [];
  const downloads = [];
  const file = { name: "cong.truong.MP4" };
  let finish;
  const response = new Promise(resolve => { finish = resolve; });
  const { downloadVideo, state } = vm.runInNewContext(source + `
    updateButtons = () => {};
    downloadBlob = (blob, name) => downloads.push({ blob, name });
    state.ready = true;
    state.media = video;
    ({ downloadVideo, state });
  `, {
    document: {
      getElementById: id => id === "video-export-status" ? status : id === "confidence" ? { value: "42" } : controls,
      createElement: () => controls,
    },
    AbortController, URLSearchParams, downloads, performance: { now: () => 100 },
    fetch: (path, options) => { requests.push({ path, options }); return response; },
  });
  state.videoFile = file;

  const pending = downloadVideo();
  await downloadVideo();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].path, "/api/export?extension=mp4&confidence=0.42");
  assert.equal(requests[0].options.body, file);
  assert.equal(downloads.length, 0);

  const blob = { size: 500, type: "video/webm" };
  finish({ ok: true, blob: async () => blob });
  await pending;
  assert.equal(downloads[0].blob, blob);
  assert.equal(downloads[0].name, "cong.truong-safegate.webm");
  assert.equal(state.videoExport, null);
});
