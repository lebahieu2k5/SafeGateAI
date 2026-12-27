const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const motion = vm.runInNewContext(
  readFileSync("web/media/motion.js", "utf8") + "\n({ trackFrame, frameAt })",
);
const sample = (at, x) => ({ at, people: [], boxes: [{ kind: "helmet", box: [x, .2, x + .12, .32] }] });

test("boxes survive normal inference gaps and move smoothly between samples", () => {
  const first = motion.trackFrame(sample(1, .2), null, 1.3, 1);
  assert.equal(motion.frameAt(first, 1.8, 1).boxes.length, 1);
  const next = motion.trackFrame(sample(1.6, .26), first, 1.9, 1);
  const start = motion.frameAt(next, 1.9, 1).boxes[0].box[0];
  const eased = motion.frameAt(next, 2.05, 1).boxes[0].box[0];
  assert.equal(start, .2);
  assert.ok(eased > start && eased < .32);
  assert.equal(motion.frameAt(next, 4, 1), null);
});

test("an empty result clears the overlay and stale frames expire at higher playback speed", () => {
  const first = motion.trackFrame(sample(1, .2), null, 1.3, 1);
  assert.equal(motion.frameAt(first, 4.4, 2), null);
  const empty = motion.trackFrame({ at: 1.6, boxes: [], people: [] }, first, 1.7, 1);
  assert.equal(motion.frameAt(empty, 1.8, 1).boxes.length, 0);
});

test("a new person never inherits the previous tracker ID's position", () => {
  const frame = (at, x, track_id) => ({ at, boxes: [], people: [{ track_id, box: [x, .2, x + .2, .7] }] });
  const first = motion.trackFrame(frame(1, .2, 1), null, 1.2, 1);
  const second = motion.trackFrame(frame(1.3, .24, 2), first, 1.5, 1);
  assert.equal(motion.frameAt(second, 1.5, 1).people[0].box[0], .24);
});
