"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const test = require("node:test");
const client = require("../lib/aims_client");

const root = path.join(__dirname, "..");

function listen(handler) {
  const server = http.createServer(handler);
  return new Promise((resolve, reject) => {
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      resolve({ server, port: address.port });
    });
    server.on("error", reject);
  });
}

function close(server) {
  return new Promise((resolve) => server.close(() => resolve()));
}

function json(res, status, body) {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(payload),
  });
  res.end(payload);
}

test("manifest, package, and panel use the same plugin id", () => {
  const xml = fs.readFileSync(path.join(root, "manifest.xml"), "utf8");
  const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  const install = fs.readFileSync(path.join(root, "install.ps1"), "utf8");
  const uninstall = fs.readFileSync(path.join(root, "uninstall.ps1"), "utf8");
  assert.match(xml, /<Id>com\.aims\.studio\.panel<\/Id>/);
  assert.match(xml, /<Name>AI Media Studio<\/Name>/);
  assert.match(xml, /<FilePath>main\.js<\/FilePath>/);
  assert.match(xml, /<Version>2\.0\.0-rc8<\/Version>/);
  assert.equal(pkg.name, "com.aims.studio.panel");
  assert.equal(pkg.version, "2.0.0-rc8");
  assert.equal(pkg.main, "main.js");
  assert.match(main, /com\.aims\.studio\.panel/);
  assert.match(install, /com\.aims\.studio\.panel/);
  assert.match(uninstall, /com\.aims\.studio\.panel/);
  assert.match(main, /contextIsolation: true/);
  assert.match(main, /sandbox: true/);
  assert.match(main, /nodeIntegration: false/);
});

test("findAims uses 8000 when that port is AI Media Studio", async () => {
  const aims = await listen((req, res) => {
    json(res, 200, { ok: true, app: "AI Media Studio V2", version: "2.0.0-rc5", panel_api: 1 });
  });
  try {
    const found = await client.findAims([aims.port]);
    assert.equal(found.ok, true);
    assert.equal(found.port, aims.port);
    assert.equal(found.version, "2.0.0-rc5");
    assert.match(found.message, new RegExp(String(aims.port)));
  } finally {
    await close(aims.server);
  }
});

test("findAims skips a different program on the first port", async () => {
  const other = await listen((req, res) => {
    json(res, 200, { ok: true, app: "Not Studio" });
  });
  const aims = await listen((req, res) => {
    json(res, 200, { ok: true, app: "AI Media Studio V2", version: "9", panel_api: 1 });
  });
  try {
    const found = await client.findAims([other.port, aims.port]);
    assert.equal(found.ok, true);
    assert.equal(found.port, aims.port);
  } finally {
    await close(other.server);
    await close(aims.server);
  }
});

test("findAims reports when nothing is running", async () => {
  const server = await listen((req, res) => res.end());
  const port = server.port;
  await close(server.server);
  const found = await client.findAims([port]);
  assert.equal(found.ok, false);
  assert.equal(found.port, null);
  assert.equal(found.message, client.NOT_RUNNING);
});

test("findAims reports when the port answers but is not AI Media Studio", async () => {
  const other = await listen((req, res) => {
    res.writeHead(200, { "Content-Type": "text/html" });
    res.end("<html>nope</html>");
  });
  try {
    const found = await client.findAims([other.port]);
    assert.equal(found.ok, false);
    assert.match(found.message, /isn't AI Media Studio/);
  } finally {
    await close(other.server);
  }
});

test("pull posts the mode and keeps the clip link", async () => {
  let posted = null;
  const aims = await listen((req, res) => {
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      posted = { url: req.url, body: JSON.parse(Buffer.concat(chunks).toString("utf8")) };
      json(res, 200, {
        ok: true,
        message: 'Pulled "Kitchen".',
        note: "Used the clip under the playhead.",
        items: [
          {
            name: "Kitchen.mov",
            path: "C:\\clips\\Kitchen.mov",
            resolve: {
              clip_id: "abc",
              clip_name: "Kitchen",
              record_frame: 48,
              track_index: 1,
            },
          },
        ],
      });
    });
  });
  try {
    const result = await client.pullFromResolve(aims.port, "selection");
    assert.equal(posted.url, "/resolve/pull");
    assert.deepEqual(posted.body, { mode: "selection" });
    assert.equal(result.ok, true);
    assert.match(result.message, /Pulled "Kitchen"/);
    assert.match(result.message, /playhead/);
    assert.equal(result.link.clip_id, "abc");
    assert.equal(result.link.record_frame, 48);
    assert.equal(result.link.track_index, 1);
  } finally {
    await close(aims.server);
  }
});

