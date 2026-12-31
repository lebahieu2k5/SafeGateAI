const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const app = readFileSync("web/media/app.js", "utf8").split("function animate()")[0];

function render(camera, roi) {
  const ops = [];
  const picture = { width: 640, height: 480, getContext: () => context };
  const video = { videoWidth: 640, videoHeight: 480, readyState: 2, currentTime: 0 };
  const context = {
    drawImage: () => ops.push(["frame"]),
    fillRect: (...rect) => ops.push(["dim", ...rect]),
    strokeRect: (...rect) => ops.push(["border", ...rect]),
    save() {},
    restore() {},
  };
  const field = { checked: false, textContent: "" };
  vm.runInNewContext(app + `
    state.camera = camera;
    state.roi = roi;
    state.media = video;
    dimensions = () => [640, 480];
    visibleResult = () => null;
    showWarnings = recordWarnings;
    paint();
  `, {
    camera, roi, recordWarnings: () => ops.push(["warnings"]),
    document: {
      getElementById: id => id === "video" ? video : id === "picture" ? picture : field,
      createElement: () => picture,
    },
  });
  return ops.filter(op => op[0] !== "dim" || (op[3] > 0 && op[4] > 0));
}

test("camera shows the right half of the actual frame as the monitoring area", () => {
  assert.deepEqual(render(true, [.5, 0, 1, 1]), [
    ["frame"],
    ["dim", 0, 0, 320, 480],
    ["border", 320, 0, 320, 480],
    ["warnings"],
  ]);
});

test("full-frame configuration and uploaded media keep the original preview", () => {
  assert.deepEqual(render(true, [0, 0, 1, 1]), [["frame"], ["warnings"]]);
  assert.deepEqual(render(false, [.5, 0, 1, 1]), [["frame"], ["warnings"]]);
});
