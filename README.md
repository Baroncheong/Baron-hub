# Baron Hub 多合一手提電腦助手

[English](#english) | [中文](#中文)

## English

An all-in-one helper for Windows laptops, made for gaming laptops with an NVIDIA GPU. One app with six tools that waits in the tray at the bottom right of the taskbar.

Baron Hub ships as an **empty shell**: it holds nobody's personal links or folders. The first time it opens, a setup window lets you **import a settings file**, or **auto-detect** the apps on your PC and type in a few of your own.

### Features

| Tool | What it does |
|---|---|
| 🎮📚🔋 One-click modes | Switch between Game, Study and Battery: sets the Windows power mode, the refresh rate of every display, and closes or opens chosen programs |
| 🧹 Drives and cleanup | Shows free space on **every drive** (C:, D:, F:…); clears temp files, NVIDIA/DirectX shader cache, crash dumps and the Recycle Bin on C:; finds the biggest files in your user folder or on any whole drive; notifies you when C: drops under 15 GB |
| 🚀 Launcher | Games, websites and folders on one page, filled from your settings file or auto-detection; add more any time |
| 📈 Live info | Everything live: per-core CPU load, clock and **CPU temperature**; GPU temperature, load, VRAM, power, clocks and fan; RAM; free space and read/write speed of every drive; network speed; battery; uptime; the busiest programs; plus **every sensor** (temperatures, fan speeds, power, voltages, clocks) |
| 📉 Live graphs | The last 5 minutes of CPU and GPU temperature, load and power as line charts, on Live info and on Home |
| 📊 Overlay | A small always-on-top window: CPU (and temperature), RAM, GPU load/temperature/power, C: and battery. Drag it anywhere; right-click to hide |
| ⏱ Startup helper | Every startup app by its real name, with one switch each: at login, delayed or off. Suggestions grouped, one-click optimise that shows the changes first. Undo any time |
| 🌐 Languages and themes | Traditional Chinese, Simplified Chinese and English, picked from your Windows display language; light or dark following Windows. Both can be changed in Settings |

### Getting started

1. Download `BaronHub-V1.0.zip` (or the newest version) from [Releases](https://github.com/Baroncheong/Baron-hub/releases/latest) and unzip it anywhere.
2. Run `BaronHub.exe`. Nothing to install. If SmartScreen says "unknown publisher", click **More info → Run anyway** (the exe isn't code-signed).
3. In the setup window, pick one:
   - **📄 Import settings file**: choose a `.json` file. Export one from another PC, or write your own from [`examples/baron-hub.settings.example.json`](examples/baron-hub.settings.example.json).
   - **🔍 Auto-detect**: finds well-known apps in the Start menu (Steam, Epic, Battle.net, Discord, Chrome, VS Code, Office, Fusion, MATLAB, Armoury Crate, NVIDIA App and more), your Downloads/Documents/Desktop/Pictures/Videos folders, each display's resolution and refresh rates, the NVIDIA GPU and the battery. Tick what you want and type extra websites and folders, one per line (`name | address` works too).
4. Optional: in **⚙ Settings**, turn on **Start Baron Hub with Windows**.

Your settings stay on your PC in `%APPDATA%\BaronHub\config.json`. **⚙ Settings** can import, export or re-run auto-detection. Any field a settings file leaves out keeps its default, so a few lines are enough. The format is described in the Chinese section below and in the example file.

### CPU temperature, fans and power

Baron Hub reads these itself with [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor), built in. Windows only allows this with a driver, so it needs two things, and the Live info page walks you through both:

1. **Run Baron Hub as administrator.** The Live info page has a *Restart as admin* button (Windows asks once). To skip that prompt at every login, turn on *Start with Windows as admin* in Settings: it creates a Windows scheduled task.
2. **Install the free [PawnIO](https://pawnio.eu/) driver once.** The *Install PawnIO driver* button runs `winget install PawnIO` for you.

If LibreHardwareMonitor itself is already running with **Options → Remote Web Server → Run**, Baron Hub also reads from it (`lhm_url` in the settings file). Without either, everything else still works.

### Notes

- FPS isn't shown (it needs hooks into the game). Use the NVIDIA App overlay (Alt+R).
- Vendor performance modes such as Armoury Crate are not changed; Baron Hub sets the Windows power mode, which is separate. CPU Turbo Boost settings are never touched.
- Clearing Windows temp files and the Windows Update cache needs Baron Hub to run as administrator.
- Files changed in the last hour are never cleaned.
- The startup helper can delay your own account's startup items (HKCU Run key and Startup folder). "Off" uses the same switch as Task Manager's Startup tab; all-user items can only be turned off when Baron Hub runs as admin.

### Building from source

```powershell
git clone https://github.com/Baroncheong/Baron-hub
cd Baron-hub
uv venv; uv pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\pythonw -m baron_hub
```

Every push builds `BaronHub.exe` with GitHub Actions; publishing a GitHub Release (or pushing a tag) such as `V1.1` builds and attaches `BaronHub-V1.1.zip` and the notes in `release-notes/V1.1.md`.

---

## 中文

多合一 Windows 手提電腦助手，啱 NVIDIA 顯卡嘅打機手提電腦。一個 app 包晒六樣嘢，平時縮埋喺工作列右下角。

Baron Hub 本身係一個**空殼**：入面冇任何人嘅私人網址或者資料夾。第一次開會彈出設定精靈，你可以**匯入設定檔**，或者**自動偵測**你部機嘅程式再自己打幾樣。

| 功能 | 做咩 |
|---|---|
| 🎮📚🔋 一鍵模式 | 一撳轉「打機／溫書／慳電」：轉 Windows 電源模式、調所有 mon 嘅刷新率、關同開指定程式 |
| 🧹 硬碟管家 | 顯示**每隻碟**（C:、D:、F:…）剩幾多；清 C 盤暫存檔、NVIDIA shader 快取、當機記錄、回收筒；喺使用者資料夾或者任何一隻碟搵出最大嘅檔案；C 盤剩低過 15 GB 會彈通知 |
| 🚀 萬能啟動器 | 遊戲、網站、常用資料夾一頁搞掂；由設定檔或者自動偵測填入，之後仲可以自己加 |
| 📈 即時資訊 | 成部機嘅 live 數據：CPU 每核使用率、頻率、**CPU 溫度同功耗**；GPU 溫度、使用率、VRAM、功耗、時脈、風扇；RAM；每隻硬碟剩幾多、讀寫速度；網速；電池；開機幾耐；最食資源嘅程式；仲有**全部感應器**（溫度、風扇轉速、功耗、電壓、時脈） |
| 📉 即時曲線圖 | CPU 同 GPU 最近 5 分鐘嘅溫度、使用率、功耗曲線，喺即時資訊頁同主頁都睇到 |
| 📊 系統浮窗 | 永遠喺最上面嘅細窗：CPU（同溫度）、RAM、GPU 使用率／溫度／功耗、C 盤、電量；可拖、右撳收埋 |
| ⏱ 開機助手 | 每個開機程式顯示真名，一個掣揀「開機開／延遲／停用」；分組建議，一鍵優化會先列出改動；隨時還原 |
| 🌐 語言同主題 | 繁體中文、简体中文、English，跟 Windows 顯示語言自動揀；淺色／深色跟 Windows。兩樣都可以喺設定改 |

### 點用

**最簡單：** 去 [Releases](https://github.com/Baroncheong/Baron-hub/releases/latest) 下載 `BaronHub-V1.0.zip`（或者最新版本），解壓到任何位置，雙擊 `BaronHub.exe`。唔使安裝。更新時直接覆蓋舊嘅 exe，設定會保留（存喺 `%APPDATA%\BaronHub`）。

**用 source 跑：**

```powershell
git clone https://github.com/Baroncheong/Baron-hub
cd Baron-hub
uv venv; uv pip install -r requirements.txt
.venv\Scripts\pythonw -m baron_hub
```

第一次開完，喺「設定」開「開機自動啟動」，之後每次開機都會喺背景等住。

### 第一次設定

第一次開 Baron Hub 會彈出設定精靈，有兩個揀法：

1. **📄 匯入設定檔**：揀一個 `.json` 設定檔，即刻用得。可以由另一部機「匯出設定檔」得嚟，或者跟 [`examples/baron-hub.settings.example.json`](examples/baron-hub.settings.example.json) 自己寫。
2. **🔍 自動偵測**：Baron Hub 會搵：
   - 開始功能表入面常見嘅程式（Steam、Epic、Battle.net、Discord、Chrome、VS Code、Office、Fusion、MATLAB、Armoury Crate、NVIDIA App 等等）
   - 你嘅「下載／文件／桌面／相片／影片」資料夾
   - 每個螢幕嘅解像度同支援嘅刷新率、有冇 NVIDIA 顯卡、有冇電池

   你剔要邊啲，再喺兩個格度打自己嘅網址同資料夾（每行一個，可以寫 `名 | 網址`）。

之後隨時可以喺「設定」頁 **匯入／匯出設定檔** 或者 **重新設定（自動偵測）**。設定存喺 `%APPDATA%\BaronHub\config.json`，只喺你部機，唔會上 GitHub。

#### 設定檔格式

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
| `close_action` | 撳 X 時：`ask`（問）、`tray`（背景運行）、`quit`（完全關閉） |
| `lhm_url` | LibreHardwareMonitor 網頁伺服器地址（預設 `http://127.0.0.1:8085/data.json`） |
| `theme` | `system`（跟 Windows）、`light`、`dark` |
| `language` | `auto`（跟 Windows）、`zh_Hant`、`zh_Hans`、`en` |

設定檔冇寫嘅欄位會用預設值，所以寫幾行都得。

### 模式預設

| 模式 | 電源模式 | 刷新率 | 自動關閉 |
|---|---|---|---|
| 打機 | 最佳效能 | 最高 | 冇 |
| 溫書 | 平衡 | 最高 | 自動偵測時揀咗嘅遊戲平台 |
| 慳電 | 最佳電源效率 | 60 Hz（或最接近） | 自動偵測時揀咗嘅遊戲平台 |

全部可以用設定檔改，或者喺設定頁撳「打開設定檔」直接改。

### 誠實講明嘅限制

- **CPU 溫度、風扇、功耗要管理員權限同 PawnIO 驅動。** Baron Hub 內置 [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) 直接讀，唔使另外開程式，但 Windows 只准有驅動嘅程式讀呢啲，所以：
  1. **以管理員身份運行**：即時資訊頁有「以管理員身份重開」掣（Windows 會問一次）。想開機唔使每次問，喺設定開「開機以管理員身份啟動」（用 Windows 工作排程器）。
  2. **裝一次免費嘅 [PawnIO](https://pawnio.eu/) 驅動**：撳「安裝 PawnIO 驅動」，會幫你行 `winget install PawnIO`。

  如果你本身開緊 LibreHardwareMonitor 嘅 Remote Web Server，Baron Hub 都會讀佢（設定檔 `lhm_url`）。兩樣都冇嘅話，其他數據照常顯示。
- **FPS 唔顯示**，因為要 hook 落遊戲。請用 NVIDIA App 嘅 overlay（Alt+R）。GPU 數字靠 `nvidia-smi`，GPU 休眠時顯示「休眠中」。
- **手提電腦廠商自己嘅效能模式（例如 Armoury Crate）唔會郁。** 佢哋冇公開 API；Baron Hub 改嘅係 Windows 自己嘅電源模式，兩者各自獨立。CPU Turbo Boost 設定完全唔掂。
- **「Windows 暫存檔」同「Windows Update 快取」要用系統管理員身分開先清到**，否則個 checkbox 係灰色。
- 清理時一個鐘內改過嘅檔案會保留，避免刪咗運行緊嘅程式要用嘅嘢。
- 開機助手可以延遲你自己帳戶嘅開機項目（HKCU Run + Startup 資料夾）。「停用」同工作管理員開機分頁用同一個開關；全機項目要以管理員身份運行先停用到。
- Windows SmartScreen 可能話「未知發行者」，因為個 exe 冇數碼簽署：撳「其他資訊 → 仍要執行」。

### 開發

```bash
pip install -r requirements-dev.txt
pytest -q
pyinstaller --onefile --windowed --name BaronHub --collect-data customtkinter --hidden-import pystray._win32 run_baron_hub.py
```

每次 push 都會用 GitHub Actions build `BaronHub.exe`。喺 GitHub 出一個 Release（或者推一個 tag，例如 `V1.1`）會自動 build，附 `BaronHub-V1.1.zip`，說明用 `release-notes/V1.1.md`。

| 檔案 | 內容 |
|---|---|
| `baron_hub/app.py` | 主視窗、浮窗、系統匣 |
| `baron_hub/modes.py` | 一鍵模式 |
| `baron_hub/cleaner.py` | C 盤清理同大檔案搜尋 |
| `baron_hub/monitor.py` | 主頁同浮窗嘅 CPU／RAM／GPU／電量數字 |
| `baron_hub/sensors.py` | 即時資訊頁同曲線圖數據：psutil、nvidia-smi |
| `baron_hub/hwlib.py` | 內置感應器（LibreHardwareMonitorLib） |
| `baron_hub/charts.py` | 即時曲線圖 |
| `baron_hub/i18n.py` | 所有文字（繁中、English；简中（普通話用字）由 `tools/make_hans.py` 用 OpenCC 加用字表轉出 `i18n_hans.py`） |
| `baron_hub/theme.py`、`icons.py` | 淺色／深色配色、logo 同 icon（用 Pillow 畫，唔使圖檔） |
| `baron_hub/startup.py` | 開機項目同延遲啟動 |
| `baron_hub/winapi.py` | Windows API（電源模式、刷新率、回收筒） |
| `baron_hub/config.py` | 設定、預設值、匯入／匯出 |
| `baron_hub/detect.py` | 第一次設定嘅自動偵測 |

## License

MIT

Third-party parts bundled in `BaronHub.exe`: [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (MPL-2.0, unmodified), [HardwareMonitor](https://github.com/snip3rnick/PyHardwareMonitor) (BSD-3-Clause), [pythonnet](https://github.com/pythonnet/pythonnet) (MIT), [customtkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT), [psutil](https://github.com/giampaolo/psutil) (BSD-3-Clause), [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0), [Pillow](https://github.com/python-pillow/Pillow) (MIT-CMU). The PawnIO driver is not bundled; it is installed separately from its own site.
