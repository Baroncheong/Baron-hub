"""Write baron_hub/i18n_hans.py: Simplified Chinese in Mandarin wording.

The Traditional Chinese text is Cantonese, so this converts the characters
with OpenCC (Hong Kong -> Simplified) and then swaps Cantonese words for
Mandarin ones. Strings that need more than word swaps are in OVERRIDES.

    pip install opencc-python-reimplemented
    python tools/make_hans.py
"""

import pprint
import sys
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from baron_hub.i18n import STRINGS  # noqa: E402

# Longer phrases first.
WORDS = [
    ("今日想点用部机？", "今天想怎么用电脑？"), ("撳一下就转模式", "点一下就切换模式"), ("一次过搞掂", "一次搞定"),
    ("打机模式", "游戏模式"), ("温书模式", "学习模式"), ("悭电模式", "省电模式"), ("温书", "学习"), ("悭电", "省电"),
    ("打机", "玩游戏"), ("部机", "电脑"), ("而家", "现在"), ("用紧", "正在用"), ("转紧", "正在切换到"), ("计紧", "计算中"),
    ("清紧", "清理中"), ("扫紧", "扫描中"), ("读紧", "正在读取"), ("运作中", "运行中"), ("开紧", "正在运行"),
    ("唔使", "不用"), ("唔会", "不会"), ("唔准", "不允许"), ("唔郁", "不动"), ("唔到", "不到"), ("唔", "不"),
    ("冇", "没有"), ("嘅", "的"), ("喺", "在"), ("咗", "了"), ("啲", "些"), ("嘢", "东西"), ("佢哋", "它们"), ("佢", "它"),
    ("係", "是"), ("咁", "这样"), ("睇", "看"), ("揀", "选"), ("撳", "点击"), ("嚟", "来"), ("畀", "给"), ("俾", "给"),
    ("边啲", "哪些"), ("边隻", "哪个"), ("边度", "哪里"), ("点样", "怎样"), ("点开", "怎么打开"), ("几多", "多少"),
    ("几耐", "多久"), ("仲有", "还有"), ("仲", "还"), ("晒", "全部"), ("就得", "就可以"), ("要先", "需要先"),
    ("自己读", "自己读取"), ("粒", "小时"), ("隻", "个"), ("只碟", "个硬盘"), ("硬碟", "硬盘"), ("碟", "盘"),
    ("搵", "找"), ("改个名", "改个名字"), ("掣", "按钮"), ("话佢知", "告诉它"), ("迟啲先", "稍后再说"),
    ("一开就", "启动时"), ("开机后", "开机后"), ("重开", "重新启动"), ("开咗机", "已开机"), ("开咗", "已打开"),
    ("剩低过", "少于"), ("剩", "剩余"), ("快爆", "快满"), ("清下啦", "清理一下吧"), ("清走", "清除"),
    ("做唔到", "无法完成"), ("开唔到", "无法打开"), ("读唔到", "无法读取"), ("搵唔到", "找不到"), ("转到", "切换到"),
    ("撳下面", "点击下面"), ("问你一次", "询问一次"), ("彈视窗问", "弹窗询问"), ("弹视窗问", "弹窗询问"),
    ("就好", "就行"), ("差一步", "还差一步"), ("一撳就开", "一键打开"), ("右撳", "右键点击"), ("刷新率", "刷新率"),
    ("插住电", "已接通电源"), ("用紧电池", "正在使用电池"), ("大约还用得", "大约还能用"), ("大约仲用得", "大约还能用"),
    ("要关", "要关闭"), ("会关", "会关闭"), ("关同开", "关闭和打开"), ("同", "和"), ("呢个", "这个"), ("呢部", "这台"),
    ("呢度", "这里"), ("呢", "这"), ("嗰", "那"), ("啦", "吧"), ("喇", "了"), ("吖", "啊"),
]

