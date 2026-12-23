# Resolve panel

This is the panel that lives inside DaVinci Resolve Studio. The wide bar along the bottom is the layout it opens with. **Layout** switches it to a tall panel on the right and moves the window there. Click **Layout** again and it returns to the wide bar along the bottom. Minimize shrinks it to a small badge in the bottom-right corner. After you have used **Layout**, the panel remembers that choice. A saved size that does not match the layout is ignored.

The full AI Media Studio window, with the canvas and the nodes, is still there. **Advanced** in the panel title bar opens it in the browser. Day to day, stay in the panel.

Resolve cannot really dock a plugin into the Edit page. The panel is its own window with no Windows title bar. It places itself along the bottom, or along the right, and it remembers the layout, the size, and the position.

## Install on Windows

Quit Resolve completely first. Also close any AI Media Studio window, and any extra Python that is already running `run_server.py`. Two copies are the usual reason a pull says `DaVinciResolveScript` was not found.

The Windows release zip includes a `resolve_panel` folder next to the exe. From a checkout, use the repo folder instead.

1. Open PowerShell.
2. Go to the panel folder:

```
cd F:\Dev\ai-media-studio-v2\resolve_panel
```

From an unzipped release:

```
cd C:\path\to\AIMediaStudioV2\resolve_panel
```

3. Run:

