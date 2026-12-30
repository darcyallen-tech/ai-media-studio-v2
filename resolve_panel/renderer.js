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
  slots: { start_still: null, end_still: null, source_video: null, ref_images: [] },
  results: [],
  freshItems: [],
  libraryItems: [],
  scope: "session",
  sessionStart: Date.now(),
  selected: null,
  generating: false,
  newCount: 0,
  connected: false,
  starting: false,
  resolveInside: false,
  audioKind: "music",
  videoKind: "t2v",
  maskOn: false,
  estimateTimer: null,
  pollTimer: null,
  enhanceUndo: { original: "", prompt: "", canUndo: false },
  dragSlot: null,
  gradedClip: true,
  pulling: false,
  panelVersion: (window.aimsVersion && window.aimsVersion.PANEL_VERSION) || "",
  enhanceRec: null,
  resolveProject: "",
  resolveTimeline: "",
  sourceContext: null,
  timelineDismissed: "",
  generateContext: null,
};

const audioPlayer = window.aimsAudioPlayer
  ? window.aimsAudioPlayer.createPlayer()
  : null;

const $ = (id) => document.getElementById(id);

function slotsApi() {
  return window.aimsSlots;
}

function uxApi() {
  return window.aimsPanelUx;
}

function recApi() {
  return window.aimsEnhanceRec;
}

function hintApi() {
  return window.aimsModelHints;
}

function errorApi() {
  return window.aimsErrorSwitch;
}

function timelineApi() {
  return window.aimsTimelineWatch;
}

function formatLog(text) {
  const api = window.aimsErrors;
  return api && api.formatPanelError ? api.formatPanelError(text) : text || "";
}

function setLog(text) {
  const shown = formatLog(text);
  $("log").textContent = shown;
  paintErrorSwitch(shown);
}

function paintErrorSwitch(message) {
  const box = $("error-switch");
  if (!box) return;
  box.innerHTML = "";
  const api = errorApi();
  const pack = api
    ? api.switchChips(message, ui.models, ui.modelId, currentSettings(), ui.slots)
    : { chips: [] };
  const chips = pack.chips || [];
  box.hidden = !chips.length;
  chips.forEach((chip) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = chip.text;
    button.addEventListener("click", () => switchToModel(chip.id, chip.label));
    box.appendChild(button);
  });
}

function currentSettings() {
  return {
    aspect: $("aspect") && $("aspect").value,
    duration: $("duration") && $("duration").value,
    resolution: $("resolution") && $("resolution").value,
  };
}

function paintEnhanceRec() {
  const box = $("enhance-rec");
  const rec = ui.enhanceRec;
  if (!box) return;
  if (!rec) {
    box.hidden = true;
    return;
  }
  const api = recApi();
  $("enhance-rec-text").textContent = api ? api.chipText(rec) : `Try ${rec.label || rec.id}`;
  $("enhance-rec-text").title = $("enhance-rec-text").textContent;
  box.hidden = false;
}

function paintModelHint() {
  const hint = $("model-hint");
  if (!hint) return;
  const api = hintApi();
  const pack = api ? api.modelHint(selectedModel(), ui.task, currentAudioKind(), currentVideoKind()) : { text: "", title: "" };
  hint.hidden = !pack.text;
  hint.textContent = pack.text || "";
  hint.title = pack.title || pack.text || "";
}

function paintTimelineWarn(status) {
  const box = $("timeline-warn");
  const api = timelineApi();
  if (!box || !api) return;
  const change = api.detectChange(ui.sourceContext, status || { resolve: { project: ui.resolveProject, timeline: ui.resolveTimeline } }, ui.slots);
  const key = change ? api.dismissKey(change) : "";
  if (!change || (key && key === ui.timelineDismissed)) {
    box.hidden = true;
    return;
  }
  $("timeline-warn-text").textContent = change.message;
  $("timeline-warn-text").title = change.message;
  box.hidden = false;
}

function rememberResolveContext(status) {
  const resolve = (status && status.resolve) || {};
  ui.resolveProject = resolve.project || ui.resolveProject || "";
  ui.resolveTimeline = resolve.timeline || ui.resolveTimeline || "";
}

function currentResolveContext() {
  return { project: ui.resolveProject || "", timeline: ui.resolveTimeline || "" };
}

function markResolveSources() {
  const api = timelineApi();
  if (!api) return;
  ui.sourceContext = api.recordContext(ui.sourceContext, { resolve: currentResolveContext() }, ui.slots);
  if (!api.hasResolveSources(ui.slots)) ui.sourceContext = null;
}

