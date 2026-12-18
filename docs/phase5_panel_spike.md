# Phase 5 trial: a Resolve panel for AI Media Studio

The trial window has been replaced by the real panel. Install steps and how to test it are in [resolve_panel.md](resolve_panel.md). The notes below are the research from the trial.

Master was already healthy before this trial was added. Nothing on master was changed to make the tests pass.

## Master, checked first

Checked at commit `fcdeaa6` (the merge of Phase 3, pull request #5).

- Backend tests: **81 passed** (`pytest backend/tests`, about 0.7 seconds).
- Frontend production build: **succeeded** (`npm run build` in `frontend`). Vite finished the build. It also printed a warning that the studio's JavaScript bundle is large. That warning was already there. The build did not fail.

## What this trial is

DaVinci Resolve Studio can open a small extra window from **Workspace > Workflow Integrations**. That window is a Workflow Integration plugin. Blackmagic ships the instructions and a sample plugin with Resolve itself.

This computer is Linux, and it does not have Resolve installed. Darcy's PC was not used. The notes below come from Blackmagic's own Workflow Integration readme (the file that ships in the developer folder, as republished from that package), plus plugins that install into the same place, including one tested on Windows with Resolve Studio 21.2. The first thing to do on Darcy's PC, if the menu item is missing, is to open that local readme and compare the folder. In Resolve: **Help > Documentation > Developer**, then **Workflow Integrations**.

## How a plugin is put together on Windows

Resolve Studio looks for plugins when it starts. It reads each plugin's `manifest.xml` and adds a menu item. The name in the menu is the `<Name>` in that file. For this trial the menu name is **AI Media Studio**.

The plugin id in the manifest must match the id the window uses when it says hello to Resolve. Both are `com.aims.studio.panel`.

A plugin folder contains:

- `manifest.xml` — id, menu name, version, and the file Resolve should start (`main.js`)
- `package.json` — Electron's startup file. Blackmagic's older readme calls this `package.js`. That name is a typo in the readme. Electron and working plugins use `package.json`.
- `main.js` — opens the window
- `index.html` — the page inside the window
- `WorkflowIntegration.node` — Resolve's own link file. It is not in this project. The install script copies it from the sample that shipped with the same Resolve.

Resolve draws the menu at startup. After installing or removing the panel, quit Resolve completely and open it again. Closing only the panel window is not enough.

### Where it is installed

```
%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins\com.aims.studio.panel
```

On a normal Windows PC that is:

```
C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins\com.aims.studio.panel
```

The sample plugin, including `WorkflowIntegration.node`, is usually here:

```
C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Workflow Integrations\Examples\SamplePlugin
```

The install script also looks under `C:\Program Files\Blackmagic Design\DaVinci Resolve\...` in case this Resolve put the developer files there. It prefers the copy inside `SamplePlugin`.

### How it is opened

**Workspace > Workflow Integrations > AI Media Studio**

Resolve starts the plugin with the Electron copy that is built into Resolve. The plugin does not download Electron, and Node.js is not required to install it. The window is a separate window. It does not sit inside the Edit page as a docked tab. Blackmagic's readme describes it as the plugin's HTML page in a separate window.

Resolve can keep more than one of these windows open at the same time.

### What the window can ask Resolve to do

The link file gives the window the same Resolve object that Python scripts get. From there it can reach the open project, the media pool, the current timeline, clips, the gallery, and render jobs. The calls Phase 3 already uses are all in that set: the selected clips, the playhead, exporting a frame, and putting a file back in the media pool or on the timeline.

Since Resolve 20.1 the window can also use promise versions of those calls (`InitializePromise`, `GetResolvePromise`), so a slow call does not have to freeze the window by itself. The same version added a notice when Resolve quits. Render start and render stop were already available.

There is no separate command-line version of this JavaScript link. It only works inside a plugin that Resolve launched.

### Studio, and Windows

Workflow Integration plugins run in **DaVinci Resolve Studio**. The free version does not load them, and it does not show the menu.

Blackmagic's readme says these plugins run on Windows and Mac. They do not run on Linux. Python and Lua workflow scripts do run on Linux. This trial is the window, because that is what should open on Darcy's Windows PC.

### Electron version

Resolve 20.1's workflow notes say the bundled Electron is 36.3.2. From Resolve 19.0.2 onward, that Electron locks the page down: the page cannot talk to Node directly. The recommended shape is a small preload file and messages to `main.js`. This trial follows that shape (`contextIsolation` on, `sandbox` on, `nodeIntegration` off).

This trial did not read a Resolve 21.1 readme off disk, so it does not claim 21.1 still uses Electron 36.3.2. That does not matter for install, as long as `WorkflowIntegration.node` is copied from the same Resolve Studio 21.1 that will open the panel. A copy from an older Resolve, or from a Mac, will fail to load.

## The design to build for real

Use a thin panel. The studio canvas stays in its own AI Media Studio window. The Resolve window is a remote control.

The panel talks to the studio that is already running, at `http://127.0.0.1:8000`. If 8000 is busy, the studio already falls back to 8001, and the panel checks that next. It only accepts a health reply whose app name is **AI Media Studio V2**, so some other program on those ports is ignored.

It uses the Phase 3 endpoints that are already in the app:

- `POST /resolve/pull` with `{"mode":"selection"}` for the selected clip (the backend already falls back to the clip under the playhead when the selection is not a media clip)
- `POST /resolve/pull` with `{"mode":"frame"}` for the playhead frame
- `GET /library?source=generated` for the newest generated file
- `POST /resolve/send` to put that file on the timeline, in the AI Media Studio bin, which is what Send already does

If AI Media Studio is not running, the panel says so and the action buttons stay off. Press **Refresh** after starting the studio. The panel does not start the studio by itself. Starting it from the panel would be easy to get wrong (two copies, or the wrong port).

### The External scripting checkbox

The buttons in this trial go through the Python backend. That backend connects from outside Resolve, so **Preferences > System > General > External scripting** still has to be **Local**. The free version cannot do that. Phase 3 already tells the user this.

The panel can also talk to Resolve directly. On startup it loads `WorkflowIntegration.node` and, if Resolve launched it, asks for the product name and version. That line in the window is the direct link. Blackmagic's workflow readme never mentions the External scripting checkbox for this link. The checkbox is for outside programs. A later build could do the pull and the send inside the panel, and then the checkbox could stay off.

This trial does not do that. The clip trim, the library save, and the timeline placement already work in Python and already have tests. Copying them into JavaScript would be a second implementation to keep in step with Resolve 21.1. The recommendation for the real build is to keep the buttons on the existing backend, and leave External scripting on Local.

Use the direct link in the panel only for the status line, unless the checkbox turns out to be a real problem on Darcy's machine.

### What a pull does to the open studio window

A pull from this panel saves the file into the Library (Uploads). The open studio window does not drop that file onto a Source card, and Library does not refresh on its own for Uploads. Open Library, or switch away from Uploads and back, to see the new file. Putting the file on a card automatically is part of the real build, not this trial.

**Send latest result back** sends the newest file in the generated Library, not the clip that was just pulled. If nothing has been generated yet, the button says so and does not call Resolve. If a pull earlier in this panel session remembered a source clip, and the generated file does not already have one, the send includes that clip so the result can land back on it.

## What was checked here

Checked on this Linux machine, with no Resolve:

- The panel's own tests: **11 passed** (`node --test` in `resolve_panel`). They cover finding port 8000, skipping a different program on 8000 and using 8001, the "studio isn't running" message, both pull modes' request shape, a failed pull message, the newest generated file, and the send body.
- The real studio was started with `run_server.py --no-browser`. Health on port 8000 returned app name **AI Media Studio V2**, version **2.0.0-rc5**.
- Electron 36.3.2 opened the panel as its own window. The window showed the studio running on port 8000, said it was not inside Resolve, and showed no generated result. That "not inside Resolve" line is expected here: Resolve did not launch the window, and `WorkflowIntegration.node` is not in the folder.
- **Pull selected clip** called the real backend. The reply was the existing "Resolve scripting isn't available" message, because this machine has no Resolve. The button, the request, and the message on screen all worked.
- **Send latest result back** called the real Library. It reported that there is no generated result yet, and it did not call send.

Not checked, because they need Darcy's PC:

- The menu item inside Resolve Studio 21.1
- Loading `WorkflowIntegration.node` from his install
- A real pull of a selected clip or a playhead frame
- A real send onto a timeline
- Whether the direct Resolve line connects while External scripting is off
- Whether ProgramData needs an Administrator PowerShell on his PC
- The exact Electron version in his 21.1 readme

## Try it on the Windows PC

1. Quit DaVinci Resolve completely.
2. Start AI Media Studio the usual way and leave it open.
3. In Resolve, set **Preferences > System > General > External scripting** to **Local**. This trial's buttons need that. Studio only.
4. Open PowerShell and go to the `resolve_panel` folder in this project.
5. Run:

```
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

6. If Windows says access is denied, close PowerShell, open it as Administrator, go back to that folder, and run the same command.
7. The script should end with an installed folder under `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins\com.aims.studio.panel`. It should also say it copied the Resolve link from the sample plugin. If it cannot find that file, the script prints where to look: **Help > Documentation > Developer > Workflow Integrations > Examples > SamplePlugin**. Copy `WorkflowIntegration.node` into the installed folder.
8. Start Resolve Studio. Open a project and a timeline. Select a clip, or park the playhead on one.
9. Choose **Workspace > Workflow Integrations > AI Media Studio**.
10. The window should say AI Media Studio is running on port 8000 (or 8001 if 8000 was already taken). The next line should say Resolve is connected, and include the version.
11. Click **Pull selected clip**. The message should name the clip. In the AI Media Studio window, open Library and look under Uploads. Switch away and back if Library was already open. The file is there. It will not appear on a card by itself.
12. Click **Pull playhead frame**. A still should show up in the same Uploads list.
13. Generate a still or a clip in AI Media Studio, or use one that is already in the generated Library. Click **Send latest result back**. Resolve should place that file on the timeline and in the AI Media Studio bin. The panel repeats the message the studio already uses for Send.
14. Quit AI Media Studio and press **Refresh** in the panel. It should say the studio isn't running, and the action buttons should be off. Start the studio again and press **Refresh**.

If the menu item is missing: Resolve was not fully quit after install, this is the free version, or the folder in his local readme is different from the one above. Compare **Help > Documentation > Developer**.

Node.js is not required for these steps.

## Remove it

1. Quit Resolve.
2. In the `resolve_panel` folder, run:

```
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

3. Start Resolve again. **AI Media Studio** should be gone from **Workspace > Workflow Integrations**.

The script only deletes that one folder, and only if the manifest inside it is this panel. If Windows says the folder is in use, quit Resolve and run it again. If access is denied, use an Administrator PowerShell.

## Risks and unknowns

- The panel has not been opened by Resolve 21.1. The file layout matches Blackmagic's readme and plugins that already load on Studio 21, but his machine is the real test.
- `WorkflowIntegration.node` has to come from this Resolve install. The project does not include that file.
- The menu is built when Resolve starts. Install and remove need a full restart.
- Writing to `C:\ProgramData` may need Administrator.
- The window is separate. It is not a panel docked in the Edit page.
- These buttons still need External scripting set to Local. The direct link is only used for the status line.
- A pull does not update the open studio canvas.
- Send uses the newest generated file. A pull, by itself, does not give Send something to send.
- If both port 8000 and 8001 are AI Media Studio, the panel uses 8000.
- Resolve 20.1 fixed plugin calls that froze while a Resolve dialog was open. It is not confirmed here that 21.1 still behaves while a modal dialog is up. The direct link sets a 20 second timeout. The buttons talk to the Python backend, which has its own wait, and a dialog in Resolve can still make a pull or send sit there.
- If 21.1's sample opens the HTML page itself and also runs `main.js`, Darcy might see an extra blank window. Working plugins create their own window the same way this one does. His test will show whether 21.1 does something extra.

## How big the real build is

Stay on this design and the build is small.

Already done: the window, the three actions, finding the port, the install script, and the remove script.

Still to do for a usable panel, before any visual redesign:

- Run the steps above on Resolve Studio 21.1 and adjust the install folder only if his readme disagrees.
- Make the open studio window notice a pull: refresh Library, and put the file on a Source card the way the canvas pull button already does. That is a change in the frontend, not a new Resolve API.
- Add these install steps to the normal how-to once the panel is the one he should use.
- Leave `resolve_pull.py` and `resolve_export.py` as they are.

The later UI revamp replaces this plain page. It should keep the same three actions and the same backend calls.

The large version of the build is the one that moves pull and send into the panel so External scripting can stay off. That rewrites the timeline reads and the timeline write in JavaScript, and it has to stay in step with the Python code that already has tests. Do that only if the checkbox is a problem in real use.
