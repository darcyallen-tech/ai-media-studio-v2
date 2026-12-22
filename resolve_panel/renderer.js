"use strict";

const TASKS = [
  { id: "image", label: "Image" },
  { id: "edit", label: "Edit" },
  { id: "video", label: "Video" },
  { id: "extend", label: "Extend" },
  { id: "audio", label: "Audio" },
  { id: "upscale", label: "Upscale" },
];

const ui = {
  task: "edit",
  models: [],
  modelId: "",
  frame: null,
  clip: null,
  used: null,
  results: [],
  freshItems: [],
  libraryItems: [],
  scope: "session",
  sessionStart: Date.now(),
  selected: null,
  generating: false,
  newCount: 0,
  connected: false,
  audioKind: "music",
  maskOn: false,
  estimateTimer: null,
  panelVersion: (window.aimsVersion && window.aimsVersion.PANEL_VERSION) || "",
};

const audioPlayer = window.aimsAudioPlayer
  ? window.aimsAudioPlayer.createPlayer()
  : null;

const $ = (id) => document.getElementById(id);

function setLog(text) {
  $("log").textContent = text || "";
}

function mediaUrl(item) {
  if (!item) return "";
  if (item.thumb) return item.thumb;
  if (item.thumb_url && ui.base) return ui.base + item.thumb_url;
  if (item.url && ui.base) return ui.base + item.url;
  return "";
}

function paintCard(button, item, emptyLabel) {
  button.classList.toggle("empty", !item);
  button.classList.toggle("on", !!(item && ui.used && item.path && ui.used.path === item.path));
  button.style.backgroundImage = item && mediaUrl(item) ? `url("${mediaUrl(item)}")` : "";
  const label = item ? item.timecode || item.name || emptyLabel : emptyLabel;
  button.innerHTML = `<span class="card-label">${label}</span>`;
}

function paintSources() {
  paintCard($("frame-card"), ui.frame, "Playhead frame");
  paintCard($("clip-card"), ui.clip, "Clip");
}

function audioKindApi() {
  return window.aimsAudioKinds;
}

function currentAudioKind() {
  const api = audioKindApi();
  return api ? api.normalizeKind(ui.audioKind) : ui.audioKind || "music";
}

function paintVersion(status) {
  const versionApi = window.aimsVersion;
  const panelVersion = (status && status.panel_version) || ui.panelVersion || (versionApi && versionApi.PANEL_VERSION) || "";
  ui.panelVersion = panelVersion;
  $("panel-version").textContent = panelVersion ? `Panel ${panelVersion}` : "";
  const notice = $("version-notice");
  const backendVersion = status && status.aims && status.aims.ok ? status.aims.version : "";
  const text = versionApi ? versionApi.mismatchNotice(panelVersion, backendVersion) : "";
  notice.hidden = !text;
  notice.textContent = text;
}

function paintStatus(status) {
  const aims = status.aims || {};
  const resolve = status.resolve || {};
  ui.connected = !!aims.ok;
  ui.base = aims.ok ? `http://127.0.0.1:${aims.port}` : "";
  if (aims.started_at) {
    const parsed = Date.parse(aims.started_at);
    if (Number.isFinite(parsed)) ui.sessionStart = parsed;
  }
  $("aims-dot").className = "dot" + (aims.ok ? (aims.warning ? " warn" : " ok") : "");
  $("aims-label").textContent = aims.ok ? `AIMS :${aims.port}` : "AIMS offline";
  $("resolve-dot").className = "dot" + (resolve.inside ? " ok" : "");
  $("resolve-label").textContent = resolve.detail || "Resolve offline";
  const spend = status.spend || (aims.spend && aims.spend.label) || "$0.00";
  $("spend").textContent = `Session ${spend}`;
  $("pin").classList.toggle("on", !!status.pinned);
  applyLayout(status.layout || "horizontal", status.showCard);
  $("pull-clip").disabled = !ui.connected || ui.generating;
  $("pull-frame").disabled = !ui.connected || ui.generating;
  paintVersion(status);
  if (aims.warning) setLog(aims.warning);
}

function selectedModel() {
  return ui.models.find((row) => row.id === ui.modelId) || ui.models[0] || null;
}

