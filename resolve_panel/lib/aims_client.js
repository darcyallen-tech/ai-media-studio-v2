"use strict";

const http = require("http");

const APP_NAME = "AI Media Studio V2";
const PORTS = [8000, 8001];

const NOT_RUNNING =
  "AI Media Studio isn't running. Start it, then press Refresh.";
const WRONG_APP =
  "Port 8000 or 8001 is in use, but it isn't AI Media Studio. Close that other program, or start AI Media Studio.";
const NO_RESULT =
  "There's no generated result yet. Make a still or a clip in the AI Media Studio window, then try again.";

function requestJson(url, options) {
  const method = (options && options.method) || "GET";
  const timeoutMs = (options && options.timeoutMs) || 1500;
  const body = options && options.body != null ? options.body : null;
  const payload = body == null ? null : Buffer.from(JSON.stringify(body));
  return new Promise((resolve, reject) => {
    const req = http.request(
      url,
      {
        method,
        headers: payload
          ? {
              "Content-Type": "application/json",
              "Content-Length": payload.length,
            }
          : {},
        timeout: timeoutMs,
      },
      (res) => {
        const chunks = [];
        res.on("data", (chunk) => chunks.push(chunk));
        res.on("end", () => {
          const text = Buffer.concat(chunks).toString("utf8");
          if (!text) {
            resolve({ status: res.statusCode || 0, body: null });
            return;
          }
          try {
            resolve({ status: res.statusCode || 0, body: JSON.parse(text) });
          } catch (err) {
            reject(
              new Error(
                `AI Media Studio returned something that isn't a status message (HTTP ${res.statusCode || 0}).`,
              ),
            );
          }
        });
      },
    );
    req.on("timeout", () => {
      req.destroy();
      reject(new Error("timed out"));
    });
    req.on("error", reject);
    if (payload) req.write(payload);
    req.end();
  });
}

function messageFrom(body, fallback) {
  if (!body || typeof body !== "object") return fallback;
  if (typeof body.message === "string" && body.message.trim()) return body.message.trim();
  if (typeof body.detail === "string" && body.detail.trim()) return body.detail.trim();
  if (Array.isArray(body.detail) && body.detail[0] && body.detail[0].msg) {
    return String(body.detail[0].msg);
  }
  return fallback;
}

function isAimsHealth(status, body) {
  return status >= 200 && status < 300 && !!body && body.ok === true && body.app === APP_NAME;
}

async function findAims(ports) {
  const list = ports && ports.length ? ports : PORTS;
  let sawOther = false;
  for (const port of list) {
    const url = `http://127.0.0.1:${port}/health`;
    try {
      const { status, body } = await requestJson(url, { timeoutMs: 1500 });
      if (isAimsHealth(status, body)) {
        return {
          ok: true,
          port,
          version: body.version ? String(body.version) : "",
          message: `AI Media Studio is running on port ${port}.`,
        };
      }
      if (status) sawOther = true;
    } catch (err) {
      if (err && err.message && err.message.indexOf("isn't a status") !== -1) {
        sawOther = true;
      }
    }
  }
  return {
    ok: false,
    port: null,
    version: "",
    message: sawOther ? WRONG_APP : NOT_RUNNING,
  };
}

function baseUrl(port) {
  return `http://127.0.0.1:${port}`;
}

function linkFromItem(item) {
  if (!item || typeof item !== "object") return null;
  const resolve = item.resolve;
  if (!resolve || typeof resolve !== "object") return null;
  const frame = finiteInt(resolve.record_frame);
  const track = finiteInt(resolve.track_index);
  const clipId = resolve.clip_id ? String(resolve.clip_id) : "";
  const clipName = resolve.clip_name ? String(resolve.clip_name) : "";
  if (frame == null && track == null && !clipId && !clipName) return null;
  return {
    record_frame: frame,
    track_index: track,
    clip_id: clipId,
    clip_name: clipName,
  };
}

