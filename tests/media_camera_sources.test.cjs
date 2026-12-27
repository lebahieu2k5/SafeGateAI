const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const source = readFileSync("web/media/app.js", "utf8").split("function openFile")[0];

test("camera selection filters inputs and opens the selected device without audio", async () => {
  const select = { value: "", replaceChildren(...items) { this.options = items; } };
  const inputs = [
    { kind: "videoinput", deviceId: "laptop", label: "Integrated Webcam" },
    { kind: "audioinput", deviceId: "mic", label: "Microphone" },
    { kind: "videoinput", deviceId: "phone", label: "USB Camera" },
  ];
  const stream = { getTracks: () => [] };
  const requests = [];
  const widget = { getContext: () => ({}), play: async () => {} };
  const camera = vm.runInNewContext(source + `
    resetSource = () => ++state.version;
    updateButtons = feedback = animate = schedule = () => {};
    waitForCameraFrame = async () => {};
    displaySource = () => true;
    ({ refreshCameraSources, startCamera, state });
  `, {
    document: { getElementById: id => id === "camera-source" ? select : widget, createElement: () => widget },
    window: { isSecureContext: true },
    navigator: { mediaDevices: {
      enumerateDevices: async () => inputs,
      getUserMedia: async options => { requests.push(options); return stream; },
    } },
    Option: class { constructor(label, value) { this.label = label; this.value = value; } },
  });

  await camera.refreshCameraSources();
  assert.deepEqual(select.options.map(item => item.value), ["", "laptop", "phone"]);
  select.value = "phone";
  await camera.startCamera();
  assert.equal(requests[0].video.deviceId.exact, "phone");
  assert.equal(requests[0].video.width.ideal, 640);
  assert.equal(requests[0].audio, false);
  assert.equal(camera.state.camera, stream);
  assert.equal(select.value, "phone");

  inputs.pop();
  await camera.refreshCameraSources();
  assert.equal(select.value, "");
  await camera.startCamera();
  assert.equal(requests[1].video.deviceId, undefined);
});