function fillSelect(select, values, current) {
  const list = values && values.length ? values : [];
  select.innerHTML = "";
  list.forEach((value) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    select.appendChild(option);
  });
  if (current && list.includes(current)) select.value = current;
  else if (list.length) select.value = list[0];
  select.parentElement.hidden = list.length === 0;
}

function nanoCard(model) {
  const ep = String((model && model.endpoint) || "").toLowerCase();
  if (ep.includes("svg-layering")) return "svg";
  if (ep.includes("layer-decomposition")) return "layers";
  if (ep.includes("dense-perception")) return "perception";
  return "";
}

function paintModelFields() {
  const model = selectedModel();
  const task = ui.task;
  fillSelect($("aspect"), model && model.aspect_choices, $("aspect").value);
  const resolutions = (model && (model.resolution_choices || model.factor_choices)) || [];
  fillSelect($("resolution"), resolutions, model && (model.default_resolution || model.default_factor));
  fillSelect($("duration"), model && model.duration_enum, model && model.default_duration);
  const variations = task === "image" || task === "edit" ? ["1", "2", "4"] : [];
  fillSelect($("variations"), variations, $("variations").value || "1");
  $("audio-field").hidden = !(model && model.supports_audio) || task !== "video";
  paintAudioKindPills();
  $("duration-field").hidden = !(task === "video" || task === "extend" || task === "audio");
  $("aspect-field").hidden = !(task === "image" || task === "edit" || task === "video");
  const card = nanoCard(model);
  $("nano").hidden = !card;
  $("layers-field").hidden = card !== "layers";
  $("layer-notes").hidden = card !== "layers";
  $("perception-field").hidden = card !== "perception";
  $("perception-target").hidden = card !== "perception" || $("perception").value !== "instance_segmentation";
  $("mask-toggle").hidden = task !== "edit";
  if (model) $("cost").textContent = ui.cost || "";
}

function paintAudioKindPills() {
  const bar = $("audio-kind-pills");
  const api = audioKindApi();
  const kinds = (api && api.AUDIO_KINDS) || [];
  bar.hidden = ui.task !== "audio";
  bar.innerHTML = "";
  if (ui.task !== "audio") return;
  kinds.forEach((kind) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", kind.id === currentAudioKind() ? "true" : "false");
    button.textContent = kind.label;
    if (kind.title) button.title = kind.title;
    button.className = kind.id === currentAudioKind() ? "on" : "";
    button.addEventListener("click", async () => {
      if (currentAudioKind() === kind.id) return;
      ui.audioKind = kind.id;
      paintAudioKindPills();
      paintModelFields();
      await loadModels();
      if (kind.id === "video_sfx" && !currentSource()) {
        setLog("Pull a clip first. Video SFX needs a video.");
      }
    });
    bar.appendChild(button);
  });
}

function paintModels() {
  const select = $("model");
  select.innerHTML = "";
  ui.models.forEach((row) => {
    const option = document.createElement("option");
    option.value = row.id;
    option.textContent = row.label || row.id;
    select.appendChild(option);
  });
  if (ui.modelId) select.value = ui.modelId;
  ui.modelId = select.value;
  paintModelFields();
}

function resultsApi() {
  return window.aimsResults;
}

function thumbSrc(item) {
  if (!item) return "";
  if (item.thumb) return item.thumb;
  const raw = item.thumb_url || ((item.kind === "image" || item.kind === "svg") && item.url) || "";
  if (!raw) return "";
  if (raw.indexOf("data:") === 0 || raw.indexOf("http") === 0) return raw;
  if (raw.indexOf("/") === 0 && ui.base) return ui.base + raw;
  return "";
}

function displayName(item) {
  const api = resultsApi();
  if (item && item.song_name) return item.song_name;
  if (api) return api.shortName(item && (item.filename || item.name));
  return (item && item.name) || "result";
}

