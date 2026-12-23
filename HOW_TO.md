# AI Media Studio V2 — How to

**Version:** 2.0.0-rc8

Start from a zip on Windows. You pay fal / xAI for usage. This app is free.

Keys never belong in this file. Paste them only in Settings.

---

## 1. Unzip and run

1. Unzip the folder so you can see `AIMediaStudioV2.exe`, `_internal\`, `AMS_V2.bat`, and `resolve_panel\`.
2. Double-click **AIMediaStudioV2.exe** (or **AMS_V2.bat**). Keep `_internal` next to the exe.
3. A window titled **AI Media Studio V2** should open in a few seconds.

**WebView2.** The desktop window uses Microsoft Edge WebView2. Windows 10/11 usually already have it. If the window fails and a browser tab opens instead (or nothing does), install the Evergreen Runtime:

https://developer.microsoft.com/microsoft-edge/webview2/

Then run the exe again.

The app listens on `http://127.0.0.1:8000`. If 8000 is busy it tries **8001** and still opens a window. If both are busy it exits — close the other Studio window and try again.

Files you generate go here (not inside the zip):

`%LOCALAPPDATA%\AI Media Studio V2\outputs`

On most PCs that is `C:\Users\<you>\AppData\Local\AI Media Studio V2\outputs`.

---

## 2. Settings → keys

Open **Settings** (top of the app).

Under **API keys**, paste one or more, then **Save keys**. The field shows `(not set)` or a last-4 mask. Stored only in `%LOCALAPPDATA%\AI Media Studio V2\secrets.json`.

