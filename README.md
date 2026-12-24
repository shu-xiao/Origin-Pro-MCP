# Origin Pro MCP

**English** | [繁體中文](README.zh-TW.md)

Tell your AI assistant what you want, and it plots, fits, and exports in **OriginLab Origin / OriginPro** for you.

**Thank you to [youngminsw](https://github.com/youngminsw)**, who created the [original Origin-Pro-MCP](https://github.com/youngminsw/Origin-Pro-MCP). This is a fork of that work. If it helps you, please give the original a star.

**Your data:** this server runs on your computer and does not send data anywhere itself. Your AI app does: whatever the AI reads through it, such as worksheet values, column names, fit results, and file paths, goes to the AI service you use. Check that service's data policy before using unpublished or confidential data.

**You need:** a Windows computer with a licensed Origin (tested with 2018 and 2020), and one of the AI apps below on the same computer.

## Install

Find your app and click its button. Then follow the steps for A, B, or C below.

| App | Button | Steps |
| :--- | :--- | :---: |
| **Claude Desktop** | [![Download extension](https://img.shields.io/badge/Download_extension-D97757?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/origin-pro.mcpb) | A |
| **ChatGPT desktop, Codex** | [![Download for Codex](https://img.shields.io/badge/Download_for_Codex-10A37F?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup-codex.zip) | B |
| **Google Antigravity** | [![Download for Antigravity](https://img.shields.io/badge/Download_for_Antigravity-4285F4?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup-antigravity.zip) | B |
| **VS Code (GitHub Copilot)** | [![Install in VS Code](https://img.shields.io/badge/Install_in_VS_Code-0098FF?style=for-the-badge)](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522origin-pro%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--quiet%2522%252C%2522--from%2522%252C%2522https%253A%252F%252Fgithub.com%252Fshu-xiao%252FOrigin-Pro-MCP%252Farchive%252Frefs%252Ftags%252Fv0.4.0.zip%2522%252C%2522origin-pro-mcp%2522%255D%257D) | C |
| **Grok Build (formerly Cursor)** | [![Install in Grok Build](https://img.shields.io/badge/Install_in_Grok_Build-222222?style=for-the-badge)](https://cursor.com/en/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy90YWdzL3YwLjQuMC56aXAiLCJvcmlnaW4tcHJvLW1jcCJdfQ==) | C |
| **LM Studio** | [![Install in LM Studio](https://img.shields.io/badge/Install_in_LM_Studio-4F46E5?style=for-the-badge)](https://lmstudio.ai/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy90YWdzL3YwLjQuMC56aXAiLCJvcmlnaW4tcHJvLW1jcCJdfQ==) | C |
| **Claude Code, Cowork** | [![Add the plugin](https://img.shields.io/badge/Add_the_plugin-D97757?style=for-the-badge)](https://claude.ai/customize/plugins) | C |
| **OpenCode** | [One command](docs/GUIDE.md#run-one-command) | C |
| **Devin Desktop (formerly Windsurf)** | [Paste the settings](docs/GUIDE.md#paste-the-settings) | C |

Another app? See the [manual setup guide](docs/GUIDE.md#step-3-connect-your-ai-app). AI websites and phone apps cannot connect directly.

### A. Claude Desktop

1. In Claude, open **Settings > Extensions** and drag the downloaded file onto the page.
2. Click **Install**, choose the folder Claude may save Origin files in, then go to [Try it](#try-it).

### B. Codex and Antigravity

1. Open the downloaded zip file and double-click the **setup** file inside. If Windows shows a warning, choose **Run** (or **More info > Run anyway**).
2. A black window appears. It can take a few minutes. When it asks, type the folder the AI may save Origin files in, or press Enter to use the suggested one. When it says **Done**, press any key to close it.
3. Quit the AI app completely, open it again, and go to [Try it](#try-it).

The setup file adds one entry to the app's MCP settings and keeps a copy of the old file.

### C. The other apps

1. **Prepare your computer (only once).** [Download setup.zip](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup.zip), open it, and double-click **setup.cmd**. When the black window asks, type the folder the AI may save Origin files in, or press Enter to use the suggested one. When it says **Done**, restart your AI app.
2. **Click your app's button** in the table and confirm in the app. For the Claude plugin, choose **Add > Add marketplace**, enter `shu-xiao/Origin-Pro-MCP`, and add **Origin Pro**.

**What are the setup files?** Small scripts that install [uv](https://docs.astral.sh/uv/), the free tool your AI app needs to start this server, download the server, and save your folder choice. They do not install Origin or an AI app. You can read them first: [setup.cmd](install/setup.cmd), [Codex](install/setup-codex.cmd), [Antigravity](install/setup-antigravity.cmd).

Use one method per app. If Claude has both the extension and the plugin, tools may appear twice.

## Try it

> Use origin-pro to make a scatter graph from x = 1, 2, 3, 4, 5 and y = 2.1, 4.0, 5.9, 8.1, 10.0.

Origin opens and the graph appears. Keep a copy of important projects: the AI can change and save files. The save and export tools write only to the folder you chose, but direct LabTalk commands are [not limited to it](docs/GUIDE.md#direct-labtalk-safety).

## More

- **Update:** you keep the version you installed until you update. Download this page's file or click its button again, then restart your computer. The Claude plugin updates itself to each new release if you turn on **Sync automatically**. See [what changed](https://github.com/shu-xiao/Origin-Pro-MCP/releases).
- **Something is wrong:** [common problems](docs/GUIDE.md#common-problems), or [open an issue](https://github.com/shu-xiao/Origin-Pro-MCP/issues) here rather than contacting the original author.
- **Commands, settings, all tools, and how it works:** [manual setup and reference](docs/GUIDE.md).

[MIT license](LICENSE). Copyright (c) 2026 youngminsw.