test("pull shows the backend message when Resolve can't do it", async () => {
  const aims = await listen((req, res) => {
    json(res, 200, {
      ok: false,
      code: "scripting_disabled",
      message: "Set External scripting to Local.",
      items: [],
    });
  });
  try {
    const result = await client.pullFromResolve(aims.port, "frame");
    assert.equal(result.ok, false);
    assert.equal(result.message, "Set External scripting to Local.");
    assert.equal(result.link, null);
  } finally {
    await close(aims.server);
  }
});

test("latest result is the first generated item", async () => {
  const aims = await listen((req, res) => {
    assert.equal(req.url, "/library?source=generated");
    json(res, 200, {
      source: "generated",
      items: [
        { name: "newest.png", path: "C:\\out\\newest.png", kind: "image", song_name: "" },
        { name: "older.png", path: "C:\\out\\older.png", kind: "image" },
      ],
    });
  });
  try {
    const result = await client.latestResult(aims.port);
    assert.equal(result.ok, true);
    assert.equal(result.item.name, "newest.png");
    assert.equal(result.item.path, "C:\\out\\newest.png");
  } finally {
    await close(aims.server);
  }
});

test("send posts the newest result onto the timeline", async () => {
  let sent = null;
  const aims = await listen((req, res) => {
    if (req.url.startsWith("/library")) {
      json(res, 200, {
        items: [
          {
            name: "shot.png",
            path: "C:\\out\\shot.png",
            kind: "image",
            resolve: { clip_id: "from-file", record_frame: 10, track_index: 2, clip_name: "Src" },
          },
        ],
      });
      return;
    }
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      sent = JSON.parse(Buffer.concat(chunks).toString("utf8"));
      json(res, 200, { ok: true, message: "Placed on the timeline." });
    });
  });
  try {
    const result = await client.sendLatest(aims.port, {
      clip_id: "from-session",
      record_frame: 99,
      track_index: 3,
      clip_name: "Session",
    });
    assert.equal(result.ok, true);
    assert.equal(result.message, "Placed on the timeline.");
    assert.equal(sent.path, "C:\\out\\shot.png");
    assert.equal(sent.destination, "timeline");
    assert.equal(sent.type, "image");
    assert.equal(sent.source_clip_id, "from-file");
    assert.equal(sent.source_frame, 10);
  } finally {
    await close(aims.server);
  }
});

test("send uses the pulled clip when the result has no source link", async () => {
  const item = { name: "shot.png", path: "C:\\out\\shot.png", kind: "video", resolve: null };
  const payload = client.sendPayload(item, {
    clip_id: "abc",
    clip_name: "Kitchen",
    record_frame: 48,
    track_index: 1,
  });
  assert.equal(payload.destination, "timeline");
  assert.equal(payload.type, "video");
  assert.equal(payload.source_clip_id, "abc");
  assert.equal(payload.source_frame, 48);
  assert.equal(payload.source_track, 1);
  assert.equal(payload.source_clip_name, "Kitchen");
});

test("send does not call Resolve when there is no generated result", async () => {
  let posts = 0;
  const aims = await listen((req, res) => {
    if (req.method === "POST") posts += 1;
    json(res, 200, { source: "generated", items: [] });
  });
  try {
    const result = await client.sendLatest(aims.port, null);
    assert.equal(result.ok, false);
    assert.equal(result.message, client.NO_RESULT);
    assert.equal(posts, 0);
  } finally {
    await close(aims.server);
  }
});

test("an older studio is named instead of a raw method error", async () => {
  const old = await listen((req, res) => {
    if (req.url === "/health") {
      json(res, 200, { ok: true, app: "AI Media Studio V2", version: "old" });
      return;
    }
    res.writeHead(405, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ detail: "Method Not Allowed" }));
  });
  const current = await listen((req, res) => {
    json(res, 200, { ok: true, app: "AI Media Studio V2", version: "new", panel_api: 1 });
  });
  try {
    const onlyOld = await client.findAims([old.port]);
    assert.equal(onlyOld.ok, false);
    assert.equal(onlyOld.message, client.staleStudioMessage(old.port));
    assert.match(onlyOld.message, /older version/);
    assert.doesNotMatch(onlyOld.message, /Method Not Allowed/);

    const skipped = await client.findAims([old.port, current.port]);
    assert.equal(skipped.ok, true);
    assert.equal(skipped.port, current.port);
    assert.match(skipped.warning, /older version/);

    const pulled = await client.ingest(old.port, { path: "C:\\clip.mov" });
    assert.equal(pulled.ok, false);
    assert.equal(pulled.message, client.staleStudioMessage(old.port));
  } finally {
    await close(old.server);
    await close(current.server);
  }
});
