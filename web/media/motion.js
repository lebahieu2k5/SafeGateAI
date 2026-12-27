"use strict";

function trackFrame(result, previous, now, rate) {
  const gap = previous ? result.at - previous.at : 0;
  const last = gap > 0 && gap <= 1.6 * rate ? previous : null;
  const rendered = last && frameAt(last, now, rate);

  function match(items, oldItems, displayed, compatible) {
    const used = new Set();
    return items.map(item => {
      let best = -1;
      let distance = .65;
      oldItems?.forEach((old, index) => {
        if (used.has(index) || !compatible(item, old)) return;
        const width = Math.max(item.box[2] - item.box[0], old.box[2] - old.box[0], .01);
        const height = Math.max(item.box[3] - item.box[1], old.box[3] - old.box[1], .01);
        const dx = (item.box[0] + item.box[2] - old.box[0] - old.box[2]) / (2 * width);
        const dy = (item.box[1] + item.box[3] - old.box[1] - old.box[3]) / (2 * height);
        const score = Math.hypot(dx, dy);
        if (score < distance) { best = index; distance = score; }
      });
      if (best < 0) return null;
      used.add(best);
      const old = oldItems[best].box;
      const delta = [0, 1].map(i => (item.box[i] + item.box[i + 2] - old[i] - old[i + 2]) / 2);
      return { from: displayed?.[best], delta };
    });
  }

  return { ...result, shownAt: now, gap,
    movingBoxes: match(result.boxes, last?.boxes, rendered?.boxes, (a, b) => a.kind === b.kind),
    movingPeople: match(result.people, last?.people, rendered?.people,
      (a, b) => a.track_id === undefined || b.track_id === undefined || a.track_id === b.track_id),
  };
}

function frameAt(frame, time, rate) {
  const age = time - frame.at;
  if (age < -.04 || age > Math.min(1.6 * rate, frame.maxAge ?? Infinity)) return null;
  const ease = Math.max(0, Math.min(1, (time - frame.shownAt) / (.21 * rate)));
  const lead = Math.max(0, Math.min(.65, age / frame.gap, .4 * rate / frame.gap));
  const blend = (box, motion, from) => box.map((value, i) => {
    const target = value + Math.max(-.06, Math.min(.06, motion.delta[i % 2] * lead));
    const start = from?.[i] ?? value;
    return Math.min(1, Math.max(0, start + (target - start) * ease));
  });
  const position = (item, motion) => !motion ? item : { ...item, box: blend(item.box, motion, motion.from?.box) };
  return { ...frame,
    predicted: frame.movingBoxes.some(Boolean) || frame.movingPeople.some(Boolean),
    boxes: frame.boxes.map((item, i) => position(item, frame.movingBoxes[i])),
    people: frame.people.map((item, i) => {
      const motion = frame.movingPeople[i];
      if (!motion) return item;
      const regions = Object.fromEntries(Object.entries(item.regions ?? {}).map(([kind, box]) =>
        [kind, blend(box, motion, motion.from?.regions?.[kind])]));
      return { ...position(item, motion), regions };
    }),
  };
}

function currentFrame(frame, expected, mediaTime, maxAge) {
  return frame?.stream_id === expected.stream && frame.frame_id === expected.id &&
    frame.capture_timestamp === expected.captured && frame.timestamp === expected.at &&
    mediaTime >= expected.at - .04 && mediaTime - expected.at <= maxAge;
}

function timelineFrame(frames, mediaTime) {
  let low = 0, high = frames.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (frames[mid].at <= mediaTime + .001) low = mid + 1;
    else high = mid;
  }
  const selected = frames[low - 1];
  return selected && mediaTime - selected.at <= .5 ? selected : null;
}
