"""Write baron_hub/i18n_hans.py: the Simplified Chinese strings, converted
from the Traditional Chinese ones with OpenCC (Hong Kong -> Simplified).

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

cc = OpenCC("hk2s")
hans = {k: v[0] if k.startswith("settings.lang.") else cc.convert(v[0]) for k, v in STRINGS.items()}
out = ROOT / "baron_hub" / "i18n_hans.py"
out.write_text('"""Simplified Chinese. Made by tools/make_hans.py; do not edit by hand."""\n\nHANS = '
               + pprint.pformat(hans, width=120, sort_dicts=True) + "\n", encoding="utf-8")
print(f"{out}: {len(hans)} strings")
