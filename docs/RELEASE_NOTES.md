# AI Media Studio V2 — release notes

## Fal catalog (2027-01-01)

Added: Mureka 9.6 song and instrumental (non-streaming), Krea 2 Large / Medium / Medium Turbo image-to-image, Qwen Image 3.5 text-to-image and edit, and Lyria 4. Qwen Image 3 and Lyria 3.5 stay callable and are superseded in the dropdowns. Streaming Mureka routes were left out. MiniMax H3 Reference to Video, GPT Image 2.6 Edit, and Fibo 2.0 Edit optional API updates did not need a request change.

## 2.0.0-rc9 (Windows, 2026-12-29)

Windows zip: `AIMediaStudioV2-2.0.0-rc9-windows.zip`. Everything since 2.0.0-rc8 is included.

- **Resolve panel Phase 1 (#12).** Auto-launch AIMS headlessly, drag-and-drop, `Ctrl+V` paste and multi-reference slots, Refresh, Undo Enhance, timecode, and `Ctrl+Enter` / `Esc` shortcuts.
- **Resolve panel Phase 2 and UI fixes (#13).** Transparent minimize pill, slimmer horizontal bar, graded playhead frame, default-on graded clip pull via Deliver range render with preset backup and restore, image and video previews, and smart audio/video track placement for To Timeline.
- **Resolve panel Phase 3 (#14).** Smart Enhance model recommendations with a one-click Switch chip, Switch chips for Fal policy and input mismatches, inline model hints, and timeline-change warnings.
- **Resolve panel Video-to-Video (#15).** Text/Image/Video-to-Video sub-pills, automatic switching and a Clip thumbnail when pulling or dropping a video, and a fixed Text-to-Video hint.
- **New Fal models (#16).** Seedance 2.6 Flash, Kling 4.5 Preview reference-to-video, Mischief 2 and Mischief 1, MiniMax H3 Max looping, Iris360 Dev, Ideogram 4.6 Layerize, Mirelo SFX 2.1, and MAI-Voice-2.1 / 2.1 Flash.
- **Happy Wan Edit Video and Video-to-Video cleanup (#17).** Added Happy Wan Prime and Happy Wan US Prime Edit Video. Upscalers and Video→Image were removed from Video-to-Video, `Video · ` prefixes were stripped, and the dropdown is now grouped.
- **Smart Enhance upgrade and grouped Upscale tab (#18).** Smart Enhance can recommend upscalers across tabs (Video→Upscale and Image/Edit→Upscale) and considers a compact catalog based on the attached media. Natural-language prompts for realistic restyles and quality improvements now match suitable models: general video quality improvements suggest SeedVR2 and note that color grading is separate, while Topaz 8-bit to 10-bit SDR is reserved for bit-depth and debanding requests. The Resolve Upscale tab groups Image Upscalers and Video Upscalers.

## Fal catalog (2026-12-25)

Added: Seedance 2.6 Flash (T2V / I2V / R2V, 720p or 1080p), Kling 4.5 Preview reference-to-video, Mischief 2 (T2V / I2V) and Mischief 1 (I2V), H3 Max looping T2V and I2V, Iris360 Dev panorama stills, Ideogram 4.6 Layerize, Mirelo SFX 2.1 text, video-to-audio, and video-to-video mix (SFX 2.0 stays), and MAI-Voice-2.1 plus Flash.

Not wired: VEED Fabric 2.0 needs `image_url` and `audio_url`, and the Image→Video lane has no audio slot. Iris360 Pro is a different size and photo flow. Kling 4.5 draft-to-video still needs a stored `draft_id`.

## 2.0.0-rc8 (Windows, 2026-12-22)

Windows zip: `AIMediaStudioV2-2.0.0-rc8-windows.zip`. Everything since 2.0.0-rc7 is included.

- **Resolve panel Audio kinds.** Music, SFX, Video SFX, and Voice are pills above Model, matching the main app.
- **Resolve panel audio playback.** Session and Library audio results have a play/pause button, scrub bar, and elapsed / total time. Starting one result pauses any other.
- **Windows zip includes the Resolve panel.** `packaging/build_windows.ps1` copies the plugin files plus `install.ps1` and `uninstall.ps1` into the package. The panel version matches the app (`2.0.0-rc8`) and warns when the installed plugin is out of date.

## 2.0.0-rc7 (Windows, 2026-12-21)

Windows zip: `AIMediaStudioV2-2.0.0-rc7-windows.zip`. Everything since 2.0.0-rc6 is included.

- **More Text-to-SFX models.** The **SFX** kind now lists five models: ElevenLabs Sound Effects V3, Sonilo Text-to-SFX (updated to Fal's 0.5–180s range), Mirelo SFX 2.0 Text-to-Audio (one sample per run so it does not double-bill), Stable Audio 3 Small SFX, and CassetteAI Sound Effects.
- **Video-to-SFX.** A new **Video SFX** kind in the backend, the main app, and the Resolve panel. Models: Mirelo SFX 2.0 Video-to-Audio (one sample per run), Sonilo Video-to-SFX, Kling Video-to-Audio, MMAudio V2 (the WAV is extracted with ffmpeg), and Sonilo Video+SFX Mix. The Resolve panel attaches the pulled clip automatically.

## 2.0.0-rc6 (Windows, 2026-12-18)

Windows zip: `AIMediaStudioV2-2.0.0-rc6-windows.zip`. Everything since 2.0.0-rc5 is included (the earlier catalog sections below, previously marked "Unreleased", are part of this release).

- **Fal-only cleanup and unified secrets store.** Local Comfy and Runware removed; music and Character Builder are cloud-only; Frame Editor runs on fal. The Fal key lives in one file, `%LOCALAPPDATA%\AI Media Studio V2\secrets.json`, and keys from `.env` or older secrets files are migrated there on startup, so the panel and the full app share the same key.
- **DaVinci Resolve pull and Workflow Integration panel.** Pull timeline media straight into source nodes and send results back to the Media Pool ("AI Generated" bin) or the timeline at the playhead. The in-Resolve panel (Workspace > Workflow Integrations) is a roomy three-column bar at the bottom by default, with a vertical right-side layout toggle, stay-on-top pin, minimized badge, edit mask, Session/Library results, and **Playhead frame**, which grabs the frame under the playhead (accounting for trims, fps differences and drop-frame).
- **Nano Banana 3 support.** Saves Nano Banana 3 SVG, layer, and perception outputs.
- **Phase 6 UI revamp.** The full app (advanced mode) matches the panel's look: charcoal and orange, one set of buttons, chips and inputs, clear focus outlines, drawers that no longer slide under the toolbar, errors that say what to do, the full Fal catalog loading (1,463 models), and a tool button that shows the tool name.
- **Dec 18 Fal catalog update and deprecation migrations.** Added Seedance 2.6, Muse Video 2, Muse Image 2, PixVerse V7, Kling 4.5 Preview, LTX 2.5 Layout to Render, Descript Lip Sync 2.5, Pixelcut Expand, Topaz 8-bit to 10-bit video, Happy Wan Prime 4K / 4K HDR, and Gemini 3.8 Flash TTS. Migrated the sunset Topaz image/video upscalers to `topaz/upscale/...` and `fal-ai/gemini-3.1-flash-tts` to `google/gemini-3.8-flash-tts`.

### Fal catalog (2026-12-18)

Added: Seedance 2.6 (T2V / I2V / R2V), Muse Video 2 (T2V / I2V / R2V / Edit / Extend), Muse Image 2 (T2I / Edit), PixVerse V7 (T2V / I2V / R2V), Kling 4.5 Preview (T2V / I2V / First→Last), LTX 2.5 Layout to Render, Descript Lip Sync 2.5, Pixelcut Expand, Topaz 8-bit to 10-bit video, Happy Wan Prime 4K / 4K HDR, Gemini 3.8 Flash TTS.

Migrated: `fal-ai/topaz/upscale/image` → `topaz/upscale/image/precision`. `fal-ai/topaz/upscale/video` precision models (Proteus, Artemis, Gaia) → `topaz/upscale/video/precision`. Starlight tools stay on `topaz/upscale/video/generative`, now defaulting to Starlight 2.7, with Starlight Fast 3 added. Nyx is not on the replacement enums, so those rows run Artemis High Quality. `fal-ai/gemini-3.1-flash-tts` resolves to `google/gemini-3.8-flash-tts`.

Not wired: Kling 4.5 `draft-to-video` (needs a stored `draft_id`). `google/nano-banana-lite/edit` is not in the curated catalog; its required inputs are `prompt` and `image_urls`. No `mirelo-ai/sfx-v1*` or `sfx1.6` endpoints remain.

### Phase 1 cleanup (2026-12-09)

Local Comfy (character builder and music) and Runware are gone. Music is cloud-only. Frame Editor runs on fal: LTX 2.5 Shot Edit (timed pins), Happy Wan and Happy Wan Prime (untimed reference stills), and Kling 4.0 Edit (first / middle / last stills). Catalog fixes: Mirelo SFX 2.0, MAI-Image-2.7, ElevenLabs Sound Effects V3, Ray 2 → Ray 3.2, Ray 2 reframe → Ray 3.2 reframe. Removed: ID-V2V, Mirage Avatar X, Luma Photon reframe, Juggernaut inpaint.

### Fal catalog update (2026-10-03)

Catalog entries after 2.0.0-rc5. Prices are the rates encoded in the Fal catalog.

- **FLUX 3 text-to-image** (`blackforestlabs/flux-3/text-to-image`) and **FLUX 3 edit-image** (`blackforestlabs/flux-3/edit-image`, up to 10 refs). Promo $0.024 per 1K image until Oct 8, 2026, then $0.048.
- **MiniMax H3 Max Recast** (V2V, `minimax/h3-max/recast`). $0.30/s @768p, $0.45/s @1080p.
- **H3 Max Extend Video** (`minimax/h3-max/extend-video`): $0.05/s @480p, $0.08/s @768p, $0.16/s @1080p, $0.32/s @2K. **H3 Max Turbo Extend Video** (`minimax/h3-max-turbo/extend-video`): $0.025/s @480p, $0.04/s @768p, $0.08/s @1080p, $0.16/s @2K (half the H3 Max extend rates). Both billed on new seconds only.
- **Grok Imagine Video 1.5 Lite** T2V (`xai/grok-imagine-video/v1.5/lite/text-to-video`) and I2V (`xai/grok-imagine-video/v1.5/lite/image-to-video`). $0.02/s @480p, $0.03/s @720p, $0.14/s @1080p. I2V adds $0.01 per input still.
- **LTX 2.3 Quality Outpaint** (`fal-ai/ltx-2.3-quality/outpaint`). $0.0024075 per megapixel (width × height × frames).
- **H3 Max Reference-to-Video** middle-frame payload (`middle_image_url` + `middle_frame_time`, with start and end images, 480P or 768P). Backend only; no UI picker yet.

**Music song name (local, after 2.0.0-rc5)**

- Optional song name on music generates (Fal music, ACE-Step and YuE2 in Comfy). When set, the saved file is named `{song-slug}_{timestamp}`; when blank, the old file name is kept.
- The song name shows as the Library label and can be edited later. Editing it does not rename the file on disk (`POST /library/song-name`).
- Send to Resolve can use the song name as the Media Pool clip name.

## Local Comfy character pipeline

Character Builder Front / extra angles / Confirm run on a local ComfyUI instance (Settings **COMFY_URL**, default `http://127.0.0.1:8188`). No fal or xAI keys for those three buttons.

- Front: Z-Image Turbo T2I at ~2 MP 9:16 (`workflows/comfy/ZimageTurbo T2I.json`)
- Side, ¾ front, ¾ back, Back, Close-up, Top: Qwen R2I Multiangle, IMAGE1 = Front (`Qwen R2I - Multiple Angles Generator.json`)
- Confirm: SeedVR2 upscale, long-edge cap 3840, writes `*_4k.png` beside the 2 MP still. Qwen keeps using 2 MP Front.
- Comfy must already be running. Offline toast: “ComfyUI is not running. Start Comfy, then retry.”
- **16 GB VRAM recommended.** Workflows built on an RTX 5070 Ti.
- ACE-Step JSON in `workflows/comfy/` is not wired from this pipeline. Binding map: `docs/COMFY_BINDINGS.md`.

## 2.0.0-rc4 (Windows)

Windows zip: `AIMediaStudioV2-2.0.0-rc4-windows.zip`. Double-click `AIMediaStudioV2.exe` (keep `_internal` next to it). Keys stay in Settings / `%LOCALAPPDATA%\AI Media Studio V2`.

Mac/Linux have no exe — run from source (see README). The older **2.0.0-rc3** GitHub zip is stale: it does not include Muse fallback / Match source, H3 Max, or Gemini Omni Flash 1.1.

**Catalog / canvas**
- **Muse Image** (`meta/muse-image/text-to-image`) and **Muse Image Edit** (`meta/muse-image/edit`) — T2I + I2I/R2I, ~$0.01, no `mask_url`. Strong cheap furniture test. Aspect **Match source** omits `aspect_ratio` so output follows the still; do not default I2I to 9:16. Partner fetch cannot use stale `v3b.fal.media` URLs — app falls back to data-URI / JPEG-WebP re-upload on `file_download_error`.
- **MiniMax H3 Max** T2V + I2V beside existing H3 (does not replace it). Promo ~$0.025/s @480p / ~$0.04/s @768p until 1 Sep 2026.
- **Gemini Omni Flash 1.1** — T2V, I2V, R2V, and V2V edit (NL video edit: prompt + source clip).
- **Catalog hide** (endpoints kept for history): Flux 1.1 Pro Ultra, Seedream 4.5, Fibo Edit v1, Kling 2.5 / 2.6, Grok Imagine v1 Edit / Quality Edit, MiniMax Music 2.6, Lyria 2, Luma Ray 2, MiniMax Speech 02 HD.
- Still visible: Flux Kontext Pro, LTX 2.3 Retake, Fibo Edit 1.5, Aleph 2.0.
- JPEG convert must not lock the UI.

## 2.0.0-rc3 (Windows)

Windows zip: `AIMediaStudioV2-2.0.0-rc3-windows.zip`. Double-click `AIMediaStudioV2.exe` (keep `_internal` next to it). Keys stay in Settings / `%LOCALAPPDATA%\AI Media Studio V2`.

Mac/Linux have no exe — run from source (see README). The older **2.0.0-rc2** GitHub zip is stale: it does not include Compare Source or the Mask node.

**Catalog / canvas**
- **Fibo Edit 1.5** (`bria/fibo-edit-1.5/edit`) — I2I/R2I, up to 4 refs, ~$0.04, licensed. Strong furniture pop-in in testing. A strong default for staging; Flux 2 Pro / Nano Banana Pro remain in the list. Optional mask only with a single source still. Extra refs disable mask.
- **Compare Source** on still Results — opens a COMPARE node (source under result, opacity, overlay toggle, swap). Enabled when the job had a source still. T2I: button visible, disabled, “No source image on this job.” Tool results (Upscale / Restore / Deblur) inherit the original job’s source still.
- **Mask node** — one **Add Mask** button on Prompt; **Mask attached** chip when a mask exists. I2I (and R2I with exactly 1 image) when the model supports_mask (Fibo Edit 1.5 / Fibo Edit v1) or Seedream boxes. Boxes + brush. White = edit, black = keep. Same pixel size as source.
- Image Region subtab removed. Region editing is the Mask node only. Drop-a-still is no longer the primary mask UI. Seedream 5 Pro edit stays in the I2I model list.

## 2.0.0-rc2 (Windows)

Windows zip: `AIMediaStudioV2-2.0.0-rc2-windows.zip`. Double-click `AIMediaStudioV2.exe` (keep `_internal` next to it). Keys stay in Settings / `%LOCALAPPDATA%\AI Media Studio V2`.

Mac/Linux have no exe — run from source (see README).

**Catalog**
- **Wan 3.0** (fal) — T2V, I2V (optional last frame), R2V. Up to 30s @ 1080p, native audio. R2V: up to 10 stills + video/audio refs; cite Image 1 / Image 2 in the prompt. Est. $0.05/s @480p, $0.10/s @720p, $0.20/s @1080p.
- **Fibo Gen 1.5** (Bria, fal) — T2I, high-fidelity / typography / licensed data. ~$0.04 per image. Commercial OK.
- **Fibo Edit** (Bria, fal) — I2I, precise local edits, optional mask. ~$0.04 per image. Commercial OK.

## Phase 26

Native desktop window via pywebview (Edge WebView2). Double-click `AIMediaStudioV2.exe` opens **AI Media Studio V2** at `http://127.0.0.1:8000/` instead of a browser tab. Closing the window stops the server. If WebView2 is missing, the default browser opens as in Phase 25. Port 8000 busy → try 8001, else a clear console message.

## Phase 25

Windows one-folder package (`packaging/build_windows.ps1` → `dist/AIMediaStudioV2/`). Double-click `AMS_V2.bat` / `AIMediaStudioV2.exe`; browser opens the UI. Data and keys stay in `%LOCALAPPDATA%\AI Media Studio V2`. Console stays visible for RC.

## Phase 24

Production foundation (not an EXE): FastAPI serves the Vite SPA from the same origin, portable data under `%LOCALAPPDATA%\AI Media Studio V2`, `python run_server.py` (no reload, opens the browser). Keys come from Settings / secrets store — no repo `.env` required in production.

## Phase 23B

Kling 3.0 Elements tray (`@ElementN`) on I2V / O3 V2V, and Storyboard → native `multi_prompt` (customize / intelligent cuts) for Kling 3.0 I2V and T2V. Non-Kling storyboard still uses the flattened R2V prompt.
