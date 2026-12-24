"""Every word Baron Hub shows, in Traditional Chinese, Simplified Chinese and
English. The language follows Windows unless chosen in Settings.

STRINGS holds (Traditional Chinese, English) for each key. Simplified
Chinese lives in i18n_hans.py, made from the Traditional text with
`python tools/make_hans.py` (OpenCC), so the two never drift apart.
"""

from __future__ import annotations

from baron_hub import winapi

LANGS = ("zh_Hant", "zh_Hans", "en")

STRINGS: dict[str, tuple[str, str]] = {
    "app.tagline": ("多合一電腦助手", "All-in-one PC helper"),
    # pages
    "page.home.nav": ("主頁", "Home"),
    "page.home.title": ("今日想點用部機？", "How will you use your PC today?"),
    "page.home.sub": ("撳一下就轉模式：電源、螢幕刷新率、要關嘅程式一次過搞掂。",
                      "One click switches power mode, screen refresh rate and closes the apps you choose."),
    "page.live.nav": ("即時資訊", "Live info"),
    "page.live.title": ("即時資訊", "Live info"),
    "page.live.sub": ("部機而家所有數據：溫度、使用率、功耗、風扇、硬碟同網絡。",
                      "Everything about your PC right now: temperatures, load, power, fans, disks and network."),
    "page.cleaner.nav": ("硬碟管家", "Drives"),
    "page.cleaner.title": ("硬碟管家", "Drives and cleanup"),
    "page.cleaner.sub": ("睇晒每隻硬碟剩幾多位、清 C 盤嘅暫存檔同快取，再喺任何一隻碟搵出最大嘅檔案。",
                         "See free space on every drive, clear temporary files and caches on C:, and find the biggest files on any drive."),
    "page.launcher.nav": ("啟動器", "Launcher"),
    "page.launcher.title": ("萬能啟動器", "Launcher"),
    "page.launcher.sub": ("遊戲、網站、資料夾，一撳就開。", "Games, websites and folders, one click away."),
    "page.startup.nav": ("開機助手", "Startup"),
    "page.startup.title": ("開機助手", "Startup helper"),
    "page.startup.sub": ("每個開機程式揀「開機開」、「延遲」或者「停用」，或者撳一鍵優化。",
                         "Choose “at login”, “delayed” or “off” for each startup app, or optimise in one click."),
    "page.settings.nav": ("設定", "Settings"),
    "page.settings.title": ("設定", "Settings"),
    # modes
    "mode.game": ("打機模式", "Game mode"),
    "mode.study": ("溫書模式", "Study mode"),
    "mode.battery": ("慳電模式", "Battery saver"),
    "mode.hz_max": ("最高刷新率", "highest refresh rate"),
    "mode.closes": ("會關：{apps}", "Closes: {apps}"),
    "mode.closes_none": ("唔會關任何程式", "Doesn't close any apps"),
    "mode.opens": ("開 {n} 樣嘢", "opens {n} items"),
    "power.best_performance": ("最佳效能", "Best performance"),
    "power.balanced": ("平衡", "Balanced"),
    "power.best_efficiency": ("最佳電源效率", "Best power efficiency"),
    "log.power": ("電源 → {mode}", "Power → {mode}"),
    "log.refresh": ("刷新率 {old}Hz → {new}Hz", "Refresh rate {old}Hz → {new}Hz"),
    "log.closed": ("已關閉 {apps}", "Closed {apps}"),
    "log.opened": ("已開啟 {target}", "Opened {target}"),
    "log.open_failed": ("開唔到 {target}：{error}", "Couldn't open {target}: {error}"),
    "log.nothing": ("冇嘢要改", "Nothing to change"),
    # home
    "home.active": ("而家用緊", "In use"),
    "home.switching": ("轉緊{mode}…", "Switching to {mode}…"),
    "home.switched": ("✓ 已轉{mode}。", "✓ Switched to {mode}."),
    "home.now": ("而家部機", "Right now"),
    "home.tile.cpu": ("CPU", "CPU"),
    "home.tile.gpu": ("GPU 溫度", "GPU temperature"),
    "home.tile.ram": ("RAM", "RAM"),
    "home.gpu_sleep": ("休眠中", "Asleep"),
    "home.quick": ("快捷", "Shortcuts"),
    "home.overlay": ("顯示／收埋浮窗", "Show/hide overlay"),
    "home.clean": ("硬碟管家", "Drives and cleanup"),
    "home.taskmgr": ("工作管理員", "Task Manager"),
    # charts
    "chart.temp": ("溫度", "Temperature"),
    "chart.load": ("使用率", "Load"),
    "chart.power": ("功耗", "Power"),
    "chart.no_temp": ("未有溫度數據。GPU 休眠時唔會有讀數；CPU 溫度要以管理員身份運行（睇即時資訊頁）。",
                      "No temperature yet. A sleeping GPU gives no reading; CPU temperature needs admin rights (see Live info)."),
    "chart.no_power": ("未有功耗數據", "No power data yet"),
    # live
    "live.graphs": ("最近 5 分鐘", "Last 5 minutes"),
    "live.graphs_sub": ("橙色 = CPU，藍色 = GPU。每秒更新一次。", "Orange = CPU, blue = GPU. Updates every second."),
    "live.banner.ok": ("✓ 內置感應器運作中：CPU 溫度、功耗、風扇全部直接讀取。",
                       "✓ Built-in sensors are on: CPU temperature, power and fans are read directly."),
    "live.banner.lhm": ("✓ 由 LibreHardwareMonitor 讀緊感應器。以管理員身份運行 Baron Hub 就可以唔使再開佢。",
                        "✓ Reading sensors from LibreHardwareMonitor. Run Baron Hub as admin and you won't need it."),
    "live.banner.admin": ("Windows 只准管理員權限讀 CPU 溫度、功耗同風扇。撳下面以管理員身份重開 Baron Hub（Windows 會問你一次）。想以後開機唔使再問，喺設定開「開機以管理員身份啟動」。",
                          "Windows only lets programs with admin rights read CPU temperature, power and fans. Restart Baron Hub as admin below (Windows asks once). To skip the prompt at every login, turn on “Start with Windows as admin” in Settings."),
    "live.banner.pawnio": ("差一步：要裝免費嘅 PawnIO 驅動（LibreHardwareMonitor 用嚟讀 CPU 感應器），裝一次就得。裝完重開 Baron Hub。",
                           "One more step: install the free PawnIO driver (LibreHardwareMonitor uses it to read CPU sensors). Install once, then restart Baron Hub."),
    "live.banner.failed": ("讀唔到內置感應器。可以試下重開電腦，或者開 LibreHardwareMonitor 嘅 Remote Web Server 頂住先。",
                           "Couldn't start the built-in sensors. Try restarting the PC, or run LibreHardwareMonitor's Remote Web Server for now."),
    "live.banner.nowin": ("感應器只喺 Windows 用得。", "Sensors only work on Windows."),
    "live.restart_admin": ("以管理員身份重開", "Restart as admin"),
    "live.install_pawnio": ("安裝 PawnIO 驅動", "Install PawnIO driver"),
    "live.no_temp": ("溫度：要管理員權限", "temperature needs admin"),
    "live.cpu_line": ("使用率 {load}%  ·  {mhz}{temp}{power}  ·  {cores} 核／線程",
                      "Load {load}%  ·  {mhz}{temp}{power}  ·  {cores} cores/threads"),
    "live.gpu": ("顯卡 (GPU)", "Graphics card (GPU)"),
    "live.mem": ("記憶體、硬碟、網絡", "Memory, disks, network"),
    "live.mem_line": ("RAM {used} / {total} GB（{pct}%）  ·  虛擬記憶體 {swap} GB\n硬碟 讀 {read} MB/s  寫 {write} MB/s\n網絡 ↓ {down}  ↑ {up}",
                      "RAM {used} / {total} GB ({pct}%)  ·  page file {swap} GB\nDisk read {read} MB/s  write {write} MB/s\nNetwork ↓ {down}  ↑ {up}"),
    "live.disk": ("{mount}  剩 {free} GB / {total} GB", "{mount}  {free} GB free of {total} GB"),
    "live.system": ("系統", "System"),
    "live.batt_plugged": ("電池 {pct}%，插住電", "Battery {pct}%, plugged in"),
    "live.batt_left": ("電池 {pct}%，大約仲用得 {left}", "Battery {pct}%, about {left} left"),
    "live.batt_on": ("電池 {pct}%，用緊電池", "Battery {pct}%, on battery"),
    "live.sys_line": ("開咗機 {up}  ·  {n} 個程式  ·  電源模式 {power}", "Up {up}  ·  {n} processes  ·  power mode {power}"),
    "live.top": ("最食資源嘅程式", "Busiest apps"),
    "live.all": ("全部感應器", "All sensors"),
    "live.all_none": ("未有感應器數據（睇上面點開）。", "No sensor data yet (see the top of this page)."),
    "gpu.temp": ("溫度 {v}", "Temperature {v}"),
    "gpu.load": ("使用率 {v}", "Load {v}"),
    "gpu.power": ("功耗 {v}", "Power {v}"),
    "gpu.core": ("核心時脈 {v}", "Core clock {v}"),
    "gpu.memclock": ("記憶體時脈 {v}", "Memory clock {v}"),
    "gpu.fan": ("風扇 {v}", "Fan {v}"),
    "gpu.vram": ("VRAM {used} / {total}", "VRAM {used} / {total}"),
    "gpu.pstate": ("狀態 {v}（P8 = 慳電，P0 = 全速）", "State {v} (P8 = idle, P0 = full speed)"),
    "gpu.none": ("讀唔到 NVIDIA 顯卡（冇 nvidia-smi，或者獨顯休眠中）",
                 "No NVIDIA GPU reading (no nvidia-smi, or the GPU is asleep)"),
    "time.dhm": ("{d} 日 {h} 粒 {m} 分", "{d} d {h} h {m} min"),
    "time.hm": ("{h} 粒 {m} 分", "{h} h {m} min"),
    # cleaner
    "clean.user_temp": ("使用者暫存檔 (%TEMP%)", "Your temporary files (%TEMP%)"),
    "clean.nvidia_cache": ("NVIDIA / DirectX shader 快取", "NVIDIA / DirectX shader cache"),
    "clean.crash_dumps": ("程式當機記錄", "Crash dumps"),
    "clean.recycle_bin": ("回收筒", "Recycle Bin"),
    "clean.win_temp": ("Windows 暫存檔（要管理員）", "Windows temporary files (admin)"),
    "clean.wu_cache": ("Windows Update 下載快取（要管理員）", "Windows Update download cache (admin)"),
    "clean.pick": ("清理 C 盤（系統碟）", "Clean up C: (system drive)"),
    "clean.drives": ("所有硬碟", "All drives"),
    "clean.where_home": ("我嘅使用者資料夾", "My user folder"),
    "clean.where_drive": ("成隻 {drive}", "All of {drive}"),
    "clean.admin_hint": ("灰咗嘅項目要以管理員身份運行先清到", "Greyed items need admin rights"),
    "clean.measure": ("重新計", "Recount"),
    "clean.go": ("清理所選", "Clean selected"),
    "clean.counting": ("計緊…", "Counting…"),
    "clean.cleaning": ("清緊…", "Cleaning…"),
    "clean.freed": ("清咗 {size} ✓", "Freed {size} ✓"),
    "clean.confirm_title": ("確認清理", "Confirm"),
    "clean.confirm": ("確定清走以下嘅嘢？\n\n{names}\n\n（一個鐘內用過嘅檔案會保留）",
                      "Clear these?\n\n{names}\n\n(Files used in the last hour are kept.)"),
    "clean.big": ("搵大檔案", "Find big files"),
    "clean.big_sub": ("只係列出嚟，刪唔刪由你自己決定。", "Only lists them; you decide what to delete."),
    "clean.scan": ("開始掃描", "Scan"),
    "clean.scanning": ("掃緊（大隻碟可能要幾分鐘）…", "Scanning (a big drive can take a few minutes)…"),
    "clean.rescan": ("再掃一次", "Scan again"),
    "clean.downloads": ("打開 Downloads", "Open Downloads"),
    "clean.no_big": ("冇搵到超過 200 MB 嘅檔案", "No files over 200 MB found"),
    "clean.show": ("喺檔案總管顯示", "Show in Explorer"),
    # launcher
    "launcher.add_file": ("＋ 程式／檔案", "＋ App or file"),
    "launcher.add_folder": ("＋ 資料夾", "＋ Folder"),
    "launcher.add_url": ("＋ 網址", "＋ Website"),
    "launcher.empty": ("啟動器仲係空嘅。用上面嘅掣加，或者去「設定」匯入設定檔／重新自動偵測。",
                       "The launcher is empty. Add items with the buttons above, or import a settings file or re-run detection in Settings."),
    "launcher.right_click": ("右撳按鈕可以刪除", "Right-click a button to remove it"),
    "launcher.cant_open": ("開唔到", "Couldn't open"),
    "launcher.pick_file": ("揀程式或者檔案", "Choose an app or file"),
    "launcher.pick_folder": ("揀資料夾", "Choose a folder"),
    "launcher.url_prompt": ("網址（https://…）", "Website address (https://…)"),
    "launcher.name_prompt": ("改個名", "Name for the button"),
    "launcher.remove_title": ("刪除", "Remove"),
    "launcher.remove": ("喺啟動器刪除「{name}」？（唔會刪到個程式本身）", "Remove “{name}” from the launcher? (The app itself isn't touched.)"),
    "group.遊戲": ("遊戲", "Games"),
    "group.通訊": ("通訊", "Chat"),
    "group.工具": ("工具", "Tools"),
    "group.Office": ("Office", "Office"),
    "group.工程": ("工程", "Engineering"),
    "group.系統": ("系統", "System"),
    "group.資料夾": ("資料夾", "Folders"),
    "group.網站": ("網站", "Websites"),
    "group.我嘅": ("我嘅", "Mine"),
    "group.自訂": ("自訂", "Custom"),
    # startup
    "app.already_running": ("Baron Hub 已經開緊，喺右下角系統匣度。", "Baron Hub is already running, in the system tray (bottom right)."),
    "startup.count.on": ("一開機就開", "Start at login"),
    "startup.count.delayed": ("延遲開", "Delayed"),
    "startup.count.off": ("停用", "Off"),
    "startup.state.on": ("開機開", "At login"),
    "startup.state.delayed": ("延遲", "Delayed"),
    "startup.state.off": ("停用", "Off"),
    "startup.optimise": ("一鍵優化", "Optimise"),
    "startup.optimise_n": ("一鍵優化（{n} 個建議）", "Optimise ({n} suggestions)"),
    "startup.optimised": ("✓ 已經優化", "✓ Already optimised"),
    "startup.optimise_confirm": ("以下程式會改做開機後延遲先開（隨時可以改返）：\n\n{names}",
                                 "These apps will start a little after login instead (you can change them back any time):\n\n{names}"),
    "startup.some_failed": ("呢啲改唔到：{names}", "Couldn't change: {names}"),
    "startup.group.delay": ("建議延遲", "Suggested to delay"),
    "startup.group.delay.sub": ("遊戲平台、聊天、雲端同下載工具：遲一分鐘先開都冇問題。",
                                "Game launchers, chat, cloud and download tools: fine to start a minute later."),
    "startup.group.other": ("其他", "Other"),
    "startup.group.other.sub": ("唔肯定嘅，你自己決定。", "Not sure about these; your call."),
    "startup.group.keep": ("建議保留", "Best kept at login"),
    "startup.group.keep.sub": ("驅動、保安、輸入法、音效同 VPN：最好一開機就開。",
                               "Drivers, security, input, audio and VPN: best started right away."),
    "startup.src.user": ("你嘅帳戶", "Your account"),
    "startup.src.machine": ("全機", "All users"),
    "startup.machine_admin": ("呢個係全機項目，要以管理員身份運行 Baron Hub 先改到。",
                              "This one is for all users; run Baron Hub as admin to change it."),
    "startup.machine_cant_delay": ("全機項目只可以開或者停用，唔可以延遲。", "All-user items can be turned on or off, not delayed."),
    "startup.need_autostart": ("延遲嘅程式要 Baron Hub 開機自動啟動先會開。", "Delayed apps only start if Baron Hub starts with Windows."),
    "startup.turn_on": ("開啟", "Turn on"),
    "startup.none": ("（冇搵到開機程式）", "(no startup apps found)"),
    "startup.timing": ("延遲嘅程式會喺開機後 {delay} 秒開始，逐個相隔 {gap} 秒（可以喺設定改）。「停用」同工作管理員嘅開機分頁一樣，隨時可以開返。",
                       "Delayed apps start {delay} s after login, {gap} s apart (change in Settings). “Off” works like Task Manager's Startup tab and can be undone any time."),
    # settings
    "settings.look": ("外觀同語言", "Look and language"),
    "settings.theme": ("主題", "Theme"),
    "settings.theme.system": ("跟 Windows", "Like Windows"),
    "settings.theme.light": ("淺色", "Light"),
    "settings.theme.dark": ("深色", "Dark"),
    "settings.language": ("語言", "Language"),
    "settings.lang.auto": ("跟 Windows", "Like Windows"),
    "settings.lang.zh_Hant": ("繁體中文", "繁體中文"),
    "settings.lang.zh_Hans": ("简体中文", "简体中文"),
    "settings.lang.en": ("English", "English"),
    "settings.lang_restart": ("要重開 Baron Hub 先轉到語言，而家重開？", "Baron Hub needs to restart to change language. Restart now?"),
    "settings.general": ("一般", "General"),
    "settings.autostart": ("開機自動啟動（縮埋喺工作列右下角）", "Start with Windows (in the system tray)"),
    "settings.admin_start": ("開機以管理員身份啟動（讀 CPU 溫度，唔使每次彈視窗問）",
                             "Start with Windows as admin (reads CPU temperature, no prompt each time)"),
    "settings.overlay_start": ("一開就顯示浮窗", "Show the overlay on start"),
    "settings.auto_cool": ("GPU 太熱自動轉返「平衡」電源模式", "Switch to Balanced power when the GPU gets too hot"),
    "settings.is_admin": ("✓ 而家以管理員身份運行", "✓ Running as admin"),
    "settings.not_admin": ("而家以普通權限運行", "Running without admin rights"),
    "settings.need_admin": ("要先以管理員身份運行 Baron Hub 先改到呢個設定。", "Run Baron Hub as admin first to change this."),
    "settings.task_failed": ("Windows 唔畀建立開機工作。", "Windows refused to create the startup task."),
    "settings.numbers": ("數值", "Numbers"),
    "settings.low_space_gb": ("C 盤剩低過幾多 GB 就提我", "Warn me when C: has less than (GB)"),
    "settings.auto_cool_temp_c": ("GPU 幾多 °C 算太熱", "GPU too hot at (°C)"),
    "settings.startup_delay_s": ("開機後幾多秒先開延遲程式", "Seconds after login before delayed apps"),
    "settings.startup_gap_s": ("延遲程式之間相隔幾多秒", "Seconds between delayed apps"),
    "settings.advanced": ("設定檔", "Settings file"),
    "settings.advanced_sub": ("模式要關／開邊啲程式、刷新率等等，可以直接改設定檔（JSON），改完撳「重新載入」。",
                              "Edit the settings file (JSON) for which apps each mode closes or opens, refresh rates and more, then press Reload."),
    "settings.import": ("匯入設定檔", "Import settings"),
    "settings.export": ("匯出設定檔", "Export settings"),
    "settings.rerun": ("重新自動偵測", "Detect again"),
    "settings.open_file": ("打開設定檔", "Open settings file"),
    "settings.reload": ("重新載入", "Reload"),
    "settings.reloaded": ("設定已重新載入。模式同工作列選單要重開 Baron Hub 先更新。",
                          "Settings reloaded. Restart Baron Hub to update the modes and tray menu."),
    "settings.imported": ("已匯入 ✓ 模式同工作列選單要重開 Baron Hub 先更新。",
                          "Imported ✓ Restart Baron Hub to update the modes and tray menu."),
    "settings.pick_file": ("揀設定檔", "Choose a settings file"),
    "settings.bad_file": ("設定檔有問題", "Problem with the settings file"),
    # wizard
    "wizard.window": ("Baron Hub 設定", "Baron Hub setup"),
    "wizard.welcome": ("歡迎使用 Baron Hub", "Welcome to Baron Hub"),
    "wizard.intro": ("Baron Hub 一開始係空嘅，要話佢知你有咩程式同網站。揀一個方法：",
                     "Baron Hub starts empty. Tell it which apps and websites you use. Pick one:"),
    "wizard.import": ("匯入設定檔（.json）", "Import a settings file (.json)"),
    "wizard.import_sub": ("已經有設定檔（例如由另一部機匯出，或者跟住 README 範例寫）就揀呢個。",
                          "Choose this if you already have one (exported from another PC, or written from the README example)."),
    "wizard.detect": ("自動偵測，再自己加幾樣", "Detect automatically, then add a few"),
    "wizard.detect_sub": ("自動搵你部機裝咗嘅常見程式同資料夾，你剔要邊啲，再加自己嘅網址。",
                          "Finds common apps and folders on this PC; tick the ones you want and add your own websites."),
    "wizard.later": ("遲啲先", "Later"),
    "wizard.imported": ("已匯入設定檔 ✓", "Settings imported ✓"),
    "wizard.results": ("偵測結果", "What we found"),
    "wizard.this_pc": ("呢部機", "This PC"),
    "wizard.tick": ("剔要放入啟動器嘅", "Tick what goes in the launcher"),
    "wizard.none_found": ("（冇搵到常見程式，可以喺下面自己加）", "(No common apps found; add your own below)"),
    "wizard.close_launchers": ("溫書／慳電模式自動關閉遊戲平台（Steam、Epic 等）",
                               "Study and battery modes close game launchers (Steam, Epic…)"),
    "wizard.add_urls": ("自己加網址（每行一個，可以寫「名 | 網址」）", "Your websites (one per line, or “name | address”)"),
    "wizard.add_paths": ("自己加資料夾或者程式（每行一個路徑，可以寫「名 | 路徑」）",
                         "Your folders or apps (one path per line, or “name | path”)"),
    "wizard.saved": ("設定好喇 ✓ 啟動器有 {n} 個掣", "All set ✓ {n} buttons in the launcher"),
    "hw.display": ("螢幕 {w}×{h}，而家 {hz}Hz（支援 {rates}）", "Screen {w}×{h}, now {hz}Hz (supports {rates})"),
    "hw.gpu_yes": ("NVIDIA 顯卡：有", "NVIDIA graphics: yes"),
    "hw.gpu_no": ("NVIDIA 顯卡：搵唔到", "NVIDIA graphics: not found"),
    "hw.battery_yes": ("電池：有", "Battery: yes"),
    "hw.battery_no": ("電池：冇（桌面電腦？）", "Battery: none (desktop?)"),
    # overlay, tray, alerts
    "overlay.disk": ("{drive}  {gb} GB 剩", "{drive}  {gb} GB free"),
    "overlay.battery": ("電  {pct}%", "Bat {pct}%"),
    "tray.title": ("Baron Hub · C: 剩 {gb} GB", "Baron Hub · C: {gb} GB free"),
    "tray.open": ("打開 Baron Hub", "Open Baron Hub"),
    "tray.modes": ("模式", "Modes"),
    "tray.quit": ("退出", "Quit"),
    "alert.low_space": ("C 盤只剩 {gb} GB，打開「硬碟管家」清下啦", "C: has only {gb} GB left. Open Drives and cleanup to free space."),
    "alert.too_hot": ("GPU {temp}°C 太熱，已轉返「平衡」電源模式", "GPU at {temp}°C: switched to Balanced power"),
    # settings file checks
    "cfg.not_object": ("設定檔最外層要係 { … }", "The settings file must be a JSON object { … }"),
    "cfg.launcher_list": ("launcher 要係一個 list", "“launcher” must be a list"),
    "cfg.group_shape": ("launcher 每組要有 group（名）同 items（list）", "Each launcher group needs “group” (a name) and “items” (a list)"),
    "cfg.item_shape": ("「{group}」入面每個掣要有 name 同 target", "Every button in “{group}” needs “name” and “target”"),
    "cfg.modes_object": ("modes 要係 { … }", "“modes” must be an object { … }"),
    "cfg.mode_object": ("模式 {key} 要係 {{ … }}", "Mode {key} must be an object {{ … }}"),
    "cfg.mode_label": ("新模式 {key} 要有 label", "New mode {key} needs a “label”"),
    "cfg.unreadable": ("讀唔到呢個檔：{error}", "Couldn't read this file: {error}"),
    # common
    "common.back": ("返回", "Back"),
    "common.done": ("完成", "Done"),
    "common.failed": ("（失敗）", " (failed)"),
    "common.cant": ("做唔到", "Couldn't do that"),
    "common.all_files": ("全部", "All files"),
}

try:
    from baron_hub.i18n_hans import HANS
except ImportError:  # before tools/make_hans.py has run
    HANS = {}

_lang = "zh_Hant"


def resolve(setting: str) -> str:
    return setting if setting in LANGS else winapi.system_language()


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in LANGS else "en"


def language() -> str:
    return _lang


def has(key: str) -> bool:
    return key in STRINGS


def t(key: str, **kw) -> str:
    pair = STRINGS.get(key)
    if pair is None:
        return key
    if _lang == "en":
        text = pair[1]
    elif _lang == "zh_Hans":
        text = HANS.get(key, pair[0])
    else:
        text = pair[0]
    return text.format(**kw) if kw else text