async function switchToModel(modelId, label) {
  if (!modelId) return;
  const rec = recApi();
  const prompt = $("prompt").value;
  const slots = rec ? rec.preserveSlots(ui.slots) : ui.slots;
  const undo = ui.enhanceUndo;
  let target = ui.models.find((row) => row.id === modelId) || null;
  const nextTab = (ui.enhanceRec && ui.enhanceRec.id === modelId && ui.enhanceRec.tab) || (rec && rec.tabForModel(target, ui.task)) || ui.task;
  if (nextTab && nextTab !== ui.task) {
    ui.task = nextTab;
    tabs();
  }
  if (nextTab === "audio" && rec) {
    ui.audioKind = rec.audioKindForModel(target, ui.audioKind);
  }
  ui.modelId = modelId;
  const modality = (ui.enhanceRec && ui.enhanceRec.id === modelId && ui.enhanceRec.modality) || "";
  if (nextTab === "video" && rec) {
    ui.videoKind = rec.videoKindForModel(target, modality || ui.videoKind);
  }
  await loadModels(modelId, modality);
  if (!ui.models.some((row) => row.id === modelId) && modality) {
    await loadModels(modelId, "");
  }
  if (ui.models.some((row) => row.id === modelId)) {
    ui.modelId = modelId;
    $("model").value = modelId;
  } else {
    ui.models = [{ id: modelId, label: label || modelId }].concat(ui.models);
    ui.modelId = modelId;
    paintModels();
  }
  ui.slots = slots;
  $("prompt").value = prompt;
  ui.enhanceUndo = undo;
  $("undo-enhance").hidden = !ui.enhanceUndo.canUndo;
  ui.enhanceRec = null;
  paintEnhanceRec();
  paintModelFields();
  paintSources();
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
  setLog(`Switched to ${label || (selectedModel() && selectedModel().label) || modelId}. Prompt and compatible sources kept.`);
  scheduleEstimate();
  paintActions();
}

function mediaUrl(item) {
  if (!item) return "";
  if (item.thumb) return item.thumb;
  if (item.thumb_url && ui.base) return ui.base + item.thumb_url;
  if (item.kind === "video") return "";
  if (item.url && ui.base) return ui.base + item.url;
  return "";
}

function currentPlan() {
  const api = slotsApi();
  return api ? api.slotPlan(ui.task, selectedModel(), currentAudioKind(), currentVideoKind()) : [];
}

function paintSources() {
  const api = slotsApi();
  const strip = $("slot-strip");
  strip.innerHTML = "";
  const plan = api && api.visiblePlan ? api.visiblePlan(currentPlan(), ui.slots) : currentPlan();
  plan.forEach((spec) => {
    const item = api ? api.readSlot(ui.slots, spec) : null;
    const card = document.createElement("div");
    card.className = "slot" + (item ? "" : " empty");
    card.dataset.slot = spec.id;
    card.draggable = !!item;
    const role = document.createElement("span");
    role.className = "slot-role";
    role.textContent = spec.label;
    card.appendChild(role);
    if (item) {
      const src = mediaUrl(item);
      const showVideoBadge = () => {
        card.classList.add("video-fallback");
        if (!card.querySelector(".video-badge")) {
          const badge = document.createElement("span");
          badge.className = "video-badge";
          badge.textContent = "VIDEO";
          card.appendChild(badge);
        }
      };
      if (src) {
        const img = document.createElement("img");
        img.className = "thumb";
        img.alt = "";
        img.src = src;
        img.addEventListener("error", () => {
          img.remove();
          if (item.kind === "video") showVideoBadge();
        });
        card.appendChild(img);
      } else if (item.kind === "video") {
        showVideoBadge();
      }
      const label = document.createElement("span");
      label.className = "card-label";
      const ux = uxApi();
      label.textContent =
        spec.role === "start_still" && ui.task !== "upscale"
          ? (ux ? ux.playheadLabel(item, item.fps) : item.timecode || item.name || spec.label)
          : item.timecode || item.name || spec.label;
      card.appendChild(label);
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "slot-remove";
      remove.title = "Remove";
      remove.textContent = "×";
      remove.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        ui.slots = api.clearSlot(ui.slots, spec);
        markResolveSources();
        paintTimelineWarn();
        paintSources();
        paintActions();
        loadModels();
      });
      card.appendChild(remove);
      card.addEventListener("dragstart", (event) => {
        ui.dragSlot = spec;
        event.dataTransfer.setData("application/x-aims-slot", spec.id);
        event.dataTransfer.effectAllowed = "move";
      });
    }
    card.addEventListener("dragover", (event) => {
      event.preventDefault();
      card.classList.add("drop-hover");
    });
    card.addEventListener("dragleave", () => card.classList.remove("drop-hover"));
    card.addEventListener("drop", (event) => {
      event.preventDefault();
      event.stopPropagation();
      card.classList.remove("drop-hover");
      document.body.classList.remove("drop-target");
      handleDrop(event, spec);
    });
    strip.appendChild(card);
  });
}

