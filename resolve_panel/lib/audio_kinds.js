"use strict";

(function (root) {
  const AUDIO_KINDS = [
    { id: "music", label: "Music" },
    { id: "sfx", label: "SFX" },
    { id: "video_sfx", label: "Video SFX", title: "Video to sound effects" },
    { id: "voiceover", label: "Voice" },
  ];

  function normalizeKind(value) {
    const raw = String(value || "")
      .trim()
      .toLowerCase()
      .replace(/-/g, "_")
      .replace(/\s+/g, "_");
    if (raw === "voice" || raw === "tts" || raw === "voiceover") return "voiceover";
    if (raw === "video_sfx" || raw === "vsfx" || raw === "video_to_sfx") return "video_sfx";
    if (raw === "sfx" || raw === "music") return raw;
    return "music";
  }

  function kindById(value) {
    const id = normalizeKind(value);
    return AUDIO_KINDS.find((row) => row.id === id) || AUDIO_KINDS[0];
  }

  function needsSourceClip(kind) {
    return normalizeKind(kind) === "video_sfx";
  }

  const api = {
    AUDIO_KINDS,
    normalizeKind,
    kindById,
    needsSourceClip,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsAudioKinds = api;
})(typeof window !== "undefined" ? window : null);
