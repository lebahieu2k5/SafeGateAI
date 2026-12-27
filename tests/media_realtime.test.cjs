const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const app = readFileSync("web/media/app.js", "utf8").split('el("file").addEventListener')[0];
const motion = readFileSync("web/media/motion.js", "utf8");

function setup() {
  const widget = { getContext: () => ({}), value: "35" };
  const source = { ...widget, readyState: 2, currentTime: 1, paused: false, playbackRate: 1 };
  const requests = [];
  const scheduled = [];
  const runtime = vm.runInNewContext(motion + "\n" + app + `
    encodeFrame = async () => ({ size: 100 });
    updateButtons = feedback = showWarnings = paint = () => {};
    schedule = delay => scheduled.push(delay);
    state.media = video;
    state.active = true;
    state.stream = "initial";
    ({ inspect, invalidate, currentFrame, timelineFrame, state });
  `, {
    document: { getElementById: id => id === "video" ? source : widget, createElement: () => widget },
    crypto: { randomUUID: () => "next" }, URLSearchParams, AbortController, performance: { now: () => 16 }, scheduled,
    setTimeout, clearTimeout,
    fetch: (path, options) => new Promise(resolve => requests.push({ path, options, resolve })),
  });
  return { ...runtime, requests, scheduled, source };
}

function respond(request, changes = {}) {
  const query = new URLSearchParams(request.path.split("?")[1]);
  request.resolve({ ok: true, json: async () => ({
    boxes: [{ kind: "helmet", box: [.2, .2, .4, .4] }], people: [],
    frame: { stream_id: query.get("stream_id"), frame_id: +query.get("frame_id"),
      capture_timestamp: +query.get("capture_timestamp"), timestamp: +query.get("timestamp"), ...changes },
  }) });
}

test("uses a single request, deduplicates frames and ignores a response during seek", async () => {
  const player = setup();
  const first = player.inspect(1, 40);
  await Promise.resolve();
  await player.inspect(1.1, 41);
  assert.equal(player.requests.length, 1);
  respond(player.requests[0]);
  await first;
  assert.equal(player.state.result.at, 1);
  await player.inspect(1.01, 40);
  assert.equal(player.requests.length, 1);

  const pending = player.inspect(1.1, 41);
  await Promise.resolve();
  player.invalidate();
  assert.equal(player.requests[1].options.signal.aborted, true);
  respond(player.requests[1]);
  await pending;
  assert.equal(player.state.result, null);
  assert.equal(player.state.stream, "next");
});

test("expired and mismatched receipts cannot replace the overlay", async () => {
  const player = setup();
  const first = player.inspect(1, 40);
  await Promise.resolve();
  player.source.currentTime = 2;
  respond(player.requests[0]);
  await first;
  assert.equal(player.state.result, null);

  const second = player.inspect(2, 80);
  await Promise.resolve();
  respond(player.requests[1], { frame_id: 0 });
  await second;
  assert.equal(player.state.result, null);
});

test("pre-scanned samples follow PTS, seek backwards and expire across a gap", () => {
  const { timelineFrame } = setup();
  const frames = [{ at: 0 }, { at: .25 }, { at: 1.2 }];
  assert.equal(timelineFrame(frames, 1.23), frames[2]);
  assert.equal(timelineFrame(frames, .35), frames[1]);
  assert.equal(timelineFrame(frames, .2), frames[0]);
  assert.equal(timelineFrame(frames, .9), null);
});

test("pausing during inference schedules the final displayed frame once", async () => {
  const player = setup();
  const first = player.inspect(1, 40);
  await Promise.resolve();
  player.source.paused = true;
  player.source.currentTime = player.state.presentedAt = 1.2;
  respond(player.requests[0]);
  await first;
  assert.deepEqual(player.scheduled, [0]);
  const final = player.inspect();
  await Promise.resolve();
  respond(player.requests[1]);
  await final;
  assert.equal(player.state.result.at, 1.2);
  assert.deepEqual(player.scheduled, [0]);
});

test("file timing shows image duration and video sample throughput separately", () => {
  const fields = new Map();
  const field = id => {
    if (!fields.has(id)) fields.set(id, { getContext: () => ({}) });
    return fields.get(id);
  };
  const record = vm.runInNewContext(app + "\nrecordFileTiming", {
    document: { getElementById: field, createElement: () => field("canvas") },
  });

  record(false, 241.4);
  assert.equal(field("file-timing").textContent, "241 ms");
  assert.equal(field("file-rate-row").hidden, true);

  record(true, 200);
  record(true, 300);
  assert.equal(field("file-timing").textContent, "250 ms/khung");
  assert.equal(field("file-rate").textContent, "4 khung/giây");
  assert.equal(field("file-rate-row").hidden, false);
});