OVERRIDES = {
    "mode.closes_none": "不会关闭任何程序",
    "mode.opens": "打开 {n} 项",
    "home.switched": "✓ 已切换到{mode}。",
    "home.switching": "正在切换到{mode}…",
    "home.gpu_sleep": "休眠中",
    "live.no_temp": "温度：需要管理员权限",
    "live.banner.ok": "✓ 内置传感器运行中：CPU 温度、功耗、风扇全部直接读取。",
    "live.banner.lhm": "✓ 正在从 LibreHardwareMonitor 读取传感器。以管理员身份运行 Baron Hub 就不再需要它。",
    "live.banner.admin": "Windows 只允许有管理员权限的程序读取 CPU 温度、功耗和风扇。点击下面以管理员身份重新启动 Baron Hub（Windows 会询问一次）。想以后开机不再询问，请在设置中打开“开机以管理员身份启动”。",
    "live.banner.pawnio": "还差一步：需要安装免费的 PawnIO 驱动（LibreHardwareMonitor 用它读取 CPU 传感器），只需安装一次。装好后重新启动 Baron Hub。",
    "live.banner.failed": "无法启动内置传感器。可以试试重启电脑，或者先运行 LibreHardwareMonitor 的 Remote Web Server。",
    "live.batt_plugged": "电池 {pct}%，已接通电源",
    "live.batt_left": "电池 {pct}%，大约还能用 {left}",
    "live.batt_on": "电池 {pct}%，正在使用电池",
    "live.sys_line": "已开机 {up}  ·  {n} 个进程  ·  电源模式 {power}",
    "live.top": "最占资源的程序",
    "live.all_none": "还没有传感器数据（看本页顶部怎么开启）。",
    "chart.no_temp": "还没有温度数据。GPU 休眠时没有读数；CPU 温度需要管理员权限（见实时信息页）。",
    "chart.no_power": "还没有功耗数据",
    "time.dhm": "{d} 天 {h} 小时 {m} 分",
    "time.hm": "{h} 小时 {m} 分",
    "page.live.nav": "实时信息", "page.live.title": "实时信息",
    "page.live.sub": "电脑现在的所有数据：温度、使用率、功耗、风扇、硬盘和网络。",
    "page.cleaner.nav": "硬盘管家", "page.cleaner.title": "硬盘管家",
    "page.cleaner.sub": "查看每个硬盘的剩余空间、清理 C 盘的临时文件和缓存，并在任何硬盘上找出最大的文件。",
    "page.launcher.title": "万能启动器", "page.launcher.sub": "游戏、网站、文件夹，一键打开。",
    "page.startup.sub": "为每个开机程序选择“开机启动”、“延迟”或“停用”，或者一键优化。",
    "page.home.sub": "点一下就切换模式：电源、屏幕刷新率、要关闭的程序一次搞定。",
    "live.graphs": "最近 5 分钟", "live.graphs_sub": "橙色 = CPU，蓝色 = GPU。每秒更新一次。",
    "live.restart_admin": "以管理员身份重新启动", "live.install_pawnio": "安装 PawnIO 驱动",
    "live.mem_line": "RAM {used} / {total} GB（{pct}%）  ·  虚拟内存 {swap} GB\n硬盘 读 {read} MB/s  写 {write} MB/s\n网络 ↓ {down}  ↑ {up}",
    "live.disk": "{mount}  剩余 {free} GB / {total} GB",
    "live.mem": "内存、硬盘、网络", "live.gpu": "显卡 (GPU)", "live.system": "系统", "live.all": "全部传感器",
    "live.cpu_line": "使用率 {load}%  ·  {mhz}{temp}{power}  ·  {cores} 核／线程",
    "gpu.none": "无法读取 NVIDIA 显卡（没有 nvidia-smi，或者独显在休眠）",
    "gpu.pstate": "状态 {v}（P8 = 省电，P0 = 全速）",
    "gpu.memclock": "显存频率 {v}", "gpu.core": "核心频率 {v}",
    "clean.user_temp": "用户临时文件 (%TEMP%)", "clean.nvidia_cache": "NVIDIA / DirectX 着色器缓存",
    "clean.crash_dumps": "程序崩溃记录", "clean.recycle_bin": "回收站",
    "clean.win_temp": "Windows 临时文件（需要管理员）", "clean.wu_cache": "Windows Update 下载缓存（需要管理员）",
    "clean.pick": "清理 C 盘（系统盘）", "clean.drives": "所有硬盘", "clean.where_home": "我的用户文件夹",
    "clean.where_drive": "整个 {drive}",
    "clean.admin_hint": "灰色项目需要以管理员身份运行才能清理", "clean.measure": "重新计算", "clean.go": "清理所选",
    "clean.counting": "计算中…", "clean.cleaning": "清理中…", "clean.freed": "已清理 {size} ✓",
    "clean.confirm_title": "确认清理", "clean.confirm": "确定清除以下内容？\n\n{names}\n\n（一小时内用过的文件会保留）",
    "clean.big": "查找大文件", "clean.big_sub": "只会列出来，删不删由你决定。", "clean.scan": "开始扫描",
    "clean.scanning": "扫描中（大硬盘可能要几分钟）…", "clean.rescan": "再扫描一次", "clean.downloads": "打开 Downloads",
    "clean.no_big": "没有找到超过 200 MB 的文件", "clean.show": "在资源管理器中显示",
    "launcher.add_file": "＋ 程序／文件", "launcher.add_folder": "＋ 文件夹", "launcher.add_url": "＋ 网址",
    "launcher.empty": "启动器还是空的。用上面的按钮添加，或者在“设置”中导入设置文件／重新自动检测。",
    "launcher.right_click": "右键点击按钮可以删除", "launcher.cant_open": "无法打开",
    "launcher.pick_file": "选择程序或文件", "launcher.pick_folder": "选择文件夹", "launcher.url_prompt": "网址（https://…）",
    "launcher.name_prompt": "按钮名称", "launcher.remove_title": "删除",
    "launcher.remove": "从启动器删除“{name}”？（不会删除程序本身）",
    "group.我嘅": "我的", "group.通訊": "通讯", "group.自訂": "自定义", "group.資料夾": "文件夹",
    "close.question": "点击 X 时，Baron Hub 应该…",
    "close.tray": "在后台继续运行",
    "close.tray.sub": "隐藏到右下角系统托盘，悬浮窗、温度提醒和延迟启动照常运作。",
    "close.tray.btn": "隐藏",
    "close.quit.sub": "全部停止：悬浮窗、温度提醒和尚未启动的延迟程序都不会再运作。",
    "close.remember": "记住我的选择",
    "close.later": "之后可以在“设置”中修改。",
    "settings.close_action": "点击 X 时",
    "settings.close.ask": "每次询问",
    "settings.close.tray": "后台运行",
    "app.already_running": "Baron Hub 已在运行，位于右下角系统托盘。",
    "startup.count.on": "开机即启动", "startup.state.on": "开机启动", "startup.state.delayed": "延迟",
    "startup.optimise_confirm": "以下程序将改为开机后延迟启动（随时可以改回）：\n\n{names}",
    "startup.some_failed": "以下项目无法修改：{names}",
    "startup.group.delay.sub": "游戏平台、聊天、云盘和下载工具：晚一分钟启动也没问题。",
    "startup.group.other.sub": "不确定的项目，由你决定。",
    "startup.group.keep.sub": "驱动、安全、输入法、音频和 VPN：最好开机立即启动。",
    "startup.src.user": "你的账户", "startup.src.machine": "所有用户",
    "startup.machine_admin": "这是所有用户的项目，需要以管理员身份运行 Baron Hub 才能修改。",
    "startup.machine_cant_delay": "所有用户的项目只能开启或停用，不能延迟。",
    "startup.need_autostart": "延迟的程序需要 Baron Hub 开机自启才会启动。",
    "startup.none": "（没有找到开机程序）",
    "startup.timing": "延迟的程序会在开机后 {delay} 秒开始，每个间隔 {gap} 秒（可在设置中修改）。“停用”和任务管理器的启动页一样，随时可以重新开启。",
    "settings.look": "外观和语言", "settings.theme.system": "跟随 Windows", "settings.lang.auto": "跟随 Windows",
    "settings.theme.light": "浅色", "settings.theme.dark": "深色",
    "settings.lang_restart": "需要重新启动 Baron Hub 才能切换语言，现在重启？",
    "settings.autostart": "开机自动启动（最小化到任务栏右下角）",
    "settings.admin_start": "开机以管理员身份启动（读取 CPU 温度，不用每次弹窗询问）",
    "settings.overlay_start": "启动时显示悬浮窗", "settings.auto_cool": "GPU 过热时自动切回“平衡”电源模式",
    "settings.is_admin": "✓ 当前以管理员身份运行", "settings.not_admin": "当前以普通权限运行",
    "settings.need_admin": "需要先以管理员身份运行 Baron Hub 才能修改这个设置。",
    "settings.task_failed": "Windows 不允许创建开机任务。",
    "settings.low_space_gb": "C 盘剩余少于多少 GB 时提醒我", "settings.auto_cool_temp_c": "GPU 多少 °C 算过热",
    "settings.startup_delay_s": "开机后多少秒再启动延迟程序", "settings.startup_gap_s": "延迟程序之间间隔多少秒",
    "settings.advanced": "设置文件",
    "settings.advanced_sub": "每个模式要关闭／打开哪些程序、刷新率等，可以直接修改设置文件（JSON），改完点击“重新载入”。",
    "settings.import": "导入设置文件", "settings.export": "导出设置文件", "settings.rerun": "重新自动检测",
    "settings.open_file": "打开设置文件", "settings.reload": "重新载入",
    "settings.reloaded": "设置已重新载入。模式和任务栏菜单需要重启 Baron Hub 才会更新。",
    "settings.imported": "已导入 ✓ 模式和任务栏菜单需要重启 Baron Hub 才会更新。",
    "settings.pick_file": "选择设置文件", "settings.bad_file": "设置文件有问题",
    "wizard.intro": "Baron Hub 一开始是空的，需要告诉它你用哪些程序和网站。选一种方式：",
    "wizard.import": "导入设置文件（.json）",
    "wizard.import_sub": "已经有设置文件（例如从另一台电脑导出，或按 README 示例编写）就选这个。",
    "wizard.detect": "自动检测，再自己添加几项",
    "wizard.detect_sub": "自动查找电脑上安装的常用程序和文件夹，你勾选需要的，再添加自己的网址。",
    "wizard.later": "稍后再说", "wizard.imported": "已导入设置文件 ✓", "wizard.results": "检测结果", "wizard.this_pc": "这台电脑",
    "wizard.tick": "勾选要放进启动器的项目", "wizard.none_found": "（没有找到常用程序，可以在下面自己添加）",
    "wizard.close_launchers": "学习／省电模式自动关闭游戏平台（Steam、Epic 等）",
    "wizard.add_urls": "添加网址（每行一个，可以写“名称 | 网址”）",
    "wizard.add_paths": "添加文件夹或程序（每行一个路径，可以写“名称 | 路径”）",
    "wizard.saved": "设置完成 ✓ 启动器有 {n} 个按钮",
    "hw.display": "屏幕 {w}×{h}，当前 {hz}Hz（支持 {rates}）", "hw.gpu_no": "NVIDIA 显卡：找不到",
    "hw.battery_no": "电池：没有（台式机？）",
    "overlay.disk": "{drive}  剩余 {gb} GB", "overlay.battery": "电量 {pct}%",
    "tray.title": "Baron Hub · C: 剩余 {gb} GB", "tray.quit": "退出",
    "alert.low_space": "C 盘只剩 {gb} GB，打开“硬盘管家”清理一下吧",
    "alert.too_hot": "GPU {temp}°C 过热，已切回“平衡”电源模式",
    "home.now": "当前状态", "home.active": "正在使用", "home.quick": "快捷操作", "home.overlay": "显示／隐藏悬浮窗",
    "home.clean": "硬盘管家", "home.taskmgr": "任务管理器",
    "mode.hz_max": "最高刷新率", "mode.closes": "会关闭：{apps}",
    "log.closed": "已关闭 {apps}", "log.opened": "已打开 {target}", "log.open_failed": "无法打开 {target}：{error}",
    "log.nothing": "无需更改", "log.power": "电源 → {mode}",
    "common.back": "返回", "common.done": "完成", "common.failed": "（失败）", "common.cant": "无法完成", "common.all_files": "全部",
    "cfg.not_object": "设置文件最外层必须是 { … }", "cfg.launcher_list": "launcher 必须是一个 list",
    "cfg.group_shape": "launcher 每组需要有 group（名称）和 items（list）",
    "cfg.item_shape": "“{group}”里每个按钮需要有 name 和 target", "cfg.modes_object": "modes 必须是 { … }",
    "cfg.mode_object": "模式 {key} 必须是 {{ … }}", "cfg.mode_label": "新模式 {key} 需要有 label",
    "cfg.unreadable": "无法读取这个文件：{error}",
    "app.tagline": "多合一电脑助手",
    "settings.lang.auto": "跟随 Windows",
    "page.settings.nav": "设置", "page.settings.title": "设置", "wizard.window": "Baron Hub 设置",
    "live.banner.nowin": "传感器只能在 Windows 上使用。",
    "power.best_performance": "最佳性能", "settings.general": "常规",
}

cc = OpenCC("hk2s")


def to_mandarin(text: str) -> str:
    out = cc.convert(text)
    for a, b in WORDS:
        out = out.replace(a, b)
    return out


hans = {}
for key, (hant, _en) in STRINGS.items():
    if key.startswith("settings.lang.") and key != "settings.lang.auto":
        hans[key] = hant  # language names stay in their own script
    elif key in OVERRIDES:
        hans[key] = OVERRIDES[key]
    else:
        hans[key] = to_mandarin(hant)
missing = set(OVERRIDES) - set(STRINGS)
if missing:
    sys.exit(f"OVERRIDES for unknown keys: {sorted(missing)}")
out = ROOT / "baron_hub" / "i18n_hans.py"
out.write_text('"""Simplified Chinese (Mandarin wording). Made by tools/make_hans.py; do not edit by hand."""\n\nHANS = '
               + pprint.pformat(hans, width=120, sort_dicts=True) + "\n", encoding="utf-8")
print(f"{out}: {len(hans)} strings")