function showResults(selectPath) {
  const api = resultsApi();
  const sessionOnly = ui.scope !== "library";
  ui.results = api
    ? api.mergeResults(ui.freshItems, ui.libraryItems, {
        sessionOnly,
        sessionStartMs: ui.sessionStart,
        limit: sessionOnly ? 24 : 48,
      })
    : ui.libraryItems;
  if (selectPath && api) {
    const key = api.pathKey(selectPath);
    ui.selected = ui.results.find((row) => api.pathKey(row.path) === key) || null;
  } else if (ui.selected && api) {
    const key = api.pathKey(ui.selected.path);
    ui.selected = ui.results.find((row) => api.pathKey(row.path) === key) || null;
  }
  paintResults();
}

function audioPathKey(item) {
  const api = resultsApi();
  return api ? api.pathKey(item && item.path) : String((item && item.path) || "");
}

function paintAudioCard(card, item) {
  const playerApi = window.aimsAudioPlayer;
  const wrap = document.createElement("div");
  wrap.className = "audio-player";
  const play = document.createElement("button");
  play.type = "button";
  play.className = "audio-play";
  play.title = "Play";
  play.textContent = "▶";
  const seek = document.createElement("input");
  seek.type = "range";
  seek.className = "audio-seek";
  seek.min = "0";
  seek.max = "1000";
  seek.value = "0";
  seek.setAttribute("aria-label", "Playback position");
  const time = document.createElement("span");
  time.className = "audio-time";
  time.textContent = "0:00/0:00";
  wrap.appendChild(play);
  wrap.appendChild(seek);
  wrap.appendChild(time);
  card.appendChild(wrap);

  const key = audioPathKey(item);
  wrap.dataset.path = key;
  play.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    ui.selected = item;
    $("result-name").textContent = displayName(item);
    const url = playerApi ? playerApi.playableUrl(item, ui.base) : "";
    if (!audioPlayer || !url) {
      setLog("Couldn't play that audio. Start AI Media Studio, then try again.");
      paintResults();
      return;
    }
    audioPlayer.toggle(key, url);
    paintSelection();
    syncAudioPlayers();
  });
  seek.addEventListener("pointerdown", (event) => event.stopPropagation());
  seek.addEventListener("click", (event) => event.stopPropagation());
  seek.addEventListener("input", (event) => {
    event.stopPropagation();
    if (!audioPlayer) return;
    const state = audioPlayer.state();
    if (state.path !== key) return;
    audioPlayer.seek(Number(seek.value) / 1000);
  });
}

function syncAudioPlayers() {
  const playerApi = window.aimsAudioPlayer;
  const state = audioPlayer ? audioPlayer.state() : { path: "", playing: false, current: 0, duration: 0 };
  document.querySelectorAll(".audio-player").forEach((wrap) => {
    const active = wrap.dataset.path === state.path;
    const play = wrap.querySelector(".audio-play");
    const seek = wrap.querySelector(".audio-seek");
    const time = wrap.querySelector(".audio-time");
    const playing = active && state.playing;
    if (play) {
      play.classList.toggle("on", playing);
      play.textContent = playing ? "❚❚" : "▶";
      play.title = playing ? "Pause" : "Play";
    }
    const current = active ? state.current : 0;
    const duration = active ? state.duration : 0;
    if (seek && document.activeElement !== seek) {
      seek.value = duration > 0 ? String(Math.round((current / duration) * 1000)) : "0";
    }
    if (time && playerApi) {
      time.textContent = `${playerApi.formatTime(current)}/${playerApi.formatTime(duration)}`;
    }
  });
}

function paintSelection() {
  const api = resultsApi();
  document.querySelectorAll("#result-grid .card").forEach((card) => {
    const selected = ui.selected && api && api.pathKey(ui.selected.path) === card.dataset.path;
    card.classList.toggle("selected", !!selected);
  });
  $("result-name").textContent = ui.selected ? displayName(ui.selected) : "Select a result";
  const locked = !ui.selected;
  ["to-pool", "to-timeline", "use-source", "open-app"].forEach((id) => {
    $(id).disabled = locked;
  });
}

function selectResult(item) {
  ui.selected = item;
  paintSelection();
}