| Key | Need it for | Get a key |
|-----|-------------|-----------|
| **fal** | Stills, video, audio, Tools, and Frame Editor | [fal dashboard](https://fal.ai/dashboard/keys) |
| **xAI** (optional) | Prompt Enhance / Grok text. Imagine models still use fal. | [xAI API keys](https://console.x.ai/team/default/api-keys) |

Each row has a **dashboard** link. Billing links are under the balance lines in Settings.

You can use the app with **fal only**. Add xAI when you want Enhance.

Character Builder and music both use fal. A song name still names the saved music file.

---

## 3. First still (T2I)

1. Mode: **Image**.
2. Model: something cheap to start, e.g. **Flux 2 (T2I · cheaper)** or **Muse Image** (~$0.01).
3. Type a prompt (a listing kitchen, a product, a title card).
4. Check **Est. cost** under the prompt. Generate.

The still appears on a Result node and in **Library**. Disk path:

`%LOCALAPPDATA%\AI Media Studio V2\outputs\YYYY-MM-DD\`

Settings → paths can open the outputs folder.

T2I Results show **Compare Source** next to Upscale, but the button is disabled (“No source image on this job.”).

---

## 4. Edit a still (I2I)

1. Stay on **Image**. For listing furniture / staging:
   - **Muse Image Edit** (~$0.01, I2I/R2I, no mask) for a cheap furniture test. Set aspect to **Match source** so the output follows the still (do not leave I2I on 9:16).
   - **Fibo Edit 1.5** (~$0.04, licensed, up to 4 refs) plus optional **Add Mask** on a single source still. Flux 2 Pro / Nano Banana Pro remain in the list for other looks.
2. Put a still on **Source**:
   - drag from **Library**, or
   - import a file into Library (image/video/audio picker), then drag it on.
3. Prompt what should change. Generate.

Need extra refs (a sofa look, a logo, a material)? Fibo Edit 1.5 takes up to 4 images: Image 1 is the source; 2–4 are refs. Cite `<image_1>` / `<image_2>` in the instruction. Muse Image Edit takes up to 10 stills (no mask).

Optional **Add Mask** on Fibo Edit 1.5 when you have exactly one source still. Click **Add Mask** on the Prompt node. Draw boxes or paint on the MASK node — white = edit, black = keep, same pixel size as the source. Extra refs on Fibo 1.5 disable mask. There is no Image Region tab; drop-a-still is no longer the primary mask UI. Seedream 5 Pro edit stays in the I2I model list.

After generate, **Compare Source** on the still Result opens a COMPARE node (source under result, opacity, overlay toggle, swap). JPEG convert does not freeze the window.

---

## 5. Simple image-to-video

1. Mode: **Video**.
2. Pick an **Image-to-Video** model (Kling O3 Standard I2V is a reasonable first try; MiniMax H3 Max is a cheaper iteration lane beside H3).
3. Drop a start still on **Source** (Library or disk via Library).
4. Optional: **Last Frame** if that model shows the chip (Kling 3.0 / O3, Seedance 2.5, H3 / H3 Max, LTX 2.5, Gemini Omni Flash 1.1).
5. Set duration / aspect / audio if shown. Read Est. cost. Generate.

The clip lands in the same dated outputs folder and in Library (Video filter).

---

## 6. Frame Editor

Needs a **fal** key. If it is missing, the Frame node tells you to open Settings.

1. Mode: **Frame**. Pick a model.
2. **LTX 2.5 Shot Edit** uses the pin times (up to 10 pins, about 1–10 seconds).
3. **Happy Wan** and **Happy Wan Prime** keep the pin strip, but the note on the node says the times are not sent. The stills go in as references.
4. **Kling 4.0 Edit** uses the pins in time order as first, middle, and last frames. The note says exact times are not sent. Clips are 3–30 seconds.
5. Drop a clip, play, pin a frame, edit that still, apply it back, then Generate.

Output length follows the source. A clip that is too long is trimmed, and the prepare step says so.

---

## 7. Storyboard lite (2–3 shots)

1. Mode: **Storyboard**.
2. Add an **Asset Hub**. Add a character or scene still if you have one (Assets panel or Library).
3. Add **2 or 3 Shots**. Short action + camera on each. Keep the duration budget in range.
4. Model:
   - **Kling 3.0 Standard or Pro I2V/T2V** if you want native multi-shot (`multi_prompt`) and, on I2V, the Elements tray (`@Element1` …).
   - Otherwise the default **MiniMax H3 Omni** flattens the board into one reference-to-video job.
5. Generate once. Shots share the hub.

Last frame is not sent from Storyboard. Use Video I2V / Bridge for first→last.

Scene Builder stills are Hero (walk-in wide), Opposite, Feature, Detail, and Overview, then Scene sheet. Detail is always on the extra-angle row (no Second-angle checkbox). Camera applies to Hero only. The sheet prompt names only the stills you attached.

---

## 8. Library

Open the **Library** side panel.

- Filters: All / Image / Video / Audio / **From Resolve**.
- Drag a row onto Source, Last Frame, a Tool, a pin, or a shot.
- Result nodes also **Send to Resolve** when you want the file in Resolve’s Media Pool.

Reuse the same kitchen still for I2I, then I2V, without hunting the folder.

---

## 9. Optional: DaVinci Resolve

Not required.

**In-Resolve panel.** The Windows zip includes `resolve_panel`. Quit Resolve, open PowerShell in that folder, and run `powershell -ExecutionPolicy Bypass -File .\install.ps1`. Then start Resolve Studio and choose **Workspace > Workflow Integrations > AI Media Studio**. The panel starts the studio if it is not already running. If the panel says its version does not match the studio, close Resolve and run `install.ps1` again from the new zip. Full steps: [docs/resolve_panel.md](docs/resolve_panel.md).

**Receive (From Resolve)**

1. Settings → **Resolve inbox (optional)**. Point it at the folder your Resolve script writes to.
2. Library → **From Resolve** → **Refresh From Resolve**.

If inbox is empty, `/resolve/status` will say no inbox is set. The packaged app does not assume a V1 install next door.

**Send**

Library row or Result node → **Send to Resolve**. Needs Resolve running with its scripting API. The file is already in outputs if send fails.

---

## If something fails

| Symptom | What to do |
|---------|------------|
| No window, or only a browser tab | Install [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/), restart the exe. |
| Second copy of the app | 8000 was busy; the new one is on **8001**. Close the extra window if you did not want two. |
| App exits immediately | 8000 **and** 8001 are in use. Close other Studio windows (or whatever bound those ports) and retry. |
| Generate blocked / “key not set” | Settings → fal → paste → **Save keys**. Mask should leave `(not set)`. |
| Frame Editor blocked | Same fal key as the rest of the app. |
| Est. cost is a dash | Wrong model id or the helper could not price it. Switch model or check Settings keys. |
| Still/clip not on disk where you looked | Packaged app writes `%LOCALAPPDATA%\AI Media Studio V2\outputs\`, not the unzip folder. |
| From Resolve is empty | Set Resolve inbox in Settings, then Refresh. |
| Compare Source is greyed out | T2I jobs have no source still. I2I/R2I Results enable it when the job had a source. |
| Muse partner fetch fails | Stale `v3b.fal.media` URLs are retried as a data-URI / JPEG-WebP re-upload. JPEG convert should not freeze the window. |

Nothing in this app phones home except the APIs behind the keys you pasted.

For what each mode and model is *for*, see `FEATURES.md`.