function audioKindApi() {
  return window.aimsAudioKinds;
}

function currentAudioKind() {
  const api = audioKindApi();
  return api ? api.normalizeKind(ui.audioKind) : ui.audioKind || "music";
}

function videoKindApi() {
  return window.aimsVideoKinds;
}

function currentVideoKind() {
  const api = videoKindApi();
  const kind = api ? api.normalizeKind(ui.videoKind) : ui.videoKind;
  return kind || "t2v";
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

function paintHint(status) {
  const hint = $("status-hint");
  const aims = (status && status.aims) || {};
  let text = "";
  if (aims.starting) text = "Starting AIMS…";
  else if (status && status.falHint) text = status.falHint;
  else if (aims.ok && aims.keys && aims.keys.fal === false) {
    text = "Fal key is missing. Open AI Media Studio Settings, paste the Fal key, then press Refresh.";
  }
  hint.hidden = !text;
  hint.textContent = text;
}

function paintStatus(status) {
  const aims = status.aims || {};
  const resolve = status.resolve || {};
  const wasConnected = ui.connected;
  ui.connected = !!aims.ok;
  ui.starting = !!aims.starting;
  ui.resolveInside = !!resolve.inside;
  ui.base = aims.ok ? `http://127.0.0.1:${aims.port}` : "";
  if (aims.started_at) {
    const parsed = Date.parse(aims.started_at);
    if (Number.isFinite(parsed)) ui.sessionStart = parsed;
  }
  $("aims-dot").className = "dot" + (aims.ok ? (aims.warning ? " warn" : " ok") : aims.starting ? " starting" : "");
  $("aims-label").textContent = aims.ok ? `AIMS :${aims.port}` : aims.starting ? "Starting AIMS…" : "AIMS offline";
  $("resolve-dot").className = "dot" + (resolve.inside ? " ok" : "");
  $("resolve-label").textContent = resolve.detail || "Resolve offline";
  rememberResolveContext(status);
  paintTimelineWarn(status);
  const spend = status.spend || (aims.spend && aims.spend.label) || "$0.00";
  $("spend").textContent = `Session ${spend}`;
  $("pin").classList.toggle("on", !!status.pinned);
  applyLayout(status.layout || "horizontal", status.showCard);
  paintHint(status);
  paintActions();
  paintVersion(status);
  if (aims.warning) setLog(aims.warning);
  return { becameOnline: !wasConnected && ui.connected };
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
  paintVideoKindPills();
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
  paintModelHint();
  paintSources();
}

function paintVideoKindPills() {
  const bar = $("video-kind-pills");
  if (!bar) return;
  const api = videoKindApi();
  const kinds = (api && api.VIDEO_KINDS) || [];
  bar.hidden = ui.task !== "video";
  bar.innerHTML = "";
  if (ui.task !== "video") return;
  kinds.forEach((kind) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", kind.id === currentVideoKind() ? "true" : "false");
    button.textContent = kind.label;
    if (kind.title) button.title = kind.title;
    button.className = kind.id === currentVideoKind() ? "on" : "";
    button.addEventListener("click", async () => {
      if (currentVideoKind() === kind.id) return;
      ui.videoKind = kind.id;
      paintVideoKindPills();
      paintModelFields();
      await loadModels();
      if (kind.id === "v2v" && !ui.slots.source_video) {
        setLog("Pull a clip first. Video→Video needs a video.");
      }
      if (kind.id === "i2v" && !ui.slots.start_still) {
        setLog("Pull a still or the playhead frame first. Image→Video needs a picture.");
      }
    });
    bar.appendChild(button);
  });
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
  const menu = window.aimsModelMenu;
  const groupV2V = ui.task === "video" && currentVideoKind() === "v2v";
  const groupUpscale = ui.task === "upscale";
  if (menu && menu.paintModelSelect) {
    ui.modelId = menu.paintModelSelect(select, ui.models, {
      groupV2V,
      groupUpscale,
      selectedId: ui.modelId,
    });
  } else {
    select.innerHTML = "";
    ui.models.forEach((row) => {
      const option = document.createElement("option");
      option.value = row.id;
      option.textContent = row.label || row.id;
      select.appendChild(option);
    });
    if (ui.modelId) select.value = ui.modelId;
    ui.modelId = select.value;
  }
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
    card.draggable = true;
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
    card.addEventListener("click", () => {
      selectResult(item);
      if (!audio) openPreview(item);
    });
    card.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("application/x-aims-item", JSON.stringify(item));
      event.dataTransfer.effectAllowed = "copy";
    });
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