function paintResults() {
  const grid = $("result-grid");
  grid.innerHTML = "";
  const noun = ui.scope === "library" ? "in the library" : "this session";
  $("result-count").textContent = ui.results.length ? `${ui.results.length} ${noun}` : ui.scope === "library" ? "library is empty" : "none this session";
  $("scope-session").classList.toggle("on", ui.scope !== "library");
  $("scope-library").classList.toggle("on", ui.scope === "library");
  const api = resultsApi();
  if (audioPlayer) audioPlayer.stopIfMissing(ui.results.map((item) => audioPathKey(item)));
  ui.results.forEach((item) => {
    const selected = ui.selected && api && api.pathKey(ui.selected.path) === api.pathKey(item.path);
    const audio = item.kind === "audio";
    const src = thumbSrc(item);
    const card = document.createElement(audio ? "div" : "button");
    if (!audio) card.type = "button";
    else {
      card.tabIndex = 0;
      card.setAttribute("role", "button");
    }
    card.dataset.path = api ? api.pathKey(item.path) : String(item.path || "");
    card.className = "card" + (selected ? " selected" : "") + (audio ? " audio" : "") + (!src && item.kind === "video" ? " video-fallback" : "");
    if (src && !audio) {
      const img = document.createElement("img");
      img.className = "thumb";
      img.alt = "";
      img.src = src;
      card.appendChild(img);
    } else {
      const mark = document.createElement("span");
      mark.className = "mark-icon";
      mark.textContent = audio ? "AUDIO" : item.kind === "video" ? "VIDEO" : (item.kind || "FILE").toUpperCase();
      card.appendChild(mark);
    }
    if (audio) paintAudioCard(card, item);
    const label = document.createElement("span");
    label.className = "card-label";
    label.textContent = displayName(item);
    card.appendChild(label);
    card.addEventListener("click", () => selectResult(item));
    if (audio) {
      card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectResult(item);
        }
      });
    }
    grid.appendChild(card);
  });
  paintSelection();
  syncAudioPlayers();
}

function paintGenerate() {
  const button = $("generate");
  button.classList.toggle("busy", ui.generating);
  button.disabled = !ui.connected && !ui.preview;
  button.innerHTML = ui.generating
    ? `<span class="bar"></span><span>${ui.progress || "Cancel"}</span>`
    : "Generate";
  document.body.classList.toggle("generating", ui.generating);
  const count = $("badge-count");
  count.hidden = ui.newCount < 1;
  count.textContent = String(ui.newCount);
  $("badge-status").textContent = ui.generating ? ui.progress || "Generating…" : "Connected";
  $("badge-title").textContent = (selectedModel() && selectedModel().label) || "AI Media Studio";
}

function currentSource() {
  const rows = [ui.used, ui.frame, ui.clip].filter(Boolean);
  const images = rows.filter((row) => row.kind === "image" || row.kind === "svg");
  const videos = rows.filter((row) => row.kind === "video");
  if (ui.task === "edit" || ui.task === "video") return images[0] || null;
  if (ui.task === "extend") return videos[0] || null;
  if (ui.task === "upscale") return images[0] || videos[0] || null;
  if (ui.task === "audio" && currentAudioKind() === "video_sfx") {
    return videos[0] || null;
  }
  return null;
}

function catalogQuery() {
  const source = currentSource();
  if (ui.task === "upscale") {
    return { mode: "tool", modality: "upscale", kind: source && source.kind === "video" ? "video" : "image" };
  }
  if (ui.task === "edit") return { mode: "image", modality: "i2i" };
  if (ui.task === "video") return { mode: "video", modality: source ? "i2v" : "t2v" };
  if (ui.task === "extend") return { mode: "video", modality: "extend" };
  if (ui.task === "audio") return { mode: "audio", modality: currentAudioKind() };
  return { mode: "image", modality: "t2i" };
}

async function loadModels() {
  if (!ui.connected || !window.aims) return;
  const source = currentSource();
  const pack = await window.aims.models({
    task: ui.task,
    audioKind: currentAudioKind(),
    sourceKind: source && source.kind,
  });
  ui.models = (pack && pack.models) || [];
  if (!ui.models.some((row) => row.id === ui.modelId)) ui.modelId = (pack && pack.default_id) || (ui.models[0] && ui.models[0].id) || "";
  paintModels();
  scheduleEstimate();
}

