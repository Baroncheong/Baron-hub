# Baron Hub

多合一 Windows 手提電腦助手，啱 NVIDIA 顯卡嘅打機手提電腦。一個 app 包晒五樣嘢，平時縮埋喺工作列右下角。

Baron Hub 本身係一個**空殼**：入面冇任何人嘅私人網址或者資料夾。第一次開會彈出設定精靈，你可以**匯入設定檔**，或者**自動偵測**你部機嘅程式再自己打幾樣。

| 功能 | 做咩 |
|---|---|
| 🎮📚🔋 一鍵模式 | 一撳轉「打機／溫書／慳電」：轉 Windows 電源模式、調所有 mon 嘅刷新率、關同開指定程式 |
| 🧹 C 盤管家 | 顯示 C 盤剩幾多；清暫存檔、NVIDIA shader 快取、當機記錄、回收筒；搵出最大嘅檔案；剩低過 15 GB 會彈通知 |
| 🚀 萬能啟動器 | 遊戲、網站、常用資料夾一頁搞掂；由設定檔或者自動偵測填入，之後仲可以自己加 |
| 📈 即時資訊 | 成部機嘅 live 數據：CPU 每核使用率、頻率、**CPU 溫度**；GPU 溫度、使用率、VRAM、功耗、時脈、風扇；RAM；每隻硬碟剩幾多、讀寫速度；網速；電池；開機幾耐；最食資源嘅程式；仲有 LibreHardwareMonitor 讀到嘅**全部感應器**（溫度、風扇轉速、功耗、電壓、時脈） |
| 📊 系統浮窗 | 永遠喺最上面嘅細窗：CPU（同溫度）、RAM、GPU 使用率／溫度／功耗、C 盤、電量；可拖、右撳收埋 |
| ⏱ 開機助手 | 將唔急嘅開機程式改做開機後延遲啟動，令部機快啲用得；隨時還原 |

## 點用

**最簡單：** 去 repo 嘅 **Actions → Build Baron Hub → 最新一次 → Artifacts**，下載 `BaronHub-exe`，解壓後雙擊 `BaronHub.exe`。（打 tag `v0.1.0` 之類會自動出 Release。）

**用 source 跑：**

```powershell
git clone https://github.com/Baroncheong/Baron-hub
cd Baron-hub
uv venv; uv pip install -r requirements.txt
.venv\Scripts\pythonw -m baron_hub
```

第一次開完，喺「設定」開「開機自動啟動」，之後每次開機都會喺背景等住。

## 第一次設定

第一次開 Baron Hub 會彈出設定精靈，有兩個揀法：

1. **📄 匯入設定檔**：揀一個 `.json` 設定檔，即刻用得。可以由另一部機「匯出設定檔」得嚟，或者跟 [`examples/baron-hub.settings.example.json`](examples/baron-hub.settings.example.json) 自己寫。
2. **🔍 自動偵測**：Baron Hub 會搵：
   - 開始功能表入面常見嘅程式（Steam、Epic、Battle.net、Discord、Chrome、VS Code、Office、Fusion、MATLAB、Armoury Crate、NVIDIA App 等等）
   - 你嘅「下載／文件／桌面／相片／影片」資料夾
   - 每個螢幕嘅解像度同支援嘅刷新率、有冇 NVIDIA 顯卡、有冇電池

   你剔要邊啲，再喺兩個格度打自己嘅網址同資料夾（每行一個，可以寫 `名 | 網址`）。

之後隨時可以喺「設定」頁 **匯入／匯出設定檔** 或者 **重新設定（自動偵測）**。設定存喺 `%APPDATA%\BaronHub\config.json`，只喺你部機，唔會上 GitHub。

### 設定檔格式

```json
{
  "launcher": [
    { "group": "網站", "items": [ { "name": "Gmail", "target": "https://mail.google.com" } ] },
    { "group": "資料夾", "items": [ { "name": "下載", "target": "%USERPROFILE%\\Downloads" } ] }
  ],
  "modes": {
    "battery": { "power": "best_efficiency", "refresh": 60, "close": ["steam.exe"], "open": [] }
  }
}
```