function sourceProblem() {
  const source = currentSource();
  const audioKind = currentAudioKind();
  if (ui.task === "edit" && !source) return "Pull a still or the playhead frame first. Edit needs a picture.";
  if (ui.task === "extend" && !source) return "Pull a clip first. Extend needs a video.";
  if (ui.task === "upscale") {
    const model = selectedModel();
    if (model && model.kind === "video" && !ui.slots.source_video) {
      return "Pull a clip first. Video upscale needs a video.";
    }
    if (model && model.kind === "image" && !ui.slots.start_still) {
      return "Pull a still or the playhead frame first. Image upscale needs a picture.";
    }
    if (!source) return "Pull a still or a clip first. Upscale needs a source.";
  }
  if (ui.task === "audio" && audioKind === "video_sfx" && !source) {
    return "Pull a clip first. Video SFX needs a video.";
  }
  if (ui.task === "video" && currentVideoKind() === "i2v" && !source) {
    return "Pull a still or the playhead frame first. Image→Video needs a picture.";
  }
  if (ui.task === "video" && currentVideoKind() === "v2v" && !ui.slots.source_video) {
    return "Pull a clip first. Video→Video needs a video.";
  }
  const promptOptional = ui.task === "upscale" || (ui.task === "audio" && audioKind === "video_sfx");
  if (!promptOptional && !$("prompt").value.trim()) return "Enter a prompt first.";
  if (!selectedModel()) return "Pick a model first.";
  return "";
}

function paintGenerate() {
  const button = $("generate");
  button.classList.toggle("busy", ui.generating);
  const ux = uxApi();
  const reason = ux
    ? ux.generateDisabledReason({
        preview: ui.preview,
        starting: ui.starting,
        connected: ui.connected,
        generating: ui.generating,
        problem: sourceProblem(),
      })
    : !ui.connected && !ui.preview
      ? "AI Media Studio is offline."
      : "";
  button.disabled = !!reason && !ui.generating;
  button.title = reason || (ui.generating ? "Stop waiting" : "Generate");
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

function paintActions() {
  const ux = uxApi();
  const pullReason = ux
    ? ux.pullDisabledReason({
        preview: ui.preview,
        starting: ui.starting,
        connected: ui.connected,
        generating: ui.generating,
      })
    : !ui.connected || ui.generating
      ? "AI Media Studio is offline."
      : "";
  $("pull-clip").disabled = !!pullReason || ui.pulling;
  $("pull-frame").disabled = !!pullReason || ui.pulling;
  $("pull-clip").title = pullReason || (ui.resolveInside ? "Pull the selected clip" : "Resolve is disconnected. Pull will try the studio.");
  $("pull-frame").title = pullReason || (ui.resolveInside ? "Grab the graded playhead frame" : "Resolve is disconnected. Pull will try the studio.");
  const graded = $("graded-toggle");
  if (graded) {
    graded.classList.toggle("on", ui.gradedClip !== false);
    graded.disabled = !!pullReason || ui.pulling;
  }
  paintGenerate();
  const generateReason = $("generate").title;
  $("action-hint").textContent = ui.generating ? "" : generateReason === "Generate" ? "" : generateReason;
}

function currentSource() {
  const api = slotsApi();
  if (api) return api.primarySource(ui.task, ui.slots, currentAudioKind(), currentVideoKind(), selectedModel());
  if (ui.task === "upscale") {
    const model = selectedModel();
    if (model && model.kind === "video") return ui.slots.source_video;
    if (model && model.kind === "image") return ui.slots.start_still;
  }
  return ui.slots.start_still || ui.slots.source_video || null;
}

function currentSlotPaths() {
  const api = slotsApi();
  return api ? api.slotPaths(ui.slots) : { start_still: "", end_still: "", source_video: "", ref_images: [] };
}

function catalogQuery() {
  const source = currentSource();
  if (ui.task === "upscale") {
    const model = selectedModel();
    const kind = model && model.kind === "video" ? "video" : source && source.kind === "video" ? "video" : "image";
    return { mode: "tool", modality: "upscale", kind };
  }
  if (ui.task === "edit") return { mode: "image", modality: "i2i" };
  if (ui.task === "video") return { mode: "video", modality: currentVideoKind() };
  if (ui.task === "extend") return { mode: "video", modality: "extend" };
  if (ui.task === "audio") return { mode: "audio", modality: currentAudioKind() };
  return { mode: "image", modality: "t2i" };
}

async function loadModels(keepId, modality) {
  if (!ui.connected || !window.aims) return;
  const source = currentSource();
  const pack = await window.aims.models({
    task: ui.task,
    audioKind: currentAudioKind(),
    videoKind: currentVideoKind(),
    sourceKind: source && source.kind,
    modality: modality || "",
  });
  ui.models = (pack && pack.models) || [];
  const want = keepId || ui.modelId;
  if (want && ui.models.some((row) => row.id === want)) ui.modelId = want;
  else if (!ui.models.some((row) => row.id === ui.modelId)) ui.modelId = (pack && pack.default_id) || (ui.models[0] && ui.models[0].id) || "";
  if (ui.task === "upscale" && !keepId) {
    const current = ui.models.find((row) => row.id === ui.modelId);
    const clip = ui.slots.source_video;
    const still = ui.slots.start_still;
    if (clip && !still && (!current || current.kind !== "video")) {
      const video = ui.models.find((row) => row.kind === "video");
      if (video) ui.modelId = video.id;
    } else if (still && !clip && current && current.kind === "video") {
      const image = ui.models.find((row) => row.kind !== "video");
      if (image) ui.modelId = image.id;
    }
  }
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

async function reloadCatalog() {
  await loadModels();
  await refreshLibrary();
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
      paintActions();
    });
    bar.appendChild(button);
  });
}