function scheduleEstimate() {
  clearTimeout(ui.estimateTimer);
  ui.estimateTimer = setTimeout(runEstimate, 250);
}

async function runEstimate() {
  if (!ui.connected || !window.aims) return;
  const model = selectedModel();
  if (!model) {
    $("cost").textContent = "";
    return;
  }
  const query = catalogQuery();
  const result = await window.aims.estimate({
    mode: query.mode,
    modality: query.modality,
    model_id: model.id,
    duration: $("duration").value || "",
    aspect: $("aspect").value || "",
    resolution: $("resolution").value || "",
    num_images: $("variations").value || "",
    kind: query.kind || "",
    factor: $("resolution").value || "",
  });
  ui.cost = (result && (result.cost || result.label)) || "";
  $("cost").textContent = ui.cost;
}

async function refreshLibrary(selectPath) {
  if (!ui.connected || !window.aims) return;
  const pack = await window.aims.library();
  ui.libraryItems = (pack && pack.items) || [];
  showResults(selectPath);
}

function sourceProblem() {
  const source = currentSource();
  const audioKind = currentAudioKind();
  if (ui.task === "edit" && !source) return "Pull a still or the playhead frame first. Edit needs a picture.";
  if (ui.task === "extend" && !source) return "Pull a clip first. Extend needs a video.";
  if (ui.task === "upscale" && !source) return "Pull a still or a clip first. Upscale needs a source.";
  if (ui.task === "audio" && audioKind === "video_sfx" && !source) {
    return "Pull a clip first. Video SFX needs a video.";
  }
  const promptOptional = ui.task === "upscale" || (ui.task === "audio" && audioKind === "video_sfx");
  if (!promptOptional && !$("prompt").value.trim()) return "Enter a prompt first.";
  if (!selectedModel()) return "Pick a model first.";
  return "";
}

async function maskPath() {
  if (!ui.maskOn) return "";
  const canvas = $("mask");
  const data = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
  let painted = false;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i] > 20) {
      painted = true;
      break;
    }
  }
  if (!painted) return "";
  const saved = await window.aims.saveMask(canvas.toDataURL("image/png"));
  return (saved && saved.path) || "";
}

function tabs() {
  const bar = $("tabs");
  bar.innerHTML = "";
  TASKS.forEach((task) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = task.label;
    button.className = task.id === ui.task ? "on" : "";
    button.addEventListener("click", async () => {
      ui.task = task.id;
      tabs();
      paintModelFields();
      await loadModels();
    });
    bar.appendChild(button);
  });
}

function applyLayout(layout, showCard) {
  document.body.className = `layout-${layout || "horizontal"}` + (ui.generating ? " generating" : "") + (showCard ? " show-card" : "");
}

function rememberPull(mode, result) {
  const item = result.items && result.items[0];
  if (!item) return;
  const card = {
    name: (item.resolve && item.resolve.clip_name) || item.name,
    kind: item.kind,
    path: item.path,
    thumb_url: item.thumb_url,
    url: item.url,
    timecode: item.resolve && item.resolve.record_frame != null ? String(item.resolve.record_frame) : "",
  };
  if (mode === "frame" || item.kind === "image") ui.frame = card;
  else ui.clip = card;
  paintSources();
}

async function pull(mode) {
  setLog(mode === "frame" ? "Grabbing the playhead frame…" : "Pulling the selected clip…");
  const result = await window.aims.pull(mode);
  setLog((result && result.message) || "Pull failed.");
  if (result && result.ok) rememberPull(mode, result);
}

function wireMask() {
  const canvas = $("mask");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  let drawing = false;
  function pos(event) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * canvas.width,
      y: ((event.clientY - rect.top) / rect.height) * canvas.height,
    };
  }
  canvas.addEventListener("pointerdown", (event) => {
    drawing = true;
    const point = pos(event);
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 16;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(point.x, point.y);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drawing) return;
    const point = pos(event);
    ctx.lineTo(point.x, point.y);
    ctx.stroke();
  });
  window.addEventListener("pointerup", () => {
    drawing = false;
  });
  $("mask-clear").addEventListener("click", () => {
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  });
}

