# -*- coding: utf-8 -*-
"""Final integrity checks for the built single-file HTML."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "基金从业三色卡片.html"
DATA_RE = re.compile(
    r'<script id="card-data" type="application/json">(.*?)</script>', re.S
)
EXTERNAL = re.compile(
    r'(?:<script[^>]+src=|<link[^>]+href=|<img[^>]+src=)\s*["\']?https?://', re.I
)
VALID_TYPES = {"concept", "number", "process"}
VALID_PRIORITY = {0, 1, 2}
REQUIRED_UI = [
    ("已会", "已会按钮"),
    ("移出已会", "移出已会入口"),
    ("统计", "统计页"),
    ("轻点", "翻转提示"),
    ("fundcards_progress_v1", "localStorage key"),
    ("rotateY", "3D 翻转动画"),
    ("题库尚未加载", "空状态"),
    ("card-data", "数据占位"),
    ("每日任务", "每日任务页"),
    ("必考重点", "优先级红卡标签"),
    ("次重点", "优先级黄卡标签"),
    ("记得", "复习通过按钮"),
    ("忘记了", "复习遗忘按钮"),
]


def main():
    if not FINAL.exists():
        sys.exit(f"缺少 {FINAL}")
    html = FINAL.read_text(encoding="utf-8")
    errors, warns = [], []

    m = DATA_RE.findall(html)
    if len(m) != 1:
        sys.exit(f"card-data script 数量异常: {len(m)}")
    try:
        cards = json.loads(m[0])
    except Exception as e:  # noqa: BLE001
        sys.exit(f"内嵌卡片 JSON 解析失败: {e}")

    ids = set()
    for i, c in enumerate(cards):
        tag = f"#{i + 1}"
        if not isinstance(c, dict):
            errors.append(f"{tag} 不是对象")
            continue
        if c.get("id") in ids:
            errors.append(f"{tag} id 重复: {c.get('id')}")
        ids.add(c.get("id"))
        if c.get("type") not in VALID_TYPES:
            errors.append(f"{tag} type 非法: {c.get('type')}")
        if c.get("priority") not in VALID_PRIORITY:
            errors.append(f"{tag} priority 非法/缺失: {c.get('priority')!r}")
        if not str(c.get("front", "")).endswith("？"):
            errors.append(f"{tag} front 不以？结尾: {c.get('front', '')[:24]}")
        for k in ("subject", "chapter", "back"):
            if not str(c.get(k, "")).strip():
                errors.append(f"{tag} 缺 {k}")
        if not c.get("src"):
            warns.append(f"{tag} 缺 src: {c.get('front', '')[:20]}")

    for needle, desc in REQUIRED_UI:
        if needle not in html:
            errors.append(f"页面缺少{desc}（找不到「{needle}」）")
    for bad in ("__CARDS_JSON__", "<!--CARD_DATA-->", "TODO"):
        if bad in html:
            errors.append(f"页面残留占位标记 {bad}")
    if EXTERNAL.search(html):
        errors.append("页面含外部 http(s) 资源引用")
    if "https://" in html or "http://" in html:
        warns.append("页面正文含 http(s) 字符串（可能只是文字说明，需人工确认）")

    print(f"卡片数: {len(cards)}")
    for subj, label in (("s1", "科目一"), ("s2", "科目二")):
        n = sum(1 for c in cards if c.get("subject") == subj)
        print(f"  {label}: {n}")
    print(f"HTML 大小: {FINAL.stat().st_size / 1024:.0f} KB")
    for w in warns[:12]:
        print("[warn]", w)
    for e in errors[:20]:
        print("[ERROR]", e)
    print("RESULT:", "FAIL" if errors else "OK")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
