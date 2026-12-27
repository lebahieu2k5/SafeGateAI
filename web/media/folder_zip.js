"use strict";

const zipCRC = Uint32Array.from({ length: 256 }, (_, value) => {
  for (let bit = 0; bit < 8; bit++) {
    value = (value >>> 1) ^ (value & 1 ? 0xedb88320 : 0);
  }
  return value;
});

async function folderZip(files, progress = () => {}) {
  const limit = 2_000_000_000;
  if (!files.length || files.length > 65535 || files.reduce((n, file) => n + file.blob.size, 0) > limit) {
    throw new Error("Gói ZIP vượt giới hạn 2 GB hoặc số lượng tệp cho phép.");
  }
  const encoder = new TextEncoder();
  const contents = [];
  const central = [];
  const used = new Set();
  const safePart = part => part.replace(/[\\:*?"<>|\x00-\x1f]/g, "_").replace(/[ .]+$/, "") || "_";
  const directories = files.map(({ path }) => (path || "").split("/").slice(0, -1)
    .filter(part => part && part !== "." && part !== "..")
    .map(safePart));
  for (const parts of directories) {
    for (let length = 1; length <= parts.length; length++) {
      used.add(parts.slice(0, length).join("/").toLowerCase());
    }
  }
  const now = new Date();
  const stamp = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
  const date = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
  const deadline = performance.now() + 30 * 60 * 1000;
  let offset = 0;
  let centralSize = 0;

  for (const [index, { name, blob }] of files.entries()) {
    const prefix = [...directories[index], ""].join("/");
    const filename = safePart(name.replaceAll("/", "_"));
    const extension = filename.lastIndexOf(".");
    const stem = extension < 0 ? filename : filename.slice(0, extension);
    const suffix = extension < 0 ? "" : filename.slice(extension);
    let path = prefix + filename;
    for (let counter = 2; used.has(path.toLowerCase()); counter++) {
      path = prefix + stem + "-" + counter + suffix;
    }
    used.add(path.toLowerCase());
    const encoded = encoder.encode(path);
    const local = new Uint8Array(30 + encoded.length);
    const record = new Uint8Array(46 + encoded.length);
    if (encoded.length > 65535 || offset + local.length + blob.size + centralSize + record.length + 22 > limit) {
      throw new Error("Gói ZIP vượt giới hạn 2 GB hoặc tên tệp quá dài.");
    }

    let crc = 0xffffffff;
    const reader = blob.stream().getReader();
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (performance.now() > deadline) throw new Error("Tạo ZIP vượt thời gian cho phép.");
        for (const byte of value) crc = (crc >>> 8) ^ zipCRC[(crc ^ byte) & 255];
      }
    } finally {
      await reader.cancel();
      reader.releaseLock();
    }
    crc ^= 0xffffffff;

    // ZIP32 STORE: PNG and WebM are already compressed. Keep their original blobs.
    const localView = new DataView(local.buffer);
    localView.setUint32(0, 0x04034b50, true);
    localView.setUint16(4, 20, true);
    localView.setUint16(6, 0x0800, true); // UTF-8 path
    localView.setUint16(10, stamp, true);
    localView.setUint16(12, date, true);
    localView.setUint32(14, crc, true);
    localView.setUint32(18, blob.size, true);
    localView.setUint32(22, blob.size, true);
    localView.setUint16(26, encoded.length, true);
    local.set(encoded, 30);

    const recordView = new DataView(record.buffer);
    recordView.setUint32(0, 0x02014b50, true);
    recordView.setUint16(4, 20, true);
    record.set(local.subarray(4, 30), 6);
    recordView.setUint32(42, offset, true);
    record.set(encoded, 46);
    contents.push(local, blob);
    central.push(record);
    offset += local.length + blob.size;
    centralSize += record.length;
    progress(index + 1);
  }

  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, files.length, true);
  end.setUint16(10, files.length, true);
  end.setUint32(12, centralSize, true);
  end.setUint32(16, offset, true);
  return new Blob([...contents, ...central, end.buffer], { type: "application/zip" });
}