function wireBadgeDrag() {
  const button = $("badge-button");
  let start = null;
  button.addEventListener("pointerdown", (event) => {
    start = { x: event.screenX, y: event.screenY, moved: false };
  });
  window.addEventListener("pointermove", (event) => {
    if (!start) return;
    const dx = event.screenX - start.x;
    const dy = event.screenY - start.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) start.moved = true;
    if (start.moved && window.aims) window.aims.moveBy(dx, dy);
    start.x = event.screenX;
    start.y = event.screenY;
  });
  window.addEventListener("pointerup", () => {
    if (start && !start.moved) window.aims.restore();
    start = null;
  });
}

function applyPreview(status) {
  ui.preview = true;
  ui.connected = true;
  ui.frame = status.frame;
  ui.clip = status.clip;
  ui.results = status.results || [];
  ui.selected = ui.results[0] || null;
  ui.models = status.model ? [status.model] : [];
  ui.modelId = status.model && status.model.id;
  ui.cost = status.cost || "";
  ui.generating = !!status.generating;
  ui.newCount = status.newCount || 0;
  ui.progress = status.progress || "";
  $("prompt").value = status.prompt || "";
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
  paintStatus(status);
  paintSources();
  paintModels();
  paintResults();
  paintGenerate();
  if (ui.selected) $("result-name").textContent = ui.selected.name;
  const thumbs = $("badge-thumbs");
  thumbs.innerHTML = "";
  ui.results.slice(0, 3).forEach((item) => {
    const img = document.createElement("img");
    img.src = mediaUrl(item);
    img.alt = item.name || "";
    thumbs.appendChild(img);
  });
  document.body.dataset.ready = "1";
}

async function boot() {
  tabs();
  wireMask();
  wireBadgeDrag();
  if (audioPlayer) audioPlayer.subscribe(() => syncAudioPlayers());
  paintVersion({ panel_version: ui.panelVersion, aims: { ok: false } });
  if (!window.aims) {
    setLog("Open this panel from Resolve's Workspace menu.");
    return;
  }
  const status = await window.aims.status();
  if (status && status.preview) {
    applyPreview(status);
    return;
  }
  paintStatus(status);
  await loadModels();
  await refreshLibrary();
  document.body.dataset.ready = "1";
  setInterval(async () => {
    const next = await window.aims.status();
    paintStatus(next);
  }, 8000);
}