function applyLayout(layout, showCard) {
  document.body.className = `layout-${layout || "horizontal"}` + (ui.generating ? " generating" : "") + (showCard ? " show-card" : "");
}

function cardFromItem(item, extra) {
  return {
    name: (item.resolve && item.resolve.clip_name) || item.name,
    kind: item.kind || "",
    path: item.path,
    thumb_url: item.thumb_url,
    url: item.url,
    thumb: item.thumb,
    fps: (extra && extra.fps) || item.fps || (item.resolve && item.resolve.fps) || 24,
    record_frame: item.resolve && item.resolve.record_frame,
    resolve: item.resolve || null,
    fromResolve: !!(item.fromResolve || item.resolve),
    generatedOn: item.generatedOn || null,
    timecode: (extra && extra.timecode) || item.timecode || (item.resolve && item.resolve.timecode) || "",
  };
}

function placeCard(item, prefer) {
  const api = slotsApi();
  if (!api || !item) return;
  const plan = currentPlan();
  let target = null;
  if (prefer === "frame") target = plan.find((row) => row.role === "start_still") || plan.find((row) => row.accepts === "image");
  if (prefer === "clip") target = plan.find((row) => row.role === "source_video") || null;
  if (prefer === "clip" && !target && item.kind !== "video") {
    target = plan.find((row) => row.role === "start_still");
  }
  if (prefer === "clip" && !target && item.kind === "video") {
    ui.slots = api.cloneSlots(ui.slots);
    ui.slots.source_video = item;
    paintSources();
    paintActions();
    return;
  }
  ui.slots = api.placeItem(ui.slots, plan, item, target);
  paintSources();
  paintActions();
}

async function syncVideoKindForItem(item) {
  if (ui.task !== "video" || !item) return false;
  const api = videoKindApi();
  const next = api
    ? api.kindAfterItem(currentVideoKind(), item, ui.slots, selectedModel())
    : item.kind === "video"
      ? "v2v"
      : currentVideoKind() === "t2v"
        ? "i2v"
        : currentVideoKind();
  if (!next || next === currentVideoKind()) return false;
  ui.videoKind = next;
  paintVideoKindPills();
  paintModelFields();
  await loadModels();
  return true;
}

async function attachItem(item, prefer) {
  if (!item) return;
  await syncVideoKindForItem(item);
  placeCard(item, prefer);
  if (ui.task === "upscale") await loadModels();
}

async function rememberPull(mode, result) {
  const item = result.items && result.items[0];
  if (!item) return;
  const watch = timelineApi();
  const stamped = watch ? watch.stampItem(item, currentResolveContext()) : item;
  const card = cardFromItem(stamped, { timecode: result.timecode, fps: result.fps });
  if (mode === "frame" || item.kind === "image") await attachItem(card, "frame");
  else await attachItem(card, "clip");
  markResolveSources();
  paintTimelineWarn();
}

async function pull(mode) {
  const frame = mode === "frame";
  const graded = !frame && ui.gradedClip !== false;
  ui.pulling = true;
  paintActions();
  setLog(frame ? "Grabbing the graded playhead frame…" : graded ? "Rendering the graded clip…" : "Pulling the selected clip…");
  const result = await window.aims.pull({ mode: frame ? "frame" : "selection", graded });
  ui.pulling = false;
  paintActions();
  setLog((result && result.message) || "Pull failed.");
  if (result && result.ok) await rememberPull(mode, result);
}

