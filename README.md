# Origin Pro MCP

**English** | [繁體中文](README.zh-TW.md)

Tell your AI assistant what you want, and it plots, fits, and exports in **OriginLab Origin / OriginPro** for you.

**Thank you to [youngminsw](https://github.com/youngminsw)**, who created the [original Origin-Pro-MCP](https://github.com/youngminsw/Origin-Pro-MCP). This is a fork of that work. If it helps you, please give the original a star.

**You need:** a Windows computer with a licensed Origin (tested with 2018 and 2020), and one of the AI apps below on the same computer.

## Claude Desktop

1. **[Download origin-pro.mcpb](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/origin-pro.mcpb)**
2. In Claude, open **Settings > Extensions** and drag the file onto the page.
3. Click **Install**.

## Other AI apps

**First, once per computer:** open **[setup.cmd](https://github.com/shu-xiao/Origin-Pro-MCP/blob/main/install/setup.cmd)**, click the download icon at the top right of the file, and double-click the downloaded file. It installs [uv](https://docs.astral.sh/uv/), the free tool that runs this server. If Windows shows a warning, check that the file came from this page, then choose **Run** (or **More info > Run anyway**).

**Then click your app's button** and confirm in the app:

| App | |
| :--- | :--- |
| VS Code (GitHub Copilot) | [![Install in VS Code](https://img.shields.io/badge/Install_in_VS_Code-0098FF?style=for-the-badge)](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522origin-pro%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--quiet%2522%252C%2522--from%2522%252C%2522https%253A%252F%252Fgithub.com%252Fshu-xiao%252FOrigin-Pro-MCP%252Farchive%252Frefs%252Fheads%252Fmain.zip%2522%252C%2522origin-pro-mcp%2522%255D%257D) |
| Grok Build (formerly Cursor) | [![Install in Grok Build](https://img.shields.io/badge/Install_in_Grok_Build-222222?style=for-the-badge)](https://cursor.com/en/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) |
| LM Studio | [![Install in LM Studio](https://img.shields.io/badge/Install_in_LM_Studio-4F46E5?style=for-the-badge)](https://lmstudio.ai/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) |
| Kiro | [![Install in Kiro](https://img.shields.io/badge/Install_in_Kiro-7C3AED?style=for-the-badge)](https://kiro.dev/launch/mcp/add?name=origin-pro&config=%7B%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22--quiet%22%2C%22--from%22%2C%22https%3A%2F%2Fgithub.com%2Fshu-xiao%2FOrigin-Pro-MCP%2Farchive%2Frefs%2Fheads%2Fmain.zip%22%2C%22origin-pro-mcp%22%5D%7D) |

**ChatGPT desktop and Codex** have no install button. Open **Settings > MCP servers > Add server > STDIO**, name it `origin-pro`, paste this as the command, then save and restart:

```text
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

**Claude Code and Cowork:** open [claude.ai/customize/plugins](https://claude.ai/customize/plugins), choose **Add > Add marketplace**, enter `shu-xiao/Origin-Pro-MCP`, and add **Origin Pro**. It follows your Claude account to other computers. If you also use the Claude Desktop extension on the same computer, tools may appear twice, so keep only one.

**Gemini CLI, Antigravity, Devin Desktop (formerly Windsurf), Cline, or another app:** see the [manual setup guide](docs/GUIDE.md#step-3-connect-your-ai-app). AI websites and phone apps cannot connect directly.

## Try it

> Use origin-pro to make a scatter graph from x = 1, 2, 3, 4, 5 and y = 2.1, 4.0, 5.9, 8.1, 10.0.

Origin opens and the graph appears. Keep a copy of important projects: the AI can change files, and [autosave](docs/GUIDE.md#settings) is on by default.

## More

- **Update:** run `setup.cmd` again, then restart your computer. The Claude plugin updates itself if you turn on **Sync automatically**.
- **Something is wrong:** [common problems](docs/GUIDE.md#common-problems), or [open an issue](https://github.com/shu-xiao/Origin-Pro-MCP/issues) here rather than contacting the original author.
- **Commands, settings, all tools, and how it works:** [manual setup and reference](docs/GUIDE.md).

[MIT license](LICENSE). Copyright (c) 2026 youngminsw.
