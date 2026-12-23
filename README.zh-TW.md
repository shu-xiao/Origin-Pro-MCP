# Origin Pro MCP

[English](README.md) | **繁體中文**

告訴 AI 助理你要什麼，它就會在 **OriginLab Origin / OriginPro** 裡幫你畫圖、擬合、匯出。

**感謝 [youngminsw](https://github.com/youngminsw)** 創作了[原版 Origin-Pro-MCP](https://github.com/youngminsw/Origin-Pro-MCP)，這裡是以它為基礎的衍生版本。如果對你有幫助，請到原專案按一顆星星。

**你需要：** 一台裝了 Origin（含授權，實測過 2018 和 2020）的 Windows 電腦，以及裝在同一台電腦上的 AI 程式。

## 安裝

找到你用的程式，按它的按鈕，再照下面 A、B 或 C 的步驟做。

| 程式 | 按鈕 | 步驟 |
| :--- | :--- | :---: |
| **Claude Desktop** | [![下載擴充功能](https://img.shields.io/badge/下載擴充功能-D97757?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/origin-pro.mcpb) | A |
| **ChatGPT 桌面版、Codex** | [![下載 Codex 安裝檔](https://img.shields.io/badge/下載_Codex_安裝檔-10A37F?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup-codex.zip) | B |
| **Google Antigravity** | [![下載 Antigravity 安裝檔](https://img.shields.io/badge/下載_Antigravity_安裝檔-4285F4?style=for-the-badge)](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup-antigravity.zip) | B |
| **VS Code（GitHub Copilot）** | [![安裝到 VS Code](https://img.shields.io/badge/安裝到_VS_Code-0098FF?style=for-the-badge)](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522origin-pro%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--quiet%2522%252C%2522--from%2522%252C%2522https%253A%252F%252Fgithub.com%252Fshu-xiao%252FOrigin-Pro-MCP%252Farchive%252Frefs%252Fheads%252Fmain.zip%2522%252C%2522origin-pro-mcp%2522%255D%257D) | C |
| **Grok Build（原 Cursor）** | [![安裝到 Grok Build](https://img.shields.io/badge/安裝到_Grok_Build-222222?style=for-the-badge)](https://cursor.com/en/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) | C |
| **LM Studio** | [![安裝到 LM Studio](https://img.shields.io/badge/安裝到_LM_Studio-4F46E5?style=for-the-badge)](https://lmstudio.ai/install-mcp?name=origin-pro&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLXF1aWV0IiwiLS1mcm9tIiwiaHR0cHM6Ly9naXRodWIuY29tL3NodS14aWFvL09yaWdpbi1Qcm8tTUNQL2FyY2hpdmUvcmVmcy9oZWFkcy9tYWluLnppcCIsIm9yaWdpbi1wcm8tbWNwIl19) | C |
| **Claude Code、Cowork** | [![加入外掛](https://img.shields.io/badge/加入外掛-D97757?style=for-the-badge)](https://claude.ai/customize/plugins) | C |
| **OpenCode** | [執行一行指令](docs/GUIDE.zh-TW.md#執行一行指令) | C |
| **Devin Desktop（原 Windsurf）** | [貼上設定](docs/GUIDE.zh-TW.md#貼上設定) | C |

用其他程式？請看[手動安裝說明](docs/GUIDE.zh-TW.md#步驟-3連接你的-ai-程式)。AI 網站和手機程式不能直接連接。

### A. Claude Desktop

1. 在 Claude 打開 **Settings > Extensions**，把下載的檔案拖進去。
2. 按 **Install**，然後[試試看](#試試看)。

### B. Codex 和 Antigravity

1. 打開下載的 zip 檔，對裡面的 **setup** 檔案按兩下。如果 Windows 跳出警告，選**執行**（或**其他資訊 > 仍要執行**）。
2. 會出現一個黑色視窗。等到顯示 **Done**（可能要幾分鐘），再按任意鍵關閉。
3. 完全結束 AI 程式再重新打開，然後[試試看](#試試看)。

安裝檔會在該程式的 MCP 設定裡加上一個項目，並備份原本的設定檔。

### C. 其他程式

1. **先準備電腦（只要做一次）。** [下載 setup.zip](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup.zip)，打開後對 **setup.cmd** 按兩下。等黑色視窗顯示 **Done**，再重新啟動 AI 程式。
2. **按表格裡的按鈕**，然後在程式裡確認。如果是 Claude 外掛，選 **Add > Add marketplace**，輸入 `shu-xiao/Origin-Pro-MCP`，再加入 **Origin Pro**。

**setup 檔案是什麼？** 是小型的安裝腳本，會安裝 [uv](https://docs.astral.sh/uv/)（AI 程式要靠這個免費工具來啟動這個伺服器），並下載伺服器。它們不會安裝 Origin 或 AI 程式。想先看內容：[setup.cmd](install/setup.cmd)、[Codex](install/setup-codex.cmd)、[Antigravity](install/setup-antigravity.cmd)。

每個程式選一種方式就好。Claude 如果同時裝了擴充功能和外掛，工具可能會出現兩次。

## 試試看

> 用 origin-pro 把 x = 1, 2, 3, 4, 5 和 y = 2.1, 4.0, 5.9, 8.1, 10.0 畫成散佈圖。

Origin 會自動打開，圖就會出現。重要的專案請先備份：AI 可以修改檔案，而且[自動存檔](docs/GUIDE.zh-TW.md#常用設定)預設是開啟的。

## 更多

- **更新：** 再執行一次安裝檔，然後重新開機。Claude Desktop 請用 [setup.zip](https://github.com/shu-xiao/Origin-Pro-MCP/raw/main/install/setup.zip)。Claude 外掛只要打開 **Sync automatically** 就會自動更新。
- **遇到問題：** 請看[常見問題](docs/GUIDE.zh-TW.md#常見問題)，或[在這裡開 issue](https://github.com/shu-xiao/Origin-Pro-MCP/issues)，不要回報給原作者。
- **指令、設定、全部工具和運作方式：** [手動安裝與詳細說明](docs/GUIDE.zh-TW.md)。

[MIT 授權](LICENSE)。Copyright (c) 2026 youngminsw。
