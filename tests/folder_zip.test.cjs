const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const folderZip = vm.runInNewContext(
  readFileSync("web/media/folder_zip.js", "utf8") + "\nfolderZip",
  { Blob, TextEncoder, performance },
);

test("ZIP keeps UTF-8 folder paths and avoids duplicate exported filenames", async () => {
  const source = new Blob(["123456789"]);
  const files = [
    { path: "Kho ảnh/mũ.jpg", name: "mũ-safegate.png", blob: source },
    { path: "Kho ảnh/mũ.png", name: "mũ-safegate.png", blob: source },
    { path: "Kho ảnh/video/a.mp4", name: "a-safegate.webm", blob: source },
  ];
  const progress = [];
  const zip = await folderZip(files, count => progress.push(count));
  const data = Buffer.from(await zip.arrayBuffer());
  const end = data.length - 22;
  assert.equal(data.readUInt32LE(end), 0x06054b50);
  assert.equal(data.readUInt16LE(end + 10), 3);
  let cursor = data.readUInt32LE(end + 16);
  const filenames = [];
  for (let index = 0; index < files.length; index++) {
    assert.equal(data.readUInt32LE(cursor), 0x02014b50);
    assert.equal(data.readUInt16LE(cursor + 8), 0x0800);
    assert.equal(data.readUInt32LE(cursor + 16), 0xcbf43926);
    const nameLength = data.readUInt16LE(cursor + 28);
    const start = data.readUInt32LE(cursor + 42);
    assert.equal(data.readUInt32LE(start), 0x04034b50);
    assert.equal(data.toString("utf8", start + 30 + nameLength, start + 39 + nameLength), "123456789");
    filenames.push(data.toString("utf8", cursor + 46, cursor + 46 + nameLength));
    cursor += 46 + nameLength;
  }
  assert.deepEqual(filenames, [
    "Kho ảnh/mũ-safegate.png", "Kho ảnh/mũ-safegate-2.png", "Kho ảnh/video/a-safegate.webm",
  ]);
  assert.deepEqual(progress, [1, 2, 3]);
});

test("ZIP refuses sizes beyond the download limit before reading blobs", async () => {
  await assert.rejects(folderZip([{ name: "large.webm", blob: { size: 2_000_000_001 } }]), /2 GB/);
});
