"use strict";

function room(wood, caption) {
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180">` +
    `<rect width="320" height="180" fill="#d7c4a8"/>` +
    `<rect y="112" width="320" height="68" fill="${wood}"/>` +
    `<rect x="78" y="24" width="164" height="86" fill="#c5d5dc" stroke="#8ea3ad"/>` +
    `<rect x="154" y="24" width="8" height="86" fill="#8ea3ad"/>` +
    `<text x="10" y="170" fill="#ffffff" font-family="sans-serif" font-size="13">${caption}</text>` +
    `</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function sample(options) {
  const generating = !!(options && options.generating);
  const frame = room("#8a6239", "01:00:12:08");
  const clip = room("#6e4e2e", "01:00:09:00");
  const results = [
    { name: "variant 1", kind: "image", thumb: room("#8a6239", "PNG"), path: "C:\\out\\variant1.png" },
    { name: "variant 2", kind: "image", thumb: room("#c9845a", "PNG"), path: "C:\\out\\variant2.png" },
    { name: "variant 3", kind: "image", thumb: room("#6e8f72", "PNG"), path: "C:\\out\\variant3.png" },
    { name: "clip", kind: "video", thumb: room("#3d4a62", "0:05"), path: "C:\\out\\clip.mp4" },
    { name: "upscale", kind: "image", thumb: room("#b9a48a", "4K"), path: "C:\\out\\upscale.png" },
    { name: "sfx", kind: "audio", thumb: "", path: "C:\\out\\sfx.wav" },
  ];
  return {
    preview: true,
    layout: (options && options.layout) || "horizontal",
    pinned: true,
    aims: {
      ok: true,
      port: 8000,
      version: "2.0.0-rc8",
      message: "AI Media Studio is running on port 8000.",
      warning: "",
    },
    resolve: {
      inside: true,
      detail: "Resolve 21.2 · Open House",
    },
    spend: "$0.84",
    task: "edit",
    prompt:
      "Add modern furniture to the empty living room — sofa, rug, coffee table, a plant by the window. Change nothing else.",
    model: {
      id: "nano banana 3 edit",
      label: "Nano Banana 3 Edit",
      endpoint: "fal-ai/google/nano-banana-3/edit",
      aspect_choices: ["Match source", "16:9", "1:1"],
      resolution_choices: ["1K", "2K", "4K"],
      default_resolution: "2K",
      supports_mask: true,
      supports_end_frame: false,
      required_slots: ["start_still"],
      optional_slots: ["ref_images"],
      size_limits: { max_ref_images: 4 },
      notes: "",
    },
    cost: "~$0.16",
    frame: { name: "Playhead frame", kind: "image", thumb: frame, timecode: "01:00:12:08", path: "C:\\pulls\\frame.png" },
    clip: { name: "Clip · Living Room", kind: "video", thumb: clip, timecode: "01:00:09:00", path: "C:\\pulls\\clip.mov" },
    results,
    generating,
    newCount: generating ? 3 : 0,
    progress: generating ? "Generating 4 variations · 3 left" : "",
  };
}

module.exports = { sample };
