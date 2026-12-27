const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const source = readFileSync("web/media/app.js", "utf8").split("async function encodeFrame")[0];
const controls = { getContext: () => null };
const preview = vm.runInNewContext(source + "\n({ detailBoxes, warningBox, state, ppeAudio, playPpeAlert })", {
  document: { getElementById: () => controls, createElement: () => controls },
  performance: { now: () => 1000 },
});

test("speaker does not beep again for the same camera track on repeated paints", () => {
  let starts = 0;
  preview.state.camera = {};
  preview.state.active = true;
  preview.ppeAudio.enabled = true;
  preview.ppeAudio.context = {
    state: "running", currentTime: 0, destination: {},
    createOscillator: () => ({ frequency: {}, connect() {}, start() { starts++; }, stop() {} }),
    createGain: () => ({ gain: {}, connect() {} }),
  };
  const result = { people: [{ track_id: 1, states: { gloves: "missing" } }] };
  for (let i = 0; i < 20; i++) preview.playPpeAlert(result);
  assert.equal(starts, 1);
  preview.state.camera = null;
  preview.ppeAudio.enabled = false;
});

test("speaker reads the missing PPE in Vietnamese once without queuing speech", () => {
  let now = 1000;
  const spoken = [];
  const localVoice = { lang: "vi-VN", localService: true };
  const synth = { speaking: false, pending: false, getVoices: () => [localVoice],
    speak(message) { spoken.push(message); }, cancel() {} };
  const app = vm.runInNewContext(source + "\n({ state, ppeAudio, playPpeAlert })", {
    document: { getElementById: () => controls, createElement: () => controls },
    performance: { now: () => now },
    window: { speechSynthesis: synth, SpeechSynthesisUtterance: function(text) { this.text = text; } },
  });
  app.state.camera = {};
  app.state.active = true;
  app.ppeAudio.enabled = true;
  const result = { people: [{ track_id: 3, states: {
    "safety-vest": "missing", gloves: "missing", boots: "unknown", hardhat: "present",
  } }] };
  app.playPpeAlert(result);
  assert.equal(spoken.length, 1);
  assert.equal(spoken[0].text, "Cảnh báo. Đối tượng thiếu áo bảo hộ và găng tay.");
  assert.equal(spoken[0].voice, localVoice);
  for (let i = 0; i < 10; i++) app.playPpeAlert(result);
  assert.equal(spoken.length, 1);
  now += 31000;
  synth.speaking = true;
  app.playPpeAlert(result);
  assert.equal(spoken.length, 1);
  synth.speaking = false;
  app.playPpeAlert(result);
  assert.equal(spoken.length, 2);
  now += 31000;
  synth.getVoices = () => [{ lang: "vi-VN", localService: false }];
  app.playPpeAlert(result);
  assert.equal(spoken.length, 2, "remote voices must not receive alert text");
});

test("limb warnings use the requested concise labels and hide unknown states", () => {
  const person = { box: [.1, .1, .9, .9], states: { gloves: "missing", boots: "unknown" } };
  const warning = preview.warningBox(person, false, false);
  assert.equal(warning[1], "Thiếu găng tay");
  person.states.gloves = "unknown";
  assert.equal(preview.warningBox(person, false, false), null);
});

test("English local voice is used when Vietnamese is unavailable and test works without camera", () => {
  const messages = [];
  const english = { lang: "en-US", localService: true };
  const synth = { speaking: false, pending: false, getVoices: () => [english], speak(m) { messages.push(m); }, cancel() {} };
  const app = vm.runInNewContext(source + "\n({ state, ppeAudio, playPpeAlert, testPpeVoice })", {
    document: { getElementById: () => controls, createElement: () => controls },
    performance: { now: () => 1000 },
    window: { speechSynthesis: synth, SpeechSynthesisUtterance: function(text) { this.text = text; } },
  });
  app.testPpeVoice();
  assert.equal(messages[0].lang, "en-US");
  assert.equal(messages[0].text, "Safety alert voice is ready.");
  app.state.camera = {};
  app.state.active = true;
  app.ppeAudio.enabled = true;
  app.playPpeAlert({ people: [{ track_id: 1, states: { gloves: "missing", boots: "missing" } }] });
  assert.equal(messages[1].text, "Warning. Person is missing gloves and boots.");
});

test("a detail warning supersedes an overlapping old PPE box but keeps a neighbor's box", () => {
  const previous = [
    { kind: "helmet", box: [.2, .15, .28, .24] },
    { kind: "helmet", box: [.6, .2, .69, .3] },
    { kind: "vest", box: [.18, .27, .32, .55] },
  ];
  preview.state.result = { boxes: previous };
  const people = [{
    states: { hardhat: "missing", "safety-vest": "unknown" },
    regions: { hardhat: [.16, .12, .3, .26] },
  }];

  const boxes = preview.detailBoxes([], people);

  assert.equal(boxes.length, 2);
  assert.equal(boxes[0].box[0], .6);
  assert.equal(boxes[1].kind, "vest");
});

test("recorded alerts select exact combinations or single clips without inventing missing files", () => {
  const app = vm.runInNewContext(source + "\n({ recordedPpeClips })", {
    document: { getElementById: () => controls, createElement: () => controls },
  });
  assert.equal(app.recordedPpeClips(["gloves", "hardhat"])[0], "missing_helmet_gloves.mp3");
  assert.equal(Array.from(app.recordedPpeClips(["hardhat", "gloves", "boots"])).join(","),
    "missing_helmet.mp3,missing_gloves.mp3,missing_boots.mp3");
  assert.equal(app.recordedPpeClips(["unknown"] ).length, 0);
});

test("recorded audio is sequential, cancellable and does not replay on repaint", async () => {
  const clips = [];
  function Audio(url) {
    this.url = url;
    this.play = () => { clips.push(this); return Promise.resolve(); };
    this.pause = () => { this.paused = true; };
  }
  const app = vm.runInNewContext(source + "\n({ state, ppeAudio, playPpeAlert, stopPpeRecording })", {
    document: { getElementById: () => controls, createElement: () => controls },
    performance: { now: () => 1000 }, window: { Audio },
  });
  app.state.camera = {};
  app.state.active = true;
  app.ppeAudio.enabled = true;
  const result = { people: [{ track_id: 1, states: { hardhat: "missing", gloves: "missing", boots: "missing" } }] };
  app.playPpeAlert(result);
  app.playPpeAlert(result);
  assert.equal(clips.length, 1);
  assert.ok(clips[0].url.endsWith("missing_helmet.mp3"));
  clips[0].onended();
  assert.equal(clips.length, 2);
  app.stopPpeRecording();
  assert.equal(clips[1].paused, true);
  assert.equal(app.ppeAudio.playing, false);
});

test("a rejected audio play releases the player and calls fallback only once", async () => {
  let fallback = 0;
  function Audio() {
    this.play = () => Promise.reject(new Error("blocked"));
    this.pause = () => {};
  }
  const localControls = { getContext: () => null, textContent: "" };
  const app = vm.runInNewContext(source + "\n({ ppeAudio, playPpeRecording })", {
    document: { getElementById: () => localControls, createElement: () => localControls },
    window: { Audio },
  });
  app.playPpeRecording(["boots"], () => { fallback++; });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(app.ppeAudio.playing, false);
  assert.equal(fallback, 1);
});
