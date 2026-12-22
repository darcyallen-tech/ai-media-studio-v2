"use strict";

(function (root) {
  function formatTime(value) {
    const total = Math.max(0, Math.floor(Number(value) || 0));
    const minutes = Math.floor(total / 60);
    const seconds = total % 60;
    return `${minutes}:${String(seconds).padStart(2, "0")}`;
  }

  function playableUrl(item, base) {
    if (!item) return "";
    const raw = String(item.url || "");
    if (!raw || raw.indexOf("data:") === 0) return "";
    if (raw.indexOf("http://") === 0 || raw.indexOf("https://") === 0) return raw;
    if (raw.indexOf("/") === 0 && base) return String(base).replace(/\/$/, "") + raw;
    return "";
  }

  function createPlayer(options) {
    const makeAudio =
      (options && options.createAudio) ||
      (typeof Audio === "function" ? () => new Audio() : null);
    const listeners = [];
    let audio = null;
    let path = "";

    function emit() {
      const snapshot = state();
      listeners.forEach((fn) => fn(snapshot));
    }

    function ensure() {
      if (audio) return audio;
      if (!makeAudio) return null;
      audio = makeAudio();
      if (audio && typeof audio.addEventListener === "function") {
        ["timeupdate", "loadedmetadata", "durationchange", "play", "pause", "ended"].forEach((name) => {
          audio.addEventListener(name, emit);
        });
      }
      return audio;
    }

    function state() {
      const el = audio;
      const duration = el && Number.isFinite(el.duration) ? el.duration : 0;
      return {
        path,
        playing: !!(el && !el.paused && !el.ended),
        current: el ? Number(el.currentTime) || 0 : 0,
        duration,
      };
    }

    function play(nextPath, url) {
      const el = ensure();
      if (!el || !nextPath || !url) return state();
      if (path && path !== nextPath && typeof el.pause === "function") el.pause();
      if (path !== nextPath || el.src !== url) {
        path = nextPath;
        el.src = url;
      }
      const started = typeof el.play === "function" ? el.play() : null;
      if (started && typeof started.catch === "function") started.catch(() => {});
      emit();
      return state();
    }

    function pause() {
      if (audio && typeof audio.pause === "function") audio.pause();
      emit();
      return state();
    }

    function toggle(nextPath, url) {
      const current = state();
      if (current.path === nextPath && current.playing) return pause();
      return play(nextPath, url);
    }

    function seek(ratio) {
      const el = ensure();
      if (!el || !Number.isFinite(el.duration) || el.duration <= 0) return state();
      const next = Math.max(0, Math.min(1, Number(ratio) || 0)) * el.duration;
      el.currentTime = next;
      emit();
      return state();
    }

    function stopIfMissing(paths) {
      if (!path) return state();
      const keys = (paths || []).map((value) => String(value || ""));
      if (keys.indexOf(path) >= 0) return state();
      pause();
      path = "";
      if (audio && typeof audio.removeAttribute === "function") audio.removeAttribute("src");
      else if (audio) audio.src = "";
      emit();
      return state();
    }

    function subscribe(fn) {
      if (typeof fn === "function") listeners.push(fn);
      return () => {
        const index = listeners.indexOf(fn);
        if (index >= 0) listeners.splice(index, 1);
      };
    }

    return {
      play,
      pause,
      toggle,
      seek,
      stopIfMissing,
      subscribe,
      state,
    };
  }

  const api = {
    formatTime,
    playableUrl,
    createPlayer,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsAudioPlayer = api;
})(typeof window !== "undefined" ? window : null);
