# Origin Pro MCP: manual setup and reference

**English** | [繁體中文](GUIDE.zh-TW.md) | [Back to the README](../README.md)

Most people only need the buttons in the [README](../README.md). Use this page if a button does not work, if you prefer commands and settings files, or if you want the details.

## Before you start

You need:

- A **Windows** computer. Origin does not run on macOS or Linux, but a Windows virtual machine works.
- **Origin or OriginPro**, installed and licensed. Tested with Origin 2018 and Origin Pro 2020. Other versions may work; versions older than Origin 8 do not.
- **An AI app that runs on that same computer**, such as Claude, ChatGPT desktop, Codex, VS Code, Gemini CLI, or another app from [Step 3](#step-3-connect-your-ai-app).

What is MCP? It is a common standard that lets AI apps use other programs. This project is the "adapter" between your AI app and Origin.

## Step 1: Install uv

[uv](https://docs.astral.sh/uv/) is a free tool that downloads and runs this server for you, including Python.

1. Press the Windows key, type `cmd`, and open **Command Prompt**.
2. Paste this line and press Enter:

   ```bat
   winget install --id=astral-sh.uv -e
   ```

3. **Close that window** when it finishes. The new command only works in windows opened afterwards.

No `winget` on your computer? Use the [other install methods](https://docs.astral.sh/uv/getting-started/installation/).

## Step 2: Download the server

Open a **new** Command Prompt, paste this line, and press Enter:

```bat
uvx --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-cli list
```

The first run may take a few minutes. It worked if you see `Available tools` followed by a long list. Doing this now also keeps your AI app from timing out on its first start.

Then choose the folder the AI may save Origin files in. Without this step, the save and export tools can write anywhere:

```bat
uvx --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-connect folder
```

## Step 3: Connect your AI app

Find your app and follow only that part.

| Your app | What to do |
| :--- | :--- |
| Claude Desktop | [Paste the settings](#paste-the-settings) |
| Claude Code, Codex CLI, Gemini CLI, OpenCode | [Run one command](#run-one-command) |
| Claude, on every computer you sign in to | [Install the Claude plugin](#install-the-claude-plugin) |
| ChatGPT desktop app, Codex in an IDE, VS Code (GitHub Copilot) | [Fill in a form](#fill-in-a-form) |
| Google Antigravity, Grok Build (formerly Cursor), Devin Desktop (formerly Windsurf), Cline, LM Studio | [Paste the settings](#paste-the-settings) |
| Another app | [Any other app](#any-other-app) |
| ChatGPT, Claude, Gemini, or Grok in a web browser or on a phone | [Not directly supported](#websites-and-phone-apps) |

These steps follow each app's documentation as of December 2026. Menus change, so check the linked page if yours looks different.

### Paste the settings

1. Open your app's settings file:

   | App | How to open it |
   | :--- | :--- |
   | [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | **Settings > Developer > Edit Config**, then open `claude_desktop_config.json` |
   | [Google Antigravity](https://antigravity.google/docs/mcp) | App: **Customizations > Installed > MCP Servers > Copy Config File Path**. IDE: **… > MCP Servers > Manage MCP Servers > View raw config** |
   | [Grok Build](https://docs.grok.com/build/agents-window/mcp) (formerly Cursor) | `%USERPROFILE%\.cursor\mcp.json` (create it if it is missing) |
   | [Devin Desktop](https://docs.devin.ai/desktop/devin-local/customizations) (formerly Windsurf) | **Customize > MCPs > This computer**, then open the config file |
   | [Cline](https://docs.cline.bot/mcp/mcp-overview) | **MCP Servers icon > Configure > Configure MCP Servers** |
   | [LM Studio](https://lmstudio.ai/docs/app/mcp) | **Program tab > Install > Edit mcp.json**. Choose a model that supports tool use |

2. If the file is empty, paste all of this:

   ```json
   {
     "mcpServers": {
       "origin-pro": {
         "type": "stdio",
         "command": "uvx",
         "args": [
           "--quiet",
           "--from",
           "https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip",
           "origin-pro-mcp"
         ]
       }
     }
   }
   ```

   If the file already has an `"mcpServers"` section, do not replace it. Add only the `"origin-pro": { ... }` part inside it, with a comma between entries.

3. Save the file. **Quit the app completely** (also from the icon near the clock) and open it again.

### Run one command

Open **Command Prompt** (not PowerShell, which can drop the `--` in these commands) and run the line for your app.

[Claude Code](https://code.claude.com/docs/en/mcp-quickstart):

```bat
claude mcp add --scope user origin-pro -- uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp
```

[Codex CLI](https://learn.chatgpt.com/docs/extend/mcp):

```bat
codex mcp add origin-pro -- uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp
```

[Gemini CLI](https://www.geminicli.com/docs/tools/mcp-server):

```bat
gemini mcp add --scope user origin-pro uvx -- --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp
```

[OpenCode](https://opencode.ai/docs/mcp-servers/) (in version 2, add `--global` before `--` to use it in every project):

```bat
opencode mcp add origin-pro -- uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp
```

Since June 18, 2026, Gemini CLI [no longer serves](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/) personal Google accounts (free, AI Pro, and AI Ultra); use Antigravity instead. It still works with a company license or a paid API key.

Then start a new session. For Codex, also [allow more time](#more-time-for-codex-and-chatgpt-desktop).

### Fill in a form

Open the form:

| App | How to open it |
| :--- | :--- |
| [ChatGPT desktop app](https://learn.chatgpt.com/docs/extend/mcp) | **Settings > MCP servers > Add server > STDIO** |
| [Codex IDE extension](https://learn.chatgpt.com/docs/extend/mcp) | **Gear menu > MCP servers > Add server > STDIO** |
| [VS Code with GitHub Copilot](https://code.visualstudio.com/docs/agent-customization/mcp-servers) | Press `Ctrl+Shift+P`, run **Chat: Open Customizations**, then **MCP Servers > Add Server (+) > Command (stdio)**. For the scope, choose **Global > Copilot Global** |

Enter `origin-pro` as the name and this as the command:

```text
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp
```

If the form has separate boxes, the command is `uvx` and each remaining part is one argument. Save, then restart the app or extension.

#### More time for Codex and ChatGPT desktop

ChatGPT desktop, Codex CLI, and the Codex extension share one settings file. By default they wait only 10 seconds for a server to start and 60 seconds for a tool to finish, which can be too short for Origin. Open `%USERPROFILE%\.codex\config.toml`, find `[mcp_servers.origin-pro]`, and add these two lines right below it:

```toml
startup_timeout_sec = 120
tool_timeout_sec = 300
```

### Install the Claude plugin

A plugin is saved to your Claude account, so it follows you to other Windows computers. It works in Claude Code and in Cowork sessions that run on, or are linked to, your PC. For ordinary chats in Claude Desktop, [paste the settings](#paste-the-settings) instead. Use one method per computer; with both, every tool appears twice.

1. Open [claude.ai/customize/plugins](https://claude.ai/customize/plugins) and choose **Add > Add marketplace**.
2. Enter `shu-xiao/Origin-Pro-MCP`, then add **Origin Pro**.
3. Turn on **Sync automatically** to receive updates.
4. Restart Claude. On each new computer you still need Origin and [Step 1](#step-1-install-uv).

### Any other app

Any app that supports **local (stdio) MCP servers** should work. Look for "MCP" in its settings and enter:

- **Command:** `uvx`
- **Arguments:** `--quiet`, `--from`, `https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip`, `origin-pro-mcp`

**Kiro** has an install button. Do Step 1 and Step 2 first: [![Install in Kiro](https://img.shields.io/badge/Install_in_Kiro-7C3AED?style=for-the-badge)](https://kiro.dev/launch/mcp/add?name=origin-pro&config=%7B%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22--quiet%22%2C%22--from%22%2C%22https%3A%2F%2Fgithub.com%2Fshu-xiao%2FOrigin-Pro-MCP%2Farchive%2Frefs%2Ftags%2Fv0.4.0.zip%22%2C%22origin-pro-mcp%22%5D%7D)

### Websites and phone apps

This server runs on your own computer, and AI websites and phone apps cannot start a program there. Use one of the desktop apps above instead.

[Gemini](https://support.google.com/gemini/answer/17209137) and [Grok](https://docs.grok.com/grok/connectors) on the web ask for the internet address of a server, and this project does not provide one. ChatGPT on the web can reach a local server through OpenAI's [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels), but that is an advanced setup we have not tested. Do not expose this server to the internet yourself: whoever reaches it can control Origin and write files on your computer.

## Try it

Ask your AI app:

> Use origin-pro to make a scatter graph from x = 1, 2, 3, 4, 5 and y = 2.1, 4.0, 5.9, 8.1, 10.0. Label the axes Time (s) and Distance (m).

If the app asks for permission to use a tool, allow it. Origin opens by itself and the graph appears. More things to ask:

- "Import `C:\Users\me\data.csv` and plot column B against column A."
- "Fit a Gaussian to this data and show me the peak position and its error."
- "Give this graph publication styling, with Temperature (K) and Absorbance (a.u.) as the axis labels."
- "Export all graphs as PDF to `C:\Users\me\figures`."

**Keep a copy of important projects.** The AI can change and save files. To limit where it can write, or to have it save open projects automatically, see [Settings](#settings).

## Common problems

| What you see | What to do |
| :--- | :--- |
| `uvx` is not recognized, or the app cannot find `uvx` | Close and reopen the window or app after Step 1. If it still fails, run `where uvx` in Command Prompt and use the full path it prints as the command. In JSON files, write each `\` as `\\` |
| The app shows no Origin tools | Run [Step 2](#step-2-download-the-server) again and check that it prints the tool list. Then quit the app completely and reopen it |
| The app reports a settings or JSON error | Usually a missing comma or bracket. Compare your file with the example above |
| "Origin is not installed on this computer" although it is | Run Origin once as administrator, close it, and try again |
| Origin stops responding | Look for a dialog box in the Origin window and close it |
| Origin refuses to close | Wait a few seconds and press X again |

More error messages are explained in [Troubleshooting](#troubleshooting).

## Update or remove

**Update.** The Claude plugin updates itself to each new release when Sync automatically is on. Every other method keeps the version named in its settings (`v…` in the address) until you change it:

- **Claude Desktop extension, setup files, and buttons:** download the file or click the button in the [README](../README.md) again. The setup files change the address in Codex and Antigravity for you.
- **Settings you typed or pasted:** replace the address with the one on this page. For a command such as `claude mcp add`, remove the old `origin-pro` entry first.

Then restart your computer, or close every AI app that uses the server and wait 10 minutes, so that the old version stops running.

**Remove.** Delete the `origin-pro` entry from your app's MCP settings, or remove the plugin.

---

# Details

You can stop reading here if everything works. The rest is reference material.

## What this fork changes

This is a fork of [`youngminsw/Origin-Pro-MCP`](https://github.com/youngminsw/Origin-Pro-MCP) 0.3.1. It is verified on **Origin 2018 (9.5) on Windows 10**; upstream is verified on Origin Pro 2020. What the fork adds or changes:

- **Origin 2018 compatibility.** Graph lookups fall back to `GraphPages` when Origin 2018 rejects `[Graph]Layer1`, and the Origin executable name is read from the COM registration (Origin 2018 registers itself as `ORIGIN~1.EXE`), so this server can find and clean up the Origin processes it started.
- **Daemon start-up under Claude Desktop.** MCP clients run their servers inside a Windows Job Object that is killed when the client closes. The shim therefore starts the daemon outside it through WMI, so closing the client no longer kills the daemon mid-session and leaves window-less "controlled by another program" Origins behind. The lockfile lives in `%USERPROFILE%\.origin-pro-mcp\`, because the Store (MSIX) build of Claude Desktop redirects `%LOCALAPPDATA%` writes into its own package folder, where a daemon started outside the package cannot see them.
- **Session end.** An Origin this server started that is still empty when its session ends is closed; one with content is kept open (see `ORIGIN_PRO_MCP_REAP_CLOSE`).
- **Tools.** New `close_origin`; `get_worksheet_data` can read in pages (`max_rows`); `list_worksheets` takes `details=True`; reading, exporting and analysis tools accept sheet names with spaces.
- **Saving.** `save_project` without a path saves over the project's own file; the first save of a session that overwrites a file keeps the previous version as `<file>.bak`, and later saves in the same session keep that backup.
- **Optional write sandbox** with `ORIGIN_PRO_MCP_ALLOWED_ROOTS` (see the table below). Without it, writes are unrestricted, as upstream.
- **Tests run on Windows too.** The unit suite passes on Windows as well as Linux.

This fork has its own version numbers from `0.4.0`, which do not match upstream's. `origin-pro-mcp` on PyPI is the **upstream** release and does not include these changes.

## Other ways to install

**Agent in WSL.** The agent may run in WSL, but the server must run on Windows, because WSL/Linux Python cannot reach Origin. Use the same settings with `uvx.exe` as the command. If WSL cannot find it, give the full path, for example `/mnt/c/Users/YOU/.local/bin/uvx.exe`.

**pip.** With Windows Python 3.10 or newer, run `pip install https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip` and set `command` to `origin-pro-mcp` with no `args`. If you use a virtual environment, give the full path of its `origin-pro-mcp.exe`.

**Local checkout.** Clone the repository to a Windows drive and run `pip install -e .` in it, or put its Windows path after `--from` and add `"--refresh"` before `"--from"` to pick up your edits. Do not run it from a `\\wsl.localhost\...` path: the background daemon cannot start from there, and Origin never opens.

**Claude plugin from the command line.** `/plugin install origin-pro --marketplace shu-xiao/Origin-Pro-MCP` in Claude Code.

### For AI agents setting this up

1. The server must run on **Windows** with a licensed Origin. From WSL, launch `uvx.exe`, never WSL Python.
2. Register a stdio server named `origin-pro` with command `uvx` and arguments `--quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-mcp`. Keep the arguments as separate array entries, and keep the servers already in the user's config.
3. Run Step 2 first, so that the download does not hit the client's start-up timeout.
4. The bundled skills need no file copying: call **`list_skills`** and **`get_skill(name)`**. Read `publication-figure` before building or styling a figure for a paper, `colormap-3d-figures` for heatmaps, contours, and 3D plots, and `labtalk-gotchas` before a non-trivial `run_labtalk` script.

## Settings

Settings are environment variables. For one computer, put them in `%USERPROFILE%\.origin-pro-mcp\settings.json`, which works with every AI app and with the Claude plugin:

```json
{
  "ORIGIN_PRO_MCP_ALLOWED_ROOTS": "C:\\Users\\YOU\\Documents\\Origin",
  "ORIGIN_PRO_MCP_AUTOSAVE": "on"
}
```

This example lets the server's save and export tools write only to one folder, and turns autosave on. Every value is text in quotes, and backslashes are doubled. If the file cannot be read, the server does not start, so a typing error cannot silently lift the write limits. Changes apply when the daemon next starts.

You can also set them in the `env` section of one app's MCP settings; a variable set there wins over the file.

### Origin window

You do not need to start Origin yourself. The server launches a separate Origin instance for each session. `ORIGIN_PRO_MCP_VISIBLE` controls its window:

| Value | Mode | Use for |
| :--- | :--- | :--- |
| `1` (default) | **Visible** — Origin window shown | Watching the agent work interactively |
| `0` | **Invisible** — Origin runs hidden | Batch runs, many concurrent agents, no window pop-ups |

### Reliability & recovery (advanced env vars)

The background daemon runs one isolated Origin instance per session. These
environment variables harden it against a wedged Origin COM call (a synchronous
operation that never returns) and against destructive mistakes.
Some default **off**, including autosave, because it writes over your project file;
the wedge-safety ones default **on** (see each row). Set any to `off` to opt out.

| Variable | Default | Effect |
| :--- | :--- | :--- |
| `ORIGIN_PRO_MCP_DISPATCH_TIMEOUT` | `90` | Soft budget (seconds) for each tool dispatch. If Origin doesn't respond within it, a persistent per-session watchdog is polled for the modal dialog that is blocking it: when one is found, the error **names its exact title** and says whether it was already auto-dismissed (the call may still finish: check the result before repeating it) or is waiting for you to close it by hand; if none is found it falls back to the generic "most likely a modal dialog" message. NOTHING is killed at this stage. A call still queued behind another one by then is cancelled. Set `off`/`0` to disable. |
| `ORIGIN_PRO_MCP_DISPATCH_KILL_GRACE` | `90` | Grace (seconds) AFTER the soft warning before Origin is **force-killed** as a last resort (so a wedged session can never permanently hold a pool slot). Total time to a hard reset = timeout + grace (default 180s). Set `off`/`0` for no warning phase (legacy: force-kill straight at the soft budget). |
| `ORIGIN_PRO_MCP_DIALOG_AUTODISMISS` | `on` | Every session runs a persistent watchdog that polls (~2s) for modal dialogs owned by its Origin process and records their titles. By **default** it also auto-dismisses (closes) each one it finds, so a startup or mid-session dialog no longer freezes the session. Set to `0`/`off`/`false`/`no` to keep detection and reporting (dispatch-timeout errors still name the dialog) without the daemon closing it — you then close it by hand in the Origin window. |
| `ORIGIN_PRO_MCP_AUTOSAVE` | `off` | Set `on` to save the project **in place** (the file of the project that is open now, same name — like pressing Save; not before `load_project` reopens that same file) **before** a destructive op (delete graph/plot, column deletion, project load/new, overwriting a populated sheet, or a `confirm`ed destructive `run_labtalk`), so a bad edit is recoverable by reloading. It never writes a differently-named copy, and never overwrites a real file with an empty/blanked project (N5-safe). Only saves a project that already has a file on disk, and never the Origin you `ATTACH` to. While it is off, nothing is saved unless the AI or you save. |
| `ORIGIN_PRO_MCP_AUTOSAVE_INTERVAL` | `300` | When autosave is on, also save the project **in place** every N seconds (proactive autosave), not just before destructive ops. Applies to agent-isolated sessions with a saved project; the Origin you `ATTACH` to is left to you. `off`/`0` disables periodic autosave (preflight still runs). |
| `ORIGIN_PRO_MCP_AUTOSAVE_REQUIRED` | `1` | When autosave is on and a required *preflight* in-place save fails, the destructive op is **not** run and an error is returned. Set `0` to proceed without saving. |
| `ORIGIN_PRO_MCP_REAP_CLOSE` | `off` | Session lifecycle: by **default** a session ending gracefully (idle / client disconnect) is **detached** — the session's worker thread stops but *your Origin window is left exactly as it was (original save path and unsaved edits intact) so you keep the project*. Set `1` to restore the old save-a-recovery-copy-and-close behavior. (By default an Origin that is still busy when the client disconnects is left to finish; it is force-killed only if the call runs past `ORIGIN_PRO_MCP_DISPATCH_TIMEOUT` plus the kill grace. With `1`, one that has not finished within seconds is force-killed.) |
| `ORIGIN_PRO_MCP_IDLE_RELEASE` | `120` | After this many seconds without a tool call, the session lets go of its Origin so **you can close the window with its X button** (Origin refuses to close while a COM client holds it). The window and unsaved edits stay as they are (an Origin with an **empty** project exits by itself when released); with autosave on, a project that already has a file is saved first (see `ORIGIN_PRO_MCP_AUTOSAVE`). The next tool call reconnects to the same window, or, if you closed it, starts a new Origin, reopens the last saved project, and tells the agent. Not done while another Origin is running (the way back would be ambiguous) or for the Origin you `ATTACH` to. `off`/`0` disables it. **Not idle yet?** Press X anyway: Origin refuses the first time, the daemon sees that message, dismisses it and lets go within a few seconds (after any running tool call), and pressing X again closes the window (an empty one closes after the first press). |
| `ORIGIN_PRO_MCP_SWEEP_ORPHANS` | `off` | By **default** a restarting daemon does **not** kill leftover Origin windows (so a restart never destroys a project you kept open). Set `1` to have startup reclaim leftover Origins (orphan cleanup, at the cost of closing kept windows). |
| `ORIGIN_PRO_MCP_NO_SPAWN` | `off` | Set `1` to stop the shim from auto-respawning the daemon. Use it to shut the daemon down from the process manager and keep it stopped — tool calls then return a clear "daemon not running" error instead of relaunching it. |
| `ORIGIN_PRO_MCP_ATTACH` | `off` | Set `1` so this session **attaches to the Origin you already have open** (the shared `ApplicationSI` instance) instead of spawning a fresh isolated one — the agent then works on your currently-open project. Only **one** session can attach (a second falls back to an isolated instance); other agents keep their own isolated Origins. The attached instance is never force-killed by the daemon (it's yours). |

### Write sandbox, paths, and start-up (env vars)

| Variable | Default | Effect |
| :--- | :--- | :--- |
| `ORIGIN_PRO_MCP_ALLOWED_ROOTS` | *(unset = unrestricted)* | Folders the server may **write** into, separated by `;` (or newlines), e.g. `C:\Users\YOU\Documents\OriginMCP-output;C:\Users\YOU\Desktop\figures`. When set, `save_project`, `close_origin(save=True)`, `export_graph`, `export_all_graphs`, `export_worksheet`, `save_graph_template`, and autosave refuse any path outside them. Each client's own value applies to its calls, also when another client started the daemon; after a change, restart the client. Reading and opening files is not restricted; opening a file outside them writes no `.bak` next to it. `run_labtalk` scripts are not path-checked. |
| `ORIGIN_PRO_MCP_LOCKFILE` | `%USERPROFILE%\.origin-pro-mcp\daemon.json` | Where the shim and the daemon find each other (port and token). `sessions.json` and `spawned-pids.log` sit next to it. Set the same value for every client that should share one daemon. |
| `ORIGIN_PRO_MCP_DAEMON_BREAKAWAY` | *(auto)* | When the shim runs inside a Windows Job Object (Claude Desktop and Claude Code both do this), it starts the daemon through WMI so the daemon outlives the client. Set `0` to start it as a plain child process instead (it is then killed with the client). |
| `ORIGIN_PRO_MCP_RECOVERY_DIR` | `%LOCALAPPDATA%\origin-pro-mcp\recovery` | Where `ORIGIN_PRO_MCP_REAP_CLOSE=1` writes recovery copies of a session's project before closing its Origin. |
| `ORIGIN_PRO_MCP_RECONNECT_GRACE` | `3` | Seconds the daemon waits for a client to reconnect before it ends that client's session. |
| `ORIGIN_PRO_MCP_START_TIMEOUT` | `45` | Seconds a new session may take to launch its Origin. |
| `ORIGIN_PRO_MCP_ORIGIN_IMAGE` | *(from the COM registration)* | Comma-separated Origin executable names used to find this server's Origin processes. The names in the COM registration are always added, so this is only needed for an unusual install. |
| `ORIGIN_PRO_MCP_WSL_DISTRO` | *(from `WSL_DISTRO_NAME`)* | WSL distribution name used to turn a WSL-only path such as `/home/...` into `\\wsl.localhost\<distro>\...`. Without it, such paths are rejected. |
| `ORIGIN_PRO_MCP_REQUIRE_WINDOWS` | `off` | Set `1` to exit at start-up off Windows. The Claude plugin sets it, so the tools do not appear in cloud (Linux) sessions. |
| `ORIGIN_PRO_MCP_USE_DAEMON` | `1` | Set `0` to run the legacy in-process server (no shim/daemon split). |

Per-call override: `run_labtalk(script, confirm=True, timeout=120)` bounds that
one call even when a longer/shorter budget than `ORIGIN_PRO_MCP_DISPATCH_TIMEOUT`
is needed (and works even when the timeout is `off`).

**Rollback:** unset any of these (or set the timeout to `off`) to return to the
prior behavior — no code change or redeploy required.

### Session lifecycle & restarts

Each MCP client process gets its own daemon session (its own isolated Origin).
Because sessions and the daemon can restart independently, the daemon keeps a
small ledger sidecar (`sessions.json`, next to the private lockfile in
`%USERPROFILE%\.origin-pro-mcp\`) recording
each session's last Origin PID and project path. When a **new** session starts,
the daemon reads that ledger once and, on the first successful tool response,
piggybacks a short one-time **`[origin-mcp]` notice** telling the agent what
happened — so it continues the work instead of silently rebuilding into an empty
window. What you may see:

- **Your MCP client restarted (new session).** Your previous Origin window was
  **detached, not closed** (see `ORIGIN_PRO_MCP_REAP_CLOSE`): the notice says it
  is still open with your project and to save/close it in the GUI before
  reloading, or just work in the fresh instance.
- **The daemon restarted and your old Origin is gone.** The notice says your
  project is not loaded and to reopen it with `load_project`.
- **Ghost windows.** Leftover Origins from earlier sessions are preserved by
  default, so they can accumulate. The notice summarizes how many are still open;
  close them in the GUI once saved, or set `ORIGIN_PRO_MCP_SWEEP_ORPHANS=1` so a
  restarting daemon reclaims them.
- **Attach (`ORIGIN_PRO_MCP_ATTACH=1`).** If you got the user's open Origin, the
  notice reminds you that autosave and force-recovery are **disabled** there —
  save explicitly and avoid destructive ops. If another session already holds the
  single attach slot, the notice says you got an isolated Origin instead.

Separately, `load_project` appends a one-line **collision warning** to its result
when the ledger shows another live Origin still holding the same project file
(saving from both would clobber it — close the other first). It also tests
whether the file is locked, which covers an Origin window you opened yourself and
any other program: the warning then names the program and its PID. Close it there
and load again, or save to a new file. A `save_project` that fails on a locked or
read-only file says so too. The notice and the
warning are advisory strings only; they never block a call, and a
missing/corrupt ledger is treated as empty.

### Checking on the daemon, and stopping it

The daemon writes **no log**: the shim starts it with its output discarded, so
a daemon that fails at start-up leaves nothing behind except the shim's
timeout error. These files in `%USERPROFILE%\.origin-pro-mcp\` (or next to
`ORIGIN_PRO_MCP_LOCKFILE`) show what it is doing:

| File | What it holds |
| :--- | :--- |
| `daemon.json` | The running daemon's `pid`, `port` and access `token`. The token is a credential: don't paste this file into an issue. |
| `sessions.json` | Each session's last Origin PID and project path (the ledger above). |
| `spawned-pids.log` | Every Origin process this server has started. |

- **Is it running?** Look up the `pid` from `daemon.json` in Task Manager (a
  `python.exe` whose command line ends in `-m origin_pro_mcp.daemon`). A
  `daemon.json` whose PID no longer exists is stale and is replaced on the
  next start.
- **Why won't it start?** Run it by hand in a terminal with the same Python
  the MCP config uses: `python -m origin_pro_mcp.daemon`. Stop any running
  daemon first, because a second one exits at once without a message. Then
  start the MCP client: its shim connects to this daemon, and errors appear in
  the terminal. Ctrl+C stops it.
- **Stop it.** Close the MCP clients; the daemon exits on its own 10 minutes
  after its last session ends. To stop it sooner, end its PID in Task Manager;
  Origins of sessions that have not ended yet then stay open, even empty
  ones. To keep it from coming back on the next tool call, set
  `ORIGIN_PRO_MCP_NO_SPAWN=1`.

### File paths

File paths can be Windows style (`C:\Users\me\fig.png`) or WSL style (`/mnt/c/Users/me/fig.png`) — the server converts WSL paths automatically, so agents running in WSL can pass their native paths.

## Version Support

Verified with **Origin Pro 2020** (upstream) and **Origin 2018 (9.5)** on Windows 10 (this fork). The implementation uses Origin's COM Automation Server and LabTalk, which exist across multiple Origin releases, so other versions may work. Treat them as unverified until someone runs the test suite and a real graph/export smoke test on that version. The server reads the version of the Origin that Windows would launch (the one in its COM registration, which matters when several are installed). An untested version runs, and the agent is told once per session. A version older than Origin 8 is refused, because [`plotxy`](https://docs.originlab.com/x-function/ref/plotxy/), which the graph tools rely on, needs Origin 8. Before Origin 2018, `.opju` projects [cannot be opened](https://docs.originlab.com/quick-help/convert-opju-project-file-format-to-older-opj/). Recipes in the bundled skills are marked with the version they were checked on.

Origin itself is Windows-only (OriginLab ships no macOS or Linux build), so the server only runs on Windows; on a Mac, run Windows and Origin in a virtual machine.

## Direct LabTalk Safety

The `run_labtalk` tool is available by default for styling, analysis, graph tweaks, and other advanced Origin operations. Most commands, including save, open, and `expGraph`, run freely. A narrow confirm gate covers a few command tokens that can touch files, the project, or the system (for example `doc -s`/`doc -n`, `del`/`delete`, `win -c`/`-cd`/`-ct`, `system.`, `run.section`/`run -*`, `dll`, `dde`, `getfilename`, `getsavename`, `label -r`, `python.`, `pip`, or a statement that starts with text substitution such as `%(cmd$)`): a script that uses one is not run, and the result names the token; call again with `confirm=True` to run it. Tokens inside string literals or comments do not trigger the gate. Prefer the typed tools for saving, loading, importing, and exporting — they apply the backups and the write sandbox, which `run_labtalk` does not.

This is an accident-prevention guard, not a security sandbox for untrusted code.

### LabTalk Gotchas

The full, current list is the bundled `labtalk-gotchas` skill
(`get_skill("labtalk-gotchas")`, or `src/origin_pro_mcp/skills/labtalk-gotchas.md`);
this section is a summary of the main traps and may lag behind it. Items are
from Origin 2020 unless marked otherwise.

- **One flag per `set` call.** `set <ds> -c color(255,0,0) -cf color(255,0,0);`
  (combining flags in ONE command) silently wipes the plot to black; the same
  applies to `-k`/`-kf`/`-z` combined (can blank the symbol). Send each flag
  as its own `set <ds> -flag val;` call.
- **Tick-label offset is `layer.<ax>.label.offsetV` / `.offsetH`** (vertical for
  the x axis, horizontal for y), in % of the tick-label font size, positive =
  toward the axis. The plausible-looking names `.offset`, `.voff`, `.hoff`,
  `.offsetX`/`.offsetY`, `.xOffset`/`.yOffset` are all silent no-ops (they "read
  back" a value but never move the labels). Use `set_tick_labels(offset_pct=)`.
- **Never write `layer.x2.majorTicks` / `layer.y2.majorTicks`.** Setting it
  to 0 wipes the number labels on ALL FOUR axes, not just the opposite side.
  Use `layer.<ax>.ticks = 0` (or `axis(op="tick", axis="top"/"right",
  tick_direction="none")`) to remove tick marks instead.
- **Units differ between line width and error-bar width.** `set -w` is
  ~200 units per point (500 = 2.5pt); error bars use `-erw <points>` /
  `-erwc <cap width>` directly in points — do not reuse the `-w` scale for
  error bars, and never style them via a bare `set -w`/`-ew`.
  `set_plot_style(error_bar_width=, error_cap_width=)` handles the units.
- **The active window matters.** `layer.*`, `col()`, and `%C` all target
  whatever window is currently active — pass `window=<name>` to `run_labtalk`
  to activate it first, or prefer the typed tools (`graph_name`/`book_name`
  params never depend on activation state).
- **A freshly created page needs a moment before its FIRST styling/read/
  export command** — `create_graph`/`add_plot_to_graph`/`ungroup_plots`
  handle this internally now; a raw `run_labtalk` sequence right after
  `CreatePage`/`plotxy` may still need its own settle.
- **Symbol shape `-k` codes** (Origin 2020, re-verified live): 1=square,
  2=circle, 3=triangle-up, 4=triangle-down, 5=diamond, 6=plus, 7=x/cross,
  8=asterisk. Codes 9-12 render as a dash/vertical-bar/literal glyph, not
  useful marker shapes.
- **`%($(i))` breaks on a curve whose column has a comment** (Origin 2018).
  The loop idiom `get %($(i)) -c c1;` substitutes the comment text instead of
  the dataset name. Bind a range to the plot index instead:
  `range p=1; get p -c c1;`.
- **`plotxy` into an existing layer rescales its axes** (Origin 2018),
  overwriting `layer.x.from/to` and `layer.y.from/to` set by hand. Read the
  ranges before plotting and write them back after.

## Architecture

```
AI app: Claude, ChatGPT desktop, VS Code, ... (Windows or WSL)
    |  stdio (MCP protocol)
    v
shim: origin-pro-mcp            one per client session; exits with the client
    |  localhost TCP + token (from the lockfile)
    v
daemon: python -m origin_pro_mcp.daemon
                                one per machine, shared by all sessions;
                                exits after 10 minutes with no sessions
    |  COM automation (Windows Python + pywin32)
    v
Origin                          one isolated instance per session
                                (GUI visible in real time)
```

The shim only forwards tool calls; everything that touches Origin runs in the
daemon, so a client that closes or crashes never takes an Origin down with it.
The skill tools (`list_skills`, `get_skill`) are answered by the shim itself.

## Direct CLI (no MCP client)

Every MCP tool is also a plain command, so the repo alone can drive
Origin — no MCP client, no per-task scripts. Same Windows-runtime rule
applies (Windows Python + pywin32 + Origin).

```bash
# List all tools with their arguments
python -m origin_pro_mcp.cli list

# Call any tool: simple flags...
python -m origin_pro_mcp.cli list_worksheets
python -m origin_pro_mcp.cli apply_publication_style --graph_name Fig1

# ...or --json for values with spaces/paths (recommended for scripting)
python -m origin_pro_mcp.cli apply_publication_style --json '{"graph_name": "Fig1", "x_label": "Temperature (K)"}'
python -m origin_pro_mcp.cli export_graph --json '{"graph_name": "Fig1", "file_path": "/mnt/c/Users/me/fig1.png"}'
```

After `pip install` (or via `uvx`) the same is available as the
`origin-pro-cli` command, e.g. `origin-pro-cli list_worksheets`.

Running a WSL agent? Invoke Windows Python with the package on the path,
for example from the repo's `src/` directory:

```bash
cd src && /mnt/c/.../python.exe -m origin_pro_mcp.cli list_worksheets
```

The CLI reflects over the same tool registry as the MCP server, so it
always exposes exactly the tools listed below.

## Running the tests

```bash
python -m pytest -m "not requires_origin"
```

runs the unit suite against a fake Origin, on Windows or Linux/WSL. Tests marked
`requires_origin` drive a real Origin through COM (Windows, pywin32, a licensed
Origin) and can touch an Origin window you have open, so run them only on a
machine where that is fine.

GitHub Actions runs the unit suite on Windows and Linux for every pull request
and every push to `main`. Its machines have no Origin, so the `requires_origin`
tests never run there: run those by hand before a release.

## Available Tools (46 total)

Several tools are **dispatchers**: one tool name with an `op`/`kind`/`method`
argument that selects the specific action, so a handful of tools cover what
used to be many single-purpose ones.

### Project Management
| Tool | Description |
|------|-------------|
| `new_project` | Create new empty Origin project (unsaved changes are discarded) |
| `save_project` | Save to a given .opju path, or without a path over the project's own file; the first overwrite in a session keeps the previous file as `<file>.bak`, and the oldest backup stays as `<file>.first.bak`; refuses to save an empty project over a real one |
| `load_project` | Open existing .opj/.opju file (backs it up to `<file>.bak` first, unless the file is outside `ORIGIN_PRO_MCP_ALLOWED_ROOTS`; warns if another Origin or program holds the same file) |
| `close_origin` | Close this session's own Origin window (optional save; refuses a user-owned window without `confirm=True`) |
| `export_all_graphs` | Export every graph in the project to image files |
| `save_graph_template` | Save a graph as a reusable .otpu/.otp template |

> **Note**: `create_worksheet`, `create_matrix`, `create_graph`,
> `create_matrix_plot`, `import_data`, and `worksheet_to_matrix` return a
> JSON string (not a sentence) with the actual assigned name — Origin may
> rename on collision, so read `"name"` from the result rather than assuming
> the requested name was used.

> **Return-format convention**: tools that create or read structured data
> (worksheets, graphs, matrices, imports, fits, stats, transforms) return a
> JSON string to parse; tools that apply styling or a one-off action (the
> Styling and Advanced sections below, plus most of Graphing) return a plain
> human-readable status string. A few dispatcher tools (`stats`, `transform`)
> mix both across their `op`/`method` choices — each is documented per-tool.

### Worksheet Data
| Tool | Description |
|------|-------------|
| `create_worksheet` | Create new workbook |
| `set_worksheet_data` | Write column data (JSON arrays) |
| `get_worksheet_data` | Read worksheet data as JSON, the whole sheet by default or in pages with `start_row`/`max_rows` (empty cells → null) |
| `import_data` | Import a CSV/text or Excel file (`format="auto"/"csv"/"excel"`); CSV/text import suppresses Origin's auto-generated sparkline mini-graph windows by default (`sparklines=False`). `file_path` may also be a directory or glob to batch-import every matching file. Every import goes into a new book, named from the file unless `book_name` is given |
| `export_worksheet` | Export a worksheet to a text file (`.csv`, `.txt`, `.dat`, `.tsv`, `.asc`) |
| `list_worksheets` | List open workbooks, graphs, and matrices; `details=True` adds per-sheet sizes and per-graph plot counts |
| `manage_columns` | Add, delete, or edit columns — `op="add"/"delete"/"properties"/"formula"` |
| `sort_worksheet` | Sort rows by a column (asc/desc) |
| `transpose_worksheet` | Transpose rows and columns |

### Matrix
| Tool | Description |
|------|-------------|
| `create_matrix` | Create a matrix book |
| `set_matrix_data` / `get_matrix_data` | Write / read a 2D grid |
| `worksheet_to_matrix` | Grid scattered XYZ into a matrix (xyz2mat) |
| `create_matrix_plot` | Surface (3D), contour, heatmap, or image from a matrix (with a data-linked color scale) |

### Graphing
| Tool | Description |
|------|-------------|
| `create_graph` | Create graph (scatter, line, line+symbol, column, bar, area, pie, histogram, box, contour, 3d_scatter); optional `template=` builds it from a saved `.otpu`/`.otp` (2D XY types only) |
| `add_plot_to_graph` | Add another dataset to an existing graph |
| `delete_graph` | Delete a graph window |
| `remove_plot` | Remove one data plot from a graph, addressed by index (COM `DataPlot.Destroy()`) — removes only that plot even if the same dataset is plotted more than once |
| `set_error_bars` | Attach Y/X error bars to an existing plot from an error column (no duplicate) |
| `set_layer_geometry` | Set a layer's panel position/size (left/top/width/height) |
| `add_second_y_axis` | Add a right-Y layer and plot on it |
| `add_layer` | Add a panel/axis layer (right-y, top-x, inset, independent) |
| `axis` | Configure axes — `op="labels"/"range"/"scale"/"tick"/"frame"`; `op="labels"` also sets the right/top-axis title on `axis="right"/"top"` |
| `annotate` | Add an annotation — `kind="reference_line"/"text"/"line"/"arrow"` |
| `colormap` | Apply a palette and/or set the Z color-scale range on a colormapped graph |
| `export_graph` | Export to an image file — raster (png/jpg/tif/bmp) or vector (pdf/eps/emf, resolution-independent); `width=` sets an exact pixel width for raster (default ~1200px wide, height follows the graph's aspect ratio) |
| `ungroup_plots` | Break a plot group so each curve can be colored independently |

### Styling
| Tool | Description |
|------|-------------|
| `apply_publication_style` | **One-call publication formatting** (recommended) |
| `set_plot_style` | Set color, line width, symbol shape/size, and open/solid marker |
| `set_graph_font` | Set font family, size, and optional bold |
| `set_legend` | Configure legend text and position |
| `set_tick_labels` | Tick-label numeric format (decimal/scientific/engineering), bold, decimal places, axis→label offset (`offset_pct`, % of font; +toward axis) |

### Analysis
| Tool | Description |
|------|-------------|
| `curve_fit` | Curve fitting: parameters ± std errors, R², SSR, reduced χ²; optional `plot_on_graph`, `x_min`/`x_max` to restrict the fit range, and `peaks=N` (gauss/lorentz/voigt) for multi-peak deconvolution |
| `list_fitting_functions` | Show available fit functions |
| `transform` | Numerical transform on an XY curve — `method="integrate"/"differentiate"/"smooth"/"interpolate"/"fft"/"find_peaks"`; `smooth` takes `smooth_method="savitzky_golay"/"adjacent"/"binomial"` |
| `stats` | Statistics on worksheet columns — `op="column"/"compare_means"/"frequency"` |

### Advanced
| Tool | Description |
|------|-------------|
| `run_labtalk` | Execute LabTalk; a few file/project/system command tokens need `confirm=True` (see Direct LabTalk Safety); optional `capture` reads variables back. If a 2+ statement script fails as a whole, it is automatically retried statement-by-statement and each statement's OK/FAILED status is reported (partial application is possible — this is intentional) |
| `get_labtalk_variable` | Read a LabTalk variable value |

### Skills
| Tool | Description |
|------|-------------|
| `list_skills` | List bundled skills (name, title, when to use) |
| `get_skill` | Load a skill's full markdown instructions by name |

## Example: Publication-Quality Figure

```python
# 1. Start fresh
new_project()

# 2. Create data
create_worksheet(book_name="Data")
set_worksheet_data(
    book_name="Data", sheet_name="Sheet1",
    columns="[[300,350,400,450,500,550,600],[0.12,0.35,0.89,1.62,1.95,1.92,1.25],[0.08,0.22,0.62,1.35,1.88,1.90,1.12]]",
    column_names="Temperature,Pristine,Annealed"
)

# 3. Create line+symbol graph
create_graph(graph_name="Fig1", data_book="Data", data_sheet="Sheet1",
             x_col=1, y_col=2, plot_type="line+symbol")
add_plot_to_graph(graph_name="Fig1", data_book="Data", data_sheet="Sheet1",
                  x_col=1, y_col=3, plot_type="line+symbol")

# 4. One call does everything: colors, fonts, ticks, frame, legend
apply_publication_style(
    graph_name="Fig1",
    x_label="Temperature (K)",
    y_label="Absorbance (a.u.)",
    x_min=280, x_max=620, y_min=0, y_max=2.2,
    legend_entries="Pristine,Annealed",
    legend_position="top-right"
)

# 5. Export
export_graph(graph_name="Fig1", file_path="C:\\Users\\me\\fig1.png")
```

Result: A publication-ready figure with bold Arial labels, colorblind-safe colors (blue circles + red triangles), filled symbols, solid lines, inward ticks, closed frame, and positioned legend.

## Bundled Skill: Publication Figure

This server ships a **bundled skill** (`src/origin_pro_mcp/skills/publication-figure.md`) that teaches the AI how to create journal-quality figures step by step. **No manual copying is needed** — the skill is packaged inside the wheel and exposed over MCP, so any connecting agent discovers it automatically:

1. Call the **`list_skills`** tool — it returns each skill's name, title, and when to use it (e.g. `publication-figure`).
2. Call **`get_skill("publication-figure")`** to load the full markdown instructions.
3. Each skill is also available as an MCP **resource** at `skill://<name>` (e.g. `skill://publication-figure`) for clients that browse resources.

When you ask the AI to "make a publication figure", it can autonomously pull this skill and follow its workflow:
   - Ask about data source, figure type, target journal
   - Use colorblind-safe color palette (steel blue → rose → teal → amber → purple → gray cyan; see the Color Palette table below)
   - Apply proper typography (Arial, bold, correct sizes)
   - Follow a pre-export checklist

The skill also documents COM quirks observed while testing on **Origin Pro 2020** — what works, what doesn't, and tested workarounds. This is invaluable if you need to customize beyond `apply_publication_style`.

### Customizing the Skill for Your Style

The included skill is a generic starting template for paper-grade Origin figures. You should **copy and customize it** to match your lab's habits, target journals, and visual taste:

- **Font**: Change from Arial to your journal's preferred font (e.g., Helvetica, Times New Roman)
- **Font sizes**: Adjust axis title/tick label/legend sizes to match your journal's figure guidelines
- **Color palette**: Replace the default colorblind-safe palette with your group's standard colors
- **Default export path**: Set to your working directory
- **Figure recipes**: Add templates for your common figure types (XRD patterns, IV curves, etc.)
- **Journal presets**: Add specific formatting rules for your target journals (Nature, ACS, RSC, etc.)

Pull the skill with `get_skill("publication-figure")` (or copy `src/origin_pro_mcp/skills/publication-figure.md`) into your project and edit freely — it's meant to be a starting point, not a rigid template.

### Key Origin Pro 2020 COM Quirks (documented in skill)

| Issue | Workaround |
|-------|-----------|
| Bold axis titles (`xb.bold`) doesn't exist | Use `\b(text)` markup in `xb.text$` |
| `legend.text$ = "..."` in a script can't hold line breaks | Set a string variable through the COM `LTStr` property, then `legend.text$ = name$;` |
| `legend.x/y` uses data coordinates, not % | Calculate from `layer.x.from/to` |
| `%C` notation fails via COM | Use actual plot names from `DataPlots` |
| `expGraph` needs `path:=`/`filename:=`/`overwrite:=replace` (a full path or missing args opens a dialog) | `export_graph` writes the file directly via `expGraph`, no clipboard involved |
| `nlr.r2` returns 0 after `nlend` | Read statistics BEFORE `nlend` |
| Combining multiple `-flag`s in ONE `set` command corrupts the plot (color reset to black, or symbol blanked) | Send one `set <ds> -flag val;` call per flag, not a delay — see "LabTalk Gotchas" above |
| `layer.x2.majorTicks`/`layer.y2.majorTicks` wipes ALL axes' number labels | Use `layer.<ax>.ticks = 0` instead |
| `[Book]Sheet!col(n).type = ...` silently ignored | Activate the sheet, then use `wks.col(n).type` |
| `set <plot>` fails when the graph isn't active | Run `win -a <graph>` before `set` commands |
| Typed LabTalk locals (`int x = ...`) unreadable later | Use untyped assignment to read values back via COM |
| A graph loaded from a `.opju` can report zero data plots over COM (per-curve styling/ungrouping silently no-ops) | The core per-curve/axis/frame tools (`set_plot_style`, `ungroup_plots`, `remove_plot`, `axis` range/scale/tick) now activate the page and re-acquire a fresh layer handle before each call; if the layer is still empty, the tool raises an actionable error instead of returning fake success — recreate the graph in-session if you hit it. Text/font/legend tools (`set_graph_font`, `set_legend`) still go through plain LabTalk and can silently no-op on a loaded graph — verify those visually |
| Dual-Y right axis looks unstylable via `layer.y.*` | Colour it via layer 2's `y2`: `add_second_y_axis(..., color="r,g,b")`, or `layer.y2.color` (line) + `layer.y2.label.color` (tick numbers) with the graph active + `page.active=2` |
| Heatmap/colormap stuck at ~8 discrete bands | `colormap(graph, levels=32..64)` (uses `numMajorLevels` + `setLevels(1)` + `updateScale()`); a `palette` recolors even when the PNG byte-size is unchanged |

### Hard limitations (no scriptable path on Origin 2020)

| Not scriptable | Do this instead |
|----------------|-----------------|
| Bar/column FILL PATTERN (hatch) — every route no-ops (`set -pfp/-pfw/-pfc`, indexed `-pfpd/-pfpi`, `rp.pattern.*`, `layer.plotN.pattern.*`), verified live | Apply hatching in PowerPoint/Illustrator, or distinguish bars by solid color |
| Plot TRANSPARENCY / alpha — `set -paap/-paal/-paas`, `rr.transparency`, `layer.transparency`, `page.transparency` all no-op, verified live | Use fully-opaque colors, or composite the alpha in PowerPoint (unconfirmed future candidate: `originpro` Python `Plot.transparency()`) |

## Supported Plot Types

| Type | Description | Data |
|------|-------------|------|
| `scatter` | Scatter plot (symbols only) | X, Y |
| `line` | Line plot (no symbols) | X, Y |
| `line+symbol` | Line with symbols (recommended for publications) | X, Y |
| `column` | Vertical bar chart | X, Y |
| `bar` | Horizontal bar chart | X, Y |
| `area` | Area plot | X, Y |
| `pie` | Pie chart | X, Y |
| `histogram` | Histogram | single Y column |
| `box` | Box chart | single Y column |
| `contour` | Filled contour map | X, Y, Z (pass `z_col`) |
| `3d_scatter` | 3D scatter (OpenGL) | X, Y, Z (pass `z_col`) |

> Matrix plots (surface, contour, heatmap, image) come from a matrix via
> `create_matrix_plot`.

## Supported Fitting Functions

| Category | Functions |
|----------|----------|
| Linear | `line` |
| Polynomial | `poly2`, `poly3`, `poly4`, `poly5` |
| Exponential | `exp1`, `exp2`, `expgrow1`, `expdecay1` |
| Peak | `gauss`, `lorentz`, `voigt` |
| Growth/Sigmoidal | `boltzmann`, `hill`, `logistic`, `lognormal` |
| Other | `power`, `sine` |

`curve_fit` returns the fitted parameter values with standard errors plus
R², SSR, reduced χ², and DoF. Exceptions: `power` fits and draws the curve,
but Origin 2020 does not expose its parameter values over COM, so only the
statistics are returned; and a `line` fit *without* `plot_on_graph` uses the
fast `fitlr` path, which returns intercept/slope values and R² only (no
standard errors, SSR, χ², or DoF — pass `plot_on_graph` to get them). Use
`list_fitting_functions` to see the parameter names for each function.

## Color Palette

`apply_publication_style` uses a muted pastel palette (no pure primaries —
easier on the eyes, survives grayscale printing, colorblind-distinguishable):

| Order | Color | RGB |
|-------|-------|-----|
| 1st | Soft steel blue | (93, 143, 179) |
| 2nd | Muted rose | (204, 102, 119) |
| 3rd | Muted teal | (68, 170, 153) |
| 4th | Soft amber | (221, 170, 102) |
| 5th | Soft purple | (153, 136, 187) |
| 6th | Gray cyan | (119, 170, 187) |

Error bars automatically match their data series color. The fit curve drawn
by `curve_fit(plot_on_graph=...)` uses a muted brick red (170, 68, 80).

> **Tip**: Never use red + green as the only two colors — colorblind users cannot distinguish them.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Origin is not installed on this computer" / "Origin is not available on this computer" | Checked before anything is started: Windows has no registration for Origin, its registered program is gone, or the server is not running on Windows. Use a Windows computer with a licensed Origin. If Origin is installed, run it once as administrator to register its Automation Server, then retry; the MCP client does not need a restart. `list_skills` and `get_skill` still work without Origin |
| "Origin ... is installed on this computer, but it is too old" | Origin was found but is older than Origin 8. Install a newer version |
| "Origin ... is installed on this computer, but Windows could not start it" | Open Origin by hand and clear whatever stops it (license, first-run dialog, a broken install), then retry |
| "Could not connect to Origin via COM" | Check that Origin/OriginPro is installed and licensed; if it is, run Origin once as administrator to re-register the Automation Server |
| Tools timeout / "Origin has not responded" | A persistent watchdog polls for modal dialogs on your session's Origin process; by default it auto-dismisses them, and a timeout error names the dialog's exact title and whether it was closed for you. If auto-dismiss is off (`ORIGIN_PRO_MCP_DIALOG_AUTODISMISS=0`), switch to the Origin window and close/confirm the named dialog yourself — the operation then finishes on its own |
| "No editable data plots found" on `set_plot_style`/`ungroup_plots`/axis ops, or "did not take effect" on an axis-range call | The graph was loaded from a `.opju` project file in a state Origin freezes over COM (its layer reports zero data plots even after activating the window). This used to silently no-op; it is now a raised error instead of a fake success. Recreate the graph in-session (`create_graph`/`plotxy`) or reopen the project fresh — no manual export-and-compare-pixels needed to detect it anymore |
| "Export failed: ... was not created" | `export_graph` writes the file directly via `expGraph` (no clipboard); this means Origin (Windows) could not write to that path — use a Windows path (`C:\...`) or `/mnt/<drive>/...` instead of a WSL/Linux path |
| "... is a Linux/WSL path that Origin ... cannot access" | Any file-path argument (import/export/save/load) given as a bare POSIX path (e.g. `/tmp/x.csv`) is now rejected upfront with this error rather than silently resolving against the wrong drive — use `/mnt/<drive>/...` (auto-translated) or a native Windows path |
| "Timed out after 20s waiting for the Origin daemon" | The shim started a daemon but could not read its lockfile. Check `%USERPROFILE%\.origin-pro-mcp\daemon.json` (or `ORIGIN_PRO_MCP_LOCKFILE`) and that `python -m origin_pro_mcp.daemon` starts with the same Python the MCP config uses. Older versions kept the lockfile under `%LOCALAPPDATA%`, which the Store build of Claude Desktop redirects, so this error appeared on every start there |
| "... is outside the folders this server may write to (ORIGIN_PRO_MCP_ALLOWED_ROOTS: ...)" | The write sandbox is on. Write into one of the listed folders, or add the folder to `ORIGIN_PRO_MCP_ALLOWED_ROOTS` in the MCP config |
| Pressing X says Origin "cannot be closed because it is being controlled by another application" | Wait a few seconds and press X again: the daemon lets go when it sees that message (English Origin UI). It also lets go by itself after 2 idle minutes (`ORIGIN_PRO_MCP_IDLE_RELEASE`) |
| An Origin window says it is "controlled by another program" after the client closed | The session ended while that Origin had content, so it was kept for you (empty ones are closed automatically). Save your work from it if you need to, then close it. Call `close_origin` before ending a session to avoid this, or set `ORIGIN_PRO_MCP_REAP_CLOSE=1` to save a recovery copy and close it automatically |
| "This session's Origin is still running, but Windows cannot reach it" | The connection to that Origin failed while its window was still open. The server does not open another Origin in that state, so your work stays in the one window. Retry once; if it fails again, save and close that window, and the next call starts a new Origin. If that does not help, quit and reopen the AI app |
| "Window 'X' not found" errors | The error lists every open workbook/graph — use one of those names (Origin may have renamed the window if the name was taken) |
| Legend missing after styling | Legend uses data coordinates — verify axis range is set before positioning |
| Symbols appear hollow | Do NOT use `set -d` flag (it's for dash patterns, not fill) |

## License

[MIT](../LICENSE). Copyright (c) 2026 [youngminsw](https://github.com/youngminsw), the author of the original project.
