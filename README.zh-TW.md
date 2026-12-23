# Origin Pro MCP

[English](README.md) | **繁體中文**

用說的就能讓 AI 助理操作 **OriginLab Origin / OriginPro**：輸入數據、畫圖、擬合曲線、套用論文格式、匯出圖檔。Origin 視窗會一直開著，你可以看著每一步，也可以隨時自己接手。

> 「把這個 CSV 畫成散佈圖，做高斯擬合，再匯出 PNG 到我的文件資料夾。」

不需要會寫程式，三個步驟就能裝好。

## 感謝原作者

這個專案能存在，要感謝 **[youngminsw](https://github.com/youngminsw)**。[Origin-Pro-MCP](https://github.com/youngminsw/Origin-Pro-MCP) 由這位作者設計、撰寫，並以 MIT 授權公開分享，這個伺服器的核心都是作者的成果。謝謝！

這裡是衍生版本（fork），加上了 Origin 2018 支援和其他修改（[完整清單](#這個版本改了什麼)）。如果這個專案對你有幫助，請到[原專案](https://github.com/youngminsw/Origin-Pro-MCP)按一顆星星。如果是這個版本出問題，請[在這裡開 issue 回報](https://github.com/shu-xiao/Origin-Pro-MCP/issues)，不要回報給原作者，因為原因可能是這裡的修改。

## 開始之前

你需要：

- 一台 **Windows** 電腦。Origin 不能在 macOS 或 Linux 上執行，但可以裝在 Windows 虛擬機裡。
- 已安裝並取得授權的 **Origin 或 OriginPro**。實測過 Origin 2018 和 Origin Pro 2020；其他版本可能可以用，早於 Origin 8 的版本不行。
- **裝在同一台電腦上的 AI 程式**，例如 Claude、ChatGPT 桌面版、Codex、VS Code、Gemini CLI，或[步驟 3](#步驟-3連接你的-ai-程式) 列出的其他程式。

MCP 是什麼？它是一種共通標準，讓 AI 程式可以使用其他軟體。這個專案就是 AI 程式和 Origin 之間的「轉接頭」。

## 步驟 1：安裝 uv

[uv](https://docs.astral.sh/uv/) 是免費工具，會自動下載並執行這個伺服器，連 Python 都會幫你準備好。

1. 按 Windows 鍵，輸入 `cmd`，打開**命令提示字元**。
2. 貼上這行，按 Enter：

   ```bat
   winget install --id=astral-sh.uv -e
   ```

3. 裝完後**關掉這個視窗**。新指令只有在之後打開的視窗裡才能用。

電腦沒有 `winget`？請用[其他安裝方式](https://docs.astral.sh/uv/getting-started/installation/)。

## 步驟 2：下載伺服器

打開**新的**命令提示字元，貼上這行，按 Enter：

```bat
uvx --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-cli list
```

第一次可能要等幾分鐘。看到 `Available tools` 和一長串清單就成功了。先做這一步，AI 程式第一次啟動時才不會因為下載太久而逾時。

## 步驟 3：連接你的 AI 程式

找到你用的程式，只要照那一段做就好。

| 你用的程式 | 做法 |
| :--- | :--- |
| Claude Desktop | [貼上設定](#貼上設定) |
| Claude Code、Codex CLI、Gemini CLI | [執行一行指令](#執行一行指令) |
| Claude，而且想在每台登入的電腦上都能用 | [安裝 Claude 外掛](#安裝-claude-外掛) |
| ChatGPT 桌面版、IDE 裡的 Codex、VS Code（GitHub Copilot） | [填寫表單](#填寫表單) |
| Google Antigravity、Grok Build（原 Cursor）、Devin Desktop（原 Windsurf）、Cline、LM Studio | [貼上設定](#貼上設定) |
| 其他程式 | [其他程式](#其他程式) |
| 用瀏覽器或手機開的 ChatGPT、Claude、Gemini、Grok | [不能直接使用](#網頁版和手機版) |

以下步驟依照各程式 2026 年 12 月的官方文件。選單可能會改，如果畫面不一樣，請看各程式附的連結。

### 貼上設定

1. 打開程式的設定檔：

   | 程式 | 怎麼打開 |
   | :--- | :--- |
   | [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | **Settings > Developer > Edit Config**，再打開 `claude_desktop_config.json` |
   | [Google Antigravity](https://antigravity.google/docs/mcp) | App：**Customizations > Installed > MCP Servers > Copy Config File Path**。IDE：**… > MCP Servers > Manage MCP Servers > View raw config** |
   | [Grok Build](https://docs.grok.com/build/agents-window/mcp)（原 Cursor） | `%USERPROFILE%\.cursor\mcp.json`（沒有就自己建立） |
   | [Devin Desktop](https://docs.devin.ai/desktop/devin-local/customizations)（原 Windsurf） | **Customize > MCPs > This computer**，再打開設定檔 |
   | [Cline](https://docs.cline.bot/mcp/mcp-overview) | **MCP Servers 圖示 > Configure > Configure MCP Servers** |
   | [LM Studio](https://lmstudio.ai/docs/app/mcp) | **Program 分頁 > Install > Edit mcp.json**。請選支援工具呼叫（tool use）的模型 |

2. 如果檔案是空的，貼上全部內容：

   ```json
   {
     "mcpServers": {
       "origin-pro": {
         "type": "stdio",
         "command": "uvx",
         "args": [
           "--quiet",
           "--from",
           "https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip",
           "origin-pro-mcp"
         ]
       }
     }
   }
   ```

   如果檔案裡已經有 `"mcpServers"`，不要整個蓋掉，只把 `"origin-pro": { ... }` 那一段加進去，項目之間用逗號隔開。

3. 存檔，**完全結束程式**（時鐘旁邊的小圖示也要結束），再重新打開。

### 執行一行指令

打開**命令提示字元**（不要用 PowerShell，它可能會吃掉指令中的 `--`），執行對應的那一行。

[Claude Code](https://code.claude.com/docs/en/mcp-quickstart)：

```bat
claude mcp add --scope user origin-pro -- uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

[Codex CLI](https://learn.chatgpt.com/docs/extend/mcp)：

```bat
codex mcp add origin-pro -- uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

[Gemini CLI](https://www.geminicli.com/docs/tools/mcp-server)：

```bat
gemini mcp add --scope user origin-pro uvx -- --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

然後開一個新的對話。用 Codex 的話，還要[延長等待時間](#延長-codex-和-chatgpt-桌面版的等待時間)。

### 填寫表單

打開表單：

| 程式 | 怎麼打開 |
| :--- | :--- |
| [ChatGPT 桌面版](https://learn.chatgpt.com/docs/extend/mcp) | **Settings > MCP servers > Add server > STDIO** |
| [IDE 裡的 Codex 擴充功能](https://learn.chatgpt.com/docs/extend/mcp) | **齒輪選單 > MCP servers > Add server > STDIO** |
| [VS Code 的 GitHub Copilot](https://code.visualstudio.com/docs/agent-customization/mcp-servers) | 按 `Ctrl+Shift+P`，執行 **Chat: Open Customizations**，再選 **MCP Servers > Add Server (+) > Command (stdio)**。範圍選 **Global > Copilot Global** |

名稱填 `origin-pro`，指令填：

```text
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-mcp
```

如果表單分成好幾格，指令（command）填 `uvx`，後面每一段各是一個參數（argument）。存檔後重新啟動程式或擴充功能。

#### 延長 Codex 和 ChatGPT 桌面版的等待時間

ChatGPT 桌面版、Codex CLI 和 Codex 擴充功能共用同一個設定檔。預設只等伺服器啟動 10 秒、等工具執行 60 秒，對 Origin 來說可能太短。打開 `%USERPROFILE%\.codex\config.toml`，找到 `[mcp_servers.origin-pro]`，在它的正下方加上這兩行：

```toml
startup_timeout_sec = 120
tool_timeout_sec = 300
```

### 安裝 Claude 外掛

外掛存在你的 Claude 帳號裡，換到別台 Windows 電腦也能用。它可以在 Claude Code，以及在你電腦上執行或已連到你電腦的 Cowork 工作階段中使用。如果是 Claude Desktop 的一般對話，請改用[貼上設定](#貼上設定)。每台電腦選一種方式就好，兩種都裝的話，每個工具會出現兩次。

1. 打開 [claude.ai/customize/plugins](https://claude.ai/customize/plugins)，選 **Add > Add marketplace**。
2. 輸入 `shu-xiao/Origin-Pro-MCP`，再加入 **Origin Pro**。
3. 打開 **Sync automatically**，之後會自動更新。
4. 重新啟動 Claude。每台新電腦還是要有 Origin，並做過[步驟 1](#步驟-1安裝-uv)。

### 其他程式

只要支援**本機（stdio）MCP 伺服器**的程式，應該都能用。在設定裡找「MCP」，填入：

- **指令（command）：** `uvx`
- **參數（arguments）：** `--quiet`、`--from`、`https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip`、`origin-pro-mcp`

### 網頁版和手機版

這個伺服器在你自己的電腦上執行，而 AI 網站和手機程式沒辦法啟動你電腦上的程式。請改用上面列出的桌面程式。

網頁版 [Gemini](https://support.google.com/gemini/answer/17209137) 和 [Grok](https://docs.grok.com/grok/connectors) 要求填入伺服器的網址，這個專案沒有提供。網頁版 ChatGPT 可以透過 OpenAI 的 [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) 連到本機伺服器，但設定比較進階，我們沒有測試過。請不要自己把這個伺服器開放到網際網路：連得到它的人，就能控制 Origin 並在你的電腦上寫入檔案。

## 試試看

對你的 AI 程式說：

> 用 origin-pro 把 x = 1, 2, 3, 4, 5 和 y = 2.1, 4.0, 5.9, 8.1, 10.0 畫成散佈圖，座標軸標題是 Time (s) 和 Distance (m)。

如果程式詢問是否允許使用工具，請選允許。Origin 會自動打開，圖就會出現。你還可以說：

- 「匯入 `C:\Users\me\data.csv`，用 A 欄當 X、B 欄當 Y 畫圖。」
- 「對這組數據做高斯擬合，告訴我峰值位置和誤差。」
- 「把這張圖改成論文格式，座標軸標題是 Temperature (K) 和 Absorbance (a.u.)。」
- 「把所有圖匯出成 PDF，放到 `C:\Users\me\figures`。」

**重要的專案請先備份。** AI 可以修改和儲存檔案。預設情況下，這個伺服器每 5 分鐘，以及在有風險的操作之前，還會自動把開啟中的專案存回原檔。想限制可以寫入的資料夾，或關掉自動存檔，請看[常用設定](#常用設定)。

## 常見問題

| 看到的狀況 | 怎麼處理 |
| :--- | :--- |
| 找不到 `uvx`，或顯示 `uvx` 不是內部或外部命令 | 做完步驟 1 之後，把視窗或程式關掉重開。還是不行的話，在命令提示字元執行 `where uvx`，把顯示的完整路徑填到 command。在 JSON 檔裡，每個 `\` 要寫成 `\\` |
| AI 程式裡沒有 Origin 的工具 | 再做一次[步驟 2](#步驟-2下載伺服器)，確認會印出工具清單，再完全結束程式後重開 |
| 程式說設定檔或 JSON 有錯 | 通常是少了逗號或括號，請和上面的範例比對 |
| 明明有裝 Origin，卻顯示 "Origin is not installed on this computer" | 用系統管理員身分執行一次 Origin，關掉後再試 |
| Origin 沒有反應 | 看看 Origin 有沒有跳出對話框，把它關掉 |
| Origin 關不掉 | 等幾秒，再按一次 X |

更多錯誤訊息請看英文版的 [Troubleshooting](README.md#troubleshooting)。

## 更新或移除

**更新。** Claude 外掛在打開 Sync automatically 時會自動更新。其他安裝方式請在命令提示字元執行：

```bat
uvx --refresh --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip origin-pro-cli list
```

然後重新開機；或關掉所有用到它的 AI 程式，等 10 分鐘，讓舊版停止執行。

**移除。** 在 AI 程式的 MCP 設定裡刪掉 `origin-pro` 那一段，或移除外掛。

---

# 詳細說明

能正常使用的話，看到這裡就夠了。以下是補充資料，完整的參考內容在[英文版](README.md#details)。

## 這個版本改了什麼

這是 [`youngminsw/Origin-Pro-MCP`](https://github.com/youngminsw/Origin-Pro-MCP) 0.3.1 的衍生版本，在 Windows 10 的 Origin 2018（9.5）上實測過；原版是在 Origin Pro 2020 上實測。主要差異：

- **支援 Origin 2018**，包括找圖層和辨識 Origin 程式的方式。
- **關掉 AI 程式時**，不會讓背景服務中途停掉，留下看不到視窗、又關不掉的 Origin。
- **結束時的處理**：空白的 Origin 會自動關閉，有內容的會保留。
- **新工具與改進**：新增 `close_origin`；讀大型工作表可以分頁；工作表名稱可以有空格。
- **存檔保護**：每次工作階段第一次覆寫檔案前，會把舊版留成 `<檔名>.bak`。
- **可以限制寫入的資料夾**（`ORIGIN_PRO_MCP_ALLOWED_ROOTS`）。

PyPI 上的 `origin-pro-mcp` 是**原版**，不包含這些修改。

## 常用設定

在這台電腦上建立 `%USERPROFILE%\.origin-pro-mcp\settings.json`，所有 AI 程式和 Claude 外掛都會讀它：

```json
{
  "ORIGIN_PRO_MCP_ALLOWED_ROOTS": "C:\\Users\\YOU\\Documents\\Origin",
  "ORIGIN_PRO_MCP_AUTOSAVE": "off"
}
```

所有值都要加引號，路徑的反斜線要寫兩次。檔案如果寫錯，伺服器不會啟動，以免寫入限制在你不知情時失效。修改後，請照[更新](#更新或移除)的說明讓舊的背景服務停止，再重新打開 AI 程式。

| 設定 | 預設 | 作用 |
| :--- | :--- | :--- |
| `ORIGIN_PRO_MCP_ALLOWED_ROOTS` | 不限制 | 存檔和匯出工具只能寫入這些資料夾，多個資料夾用 `;` 隔開。`run_labtalk` 直接執行的指令不受限制 |
| `ORIGIN_PRO_MCP_AUTOSAVE` | `on` | 自動把專案存回原檔；`off` 為全部關閉 |
| `ORIGIN_PRO_MCP_AUTOSAVE_INTERVAL` | `300` | 每隔幾秒自動存檔一次；`off` 只關掉定時存檔 |
| `ORIGIN_PRO_MCP_VISIBLE` | `1` | `0` 會隱藏 Origin 視窗 |
| `ORIGIN_PRO_MCP_IDLE_RELEASE` | `120` | 閒置幾秒後放開 Origin，讓你可以按 X 關掉視窗 |
| `ORIGIN_PRO_MCP_ATTACH` | `off` | `1` 會直接使用你已經打開的 Origin，而不是另開一個 |

全部設定請看英文版的 [Settings](README.md#settings)。

## 更多參考資料（英文）

- [其他安裝方式：WSL、pip、本機原始碼](README.md#other-ways-to-install)
- [全部 46 個工具](README.md#available-tools-46-total)
- [支援的圖形種類](README.md#supported-plot-types)和[擬合函數](README.md#supported-fitting-functions)
- [LabTalk 注意事項](README.md#direct-labtalk-safety)
- [運作架構](README.md#architecture)
- [不透過 AI、直接用命令列操作](README.md#direct-cli-no-mcp-client)
- [執行測試](README.md#running-the-tests)

## 授權

[MIT](LICENSE)。Copyright (c) 2026 [youngminsw](https://github.com/youngminsw)，原專案作者。