function finiteInt(value) {
  if (typeof value === "boolean" || value == null || value === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  return Math.round(number);
}

async function pullFromResolve(port, mode) {
  const kind = mode === "frame" ? "frame" : "selection";
  let status = 0;
  let body = null;
  try {
    const response = await requestJson(`${baseUrl(port)}/resolve/pull`, {
      method: "POST",
      body: { mode: kind },
      timeoutMs: 180000,
    });
    status = response.status;
    body = response.body;
  } catch (err) {
    return {
      ok: false,
      message: "Couldn't reach AI Media Studio. Start it, then press Refresh.",
      link: null,
      items: [],
    };
  }
  const fallback =
    kind === "frame"
      ? "Couldn't grab the playhead frame."
      : "Couldn't pull the selected clip.";
  const message = messageFrom(body, fallback);
  if (status >= 400 || !body || body.ok === false) {
    return { ok: false, message, link: null, items: [] };
  }
  const items = Array.isArray(body.items) ? body.items : [];
  const note = body.note && String(body.note).trim();
  const text = note ? `${message} ${note}` : message;
  return {
    ok: true,
    message: text,
    link: linkFromItem(items[0]),
    items,
  };
}

async function latestResult(port) {
  let status = 0;
  let body = null;
  try {
    const response = await requestJson(`${baseUrl(port)}/library?source=generated`, {
      timeoutMs: 8000,
    });
    status = response.status;
    body = response.body;
  } catch (err) {
    return {
      ok: false,
      item: null,
      message: "Couldn't read the Library. Start AI Media Studio, then press Refresh.",
    };
  }
  if (status >= 400) {
    return { ok: false, item: null, message: messageFrom(body, "Couldn't read the Library.") };
  }
  const items = body && Array.isArray(body.items) ? body.items : [];
  const item = items[0] || null;
  if (!item || !item.path) {
    return { ok: true, item: null, message: NO_RESULT };
  }
  const name = String(item.song_name || item.name || "result");
  return {
    ok: true,
    item: {
      name,
      path: String(item.path),
      kind: String(item.kind || ""),
      resolve: linkFromItem(item),
    },
    message: `Latest result: ${name}`,
  };
}

function sendPayload(item, sessionLink) {
  const link = item.resolve || sessionLink || null;
  const payload = {
    path: item.path,
    destination: "timeline",
  };
  if (item.kind === "image" || item.kind === "video" || item.kind === "audio") {
    payload.type = item.kind;
  }
  if (item.name) payload.clip_name = item.name;
  if (link) {
    if (link.record_frame != null) payload.source_frame = link.record_frame;
    if (link.track_index != null) payload.source_track = link.track_index;
    if (link.clip_id) payload.source_clip_id = link.clip_id;
    if (link.clip_name) payload.source_clip_name = link.clip_name;
  }
  return payload;
}

async function sendLatest(port, sessionLink) {
  const latest = await latestResult(port);
  if (!latest.ok) return { ok: false, message: latest.message };
  if (!latest.item) return { ok: false, message: latest.message };
  const payload = sendPayload(latest.item, sessionLink);
  let status = 0;
  let body = null;
  try {
    const response = await requestJson(`${baseUrl(port)}/resolve/send`, {
      method: "POST",
      body: payload,
      timeoutMs: 180000,
    });
    status = response.status;
    body = response.body;
  } catch (err) {
    return { ok: false, message: "Couldn't reach AI Media Studio. Start it, then press Refresh." };
  }
  const message = messageFrom(body, "Couldn't send the result back to Resolve.");
  if (status >= 400 || !body || body.ok === false) {
    return { ok: false, message };
  }
  return { ok: true, message, path: latest.item.path };
}

module.exports = {
  APP_NAME,
  PORTS,
  NOT_RUNNING,
  NO_RESULT,
  requestJson,
  findAims,
  pullFromResolve,
  latestResult,
  sendLatest,
  sendPayload,
  linkFromItem,
};
