# Origin Pro MCP

[English](README.md) | **繁體中文**

告訴 AI 助理你要什麼，它就會在 **OriginLab Origin / OriginPro** 裡幫你畫圖、擬合、匯出。

**感謝 [youngminsw](https://github.com/youngminsw)** 創作了[原版 Origin-Pro-MCP](https://github.com/youngminsw/Origin-Pro-MCP)，這裡是以它為基礎的衍生版本。如果對你有幫助，請到原專案按一顆星星。

**你需要：** 一台裝了 Origin（含授權，實測過 2018 和 2020）的 Windows 電腦，以及裝在同一台電腦上的 AI 程式。

## Claude Desktop

1. **[下載 origin-pro.mcpb](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/origin-pro.mcpb)**
2. 在 Claude 打開 **Settings > Extensions**，把檔案拖進去。
3. 按 **Install**，這樣就完成了，可以直接跳到[試試看](#試試看)。

## 其他 AI 程式

### 1. 準備電腦（只要做一次）

`setup.cmd` 是一個小安裝程式。它會安裝 [uv](https://docs.astral.sh/uv/)（AI 程式要靠這個免費工具來啟動這個伺服器），並下載伺服器。它不會安裝 Origin 或 AI 程式。

1. **[下載 setup.zip](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup.zip)**，然後打開它。
2. 對裡面的 **setup.cmd** 按兩下。如果 Windows 跳出警告，選**執行**（或**其他資訊 > 仍要執行**）。
3. 會出現一個黑色視窗。等到顯示 **Done**（可能要幾分鐘），再按任意鍵關閉。
4. 重新啟動你的 AI 程式。

想先確認它會做什麼，可以[看腳本內容](install/setup.cmd)。

### 2. 連接 AI 程式

**按下你用的程式的按鈕**，然後在程式裡確認：

| 程式 | |
| :--- | :--- |
| VS Code（GitHub Copilot） | [![安裝到 VS Code](https://img.shields.io/badge/安裝到_VS_Code-0098FF?style=for-the-badge)](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522origin-pro%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--quiet%2522%252C%2522--from%2522%252C%2522https%253A%252F%252Fgithub.com%252Fshu-xiao%252FOrigin-Pro-MCP%252Farchive%252Frefs%252Fheads%252Fmain.zip%2522%252C%2522origin-pro-mcp%2522%255D%257D) |
| Grok Build（原 Cursor） | [![安裝到 Grok Build](https://img.shields.io/badge/安裝到_Grok_Build-222222?style=for-the-badge)](https://cursor.com/en/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) |
| LM Studio | [![安裝到 LM Studio](https://img.shields.io/badge/安裝到_LM_Studio-4F46E5?style=for-the-badge)](https://lmstudio.ai/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) |
| Kiro | [![安裝到 Kiro](https://img.shields.io/badge/安裝到_Kiro-7C3AED?style=for-the-badge)](https://kiro.dev/launch/mcp/add?name=origin-pro&config=%7B%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22--quiet%22%2C%22--from%22%2C%22https%3A%2F%2Fgithub.com%2Fshu-xiao%2FOrigin-Pro-MCP%2Farchive%2Frefs%2Fheads%2Fmain.zip%22%2C%22origin-pro-mcp%22%5D%7D) |

**ChatGPT 桌面版和 Codex** 沒有安裝按鈕。打開 **Settings > MCP servers > Add server > STDIO**，名稱填 `origin-pro`，指令貼上這行，存檔後重新啟動：

```text
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

**Claude Code 和 Cowork：** 做完步驟 1 後，打開 [claude.ai/customize/plugins](https://claude.ai/customize/plugins)，選 **Add > Add marketplace**，輸入 `shu-xiao/Origin-Pro-MCP`，再加入 **Origin Pro**。它會跟著你的 Claude 帳號到其他電腦。如果同一台電腦也裝了 Claude Desktop 的擴充功能，工具可能會出現兩次，留一種就好。

**Gemini CLI、Antigravity、Devin Desktop（原 Windsurf）、Cline 或其他程式：** 請看[手動安裝說明](docs/GUIDE.zh-TW.md#步驟-3連接你的-ai-程式)。AI 網站和手機程式不能直接連接。

## 試試看

> 用 origin-pro 把 x = 1, 2, 3, 4, 5 和 y = 2.1, 4.0, 5.9, 8.1, 10.0 畫成散佈圖。

Origin 會自動打開，圖就會出現。重要的專案請先備份：AI 可以修改檔案，而且[自動存檔](docs/GUIDE.zh-TW.md#常用設定)預設是開啟的。

## 更多

- **更新：** 再執行一次步驟 1 的 `setup.cmd`，然後重新開機。Claude 外掛只要打開 **Sync automatically** 就會自動更新。
- **遇到問題：** 請看[常見問題](docs/GUIDE.zh-TW.md#常見問題)，或[在這裡開 issue](https://github.com/shu-xiao/Origin-Pro-MCP/issues)，不要回報給原作者。
- **指令、設定、全部工具和運作方式：** [手動安裝與詳細說明](docs/GUIDE.zh-TW.md)。

[MIT 授權](LICENSE)。Copyright (c) 2026 youngminsw。