$("prompt").addEventListener("input", () => {
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
});
$("model").addEventListener("change", () => {
  ui.modelId = $("model").value;
  paintModelFields();
  scheduleEstimate();
});
["aspect", "resolution", "duration", "variations"].forEach((id) => {
  $(id).addEventListener("change", () => {
    scheduleEstimate();
  });
});
$("perception").addEventListener("change", paintModelFields);
$("negative-toggle").addEventListener("click", () => {
  $("negative").hidden = !$("negative").hidden;
});
$("mask-toggle").addEventListener("click", () => {
  ui.maskOn = !ui.maskOn;
  $("mask-box").hidden = !ui.maskOn;
  $("mask-toggle").textContent = ui.maskOn ? "Mask: paint" : "Mask: none";
});
$("enhance").addEventListener("click", async () => {
  const model = selectedModel();
  const query = catalogQuery();
  setLog("Rewriting the prompt…");
  const result = await window.aims.enhance({
    prompt: $("prompt").value.trim(),
    model_id: model && model.id,
    mode: query.mode,
    modality: query.modality,
  });
  if (result && result.prompt) $("prompt").value = result.prompt;
  setLog((result && (result.error || "Prompt updated.")) || "Enhance failed.");
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
});
$("generate").addEventListener("click", async () => {
  if (ui.generating) {
    await window.aims.cancel();
    ui.generating = false;
    paintGenerate();
    setLog("Stopped waiting. If the job already started, it may still show up in Results.");
    return;
  }
  const problem = sourceProblem();
  if (problem) {
    setLog(problem);
    return;
  }
  const request = {
    task: ui.task,
    model: selectedModel(),
    source: currentSource(),
    settings: {
      prompt: $("prompt").value.trim(),
      negative: $("negative").value.trim(),
      aspect: $("aspect").value,
      resolution: $("resolution").value,
      duration: $("duration").value,
      variations: Number($("variations").value) || 1,
      audioOn: $("audio-on").checked,
      audioKind: currentAudioKind(),
      maskPath: await maskPath(),
      nano: {
        thinking: $("thinking").value,
        layers: $("layers").value,
        notes: $("layer-notes").value,
        perception: $("perception").value,
        target: $("perception-target").value,
      },
    },
  };
  ui.generating = true;
  ui.progress = "Generating…";
  paintGenerate();
  setLog("Generating…");
  const started = Date.now();
  const timer = setInterval(() => {
    const seconds = Math.round((Date.now() - started) / 1000);
    ui.progress = `Generating… ${seconds}s`;
    paintGenerate();
  }, 500);
  const result = await window.aims.generate(request);
  clearInterval(timer);
  ui.generating = false;
  paintGenerate();
  if (result && result.cancelled) {
    setLog("Stopped waiting. If the job already started, it may still show up in Results.");
    return;
  }
  setLog((result && (result.error || result.message || result.status)) || (result && result.ok ? "Done." : "Generate failed."));
  if (document.body.classList.contains("layout-min") && result && result.ok) ui.newCount += 1;
  let selectPath = "";
  if (result && result.ok && window.aimsResults) {
    const cards = window.aimsResults.cardsFromGenerate(result);
    if (cards.length) {
      ui.freshItems = cards.concat(ui.freshItems);
      selectPath = cards[0].path;
      showResults(selectPath);
    }
  }
  await refreshLibrary(selectPath);
  paintGenerate();
});
$("pull-clip").addEventListener("click", () => pull("selection"));
$("pull-frame").addEventListener("click", () => pull("frame"));
$("add-file").addEventListener("click", async () => {
  const result = await window.aims.browse();
  if (result && result.item) {
    const item = result.item;
    const card = { name: item.name, kind: item.kind, path: item.path, thumb_url: item.thumb_url, url: item.url };
    if (item.kind === "video") ui.clip = card;
    else ui.frame = card;
    paintSources();
  }
  if (result && result.message) setLog(result.message);
});
$("to-pool").addEventListener("click", () => send("pool"));
$("to-timeline").addEventListener("click", () => send("timeline"));
$("use-source").addEventListener("click", () => {
  if (!ui.selected) return;
  ui.used = ui.selected;
  if (ui.selected.kind === "video") ui.clip = ui.selected;
  else ui.frame = ui.selected;
  paintSources();
  setLog(`Using “${ui.selected.name}” as the source.`);
});
$("open-app").addEventListener("click", () => window.aims.advanced());
$("advanced").addEventListener("click", () => window.aims.advanced());
$("pin").addEventListener("click", async () => {
  const on = !$("pin").classList.contains("on");
  await window.aims.setPinned(on);
  $("pin").classList.toggle("on", on);
});
$("layout-toggle").addEventListener("click", async () => {
  const result = await window.aims.setLayout("toggle");
  applyLayout(result && result.layout);
});
$("minimize").addEventListener("click", async () => {
  ui.newCount = 0;
  await window.aims.minimize();
  applyLayout("min");
  paintGenerate();
});
$("badge-restore").addEventListener("click", async () => {
  ui.newCount = 0;
  await window.aims.restore();
  applyLayout("horizontal");
  paintGenerate();
});
$("close").addEventListener("click", () => window.aims.close());
$("scope-session").addEventListener("click", () => {
  ui.scope = "session";
  showResults();
});
$("scope-library").addEventListener("click", () => {
  ui.scope = "library";
  showResults();
});

async function send(destination) {
  if (!ui.selected) return;
  setLog(destination === "timeline" ? "Placing on the timeline…" : "Sending to the AI Generated bin…");
  const result = await window.aims.send({
    path: ui.selected.path,
    destination,
    type: ui.selected.kind,
    clip_name: ui.selected.name,
  });
  setLog((result && result.message) || "Send failed.");
}

if (window.aims && window.aims.onLayout) {
  window.aims.onLayout((payload) => applyLayout(payload.layout, payload.showCard));
}

boot();