```
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

4. If Windows says access is denied, close PowerShell, open it as Administrator, `cd` to that same folder, and run the command again.

The script copies the panel to:

```
C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins\com.aims.studio.panel
```

It also copies `WorkflowIntegration.node` from Resolve's own sample plugin. That file is how the panel talks to Resolve. It is not in the project. If the script cannot find it, in Resolve open **Help > Documentation > Developer > Workflow Integrations > Examples > SamplePlugin**, and copy `WorkflowIntegration.node` into the installed folder above.

5. Start Resolve Studio. Open a project and a timeline.
6. Choose **Workspace > Workflow Integrations > AI Media Studio**. The panel starts AI Media Studio if it is not already running, using the location `install.ps1` wrote to `aims-location.json`. If a copy is already running, the panel uses that copy and does not stop it when the panel closes.

If port 8000 is already taken by something else, the studio tries 8001. Do not leave two copies running.

You do not need Node.js for these steps.

## What you should see

- A slim dark bar along the bottom of the screen, short enough to sit under the timeline.
- A green dot for **AIMS** and the port (8000, or 8001 only if some other program already had 8000).
- A green dot for **Resolve**, with the version and the project name.
- **Session** and a dollar amount, which is what this studio process has spent since it started.
- A compact source slot strip that follows the active tab and model. It shows Start, plus End or Clip when the model uses them, any filled refs, and one empty Ref / drop slot. Drop files from Explorer, drag a Session or Library result onto a slot, or paste an image with Ctrl+V. Paste lands in Start or the next open image slot, and the status line says so only when the still actually lands. Each slot has a remove button, and slots can be reordered by drag.
- **Playhead frame** exports the graded composite from Resolve when it can. If that export is unavailable, the panel falls back to the ungraded source file and says so.
- **Selected clip** with **Graded** on (the default) renders the timeline range, so color, compound clips, and Fusion clips come through. Turn **Graded** off to pull the raw source file. Esc stops a render in progress.
- Source thumbnails after a pull, with the playhead timecode on the still (for example `01:00:12:04`).
- Task tabs: Image, Edit, Video, Extend, Audio, Upscale. The settings under the prompt change with the tab. On **Video**, Text→Video, Image→Video, and Video→Video pills sit above the prompt. Video→Video lists the catalog's video-edit models and uses the pulled clip. Pulling or dropping a clip on Video switches to Video→Video and shows the clip thumbnail. Pulling a still on Text→Video switches to Image→Video. On **Audio**, Music, SFX, Video SFX, and Voice pills sit above Model. Video SFX uses the pulled clip as the source.
- The status line shows the panel version. If that version does not match the running studio, a short notice asks you to close Resolve and re-run `resolve_panel/install.ps1`.
- **Refresh** re-checks AIMS, Resolve, the model list, and the library. If AIMS was offline and then comes up, the panel reloads models and the library on its own.
- A model list and a cost, from the same catalog the full app uses. Under Model, a single-line hint names the inputs that model needs (Start, End, refs, clip, or text only) and a short catalog note. Hover the line for the full note.
- **Enhance prompt** can suggest another catalog model when the attached stills, end frame, or clip fit that model better. The suggestion sits under the prompt as `Try <Model> — <reason>` with **Switch** and **×**. Switch keeps the enhanced prompt and the source slots. **Undo** still restores the original prompt.
- **Generate**, which turns into a progress bar. Click it again to stop waiting. If Fal returns a content-policy or input-mismatch error, one or two **Switch to <Model>** chips appear beside the message. Switch keeps the prompt and compatible slots so you can retry.
- If you change the Resolve project or timeline while pulled sources are still loaded, a short banner says the timeline changed. **Keep** dismisses it. **Clear sources** empties the slots. **To Timeline** names the timeline it is placing onto, and notes when the result was generated on a different one.
- Results. **Session** shows files made since this studio was started, newest first. The one that just finished is selected, so **To Media Pool** sends that file. **Library** shows older files too. Pictures and video show a thumbnail. Click a picture or video thumbnail to open a larger preview; Esc or a click outside closes it. Audio shows a short name, not the long file name, plus a play button, a scrub bar, and elapsed / total time. Playing one audio result pauses any other. **To Media Pool** puts the file in a bin named **AI Generated**. **To Timeline** places it at the playhead and also puts it in that bin. Audio goes on the first free unlocked audio track. Video and stills go on the first free unlocked video track above V1, preferring V2. **Use as source** uses that result for the next edit or video. **Open in app** opens the full studio.

**Pin** keeps the panel above Resolve. **Layout** flips between the bottom bar and the right side. **–** shrinks it to a small transparent badge around the **AI** pill. The badge stays above other windows, shows a ring while a job is running, and a count of new results. Hover it for a small card. Click it, or **Restore panel**, to open the layout you minimized from. You can drag the badge.

Edit models that are Nano Banana 3 SVG, layers, or dense perception show the extra controls for those outputs (thinking, layer count, layer notes, or the perception task). The files land in Results the same way other stills do. An SVG shows its preview when the studio saved one beside it.

**Mask: none** on Edit turns into a paint box. White is the area to change. Black is left alone.

## How a pull works

When the panel was opened from the Resolve menu, it reads the timeline itself and then asks the studio to copy or trim the file. That path does not use **External scripting**.

The studio window's own pull still uses Python, so that one still needs **Preferences > System > General > External scripting using** set to **Local**, and **Save**. The free version of Resolve cannot do that.

If the panel's Resolve dot is red, it could not load `WorkflowIntegration.node`. Pull then falls back to the Python path, and a missing module or a second studio will show up in the message.

If a pull says the studio on port 8000 is an older version, or it used to say Method Not Allowed, the program listening on 8000 was started before this update. Close it and start `run_server.py` again. The panel will not keep talking to that older studio. **Advanced** opens the current one, on 8000 or 8001, not a stale copy.

The Fal key is the one saved in Settings. It is stored in one place:

```
%LOCALAPPDATA%\AI Media Studio V2\secrets.json
```

On the first start, a key that was only in the project `.env`, or in an older `secrets.json` next to the project or under `AI Media Studio` without the "V2", is copied into that file. The panel, **Advanced**, and the main window all read that same file. The key is not printed in the log.

The messages are split on purpose:

- **DaVinciResolveScript** / one copy: this Python cannot see Resolve's scripting folder, or two studios are running and the panel is talking to the wrong one. Close every studio window and start a single copy.
- **External scripting** / Save: Resolve is open, but the preference is off or was not saved.
- **Already running on port 8000**: a second `run_server.py` tried to start. Close the first one, or keep it and don't start another.

## Try this

1. One studio running. Resolve open, project and timeline open, playhead on a clip.
2. Open the panel. Both dots green. Session shows a dollar amount (zero is fine).
3. **Playhead frame**. A still appears under Source. In the full app's Library it is under Uploads. The panel does not need you to go there. If Resolve can export the graded frame, that is the still you get.
4. **Selected clip**. The clip appears under Source. On **Video**, the panel switches to **Video→Video** and shows the clip thumbnail in the Clip slot. Leave **Graded** on to pull the graded timeline range. **Playhead frame** reads the picture at the playhead, not the first frame of that clip. The message includes the timecode.
5. Stay on **Edit**. Pick a model. The cost updates. Type a short change. **Generate**. The button becomes a progress bar. When it finishes, the still is in Results.
6. If the model is a Nano Banana 3 layers, SVG, or perception model, the extra fields are on the form. Generate one and confirm the files show up in Results.
7. Select the result. **To Media Pool**. In Resolve, the **AI Generated** bin has the file.
8. **To Timeline**. The file lands at the playhead.
9. **Use as source**, change the prompt, generate again.
10. **Layout**. The same panel is a tall window on the right. **Layout** again returns to the bottom bar. Quit the panel and open it again. It should come back in the same place.
11. **–**. The badge sits at the bottom right with no dark rectangle behind it. Start a generate, and the ring runs. Hover shows the card. Click the badge. The previous layout comes back.
12. **Pin**, then click around Resolve. The panel stays on top. Pin again and it can go behind.
13. **Advanced**. The browser opens the full studio.
14. Close the studio. The AIMS dot goes red and the buttons stop. Press **Refresh**, or wait: the panel starts AIMS again if it launched it, then reloads models. Do not start a second copy. The second one should refuse and name port 8000.
15. If the Fal key is missing, the status area says so. **Enhance prompt** can be undone with **Undo**. If Enhance suggests another model, **Switch** keeps the rewritten prompt. Ctrl+Enter starts Generate. Esc cancels waiting or closes the extra prompt fields.
16. Pull a frame, then switch timeline in Resolve. The panel should warn that the sources are from the old timeline. **Keep** leaves them. **Clear sources** removes them.

## Remove it

Quit Resolve, then:

```
cd F:\Dev\ai-media-studio-v2\resolve_panel
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

From an unzipped release, run the same command in that package's `resolve_panel` folder.

Start Resolve again. **AI Media Studio** is gone from **Workspace > Workflow Integrations**.

## Checked without Resolve

The pictures of the three layouts were taken from this panel on a machine that does not have Resolve. The stills in those pictures are samples, so the layout is visible. The buttons, the catalog, and a real pull still have to be tried on the Windows PC with Resolve Studio 21.1.
