# Baron Hub

多合一 Windows 手提電腦助手，啱 NVIDIA 顯卡嘅打機手提電腦。一個 app 包晒五樣嘢，平時縮埋喺工作列右下角。

| 功能 | 做咩 |
|---|---|
| 🎮📚🔋 一鍵模式 | 一撳轉「打機／溫書／慳電」：轉 Windows 電源模式、調所有 mon 嘅刷新率、關同開指定程式 |
| 🧹 C 盤管家 | 顯示 C 盤剩幾多；清暫存檔、NVIDIA shader 快取、當機記錄、回收筒；搵出最大嘅檔案；剩低過 15 GB 會彈通知 |
| 🚀 萬能啟動器 | 遊戲、網站、常用資料夾一頁搞掂，可以自己加程式／資料夾／網址（自己加嘅只存喺你部機嘅設定檔，唔會上 GitHub） |
| 📊 系統浮窗 | 永遠喺最上面嘅細窗：CPU、RAM、GPU 使用率／溫度／功耗、C 盤、電量；可拖、右撳收埋 |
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

## 模式預設

| 模式 | 電源模式 | 刷新率 | 自動關閉 |
|---|---|---|---|
| 打機 | 最佳效能 | 最高 | 冇 |
| 溫書 | 平衡 | 最高 | Steam、Epic |
| 慳電 | 最佳電源效率 | 60 Hz（或最接近） | Steam、Epic |

全部喺 `%APPDATA%\BaronHub\config.json` 改得（設定頁有「打開設定檔」掣）。`refresh` 可以係 `"max"`、`"min"` 或者數字；`close` 係程式名（例如 `"Discord.exe"`）；`open` 係程式路徑或者網址。

## 誠實講明嘅限制

- **CPU 溫度同 FPS 唔顯示。** Windows 要裝 kernel driver（例如 LibreHardwareMonitor）先讀到 CPU 溫度；FPS 要 hook 落遊戲。FPS 請用 NVIDIA App 嘅 overlay（Alt+R）。GPU 數字靠 `nvidia-smi`，GPU 休眠時顯示「休眠中」。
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
| `baron_hub/monitor.py` | CPU／RAM／GPU／電量數字 |
| `baron_hub/startup.py` | 開機項目同延遲啟動 |
| `baron_hub/winapi.py` | Windows API（電源模式、刷新率、回收筒） |
| `baron_hub/config.py` | 設定同預設值 |