async function importDroppedFile(file) {
  if (!file || !window.aims) return null;
  const path = window.aims.pathForFile ? window.aims.pathForFile(file) : file.path;
  if (path) {
    const result = await window.aims.importPath(path);
    if (result && result.item) return cardFromItem(result.item);
  }
  const buffer = await file.arrayBuffer();
  const result = await window.aims.importBytes({
    name: file.name || "drop.png",
    mime: file.type || "image/png",
    bytes: Array.from(new Uint8Array(buffer)),
  });
  if (result && result.item) return cardFromItem(result.item);
  if (result && result.message) setLog(result.message);
  return null;
}

async function handleDrop(event, spec) {
  const api = slotsApi();
  if (!api) return;
  const slotId = event.dataTransfer.getData("application/x-aims-slot");
  if (slotId && ui.dragSlot) {
    const plan = currentPlan();
    const toSpec = spec || plan.find((row) => row.id === slotId);
    ui.slots = api.reorderSlots(ui.slots, ui.dragSlot, toSpec);
    ui.dragSlot = null;
    paintSources();
    return;
  }
  const raw = event.dataTransfer.getData("application/x-aims-item");
  if (raw) {
    try {
      const item = cardFromItem(JSON.parse(raw));
      await syncVideoKindForItem(item);
      ui.slots = api.placeItem(ui.slots, currentPlan(), item, spec);
      paintSources();
      paintActions();
      setLog(`Using “${item.name}” as the source.`);
    } catch (err) {
      setLog("Couldn't use that result.");
    }
    return;
  }
  const files = event.dataTransfer.files;
  if (files && files[0]) {
    const card = await importDroppedFile(files[0]);
    if (card) {
      await syncVideoKindForItem(card);
      ui.slots = api.placeItem(ui.slots, currentPlan(), card, spec);
      paintSources();
      paintActions();
    }
  }
}