| 欄位 | 意思 |
|---|---|
| `launcher[].group` / `items[].name` | 組名同掣名 |
| `items[].target` | 網址、程式、捷徑（.lnk）或者資料夾；可以用 `%USERPROFILE%` 之類嘅環境變數 |
| `modes.<game/study/battery>.power` | `best_performance`、`balanced`、`best_efficiency` |
| `modes.*.refresh` | `"max"`、`"min"` 或者數字（揀唔高過佢嘅最高刷新率） |
| `modes.*.close` / `open` | 轉模式時要關嘅程式名（例如 `Discord.exe`）／要開嘅程式或網址 |
| `low_space_gb` | C 盤剩低過幾多 GB 就彈通知 |
| `overlay_on_start`、`auto_cool`、`auto_cool_temp_c`、`startup_delay_s` | 浮窗、GPU 過熱自動降效能、延遲啟動秒數 |
| `lhm_url` | LibreHardwareMonitor 網頁伺服器地址（預設 `http://127.0.0.1:8085/data.json`） |

設定檔冇寫嘅欄位會用預設值，所以寫幾行都得。

## 模式預設

| 模式 | 電源模式 | 刷新率 | 自動關閉 |
|---|---|---|---|
| 打機 | 最佳效能 | 最高 | 冇 |
| 溫書 | 平衡 | 最高 | 自動偵測時揀咗嘅遊戲平台 |
| 慳電 | 最佳電源效率 | 60 Hz（或最接近） | 自動偵測時揀咗嘅遊戲平台 |

全部可以用設定檔改，或者喺設定頁撳「打開設定檔」直接改。

## 誠實講明嘅限制

- **CPU 溫度、風扇、功耗要靠 LibreHardwareMonitor。** Windows 唔畀普通程式直接讀呢啲（要 kernel driver），所以 Baron Hub 讀 [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases)（免費、開源）嘅數據：
  1. 下載，用「以系統管理員身分執行」開
  2. **Options → Remote Web Server → Run**（預設 `http://127.0.0.1:8085/data.json`，可以喺設定檔 `lhm_url` 改）
  3. 想佢開機自動開：Options 剔 *Start Minimized*、*Minimize To Tray*、*Run On Windows Startup*

  冇開嘅話，即時資訊頁會顯示呢幾步，其他數據照常顯示。
- **FPS 唔顯示**，因為要 hook 落遊戲。請用 NVIDIA App 嘅 overlay（Alt+R）。GPU 數字靠 `nvidia-smi`，GPU 休眠時顯示「休眠中」。
- **手提電腦廠商自己嘅效能模式（例如 Armoury Crate）唔會郁。** 佢哋冇公開 API；Baron Hub 改嘅係 Windows 自己嘅電源模式，兩者各自獨立。CPU Turbo Boost 設定完全唔掂。
- **「Windows 暫存檔」同「Windows Update 快取」要用系統管理員身分開先清到**，否則個 checkbox 係灰色。
- 清理時一個鐘內改過嘅檔案會保留，避免刪咗運行緊嘅程式要用嘅嘢。
- 開機助手只改你自己帳戶嘅開機項目（HKCU Run + Startup 資料夾），全機項目請用工作管理員停用。
- Windows SmartScreen 可能話「未知發行者」，因為個 exe 冇數碼簽署：撳「其他資訊 → 仍要執行」。

## 開發

```bash
pip install -r requirements-dev.txt
pytest -q
pyinstaller --onefile --windowed --name BaronHub --collect-data customtkinter --hidden-import pystray._win32 run_baron_hub.py
```

| 檔案 | 內容 |
|---|---|
| `baron_hub/app.py` | 主視窗、浮窗、系統匣 |
| `baron_hub/modes.py` | 一鍵模式 |
| `baron_hub/cleaner.py` | C 盤清理同大檔案搜尋 |
| `baron_hub/monitor.py` | 主頁同浮窗嘅 CPU／RAM／GPU／電量數字 |
| `baron_hub/sensors.py` | 即時資訊頁：psutil、nvidia-smi、LibreHardwareMonitor |
| `baron_hub/startup.py` | 開機項目同延遲啟動 |
| `baron_hub/winapi.py` | Windows API（電源模式、刷新率、回收筒） |
| `baron_hub/config.py` | 設定、預設值、匯入／匯出 |
| `baron_hub/detect.py` | 第一次設定嘅自動偵測 |