function wireDropPaste() {
  const stop = (event) => {
    event.preventDefault();
    event.stopPropagation();
  };
  window.addEventListener("dragover", (event) => {
    stop(event);
    document.body.classList.add("drop-target");
  });
  window.addEventListener("dragleave", (event) => {
    if (event.target === document || event.target === document.body) {
      document.body.classList.remove("drop-target");
    }
  });
  window.addEventListener("drop", (event) => {
    stop(event);
    document.body.classList.remove("drop-target");
    handleDrop(event, null);
  });
  window.addEventListener("paste", async (event) => {
    const items = event.clipboardData && event.clipboardData.items;
    if (!items) return;
    for (const item of items) {
      if (item.type && item.type.indexOf("image/") === 0) {
        event.preventDefault();
        const file = item.getAsFile();
        if (!file) return;
        const card = await importDroppedFile(file);
        if (card) {
          if (!card.kind) card.kind = "image";
          await syncVideoKindForItem(card);
          const api = slotsApi();
          const placed = api.pasteIntoSlots(ui.slots, currentPlan(), card);
          ui.slots = placed.slots;
          paintSources();
          paintActions();
          loadModels();
          setLog(placed.placed ? "Pasted an image into the source slots." : placed.reason || "Couldn't place that image in a source slot.");
        }
        return;
      }
    }
  });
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

function fullSrc(item) {
  if (!item) return "";
  const raw = item.url || item.thumb_url || item.thumb || "";
  if (!raw) return thumbSrc(item);
  if (raw.indexOf("data:") === 0 || raw.indexOf("http") === 0) return raw;
  if (raw.indexOf("/") === 0 && ui.base) return ui.base + raw;
  return thumbSrc(item);
}

function closePreview() {
  const overlay = $("preview-overlay");
  const video = $("preview-video");
  overlay.hidden = true;
  video.pause();
  video.removeAttribute("src");
  video.load();
  $("preview-image").removeAttribute("src");
}

function openPreview(item) {
  if (!item || item.kind === "audio") return;
  const src = fullSrc(item);
  if (!src) return;
  const image = $("preview-image");
  const video = $("preview-video");
  const isVideo = item.kind === "video";
  image.hidden = isVideo;
  video.hidden = !isVideo;
  if (isVideo) {
    image.removeAttribute("src");
    video.src = src;
    const play = video.play();
    if (play && play.catch) play.catch(() => {});
  } else {
    video.pause();
    video.removeAttribute("src");
    image.src = src;
  }
  $("preview-overlay").hidden = false;
}

function wirePreview() {
  $("preview-close").addEventListener("click", (event) => {
    event.preventDefault();
    closePreview();
  });
  $("preview-overlay").addEventListener("click", (event) => {
    if (event.target === $("preview-overlay")) closePreview();
  });
}

function wireBadgeHover() {
  const badge = $("badge");
  badge.addEventListener("mouseenter", () => {
    if (window.aims && window.aims.badgeHover) window.aims.badgeHover(true);
  });
  badge.addEventListener("mouseleave", () => {
    if (window.aims && window.aims.badgeHover) window.aims.badgeHover(false);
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
  window.addEventListener("pointerup", async () => {
    if (start && !start.moved) {
      const result = await window.aims.restore();
      applyLayout((result && result.layout) || "horizontal");
    }
    start = null;
  });
}

function applyPreview(status) {
  ui.preview = true;
  ui.connected = true;
  const api = slotsApi();
  ui.slots = api ? api.emptySlots() : ui.slots;
  if (status.frame) ui.slots.start_still = status.frame;
  if (status.clip) ui.slots.source_video = status.clip;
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

function pollDelay(status) {
  const aims = status && status.aims;
  if (aims && aims.starting) return 500;
  if (!aims || !aims.ok) return 2000;
  return 8000;
}

async function pollStatus() {
  if (!window.aims) return;
  const next = await window.aims.status();
  const change = paintStatus(next);
  if (change && change.becameOnline) await reloadCatalog();
  clearTimeout(ui.pollTimer);
  ui.pollTimer = setTimeout(pollStatus, pollDelay(next));
}

async function refreshAll() {
  if (!window.aims) return;
  const next = window.aims.refresh ? await window.aims.refresh() : await window.aims.status();
  paintStatus(next);
  if (next && next.aims && next.aims.ok) await reloadCatalog();
  else setLog((next && next.aims && next.aims.message) || "AI Media Studio is offline.");
}

async function runGenerate() {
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
    paintActions();
    return;
  }
  const request = {
    task: ui.task,
    model: selectedModel(),
    source: currentSource(),
    slots: currentSlotPaths(),
    settings: {
      prompt: $("prompt").value.trim(),
      negative: $("negative").value.trim(),
      aspect: $("aspect").value,
      resolution: $("resolution").value,
      duration: $("duration").value,
      variations: Number($("variations").value) || 1,
      audioOn: $("audio-on").checked,
      audioKind: currentAudioKind(),
      videoKind: currentVideoKind(),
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
  const failText = (result && (result.error || result.message || result.status)) || (result && result.ok ? "Done." : "Generate failed.");
  setLog(failText);
  if (document.body.classList.contains("layout-min") && result && result.ok) ui.newCount += 1;
  let selectPath = "";
  if (result && result.ok && window.aimsResults) {
    const watch = timelineApi();
    const cards = window.aimsResults.cardsFromGenerate(result).map((card) =>
      watch ? watch.stampResult(card, currentResolveContext()) : card,
    );
    if (cards.length) {
      ui.freshItems = cards.concat(ui.freshItems);
      selectPath = cards[0].path;
      ui.generateContext = currentResolveContext();
      if (watch && watch.hasResolveSources(ui.slots)) {
        ui.sourceContext = ui.sourceContext || currentResolveContext();
      }
      showResults(selectPath);
    }
  }
  await refreshLibrary(selectPath);
  paintGenerate();
}

async function boot() {
  tabs();
  wireMask();
  wireBadgeDrag();
  wireBadgeHover();
  wireDropPaste();
  wirePreview();
  paintSources();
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
  const change = paintStatus(status);
  if (status && status.aims && status.aims.ok) await reloadCatalog();
  else if (change && change.becameOnline) await reloadCatalog();
  document.body.dataset.ready = "1";
  ui.pollTimer = setTimeout(pollStatus, pollDelay(status));
}

$("prompt").addEventListener("input", () => {
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
  paintActions();
});
$("model").addEventListener("change", () => {
  ui.modelId = $("model").value;
  paintModelFields();
  scheduleEstimate();
  paintActions();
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
  const api = slotsApi();
  setLog("Rewriting the prompt…");
  const previous = $("prompt").value.trim();
  const result = await window.aims.enhance({
    prompt: previous,
    model_id: model && model.id,
    mode: query.mode,
    modality: query.modality,
    image_urls: api ? api.enhanceImagePaths(ui.slots) : [],
    tab: ui.task,
    media: recApi() ? recApi().mediaSummary(ui.slots) : null,
  });
  const ux = uxApi();
  ui.enhanceUndo = ux ? ux.rememberEnhance(previous, result) : { original: previous, prompt: result && result.prompt, canUndo: !!(result && result.prompt) };
  if (result && result.prompt) $("prompt").value = result.prompt;
  $("undo-enhance").hidden = !ui.enhanceUndo.canUndo;
  const rec = recApi();
  ui.enhanceRec = rec ? rec.readRecommendation(result) : null;
  paintEnhanceRec();
  setLog((result && (result.error || "Prompt updated.")) || "Enhance failed.");
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
  paintActions();
});
$("undo-enhance").addEventListener("click", () => {
  const ux = uxApi();
  ui.enhanceUndo = ux ? ux.undoEnhance(ui.enhanceUndo) : { prompt: ui.enhanceUndo.original, canUndo: false };
  $("prompt").value = ui.enhanceUndo.prompt;
  $("undo-enhance").hidden = true;
  ui.enhanceRec = null;
  paintEnhanceRec();
  $("prompt-count").textContent = `${$("prompt").value.length} / 2000`;
  setLog("Restored the original prompt.");
  paintActions();
});
$("enhance-rec-switch").addEventListener("click", () => {
  if (!ui.enhanceRec) return;
  switchToModel(ui.enhanceRec.id, ui.enhanceRec.label);
});
$("enhance-rec-dismiss").addEventListener("click", () => {
  ui.enhanceRec = null;
  paintEnhanceRec();
});
$("timeline-keep").addEventListener("click", () => {
  const api = timelineApi();
  const change = api && api.detectChange(ui.sourceContext, { resolve: currentResolveContext() }, ui.slots);
  ui.timelineDismissed = change && api ? api.dismissKey(change) : "kept";
  $("timeline-warn").hidden = true;
});
$("timeline-clear").addEventListener("click", () => {
  const api = slotsApi();
  ui.slots = api ? api.emptySlots() : { start_still: null, end_still: null, source_video: null, ref_images: [] };
  ui.sourceContext = null;
  ui.timelineDismissed = "";
  $("timeline-warn").hidden = true;
  paintSources();
  paintActions();
  loadModels();
  setLog("Cleared Resolve sources.");
});
$("generate").addEventListener("click", () => runGenerate());
$("pull-clip").addEventListener("click", () => pull("selection"));
$("pull-frame").addEventListener("click", () => pull("frame"));
$("graded-toggle").addEventListener("click", () => {
  ui.gradedClip = ui.gradedClip === false;
  paintActions();
});
$("refresh").addEventListener("click", () => refreshAll());
$("add-file").addEventListener("click", async () => {
  const result = await window.aims.browse();
  if (result && result.item) {
    await attachItem(cardFromItem(result.item), result.item.kind === "video" ? "clip" : "frame");
  }
  if (result && result.message) setLog(result.message);
});
$("to-pool").addEventListener("click", () => send("pool"));
$("to-timeline").addEventListener("click", () => send("timeline"));
$("use-source").addEventListener("click", async () => {
  if (!ui.selected) return;
  await attachItem(cardFromItem(ui.selected), ui.selected.kind === "video" ? "clip" : "frame");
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
  const result = await window.aims.restore();
  applyLayout((result && result.layout) || "horizontal");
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

window.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (!$("preview-overlay").hidden) {
      closePreview();
      return;
    }
    if (ui.pulling && window.aims && window.aims.cancelRender) {
      window.aims.cancelRender();
      setLog("Stopping the graded clip render…");
      return;
    }
    if (ui.generating && window.aims) {
      window.aims.cancel();
      ui.generating = false;
      paintGenerate();
      setLog("Stopped waiting. If the job already started, it may still show up in Results.");
      return;
    }
    if (!$("negative").hidden) $("negative").hidden = true;
    if (ui.maskOn) {
      ui.maskOn = false;
      $("mask-box").hidden = true;
      $("mask-toggle").textContent = "Mask: none";
    }
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    return;
  }
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    if (!$("generate").disabled || ui.generating) runGenerate();
  }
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
  let message = (result && result.message) || "Send failed.";
  const watch = timelineApi();
  if (destination === "timeline" && result && result.ok && watch) {
    const generated = (ui.selected && ui.selected.generatedOn) || ui.generateContext;
    const current = {
      project: (result && result.project) || ui.resolveProject,
      timeline: (result && result.timeline) || ui.resolveTimeline,
    };
    const note = watch.timelineSendNote(generated, current, "timeline");
    if (note) message = `${message} ${note}`;
    else if (current.timeline) message = `${message} Target timeline: "${current.timeline}".`;
  }
  setLog(message);
}

if (window.aims && window.aims.onLayout) {
  window.aims.onLayout((payload) => applyLayout(payload.layout, payload.showCard));
}
if (window.aims && window.aims.onPullProgress) {
  window.aims.onPullProgress((info) => {
    if (info && info.message) setLog(info.message);
  });
}

boot();
